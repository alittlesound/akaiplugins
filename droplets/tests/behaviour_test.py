"""Behaviour of the whole effect: audio path, modulation, gates, delay mode, readouts, parameters, state."""
import json
import os
import re
import sys

import numpy as np

import engine as E

checks = failed = 0


def check(cond, msg):
    global checks, failed
    checks += 1
    if not cond:
        failed += 1
        print("FAIL", msg)


rms = E.rms
SR = E.SR
DEST = ["None", "Density", "Time", "Pitch", "Size", "Shape", "Feedback", "Dry / Wet", "Reverb", "Seed", "Freeze"]
SOUND = ["density", "time", "pitch", "size", "shape", "feedback", "drywet", "reverb"]
SEED, FREEZE = 9, 10
SQUARE_HELD = {"lfo1_shape": 2, "lfo1_speed": 0, "lfo1_amount": 100}     # +1 for the first 25 s
VIEWS = ["view", "view_density", "view_att_time", "view_att_pitch", "view_att_size", "view_att_shape"]
QUIET = {"reverb": 0, "feedback": 0}

params = json.load(open(os.path.join(E.ROOT, "params.json")))["params"]


def fresh(**kw):
    E.api().seed(21)
    h = E.Droplets(**kw)
    h.snap()
    if "freeze" in kw:
        h.set(freeze=kw["freeze"])
    return h


def render(x, **kw):
    h = fresh(**kw)
    y = h.run(x)
    h.close()
    return y


def hz(rate):
    """the LFO Speed setting for a free rate"""
    return 100 * np.log(rate / 0.02) / np.log(30 / 0.02)


def drain(h):
    out = []
    while True:
        k = h.changed()
        if k is None:
            return out
        out.append(k)
        assert len(out) < 20


# ---------------------------------------------------------------- parameters
h = E.Droplets()
check(drain(h) == [], "nothing to report at the start")
for p in params:
    v = h.get(p["key"])
    check(v is not None, "no value for " + p["key"])
    if "options" in p:
        check(v == p["options"][p["default"]], "default %s %r" % (p["key"], v))
        if p["key"] != "seed" and p["key"] not in VIEWS:
            for i, o in enumerate(p["options"]):
                h.set(**{p["key"]: i})
                check(h.get(p["key"]) == o, "option %s %d -> %r" % (p["key"], i, h.get(p["key"])))
            h.set(**{p["key"]: p["default"]})
    elif p.get("display") != "string":
        check(abs(float(v) - p["default"]) < 1e-4, "default %s %r != %r" % (p["key"], v, p["default"]))
    if p.get("dynamic_display"):
        for val in (p["min"], p["max"], p["default"]):
            h.set(**{p["key"]: val})
            d = h.get(p["key"] + "_display")
            check(bool(d) and len(d) <= 12 and d.isascii(), "display %s %r" % (p["key"], d))
            check(abs(float(h.get(p["key"])) - val) < 1e-4, "set %s %s -> %s" % (p["key"], val, h.get(p["key"])))
h.set(time=999, size=-5, input="nan", att_reverb=-500, root=60.6)
check(h.get("time") == "100" and h.get("size") == "0" and h.get("input") == "0"
      and h.get("att_reverb") == "-100" and h.get("root") == "61", "clamping")
for key in ("lfo0_speed", "lfo13_speed", "lfo123_speed", "lfo1speed", "lfo_dest", "lfo1_x", "nothing"):
    h.set(**{key: 3})
    check(h.get(key) is None, "unknown key answered: " + key)
check(h.get("lfo1_speed") == "50" and h.get("lfo12_speed") == "50", "unknown keys changed nothing")
for n in (1, 10, 12):
    h.set(**{"lfo%d_speed" % n: n})
check([h.get("lfo%d_speed" % n) for n in (1, 2, 10, 11, 12)] == ["1", "50", "10", "50", "12"], "two-digit LFO keys")
h.close()


def shows(key, **kw):
    h = E.Droplets(**kw)
    d = h.get(key + "_display")
    h.close()
    return d


def want(key, text, **kw):
    got = shows(key, **kw)
    check(got == text, "%s text with %s: %r, wanted %r" % (key, kw, got, text))


for v, t in ((0, "-24.00 st"), (50, "0 st"), (100, "+24.00 st")):
    want("pitch", t, pitch=v)
for v, t in ((24, "C0"), (60, "C3"), (69, "A3"), (84, "C5")):
    want("root", t, root=v)
for v, t in ((-60, "Off"), (0, "0.0 dB"), (12, "+12.0 dB"), (-6, "-6.0 dB")):
    want("input", t, input=v)
    want("output", t, output=v)
want("density", "off", density=50)
want("density", "taps", density=50, seed_mode=1)
want("density", "steady 4.7/s", density=30)
want("density", "steady 131/s", density=0)
want("density", "random 65/s", density=100)
want("density", "div 1", density=0, lfo1_dest=SEED)
want("density", "div 16", density=47, lfo1_dest=SEED)
want("density", "off", density=50, lfo1_dest=SEED)
want("density", "chance 100 %", density=100, lfo1_dest=SEED)
want("density", "steady 4.7/s", density=30, lfo1_dest=SEED, seed_mode=1)
want("density", "3.88 s", density=50, size=100)       # (the module holds 0.25 % short of noon)
want("density", "7.75 s", density=50, size=100, channels=1)
want("density", "20.67 s", density=50, size=100, quality=2, channels=1)
want("density", "clock x 1", density=45, size=100, seed_mode=1)
want("time", "0 % back", time=0)
want("time", "x 1", time=0, size=100)
want("time", "x 16", time=100, size=100)
want("time", "slice 40 %", time=40, size=100, freeze=1)
want("size", "delay", size=100)
want("size", "rev 4.00 s", size=0)
want("drywet", "50 %", drywet=50)
want("att_size", "-40 %", att_size=-40)

for mode, follow, cap, disp in ((0, 0, "SPEED", "0.77 Hz"), (1, 0, "DIVISION", "1/4"), (2, 0, "SPEED", "141 Hz"),
                                (2, 1, "RATIO", "x 2.00"), (1, 1, "DIVISION", "1/4"), (0, 1, "SPEED", "0.77 Hz")):
    h = E.Droplets(lfo12_mode=mode, lfo12_follow=follow, lfo12_speed=50)
    check(h.get("lfo12_caption") == cap, "caption %d %d %s" % (mode, follow, h.get("lfo12_caption")))
    check(h.get("lfo12_speed_display") == disp, "speed text %d %s" % (mode, h.get("lfo12_speed_display")))
    h.close()

# ---------------------------------------------------------------- labels (the "view" parameters)
h = E.Droplets()


def views():
    return "".join(h.get(v) for v in VIEWS)


check(views() == "AAAAAA", "labels at the start " + views())
for step, kw, expect, report in (
        (1, dict(lfo3_dest=2), "AABAAA", {"view_att_time"}),
        (2, dict(lfo4_dest=SEED), "ABBAAA", {"view_density"}),
        (3, dict(size=100), "BDDCCC", {"view", "view_density", "view_att_time", "view_att_pitch", "view_att_size",
                                       "view_att_shape"}),
        (4, dict(lfo4_dest=0), "BCDCCC", {"view_density"}),
        (5, dict(seed_mode=1), "BDDCCC", {"view_density"}),
        (6, dict(size=98.5), "BDDCCC", set()),                # stays in delay mode down to 98 %
        (7, dict(size=97), "AABAAA", {"view", "view_density", "view_att_time", "view_att_pitch", "view_att_size",
                                      "view_att_shape"}),
        (8, dict(size=98.5), "AABAAA", set()),                # and enters it only above 99 %
        (9, dict(lfo5_dest=3, lfo6_dest=4, lfo7_dest=5), "AABBBB", {"view_att_pitch", "view_att_size",
                                                                    "view_att_shape"})):
    h.set(**kw)
    check(views() == expect, "labels step %d: %s wanted %s" % (step, views(), expect))
    got = drain(h)
    check(set(got) == report and len(got) == len(report), "labels step %d reports %s" % (step, got))
# the screen cannot set them; if it holds something else it is told again; an echo is left alone
h.set(view=1)
check(h.get("view") == "A" and drain(h) == ["view"], "a wrong label setting is reported back")
h.set(view=0)
check(drain(h) == [], "an echo is not reported")
h.close()

# ---------------------------------------------------------------- state
rng = np.random.default_rng(3)
a, b = E.Droplets(), E.Droplets()
for p in params:
    if p["key"] in ("freeze", "seed") or p["key"] in VIEWS:
        continue
    if "options" in p:
        a.set(**{p["key"]: int(rng.integers(len(p["options"])))})
    elif p.get("display") != "string":
        v = rng.uniform(p["min"], p["max"])
        a.set(**{p["key"]: round(v) if p.get("display") == "int" else "%.4f" % v})
a.set(freeze=1)
state = a.get("state")
check(len(state) < 6000, "state length %d" % len(state))
b.set(freeze=1)
b.set(state=state)
check(b.get("freeze") == "Off", "a loaded project is not frozen")
for p in params:
    if p["key"] in ("freeze", "seed"):
        continue
    va, vb = a.get(p["key"]), b.get(p["key"])
    check(va == vb or abs(float(va) - float(vb)) < 1e-3, "state %s %s %s" % (p["key"], va, vb))
check(set(VIEWS) <= set(drain(b)), "labels re-sent after a load")
for p in params:
    if p["key"] in VIEWS:
        continue
    if "options" in p:
        a.set(**{p["key"]: len(p["options"]) - 1})
    elif p.get("display") != "string":
        a.set(**{p["key"]: -59.987654 if p["key"] in ("input", "output") else
                 (-99.987654 if p["min"] < 0 else 33.333333)})
check(len(a.get("state")) < 6000 and a.get("state").endswith(";"), "longest state %d" % len(a.get("state")))
b.set(state="drop1;size=77;bogus=1;lfo12_dest=2;=;x;view=1;seed=1")
check(b.get("size") == "77" and b.get("quality") == "Hi-Fi" and b.get("seed_mode") == "Latched"
      and b.get("lfo1_dest") == "None" and b.get("lfo12_dest") == "Time" and b.get("view") == "A"
      and b.get("seed") == "Off", "partial state")
b.set(state="mist1;size=5")
check(b.get("size") == "77", "foreign state ignored")
b.set(state="garbage")
check(b.get("size") == "77", "junk ignored")
a.close(); b.close()

# ---------------------------------------------------------------- audio path
QUALITIES = [(q, c) for q in range(4) for c in range(2)]
for q, c in QUALITIES:
    for size in (65, 100):
        h = fresh(quality=q, channels=c, size=size)
        quiet = h.run(E.silence(3.0))
        check(np.abs(quiet).max() < 4e-3, "silence in, silence out: q %d c %d size %d: %g" % (q, c, size,
                                                                                    np.abs(quiet).max()))
        h.close()
        h = fresh(quality=q, channels=c, size=size, drywet=100, density=75 if size < 99 else 30,
                  time=12 if size < 99 else 0, **QUIET)
        y = h.run(E.noise(8.0))
        check(0.01 < rms(y[-SR:]) < 0.9 and np.isfinite(y).all(), "wet sound: q %d c %d size %d: %g" % (q, c, size,
                                                                                              rms(y[-SR:])))
        check(np.abs(y).max() <= 1.0, "peak %d %d" % (q, c))
        check(h.get("underruns") == "0", "underrun q %d c %d" % (q, c))
        h.close()

# fully dry = the input, a few milliseconds later, at the same level in every quality
for q in range(4):
    h = fresh(quality=q, drywet=0, **QUIET)
    h.run(E.silence(0.3))
    imp = E.silence(0.2); imp[1000] = 0.5
    delay = int(np.argmax(np.abs(h.run(imp)[:, 0]))) - 1000
    h.close()
    check(60 <= delay <= 260, "quality %d delay %d samples" % (q, delay))
    for f in (110, 440, 3000, 7000):
        y = render(E.sine(f, 1.0, 0.3), quality=q, drywet=0, **QUIET)
        db = 20 * np.log10(rms(y[22050:, 0]) / (0.3 / 2 ** .5))
        lo = -0.35 if q < 3 else -3.5          # the cassette's wobble and low-pass are the module's
        check(lo < db < 0.35, "quality %d dry level at %d Hz: %.2f dB" % (q, f, db))
y = render(E.sine(440, 0.5, 1.0), drywet=0, **QUIET)
check(0.8 < np.abs(y).max() <= 1.0, "full-scale input rounds off: %.3f" % np.abs(y).max())
st = E.sine(440, 0.5, 0.4); st[:, 1] = 0
y = render(st, drywet=0, **QUIET)
check(rms(y[5000:, 0]) > 0.2 and rms(y[5000:, 1]) < 1e-3, "left stays left")
for c, both in ((0, False), (1, True)):
    h = fresh(channels=c, drywet=100, density=70, **QUIET)
    y = h.run(np.vstack([st] * 8))
    check((rms(y[-SR:, 1]) > 0.02) == both and rms(y[-SR:, 0]) > 0.02,
          "buffer %d: right channel %.4f" % (c, rms(y[-SR:, 1])))
    h.close()

lo = E.sine(440, 0.5, 0.1)
base = rms(render(lo, drywet=0, **QUIET)[10000:])
for key in ("input", "output"):
    for db in (-12, 6):
        r = rms(render(lo, drywet=0, **dict(QUIET, **{key: db}))[10000:]) / base
        check(abs(20 * np.log10(r) - db) < 0.2, "%s %d dB -> %.2f" % (key, db, 20 * np.log10(r)))
    check(np.abs(render(lo, **{key: -60})).max() < 1e-3, key + " off")

# the host's block size does not change the result
for q, size in ((0, 65), (1, 100), (2, 65), (3, 100)):
    x = E.noise(4.0)
    ref = None
    for block in (128, 1, 7, 64, 333):
        h = fresh(quality=q, size=size, lfo1_dest=2, att_time=50, lfo2_dest=3, att_pitch=20, density=70)
        y = h.run(x, block=block)
        check(h.get("underruns") == "0", "underrun q %d block %d" % (q, block))
        h.close()
        if ref is None:
            ref = y
        else:   # (the rate converter's rounding may differ by one 16-bit step)
            check(np.abs(ref - y).max() <= 1.01 / 32768, "q %d block %d differs by %g" % (q, block,
                                                                                    np.abs(ref - y).max()))
h = fresh()
pos = 0
x = E.noise(10.0)
while pos < len(x):
    n = int(rng.integers(1, 700))
    h.run(x[pos:pos + n], block=n)
    pos += n
check(h.get("underruns") == "0", "underrun with ragged blocks")
h.close()

# ---------------------------------------------------------------- modulation
x = E.noise(3.0)
base_kw = dict(drywet=70, density=30, reverb=40, feedback=40, size=60, time=30, shape=60)
base = render(x, **base_kw)
check(np.array_equal(base, render(x, **base_kw)), "the test itself repeats")
for dest in range(1, 9):
    name = SOUND[dest - 1]
    kw = dict(base_kw, lfo1_dest=dest, lfo1_amount=100, lfo1_speed=80)
    same = np.abs(base - render(x, **kw)).max()
    check(same <= 1.01 / 32768, "attenuverter at 0: %s moved by %g" % (name, same))
    kw["att_" + name] = 70
    check(not np.allclose(base, render(x, **kw), atol=1e-3), "att 70 changes %s" % name)
    off = np.abs(base - render(x, **dict(kw, lfo1_amount=0))).max()
    check(off <= 1.01 / 32768, "amount 0: %s moved by %g" % (name, off))
    # (Time, Pitch, Size and Shape have randomness of their own when nothing is patched in)
    unpatched = base if dest in (1, 6, 7, 8) else render(x, **dict(base_kw, **{"att_" + name: 70}))
    check(np.abs(unpatched - render(x, **dict(kw, lfo1_dest=0))).max() <= 1.01 / 32768, "dest None: %s" % name)
for n in range(1, 13):
    y = render(x, **dict(base_kw, att_drywet=80, **{"lfo%d_dest" % n: 7, "lfo%d_speed" % n: 80}))
    check(not np.allclose(base, y, atol=1e-3), "lfo %d reaches the sound" % n)
# without an LFO, each of the module's attenuverters adds randomness of its own
for name in ("time", "pitch", "size", "shape"):
    for att in (-80, 80):
        y = render(x, **dict(base_kw, **{"att_" + name: att}))
        check(not np.allclose(base, y, atol=1e-3), "random %s at %d" % (name, att))


def knob_for(law):
    """the attenuverter knob setting that the module reads as this amount"""
    v = (0.03 + np.sqrt(0.03 ** 2 + 4 * abs(law) / (2 / 0.47))) / 2
    return float(np.sign(law) * v * 200)


# attenuverters: a held full-scale LFO moves a control by a known amount
long = E.noise(5.0)
for dest, name, rng_cv in ((5, "shape", 1.6), (6, "feedback", 1.0), (7, "drywet", 1.0), (8, "reverb", 1.0),
                           (4, "size", 1.6)):
    kw = dict(drywet=60, density=30, reverb=30, feedback=30, size=60, time=30, shape=40)
    # turned left, Size and Shape become random ranges (the module's way), so only the mix knobs go both ways
    for moved_by in ((25, -15) if dest >= 6 else (25,)):
        att = knob_for(moved_by / 100 / rng_cv)
        moved = render(long, **dict(kw, lfo1_dest=dest, **SQUARE_HELD, **{"att_" + name: att}))
        scale = 1.005 if dest >= 6 else 1.0             # the module reads its mix knobs 0.5 % high
        target = render(long, **dict(kw, **{name: kw[name] + moved_by / scale}))
        d = rms(moved[-SR:] - target[-SR:]) / rms(target[-SR:])
        away = rms(render(long, **kw)[-SR:] - target[-SR:]) / rms(target[-SR:])
        check(d < 0.12 * away + 2e-3, "%s moved by %d: off by %.4f (unmoved %.4f)" % (name, moved_by, d, away))


def pitch_of(**kw):
    """semitones a steady 330 Hz tone comes out shifted by, in delay mode (the pitch shifter)"""
    y = render(E.sine(330, 9.0, 0.3), size=100, drywet=100, density=30, time=0, **dict(QUIET, **kw))
    return 12 * np.log2(E.peak(y[-65536:, 0], 60, 6000) / 330)


check(abs(pitch_of(pitch=100) - 24) < 0.6, "pitch knob in delay mode %.2f" % pitch_of(pitch=100))
sq = dict(SQUARE_HELD, lfo1_dest=3)
for st, kw in ((12, dict(att_pitch=knob_for(12 / 60))),
               (6, dict(att_pitch=knob_for(12 / 60), lfo1_amount=50))):
    got = pitch_of(**dict(sq, **kw))
    check(abs(got - st) < 0.5, "pitch modulation %g: %.2f" % (st, got))
two = dict(sq, att_pitch=knob_for(12 / 60), lfo1_amount=50, lfo11_dest=3, lfo11_shape=2, lfo11_speed=0,
           lfo11_amount=50)
got = pitch_of(**two)
check(abs(got - 12) < 0.5, "two halves make a whole: %.2f" % got)

# ---------------------------------------------------------------- Freeze
a_tone, b_tone = E.sine(330, 5.0, 0.3), E.sine(880, 3.0, 0.3)
for q, c in QUALITIES:
    h = fresh(quality=q, channels=c, drywet=100, density=75, size=55, time=2, shape=70, **QUIET)
    h.run(a_tone)
    h.set(freeze=1)
    h.run(b_tone[:SR // 2])
    y = h.run(b_tone)
    check(h.get("frozen") == "On", "frozen flag")
    f = E.peak(y[-65536:, 0], 100, 3000)
    check(abs(f - 330) < 25, "q %d c %d frozen keeps the old sound: %.0f Hz (%.3f)" % (q, c, f, rms(y[-SR:])))
    h.set(freeze=0)
    h.run(np.vstack([b_tone] * 6))          # long enough to refill the longest buffer's newest part
    y = h.run(b_tone)
    f = E.peak(y[-32768:, 0], 100, 3000)
    check(abs(f - 880) < 25, "q %d c %d thaws: %.0f Hz" % (q, c, f))
    h.close()


def frozen_trace(h, seconds, **transport):
    out = []
    total = int(seconds * SR / 128)
    for i in range(total):
        kw = dict(transport)
        if "ppq" in kw:
            kw["ppq"] = kw["ppq"] + i * 128 * kw["bpm"] / 60.0 / SR
        h.run(E.silence(128.5 / SR), **kw)
        out.append(h.get("frozen") == "On")
    return np.array(out)


h = fresh(lfo1_dest=FREEZE, lfo1_shape=2, lfo1_speed=hz(1.0))
t = frozen_trace(h, 4.0)
h.close()
edges = int(np.sum(t[1:] != t[:-1]))
check(edges in (7, 8) and abs(t.mean() - 0.5) < 0.03, "LFO freezes and thaws: %d edges, %.2f" % (edges, t.mean()))
for kw in (dict(lfo1_amount=0), dict(lfo1_dest=0)):
    h = fresh(**dict(dict(lfo1_dest=FREEZE, lfo1_shape=2, lfo1_speed=60), **kw))
    check(frozen_trace(h, 1.0).mean() == 0, "no freeze with %s" % kw)
    h.close()
h = fresh(freeze=1, lfo1_dest=FREEZE, lfo1_shape=2, lfo1_speed=60)
check(frozen_trace(h, 1.0).all(), "the button holds whatever the LFO does")
h.close()
for kw, released in (({"quality": 1}, True), ({"channels": 1}, True), ({"quality": 0}, False),
                     ({"channels": 0}, False), ({"size": 10}, False), ({"seed_mode": 1}, False)):
    h = fresh()
    h.set(freeze=1)
    drain(h)
    h.set(**kw)
    got = drain(h)
    check(h.get("freeze") == ("Off" if released else "On"), "freeze after %s" % kw)
    check(("freeze" in got) == released, "report after %s: %s" % (kw, got))
    h.close()


# ---------------------------------------------------------------- Seed
def bursts(y, thresh=0.01):
    env = np.array([rms(y[i:i + 441, 0]) for i in range(0, len(y) - 441, 441)])
    on = env > thresh
    return int(np.sum(on[1:] & ~on[:-1])) + int(on[0]), env


grain = dict(size=45, drywet=100, time=10, shape=70, **QUIET)
tone = E.sine(330, 4.0, 0.4)
# latched with Density at noon: nothing
h = fresh(density=50, **grain)
h.run(tone)
n, env = bursts(h.run(tone[:2 * SR]))
check(n == 0, "latched at noon makes no grains: %d %g" % (n, env.max()))
# the first tap only lets go of the latch, and says so (as on the module: at noon it makes no grain)
drain(h)
h.set(seed=1)
check(h.get("seed") == "On" and h.get("seed_mode") == "Gated", "a tap switches to Gated")
check("seed_mode" in drain(h), "and reports it")
y = h.run(tone[:SR])
check(h.get("seed") == "Off", "the gate closes by itself")
check(bursts(y)[0] == 0, "the tap that unlatches is silent: %d" % bursts(y)[0])
h.set(seed=1)
y = h.run(tone[:SR])
check(bursts(y)[0] == 1, "one tap, one grain: %d" % bursts(y)[0])
h.set(seed=1); h.set(seed=0)
check(bursts(h.run(tone[:SR]))[0] == 1, "release right away still seeds")
check("seed_mode" not in drain(h), "reported only when it changes")
h.set(seed=1); h.run(tone[:2000]); h.set(seed=1)
y = h.run(tone[:SR])
check(bursts(y)[0] >= 1, "a second tap while the gate is open seeds again: %d" % bursts(y)[0])
h.close()
# latched, grains run by themselves; gated, they do not
for mode, runs in ((0, True), (1, False)):
    h = fresh(density=25, seed_mode=mode, **grain)
    h.run(tone)
    y = h.run(tone[:2 * SR])
    check((rms(y) > 0.01) == runs, "seed mode %d runs by itself: %g" % (mode, rms(y)))
    if not runs:
        h.set(seed=1)
        check(rms(h.run(tone[:SR // 2])) > 0.01, "gated grains while the tap's gate is open")
    h.close()


def count(**kw):
    h = fresh(**dict(grain, size=40, **kw))
    h.run(tone)
    n = bursts(h.run(tone))[0]
    h.close()
    return n


two_hz = dict(lfo1_dest=SEED, lfo1_shape=2, lfo1_speed=hz(2.0))
n = count(density=50, seed_mode=1, **two_hz)
check(7 <= n <= 9, "gated: a 2 Hz LFO on Seed fires a grain per cycle: %d in 4 s" % n)
n = count(density=0, **two_hz)
check(7 <= n <= 9, "latched, divide by 1: %d" % n)
n = count(density=21, **two_hz)             # divide by 4
check(1 <= n <= 3, "latched, divide by 4: %d" % n)
n = count(density=100, **two_hz)
check(7 <= n <= 9, "latched, chance 100 %%: %d" % n)
check(count(density=50, **two_hz) == 0, "latched at noon passes nothing")

# ---------------------------------------------------------------- delay mode: the echo is where the readout says


def seconds_of(text):
    m = re.match(r"([\d.]+) (ms|s)$", text)
    return float(m.group(1)) / (1000 if m.group(2) == "ms" else 1)


def echo(h, wait=6.0):
    """seconds from a short burst to its loudest echo"""
    burst = E.silence(wait)
    burst[:200] = E.noise(200.5 / SR, 0.8)[:200]
    y = h.run(burst)[:, 0]
    env = np.convolve(np.abs(y), np.ones(200) / 200, "same")
    env[:600] = 0                              # past any dry leak
    return int(np.argmax(env)) / SR, env.max()


for q, c in QUALITIES:
    for density, t, mult in ((40, 0, 1), (30, 0, 1), (35, 20, 4)):
        h = fresh(quality=q, channels=c, size=100, density=density, time=t, shape=0, drywet=100, **QUIET)
        base_time = seconds_of(h.get("density_display"))
        check(h.get("time_display") == "x %d" % mult, "time readout %s" % h.get("time_display"))
        expect = base_time * mult
        if expect > 4.5:
            h.close()
            continue
        h.run(E.silence(4.0))
        got, level = echo(h)
        check(level > 0.02 and abs(got - expect) < 0.008 + 0.002 * expect,
              "q %d c %d density %d x%d: echo after %.3f s, readout says %.3f (level %.3f)"
              % (q, c, density, mult, got, expect, level))
        h.close()
for came_from in (80, 5):
    h = fresh(size=100, density=came_from, time=0, shape=0, drywet=100, **QUIET)
    h.run(E.silence(1.0 if came_from < 50 else 3.0))
    h.set(density=38)
    before = seconds_of(h.get("density_display"))
    h.run(E.silence(5.0))
    after = seconds_of(h.get("density_display"))
    got, level = echo(h)
    check(before == after and level > 0.02 and abs(got - after) < 0.012,
          "turned from %d: echo %.3f s, readout %.3f then %.3f" % (came_from, got, before, after))
    h.close()
# turned again before delay mode has taken over (its first 1.5 s)
h = fresh(size=100, density=80, time=0, shape=0, drywet=100, **QUIET)
h.run(E.silence(0.5))
h.set(density=38)
h.run(E.silence(5.0))
got, level = echo(h)
check(level > 0.02 and abs(got - seconds_of(h.get("density_display"))) < 0.012,
      "turned during the changeover: echo %.3f s, readout %s" % (got, h.get("density_display")))
h.close()
# tap tempo: two taps half a second apart, Density where the ratio is 1
h = fresh(size=100, density=45, time=0, shape=0, seed_mode=1, drywet=100, **QUIET)
h.run(E.silence(4.0))
h.set(seed=1); h.run(E.silence(0.5)); h.set(seed=1); h.run(E.silence(1.5))
check(h.get("density_display") == "clock x 1", "clock readout %s" % h.get("density_display"))
got, level = echo(h, 3.0)
check(abs(got - 0.5) < 0.02 and level > 0.02, "tapped tempo: echo after %.3f s" % got)
h.close()
# a synced LFO on Seed clocks it the same way: 1/4 at 100 bpm
h = fresh(size=100, density=45, time=0, shape=0, drywet=100, lfo1_dest=SEED, lfo1_shape=2, lfo1_mode=1,
          lfo1_speed=100 * 8 / 16, **QUIET)
h.run(E.silence(6.0), bpm=100.0)
burst = E.silence(3.0)
burst[:200] = E.noise(200.5 / SR, 0.8)[:200]
y = np.abs(h.run(burst, bpm=100.0)[:, 0])
env = np.convolve(y, np.ones(200) / 200, "same"); env[600:] *= 1; env[:600] = 0
check(abs(np.argmax(env) / SR - 0.6) < 0.02, "LFO clock at 100 bpm: echo after %.3f s" % (np.argmax(env) / SR))
h.close()
# the Size attenuverter is the echo's tone in delay mode
bright = {}
for att in (-90, 0, 90):
    y = render(E.noise(6.0), size=100, density=30, time=0, drywet=100, att_size=att, **QUIET)
    f, m = E.spectrum(y[-65536:, 0])
    bright[att] = float(m[f > 6000].sum() / m[f < 500].sum())
check(bright[-90] < 0.5 * bright[0] < 0.25 * bright[90] or bright[-90] < bright[0] < bright[90],
      "filter: %s" % bright)
# Freeze in delay mode loops what is there
h = fresh(size=100, density=40, time=0, shape=100, drywet=100, **QUIET)
h.run(a_tone)
h.set(freeze=1)
h.run(b_tone)
y = h.run(b_tone)
check(abs(E.peak(y[-65536:, 0], 100, 3000) - 330) < 25 and rms(y[-SR:]) > 0.02, "delay freeze %.0f Hz %.3f"
      % (E.peak(y[-65536:, 0], 100, 3000), rms(y[-SR:])))
h.close()

# ---------------------------------------------------------------- tempo sync: a square on Freeze, 1/2 note, follows the song
sync = dict(lfo1_dest=FREEZE, lfo1_shape=2, lfo1_mode=1, lfo1_speed=100 * 5 / 16)
for start in (0.0, 1.0, 32.5):
    h = fresh(**sync)
    check(h.get("lfo1_speed_display") == "1/2", "division text")
    t = frozen_trace(h, 3.0, bpm=120.0, ppq=start, playing=True)
    h.close()
    beats = start + (np.arange(len(t)) + 1) * 128 * 2.0 / SR
    wanted = (beats % 2.0) < 1.0
    away = np.abs((beats + 0.5) % 1.0 - 0.5) > 0.03
    check(np.array_equal(t[away], wanted[away]), "locked to the song from %g: %d wrong"
          % (start, np.sum(t[away] != wanted[away])))
h = fresh(**sync)
t = frozen_trace(h, 6.0, bpm=60.0, playing=False, ppq=0.7)
h.close()
edges = np.flatnonzero(t[1:] != t[:-1]) * 128 / SR
check(len(edges) >= 4 and np.allclose(np.diff(edges), 1.0, atol=0.02), "stopped: free at the tempo %s" % edges)

# ---------------------------------------------------------------- switching while running
h = fresh(density=70)
x = E.noise(30.0)
for i in range(0, 600):
    if i % 7 == 0:
        h.set(size=float(rng.choice([0, 30, 70, 100, 100])))
    if i % 11 == 0:
        h.set(quality=int(rng.integers(4)))
    if i % 13 == 0:
        h.set(channels=int(rng.integers(2)))
    if i % 5 == 0:
        h.set(freeze=int(rng.integers(2)), seed_mode=int(rng.integers(2)))
    if i % 17 == 0:
        h.set(seed=1)
    if i % 19 == 0:
        h.set(lfo1_dest=int(rng.integers(len(DEST))), att_size=float(rng.uniform(-100, 100)))
    if i % 97 == 96:
        h.set(state=h.get("state"))
    y = h.run(x[i * 2048:(i + 1) * 2048])
    if not np.isfinite(y).all() or np.abs(y).max() > 1.0:
        break
check(i == 599 and h.get("underruns") == "0", "switching %d, underruns %s" % (i, h.get("underruns")))
h.set(quality=0, channels=0, freeze=0, seed_mode=0, size=65, density=70, lfo1_dest=0, drywet=100)
y = h.run(E.noise(5.0))
check(rms(y[-SR:]) > 0.03, "still sounds after all that: %g" % rms(y[-SR:]))
h.close()

# ---------------------------------------------------------------- two instances
x = E.noise(2.0)
steady = dict(density=30, drywet=100)
alone = render(x, **steady)
E.api().seed(21)
a, b = E.Droplets(**steady), E.Droplets(quality=3, density=80, size=100)
a.snap()
parts = []
for i in range(0, len(x), 128):
    b.run(E.noise(128.5 / SR, 0.5, seed=i))
    parts.append(a.run(x[i:i + 128]))
a.close(); b.close()
check(np.abs(alone - np.vstack(parts)).max() <= 1.01 / 32768, "instances independent: %g"
      % np.abs(alone - np.vstack(parts)).max())

print("behaviour_test: %d checks, %d failed" % (checks, failed))
sys.exit(failed != 0)
