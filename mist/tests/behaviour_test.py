"""Behaviour of the whole effect: audio path, modulation, gates, parameters, state."""
import json
import os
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
STRETCH, GRANULAR, LOOPER, SPECTRAL = 1, 0, 2, 3
DEST = ["None", "Position", "Size", "Pitch", "Density", "Texture", "Dry / Wet", "Spread", "Feedback", "Reverb",
        "Freeze", "Trigger"]
SOUND = ["position", "size", "pitch", "density", "texture", "drywet", "spread", "feedback", "reverb"]
SQUARE_HELD = {"lfo1_shape": 2, "lfo1_speed": 0, "lfo1_amount": 100}     # +1 for the first 25 s

params = json.load(open(os.path.join(E.ROOT, "params.json")))["params"]


def fresh(**kw):
    E.api().seed(21)
    h = E.Mist(**kw)
    h.snap()
    if "freeze" in kw:
        h.set(freeze=kw["freeze"])
    return h


def render(x, **kw):
    h = fresh(**kw)
    y = h.run(x)
    h.close()
    return y


# every parameter is answered, defaults agree with params.json, display text exists
h = E.Mist()
for p in params:
    v = h.get(p["key"])
    check(v is not None, "no value for " + p["key"])
    if "options" in p:
        check(v == p["options"][p["default"]], "default %s %r" % (p["key"], v))
        if p["key"] != "trig":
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
            check(bool(d) and len(d) <= 12, "display %s %r" % (p["key"], d))
            check(abs(float(h.get(p["key"])) - val) < 1e-4, "set %s %s -> %s" % (p["key"], val, h.get(p["key"])))
h.set(position=999, size=-5, input="nan", att_reverb=-500, root=60.6)
check(h.get("position") == "100" and h.get("size") == "0" and h.get("input") == "0"
      and h.get("att_reverb") == "-100" and h.get("root") == "61", "clamping")
for key in ("lfo0_speed", "lfo13_speed", "lfo123_speed", "lfo1speed", "lfo_dest", "lfo1_x", "nothing"):
    h.set(**{key: 3})
    check(h.get(key) is None, "unknown key answered: " + key)
check(h.get("lfo1_speed") == "50" and h.get("lfo12_speed") == "50", "unknown keys changed nothing")
for n in (1, 10, 12):
    h.set(**{"lfo%d_speed" % n: n})
check([h.get("lfo%d_speed" % n) for n in (1, 2, 10, 11, 12)] == ["1", "50", "10", "50", "12"], "two-digit LFO keys")
for val, text in ((0, "-24.00 st"), (50, "0 st"), (100, "+24.00 st")):
    h.set(pitch=val)
    check(h.get("pitch_display") == text, "pitch text %s %s" % (val, h.get("pitch_display")))
for val, text in ((24, "C0"), (60, "C3"), (69, "A3"), (84, "C5")):
    h.set(root=val)
    check(h.get("root_display") == text, "root text %s %s" % (val, h.get("root_display")))
for val, text in ((-60, "Off"), (0, "0.0 dB"), (18, "+18.0 dB"), (-6, "-6.0 dB")):
    h.set(input=val)
    check(h.get("input_display") == text, "input text %s %s" % (val, h.get("input_display")))
for mode, follow, cap, disp in ((0, 0, "SPEED", "0.77 Hz"), (1, 0, "DIVISION", "1/4"), (2, 0, "SPEED", "141 Hz"),
                                (2, 1, "RATIO", "x 2.00"), (1, 1, "DIVISION", "1/4"), (0, 1, "SPEED", "0.77 Hz")):
    h.set(lfo12_mode=mode, lfo12_follow=follow, lfo12_speed=50)
    check(h.get("lfo12_caption") == cap, "caption %d %d %s" % (mode, follow, h.get("lfo12_caption")))
    check(h.get("lfo12_speed_display") == disp, "speed text %d %s" % (mode, h.get("lfo12_speed_display")))
h.close()

# state round trip with every parameter changed (Freeze and the trigger button are not part of a project)
rng = np.random.default_rng(3)
a, b = E.Mist(), E.Mist()
for p in params:
    if p["key"] in ("freeze", "trig"):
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
    if p["key"] in ("freeze", "trig"):
        continue
    va, vb = a.get(p["key"]), b.get(p["key"])
    check(va == vb or abs(float(va) - float(vb)) < 1e-3, "state %s %s %s" % (p["key"], va, vb))
# longest possible state fits the host's chunk
for p in params:
    if "options" in p:
        a.set(**{p["key"]: len(p["options"]) - 1})
    elif p.get("display") != "string":
        a.set(**{p["key"]: -59.987654 if p["key"] == "input" else (-99.987654 if p["min"] < 0 else 33.333333)})
check(len(a.get("state")) < 6000 and a.get("state").endswith(";"), "longest state %d" % len(a.get("state")))
# a chunk resets what it does not name, and junk is ignored
b.set(state="mist1;size=77;bogus=1;lfo12_dest=2;=;x")
check(b.get("size") == "77" and b.get("mode") == "Granular" and b.get("quality") == "Stereo 1 s"
      and b.get("lfo1_dest") == "None" and b.get("lfo12_dest") == "Size", "partial state")
b.set(state="halo1;size=5")
check(b.get("size") == "77", "foreign state ignored")
b.set(state="garbage")
check(b.get("size") == "77", "junk ignored")
a.close(); b.close()

# ---- audio path
x = E.sine(330, 1.0, 0.4)
for mode in range(4):
    for q in range(4):
        h = fresh(mode=mode, quality=q)
        quiet = h.run(E.silence(2.0))
        check(np.abs(quiet).max() < 1e-3, "silence in, silence out: mode %d q %d %g" % (mode, q, np.abs(quiet).max()))
        h.close()
        h = fresh(mode=mode, quality=q, drywet=100, reverb=0, feedback=0, density=75)
        y = h.run(E.noise(5.0))
        check(0.02 < rms(y[-SR:]) < 0.9 and np.isfinite(y).all(), "wet sound: mode %d q %d %g" % (mode, q, rms(y[-SR:])))
        check(np.abs(y).max() <= 1.0, "peak %d %d" % (mode, q))
        check(h.get("underruns") == "0", "underrun mode %d q %d" % (mode, q))
        h.close()

# fully dry = the input, 2.5 ms later
h = fresh(drywet=0, reverb=0, feedback=0)
y = h.run(E.noise(1.0, 0.3))
h.close()
h = fresh(drywet=0, reverb=0, feedback=0)
imp = E.silence(0.2); imp[1000] = 0.5
delay = int(np.argmax(np.abs(h.run(imp)[:, 0]))) - 1000
h.close()
check(80 <= delay <= 160, "delay %d samples" % delay)
for f in (60, 440, 3000, 9000):
    y = render(E.sine(f, 0.5, 0.4), drywet=0, reverb=0, feedback=0)
    db = 20 * np.log10(rms(y[10000:20000]) / (0.4 / 2 ** .5))
    check(abs(db) < 0.2, "dry level at %d Hz: %.2f dB" % (f, db))
y = render(E.sine(440, 0.5, 1.0), drywet=0, reverb=0, feedback=0)
check(0.85 < np.abs(y).max() < 1.0, "full-scale input rounds off: %.3f" % np.abs(y).max())
# stereo stays in its channels
st = E.sine(440, 0.5, 0.4); st[:, 1] = 0
y = render(st, drywet=0, reverb=0, feedback=0)
check(rms(y[5000:, 0]) > 0.2 and rms(y[5000:, 1]) < 1e-3, "left stays left")

# input level
lo = E.sine(440, 0.5, 0.1)
base = rms(render(lo, drywet=0, reverb=0, feedback=0)[10000:])
for db in (-12, 6):
    r = rms(render(lo, drywet=0, reverb=0, feedback=0, input=db)[10000:]) / base
    check(abs(20 * np.log10(r) - db) < 0.2, "input %d dB -> %.2f" % (db, 20 * np.log10(r)))
check(np.abs(render(lo, input=-60)).max() < 1e-3, "input off")

# the host's block size does not change the result
for mode in range(4):
    x = E.noise(1.5)
    E.api().seed(5)
    ref = None
    for block in (128, 1, 7, 64, 333):
        h = fresh(mode=mode, lfo1_dest=1, att_position=50, lfo2_dest=3, att_pitch=40, density=75)
        y = h.run(x, block=block)
        check(h.get("underruns") == "0", "underrun mode %d block %d" % (mode, block))
        h.close()
        if ref is None:
            ref = y
        else:
            # (the rate converter's rounding may differ by one 16-bit step)
            check(np.abs(ref - y).max() <= 1.01 / 32768, "mode %d block %d differs by %g" % (mode, block, np.abs(ref - y).max()))
# ... nor do ragged sizes
h = fresh()
pos = 0
x = E.noise(10.0)
while pos < len(x):
    n = int(rng.integers(1, 700))
    h.run(x[pos:pos + n], block=n)
    pos += n
check(h.get("underruns") == "0", "underrun with ragged blocks")
h.close()

# ---- modulation
x = E.noise(3.0)
base_kw = dict(drywet=70, density=75, reverb=40, feedback=40)
base = render(x, **base_kw)
check(np.array_equal(base, render(x, **base_kw)), "the test itself repeats")
for dest in range(1, 10):
    name = SOUND[dest - 1]
    kw = dict(base_kw, lfo1_dest=dest, lfo1_amount=100, lfo1_speed=80)
    check(np.array_equal(base, render(x, **kw)), "att 0: %s" % name)
    kw["att_" + name] = 70
    check(not np.allclose(base, render(x, **kw), atol=1e-3), "att 70 changes %s" % name)
    check(np.array_equal(base, render(x, **dict(kw, lfo1_amount=0))), "amount 0: %s" % name)
    check(np.array_equal(base, render(x, **dict(kw, lfo1_dest=0))), "dest None: %s" % name)
for n in range(1, 13):
    y = render(x, **dict(base_kw, att_drywet=80, **{"lfo%d_dest" % n: 6, "lfo%d_speed" % n: 80}))
    check(not np.allclose(base, y, atol=1e-3), "lfo %d reaches the sound" % n)

# attenuverter law (square of the knob): a held +1 at 50 % adds 25 points, at -50 % takes them away
for dest in range(1, 10):
    name = SOUND[dest - 1]
    if name == "pitch":
        continue
    kw = dict(base_kw)
    kw[name] = 40
    for att, want in ((50, 65), (-50, 15), (100, 100), (-100, 0)):
        moved = render(x, **dict(kw, lfo1_dest=dest, **SQUARE_HELD, **{"att_" + name: att}))
        want_y = render(x, **dict(kw, **{name: want}))
        check(np.abs(moved - want_y).max() < 4e-3, "%s att %d = knob %d: %g" % (name, att, want,
                                                                             np.abs(moved - want_y).max()))


def shift(**kw):
    """semitones a steady 330 Hz tone comes out shifted by, in Stretch mode"""
    y = render(E.sine(330, 5.0, 0.3), mode=STRETCH, drywet=100, reverb=0, feedback=0, density=0, texture=50, **kw)
    return 12 * np.log2(E.peak(y[-65536:, 0], 40, 6000) / 330)


att12 = 100 * 0.25 ** 0.25      # fourth power of this x 48 st = 12 st
sq = dict(SQUARE_HELD, lfo1_dest=3)
for want, kw in ((12, dict(att_pitch=att12)), (-12, dict(att_pitch=-att12)),
                 (6, dict(att_pitch=att12, lfo1_amount=50))):
    got = shift(**dict(sq, **kw))
    check(abs(got - want) < 0.25, "pitch mod %g: %g" % (want, got))
two = dict(sq, att_pitch=att12, lfo1_amount=50, lfo11_dest=3, lfo11_shape=2, lfo11_speed=0, lfo11_amount=50)
got = shift(**two)
check(abs(got - 12) < 0.25, "two halves make a whole: %g" % got)
got = shift(pitch=100, att_pitch=100, **sq)
check(abs(got - 48) < 0.5, "pitch stops at +48 st: %g" % got)

# ---- Freeze
a_tone, b_tone = E.sine(330, 4.0, 0.3), E.sine(880, 4.0, 0.3)
for mode in (GRANULAR, STRETCH, LOOPER, SPECTRAL):
    h = fresh(mode=mode, drywet=100, reverb=0, feedback=0, density=75, texture=50)
    h.run(a_tone)
    h.set(freeze=1)
    y = h.run(b_tone)
    check(h.get("frozen") == "On", "frozen flag")
    f = E.peak(y[-65536:, 0], 100, 3000)
    check(abs(f - 330) < 25, "mode %d frozen keeps the old sound: %.0f Hz (%.3f)" % (mode, f, rms(y[-SR:])))
    h.set(freeze=0)
    y = h.run(b_tone)
    f = E.peak(y[-32768:, 0], 100, 3000)
    check(abs(f - 880) < 25, "mode %d thaws: %.0f Hz" % (mode, f))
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


h = fresh(lfo1_dest=10, lfo1_shape=2, lfo1_speed=100 * np.log(1 / 0.02) / np.log(30 / 0.02))   # 1 Hz square
t = frozen_trace(h, 4.0)
h.close()
edges = int(np.sum(t[1:] != t[:-1]))
check(edges in (7, 8) and abs(t.mean() - 0.5) < 0.03, "LFO freezes and thaws: %d edges, %.2f" % (edges, t.mean()))
for kw, want in ((dict(lfo1_amount=0), 0.0), (dict(lfo1_dest=0), 0.0)):
    h = fresh(**dict(dict(lfo1_dest=10, lfo1_shape=2, lfo1_speed=60), **kw))
    check(frozen_trace(h, 1.0).mean() == want, "no freeze with %s" % kw)
    h.close()
h = fresh(freeze=1, lfo1_dest=10, lfo1_shape=2, lfo1_speed=60)
check(frozen_trace(h, 1.0).all(), "the button holds whatever the LFO does")
h.close()
# changing the buffer's format lets go of the button, and says so
for kw, released in (({"quality": 1}, True), ({"mode": SPECTRAL}, True), ({"mode": STRETCH}, False),
                     ({"mode": LOOPER}, False), ({"quality": 0}, False), ({"size": 10}, False)):
    h = fresh()
    h.set(freeze=1)
    check(h.changed() is None, "nothing to report")
    h.set(**kw)
    check(h.get("freeze") == ("Off" if released else "On"), "freeze after %s" % kw)
    check(h.changed() == ("freeze" if released else None), "report after %s" % kw)
    check(h.changed() is None, "reported once")
    h.close()


# ---- Trigger (granular with Density at its centre makes grains only when triggered)
def bursts(y, thresh=0.01):
    env = np.array([rms(y[i:i + 441, 0]) for i in range(0, len(y) - 441, 441)])
    on = env > thresh
    return int(np.sum(on[1:] & ~on[:-1])) + int(on[0]), env


quiet_kw = dict(density=50, size=35, drywet=100, reverb=0, feedback=0, position=20, texture=50)
tone = E.sine(330, 4.0, 0.4)
h = fresh(**quiet_kw)
h.run(tone)
n, env = bursts(h.run(tone[:2 * SR]))
check(n == 0, "no grains without a trigger: %d %g" % (n, env.max()))
h.set(trig=1)
check(h.get("trig") == "On", "trigger lamp")
y = h.run(tone[:SR])
check(h.get("trig") == "Off", "trigger gate closes by itself")
check(bursts(y)[0] == 1, "one tap, one grain: %d" % bursts(y)[0])
h.set(trig=1); h.set(trig=0)
check(bursts(h.run(tone[:SR]))[0] == 1, "release right away still triggers")
h.set(trig=1); h.run(tone[:SR]); h.set(trig=1)
check(bursts(h.run(tone[:SR]))[0] == 1, "a second tap without a release triggers again")
h.close()
h = fresh(lfo1_dest=11, lfo1_shape=2, lfo1_speed=100 * np.log(2 / 0.02) / np.log(30 / 0.02), **quiet_kw)
h.run(tone)
n = bursts(h.run(tone))[0]
check(7 <= n <= 9, "2 Hz LFO fires a grain per cycle: %d in 4 s" % n)
h.close()

# ---- tempo sync: a square on Freeze, half a note long (2 beats = 1 s at 120), follows the song
sync = dict(lfo1_dest=10, lfo1_shape=2, lfo1_mode=1, lfo1_speed=100 * 5 / 16)
for start in (0.0, 1.0, 32.5):
    h = fresh(**sync)
    check(h.get("lfo1_speed_display") == "1/2", "division text")
    t = frozen_trace(h, 3.0, bpm=120.0, ppq=start, playing=True)
    h.close()
    beats = start + (np.arange(len(t)) + 1) * 128 * 2.0 / SR
    want = (beats % 2.0) < 1.0
    away = np.abs((beats + 0.5) % 1.0 - 0.5) > 0.03          # not right at an edge
    check(np.array_equal(t[away], want[away]), "locked to the song from %g: %d wrong" % (start, np.sum(t[away] != want[away])))
h = fresh(**sync)
t = frozen_trace(h, 6.0, bpm=60.0, playing=False, ppq=0.7)
h.close()
edges = np.flatnonzero(t[1:] != t[:-1]) * 128 / SR
check(len(edges) >= 4 and np.allclose(np.diff(edges), 1.0, atol=0.02), "stopped: free at the tempo %s" % edges)

# ---- switching while running
h = fresh(density=75)
x = E.noise(20.0)
for i in range(0, 400):
    if i % 7 == 0:
        h.set(mode=int(rng.integers(4)))
    if i % 11 == 0:
        h.set(quality=int(rng.integers(4)))
    if i % 5 == 0:
        h.set(freeze=int(rng.integers(2)))
    y = h.run(x[i * 512:(i + 1) * 512])
    if not np.isfinite(y).all() or np.abs(y).max() > 1.0:
        break
check(i == 399 and h.get("underruns") == "0", "mode switching %d" % i)
h.set(mode=0, quality=0, freeze=0)
y = h.run(E.noise(3.0))
check(rms(y[-SR:]) > 0.05, "still sounds after all that")
h.close()

# ---- two instances do not disturb each other (Stretch draws no random numbers)
x = E.noise(2.0)
alone = render(x, mode=STRETCH, drywet=100)
E.api().seed(21)
a, b = E.Mist(mode=STRETCH, drywet=100), E.Mist(mode=SPECTRAL, quality=3)
a.snap()
parts = []
for i in range(0, len(x), 128):
    b.run(E.noise(128.5 / SR, 0.5, seed=i))
    parts.append(a.run(x[i:i + 128]))
a.close(); b.close()
check(np.array_equal(alone, np.vstack(parts)), "instances independent")

print("behaviour_test: %d checks, %d failed" % (checks, failed))
sys.exit(failed != 0)
