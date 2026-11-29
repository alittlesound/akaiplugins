"""Behaviour of the whole engine: modulation, MIDI, parameters, state."""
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


def pitch(x, near, semis=3.0):
    s = x.sum(1)
    return 12 * np.log2(E.peak_near(s, E.hz(near), semis)[0] / E.hz(near))


def rms(x):
    return float(np.sqrt((x ** 2).mean()))


params = json.load(open(os.path.join(E.ROOT, "params.json")))["params"]

# every parameter is answered, defaults agree with params.json, display text exists
h = E.Halo()
for p in params:
    v = h.get(p["key"])
    check(v is not None, "no value for " + p["key"])
    if "options" in p:
        check(v == p["options"][p["default"]], "default %s %r" % (p["key"], v))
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
h.set(frequency=99, structure=-5, volume="nan")
check(h.get("frequency") == "30" and h.get("structure") == "0" and h.get("volume") == "0", "clamping")
for mode, follow, cap, disp in ((0, 0, "SPEED", "0.77 Hz"), (1, 0, "DIVISION", "1/4"), (2, 0, "SPEED", None),
                                (2, 1, "RATIO", None), (1, 1, "DIVISION", "1/4"), (0, 1, "SPEED", "0.77 Hz")):
    h.set(lfo3_mode=mode, lfo3_follow=follow, lfo3_speed=50)
    check(h.get("lfo3_caption") == cap, "caption %d %d %s" % (mode, follow, h.get("lfo3_caption")))
    if disp:
        check(h.get("lfo3_speed_display") == disp, "speed text %d %s" % (mode, h.get("lfo3_speed_display")))
    else:
        d = h.get("lfo3_speed_display")
        check(d == "x 2.00" if follow else d.endswith(" Hz"), "speed text " + d)
h.close()

# state round trip with every parameter changed
rng = np.random.default_rng(3)
a, b = E.Halo(), E.Halo()
for p in params:
    if "options" in p:
        a.set(**{p["key"]: int(rng.integers(len(p["options"])))})
    elif p.get("display") != "string":
        v = rng.uniform(p["min"], p["max"])
        a.set(**{p["key"]: round(v) if p.get("display") == "int" else "%.4f" % v})
state = a.get("state")
check(len(state) < 4000, "state length %d" % len(state))
b.set(state=state)
for p in params:
    va, vb = a.get(p["key"]), b.get(p["key"])
    check(va == vb or abs(float(va) - float(vb)) < 1e-3, "state %s %s %s" % (p["key"], va, vb))
# a chunk resets what it does not name, and junk is ignored
b.set(state="halo1;structure=77;bogus=1;lfo9_dest=2;=;x")
check(b.get("structure") == "77" and b.get("model") == "Modal" and b.get("lfo1_dest") == "None", "partial state")
b.set(state="garbage")
check(b.get("structure") == "77", "foreign state ignored")
a.close(); b.close()


def play(note=60, vel=100, secs=1.0, settle=0.3, **kw):
    kw.setdefault("damping", 80)
    h = E.Halo(**kw)
    h.set(state=h.get("state"))      # snap smoothed knobs, as a project load does
    h.render(0.05)
    h.note(note, vel)
    x = h.render(secs)
    h.close()
    return x


# silent until the first note
h = E.Halo(model=3, damping=100)
check(rms(h.render(0.5)) == 0, "silent before a note")
h.note(60); check(rms(h.render(0.3)) > 0.01, "sounds after a note")
h.midi(0x80, 60, 0); h.midi(0x90, 60, 0); h.midi(0xB0, 123, 0)
check(rms(h.render(0.3)) > 0.01, "note off / all notes off leave it ringing")
h.midi(0xB0, 120, 0); check(rms(h.render(0.3)[200:]) == 0, "all sound off")
h.note(60); check(rms(h.render(0.3)) > 0.01, "plays again after all sound off")
h.close()

# note off changes nothing; damping sets the length
h = E.Halo(damping=40); h.note(60); h.render(0.1); h.midi(0x80, 60, 0); y = h.render(0.5); h.close()
h = E.Halo(damping=40); h.note(60); h.render(0.1); z = h.render(0.5); h.close()
check(np.array_equal(y, z), "note off has no effect")
tail = [rms(play(damping=d, secs=2.0)[-20000:]) for d in (20, 50, 80)]
check(tail[0] < tail[1] * 0.3 and tail[1] < tail[2] * 0.7, "damping sets decay %s" % tail)

# transpose, fine tune, bend
check(abs(pitch(play(60, frequency=7), 67)) < 0.05, "frequency +7")
check(abs(pitch(play(60, frequency=-30), 30)) < 0.05, "frequency -30")
check(abs(pitch(play(60, fine=50), 60.5, 0.4)) < 0.05, "fine +50")
for raw, st in ((16383, 2.0), (0, -2.0), (8192, 0.0)):
    h = E.Halo(damping=80); h.midi(0xE0, raw & 127, raw >> 7); h.note(60); x = h.render(1.0); h.close()
    check(abs(pitch(x, 60 + st, 0.8)) < 0.05, "bend %d %f" % (raw, pitch(x, 60 + st, 0.8)))

# velocity and strike level, on a struck, an energy-string and the FM model
for model in (0, 2, 3):
    lv = [rms(play(vel=v, velocity=100, model=model, damping=55, secs=0.4)) for v in (127, 64, 16)]
    check(lv[0] > lv[1] * 1.3 and lv[1] > lv[2] * 1.5, "velocity model %d %s" % (model, lv))
    st = [rms(play(strike=s, model=model, damping=55, secs=0.4)) for s in (100, 25, 0)]
    check(st[0] > st[1] * 1.8 and st[2] < st[1] * 0.1, "strike level model %d %s" % (model, st))
check(np.array_equal(play(vel=127, velocity=0), play(vel=10, velocity=0)), "velocity amount 0")
check(rms(play(volume=-60)) == 0, "volume off")
r = rms(play(volume=-6)) / rms(play(volume=0))
check(abs(r - 10 ** (-6 / 20)) < 0.01, "volume -6 dB %f" % r)

# attenuverter at the centre: an assigned LFO does nothing
base = play()
for dest in range(1, 6):
    kw = {"lfo1_dest": dest, "lfo1_amount": 100, "lfo1_speed": 80}
    check(np.array_equal(base, play(**kw)), "att 0 dest %d" % dest)
    att = ("frequency", "structure", "brightness", "damping", "position")[dest - 1]
    kw["att_" + att] = 60
    m = play(**kw)
    check(not np.allclose(base, m, atol=1e-3), "att 60 changes dest %d" % dest)
    check(np.array_equal(base, play(**dict(kw, lfo1_amount=0))), "amount 0 dest %d" % dest)
    check(np.array_equal(base, play(**dict(kw, lfo1_dest=0))), "dest None %d" % dest)

# every LFO slot reaches the engine
for n in range(1, 9):
    m = play(**{"lfo%d_dest" % n: 3, "lfo%d_speed" % n: 80, "att_brightness": 80})
    check(not np.allclose(base, m, atol=1e-3), "lfo %d" % n)

# frequency modulation depth: the knob's fourth-power law over 48 semitones. A square wave this slow holds +1 for 5 s.
sq = {"lfo1_dest": 1, "lfo1_shape": 2, "lfo1_speed": 0, "lfo1_amount": 100}
att12 = 100 * 0.25 ** 0.25
check(abs(pitch(play(att_frequency=att12, **sq), 72)) < 0.1, "fm +12")
check(abs(pitch(play(att_frequency=-att12, **sq), 48)) < 0.1, "fm -12")
check(abs(pitch(play(att_frequency=att12, **dict(sq, lfo1_amount=50)), 66)) < 0.1, "fm +6 by amount")
# stacking: two LFOs on one destination add
two = dict(sq, lfo5_dest=1, lfo5_shape=2, lfo5_speed=0, lfo5_amount=50)
two["lfo1_amount"] = 50
check(abs(pitch(play(att_frequency=att12, **two), 72)) < 0.1, "two halves make a whole")
x1 = play(att_brightness=80, lfo1_dest=3, lfo1_amount=40, lfo1_speed=70, lfo2_dest=3, lfo2_amount=40, lfo2_speed=70)
x2 = play(att_brightness=80, lfo1_dest=3, lfo1_amount=80, lfo1_speed=70)
x3 = play(att_brightness=80, lfo1_dest=3, lfo1_amount=40, lfo1_speed=70)
check(np.abs(x1 - x3).max() > 1e-3, "second LFO adds")

# tempo sync locks to the song: square on 1/2 (2 beats = 1 s at 120), up then down
sync = {"lfo1_dest": 1, "lfo1_shape": 2, "lfo1_mode": 1, "lfo1_speed": 100 * 5 / 16, "lfo1_amount": 100,
        "att_frequency": att12, "damping": 100}
for start in (0.0, 1.0, 32.5):
    h = E.Halo(**sync); h.set(state=h.get("state"))
    check(h.get("lfo1_speed_display") == "1/2", "division text " + h.get("lfo1_speed_display"))
    h.note(60)
    x = h.render(2.0, bpm=120, ppq=start, playing=True)
    h.close()
    low, want_low = [], []
    for i in range(8):
        mid = start + (i * 0.25 + 0.125) * 2.0          # beats at the middle of each quarter second
        down = (mid % 2.0) >= 1.0
        seg = x[int((i * 0.25 + 0.03) * E.SR):int((i * 0.25 + 0.22) * E.SR)]
        want_low.append(down)
        low.append(E.peak_near(seg.sum(1), E.hz(48), 0.5)[1])     # the fundamental an octave down
        if not down:
            check(abs(pitch(seg, 72, 1.0)) < 0.3, "sync up pitch %g %d" % (start, i))
    lo = [v for v, d in zip(low, want_low) if d]
    hi = [v for v, d in zip(low, want_low) if not d]
    check(min(lo) > 5 * max(hi), "sync start %g: low %s up %s" % (start, np.round(lo, 1), np.round(hi, 1)))

# the render size does not matter (sample-accurate MIDI splits blocks)
def split(block):
    h = E.Halo(lfo1_dest=5, att_position=50, damping=70)
    h.note(60); x = h.render(frames=8192, block=block, bpm=120, ppq=0.0, playing=True); h.close()
    return x
ref = split(128)
for bl in (1, 7, 64, 100):
    check(np.abs(split(bl) - ref).max() < 2e-3, "block %d: %g" % (bl, np.abs(split(bl) - ref).max()))

# two instances do not disturb each other (modal uses no shared random numbers)
a = E.Halo(damping=70); b = E.Halo(model=2, voices=2)
a.note(60); ya = []
for i in range(50):
    b.note(40 + i % 30); b.render(frames=128); ya.append(a.render(frames=128))
b.close(); a.close()
a = E.Halo(damping=70); a.note(60); yb = a.render(frames=6400); a.close()
check(np.array_equal(np.vstack(ya), yb), "instances independent")

print("behaviour_test: %d checks, %d failed" % (checks, failed))
sys.exit(failed != 0)
