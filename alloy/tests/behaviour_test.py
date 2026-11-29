"""Behaviour of the whole instrument: notes, gates, sound, modulation, parameters, state."""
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
MODAL, STRING, STRINGS, DARK = 0, 1, 2, 3
DEST = ["None", "FM (Pitch)", "Bow Timbre", "Flow", "Blow Timbre", "Mallet", "Strike Timbre", "Geometry",
        "Brightness", "Damping", "Position", "Space", "Strength", "Play"]
FM, STRENGTH, PLAY = 1, 12, 13
SOUND = ["bow_timbre", "flow", "blow_timbre", "mallet", "strike_timbre", "geometry", "brightness", "damping",
         "position", "space"]
SQUARE_HELD = {"lfo1_shape": 2, "lfo1_speed": 0, "lfo1_amount": 100}     # +1 for the first 25 s
NOT_SAVED = ("play", "hold")

params = json.load(open(os.path.join(E.ROOT, "params.json")))["params"]
rng = np.random.default_rng(3)


def fresh(**kw):
    E.api().seed(21)
    h = E.Alloy(**kw)
    h.snap()
    for k in NOT_SAVED:
        if k in kw:
            h.set(**{k: kw[k]})
    return h


def render(seconds=1.5, note=60, velocity=100, hold_for=0.6, block=128, **kw):
    """one note: held for hold_for seconds, then released"""
    h = fresh(**kw)
    h.on(note, velocity)
    a = h.run(hold_for, block=block)
    h.off(note)
    b = h.run(seconds - hold_for, block=block)
    h.close()
    return np.vstack([a, b])


def val(h, key):
    return float(h.get(key))


# ---- every parameter is answered, defaults agree with params.json, display text exists
h = E.Alloy()
for p in params:
    v = h.get(p["key"])
    check(v is not None, "no value for " + p["key"])
    if "options" in p:
        check(v == p["options"][p["default"]], "default %s %r" % (p["key"], v))
        if p["key"] != "play":
            for i, o in enumerate(p["options"]):
                h.set(**{p["key"]: i})
                check(h.get(p["key"]) == o, "option %s %d -> %r" % (p["key"], i, h.get(p["key"])))
            h.set(**{p["key"]: p["default"]})
    elif p.get("display") != "string":
        check(abs(float(v) - p["default"]) < 1e-4, "default %s %r != %r" % (p["key"], v, p["default"]))
    if p.get("dynamic_display"):
        for x in (p["min"], p["max"], p["default"]):
            h.set(**{p["key"]: x})
            d = h.get(p["key"] + "_display")
            check(bool(d) and len(d) <= 12, "display %s %r" % (p["key"], d))
            check(abs(float(h.get(p["key"])) - x) < 1e-4, "set %s %s -> %s" % (p["key"], x, h.get(p["key"])))
h.set(geometry=999, damping=-5, volume="nan", att_space=-500, coarse=12.6, fine=1e9, model=99, newnote=-3)
check(h.get("geometry") == "100" and h.get("damping") == "0" and h.get("volume") == "0"
      and h.get("att_space") == "-100" and h.get("coarse") == "13" and h.get("fine") == "100", "clamping")
check(h.get("model") == "Dark Voice" and h.get("newnote") == "Strike again", "option clamping")
for key in ("lfo0_speed", "lfo17_speed", "lfo123_speed", "lfo1speed", "lfo01_speed", "lfo_dest", "lfo1_x",
            "nothing", "now_att_flow", "now_nothing", "geometry_displayx", "now_volume"):
    h.set(**{key: 3})
    check(h.get(key) is None, "unknown key answered: " + key)
check(h.get("lfo1_speed") == "50" and h.get("lfo16_speed") == "50", "unknown keys changed nothing")
for n in (1, 10, 16):
    h.set(**{"lfo%d_speed" % n: n})
check([h.get("lfo%d_speed" % n) for n in (1, 2, 10, 15, 16)] == ["1", "50", "10", "50", "16"], "two-digit LFO keys")
for key, table in (("coarse", ((-30, "-30 st"), (0, "0 st"), (7, "+7 st"), (30, "+30 st"))),
                   ("fine", ((-100, "-2.00 st"), (0, "0.00 st"), (50, "+0.50 st"), (100, "+2.00 st"))),
                   ("strength", ((0, "-15.0 dB"), (50, "0.0 dB"), (100, "+15.0 dB"))),
                   ("volume", ((-60, "Off"), (0, "0.0 dB"), (6, "+6.0 dB"), (-12, "-12.0 dB"))),
                   ("fm", ((-100, "-100 %"), (0, "0 %"), (40, "+40 %"))),
                   ("att_space", ((-7, "-7 %"), (0, "0 %"), (100, "+100 %"))),
                   ("geometry", ((0, "0 %"), (33.4, "33 %"), (100, "100 %")))):
    for x, text in table:
        h.set(**{key: x})
        check(h.get(key + "_display") == text, "%s text %s %r" % (key, x, h.get(key + "_display")))
for mode, follow, cap, disp in ((0, 0, "SPEED", "0.77 Hz"), (1, 0, "DIVISION", "1/4"), (2, 0, "SPEED", "141 Hz"),
                                (2, 1, "RATIO", "x 2.00"), (1, 1, "DIVISION", "1/4"), (0, 1, "SPEED", "0.77 Hz")):
    h.set(lfo16_mode=mode, lfo16_follow=follow, lfo16_speed=50)
    check(h.get("lfo16_caption") == cap, "caption %d %d %s" % (mode, follow, h.get("lfo16_caption")))
    check(h.get("lfo16_speed_display") == disp, "speed text %d %s" % (mode, h.get("lfo16_speed_display")))
for i, name in enumerate(DEST):
    h.set(lfo3_dest=i)
    check(h.get("lfo3_dest") == name, "destination %d %r" % (i, h.get("lfo3_dest")))
h.close()

# ---- state round trip with every parameter changed (PLAY and HOLD are not part of a project)
a, b = E.Alloy(), E.Alloy()
for p in params:
    if p["key"] in NOT_SAVED:
        continue
    if "options" in p:
        a.set(**{p["key"]: int(rng.integers(len(p["options"])))})
    elif p.get("display") != "string":
        v = rng.uniform(p["min"], p["max"])
        a.set(**{p["key"]: round(v) if p.get("display") == "int" else "%.4f" % v})
a.set(hold=1)
state = a.get("state")
check(len(state) < 6000, "state length %d" % len(state))
b.set(hold=1)
b.set(state=state)
check(b.get("hold") == "Off", "a loaded project is not held")
check(b.changed() is None, "loading reports nothing")
for p in params:
    if p["key"] in NOT_SAVED:
        continue
    va, vb = a.get(p["key"]), b.get(p["key"])
    check(va == vb or abs(float(va) - float(vb)) < 1e-3, "state %s %s %s" % (p["key"], va, vb))
check(b.get("state") == state, "state is stable")
# the longest possible state fits the host's chunk
for p in params:
    if "options" in p:
        a.set(**{p["key"]: len(p["options"]) - 1})
    elif p.get("display") != "string":
        a.set(**{p["key"]: -59.987654 if p["key"] == "volume" else (-29 if p["key"] == "coarse" else
                 (-99.987654 if p["min"] < 0 else 33.333333))})
check(len(a.get("state")) < 6000 and a.get("state").endswith(";"), "longest state %d" % len(a.get("state")))
# a chunk resets what it does not name, and junk is ignored
b.set(state="alloy1;geometry=77;bogus=1;lfo16_dest=7;=;x;play=1;hold=1")
check(b.get("geometry") == "77" and b.get("model") == "Modal" and b.get("newnote") == "Strike again"
      and b.get("lfo1_dest") == "None" and b.get("lfo16_dest") == "Geometry" and b.get("strike") == "80",
      "partial state")
check(b.get("hold") == "Off" and b.get("play") == "Off", "a chunk cannot start a note")
b.set(state="mist1;geometry=5")
check(b.get("geometry") == "77", "foreign state ignored")
b.set(state="garbage")
check(b.get("geometry") == "77", "junk ignored")
a.close(); b.close()

# ---- silence until played
for model in range(4):
    h = fresh(model=model, space=100)
    check(np.abs(h.run(1.0)).max() == 0.0, "idle is silent, model %d" % model)
    h.close()

# ---- pitch
h = fresh()
h.on(60); h.run(0.05)
check(abs(h.now("pitch") - 60) < 1e-3, "note 60: %g" % h.now("pitch"))
h.set(coarse=12); h.run(0.05)
check(abs(h.now("pitch") - 72) < 1e-3, "coarse: %g" % h.now("pitch"))
h.set(coarse=0, fine=100); h.run(1.0)
check(abs(h.now("pitch") - 62) < 0.01, "fine: %g" % h.now("pitch"))
h.set(fine=-50); h.run(1.0)
check(abs(h.now("pitch") - 59.5) < 0.01, "fine down: %g" % h.now("pitch"))
h.set(fine=0); h.run(1.0)
for (lsb, msb), want in (((127, 127), 2.0), ((0, 0), -2.0), ((0, 96), 1.0), ((0, 64), 0.0)):
    h.midi(0xE0, lsb, msb); h.run(0.1)
    check(abs(h.now("pitch") - 60 - want) < 0.01, "bend %d %d: %g" % (lsb, msb, h.now("pitch")))
h.close()


def cents(y, f0):
    f = E.peak(y, f0 * 0.9, f0 * 1.1)
    return 1200 * np.log2(f / f0)


for model in (MODAL, STRING, STRINGS):
    for note in (36, 48, 60, 69, 72, 84, 96):
        f0 = 440 * 2 ** ((note - 69) / 12)
        y = render(1.2, note=note, hold_for=1.2, model=model, space=0, brightness=65, damping=75)
        c = cents(y[2000:, 1], f0)
        check(abs(c) < (20 if note < 90 else 40), "model %d note %d: %.1f cents" % (model, note, c))
for model in range(4):
    for note in (0, 1, 12, 24, 108, 120, 127):
        y = render(0.5, note=note, hold_for=0.3, model=model, bow=40, blow=40, coarse=30 if note > 64 else -30)
        check(np.isfinite(y).all() and np.abs(y).max() <= 1.0, "extreme note %d model %d" % (note, model))

# ---- every model makes its own sound, with each exciter
sounds = []
for model in range(4):
    y = render(1.5, model=model)
    sounds.append(y)
    check(0.02 < rms(y[:SR // 2]) and np.abs(y).max() <= 1.0, "strike sounds, model %d: %g" % (model, rms(y[:SR // 2])))
    for name in ("bow", "blow"):
        y = render(1.5, model=model, strike=0, contour=80, **{name: 80})
        level = rms(y[SR // 5:SR // 2])
        if model == DARK and name == "bow":
            check(level == 0.0 or level < 0.9, "dark voice: bow is a detune control")
        else:
            check(0.005 < level, "%s sounds, model %d: %g" % (name, model, level))
    y = render(1.0, model=model, strike=0)
    check(rms(y) < 0.002, "no exciter, no sound, model %d: %g" % (model, rms(y)))
for i in range(4):
    for j in range(i):
        check(not np.allclose(sounds[i], sounds[j], atol=1e-2), "models %d and %d differ" % (i, j))

# ---- outputs: at no Space the left is the exciter and the right the resonator
y = render(1.0, space=0, damping=80)
check(rms(y[SR // 2:, 1]) > 4 * rms(y[SR // 2:, 0]), "right rings, left is only the strike: %g %g" % (
    rms(y[SR // 2:, 1]), rms(y[SR // 2:, 0])))
y = render(1.0, space=60)
check(0.3 < rms(y[:, 0]) / rms(y[:, 1]) < 3.0, "stereo is balanced")

# ---- volume
base = rms(render(volume=-12))
for db in (-24, -18, -6):
    r = rms(render(volume=db)) / base
    check(abs(20 * np.log10(r) - (db + 12)) < 0.4, "volume %d -> %.2f" % (db, 20 * np.log10(r)))
check(np.abs(render(volume=-60)).max() == 0.0, "volume off")
y = render(volume=6, strength=100, velocity=127, bow=100, blow=100, strike=100)
check(np.abs(y).max() <= 1.0, "loudest setting stays in range %g" % np.abs(y).max())

# ---- gates
h = fresh()
check(h.now("gate") == 0 and h.now("strikes") == 0, "starts released")
h.on(60); h.run(0.1)
check(h.now("gate") == 1 and h.now("strikes") == 1, "note on")
h.on(64); h.run(0.1)
check(h.now("gate") == 1 and h.now("strikes") == 2 and abs(h.now("pitch") - 64) < 1e-3, "strike again")
h.off(64); h.run(0.1)
check(h.now("gate") == 1 and h.now("strikes") == 2 and abs(h.now("pitch") - 60) < 1e-3, "back to the held key")
h.off(60); h.run(0.1)
check(h.now("gate") == 0 and h.now("strikes") == 2, "all keys up")
check(abs(h.now("pitch") - 60) < 1e-3, "the tail keeps its pitch")
h.on(60); h.on(64); h.on(67); h.run(0.1)
check(h.now("strikes") == 3 and abs(h.now("pitch") - 67) < 1e-3, "a chord in one instant strikes once")
h.off(64); h.run(0.05)
check(abs(h.now("pitch") - 67) < 1e-3, "releasing a lower key keeps the newest")
h.off(67); h.run(0.05)
check(abs(h.now("pitch") - 60) < 1e-3 and h.now("gate") == 1, "newest of the rest")
h.midi(0x90, 60, 0); h.run(0.05)
check(h.now("gate") == 0, "note on with velocity 0 is a release")
h.on(60); h.run(0.05); h.on(60); h.run(0.05)
check(h.now("strikes") == 5, "the same key again strikes again: %d" % h.now("strikes"))
h.off(60); h.run(0.05)
check(h.now("gate") == 0, "one release is enough")
h.off(99); h.midi(0x80); h.midi(0xF8, 0, 0); h.midi(0xC0, 5, 0); h.cc(1, 100); h.run(0.05)
check(h.now("gate") == 0 and h.now("strikes") == 5, "unrelated MIDI ignored")
h.close()

h = fresh(newnote=1)
h.on(60, 100); h.run(0.1); h.on(64, 20); h.run(0.1)
check(h.now("strikes") == 1 and h.now("gate") == 1 and abs(h.now("pitch") - 64) < 1e-3, "slur")
check(abs(h.now("strength") - 0.5) < 1e-3, "a slurred note keeps the strength: %g" % h.now("strength"))
h.off(60); h.off(64); h.run(0.1); h.on(62); h.run(0.1)
check(h.now("strikes") == 2, "slur: a detached note strikes")
h.close()

# very short notes still sound, whatever the block size
for block in (1, 32, 128, 1024):
    h = fresh()
    h.on(60); h.off(60)
    h.run(0.0035, block=block)
    check(h.now("gate") == 1 and h.now("strikes") == 1, "short note gate, block %d" % block)
    y = h.run(0.1, block=block)
    check(h.now("gate") == 0 and h.now("strikes") == 1 and rms(y) > 0.01, "short note sounds, block %d %g" % (block, rms(y)))
    h.close()
h = fresh()
h.on(60); h.run(0.1); h.off(60); h.on(62); h.off(62); h.run(0.1)
check(h.now("strikes") == 2 and h.now("gate") == 0, "release then tap: %d" % h.now("strikes"))
h.close()
h = fresh()
for i in range(50):
    h.on(60); h.run(0.02); h.off(60); h.run(0.02)
check(h.now("strikes") == 50, "fast repeats: %d" % h.now("strikes"))
for i in range(50):
    h.on(40 + i % 40); h.run(0.003)
check(h.now("strikes") >= 90 and h.now("gate") == 1, "fast legato repeats: %d" % h.now("strikes"))
for i in range(128):
    h.on(i)
h.run(0.05)
check(h.now("gate") == 1 and abs(h.now("pitch") - 127) < 1e-3, "more keys than the list holds")
for i in range(128):
    h.off(i)
h.run(0.05)
check(h.now("gate") == 0, "and all released")
h.close()

# sustain pedal
h = fresh()
h.cc(64, 127); h.on(60); h.run(0.05); h.off(60); h.run(0.3)
check(h.now("gate") == 1, "pedal holds")
h.on(60); h.run(0.05)
check(h.now("strikes") == 2 and h.now("gate") == 1, "re-struck under the pedal")
h.off(60); h.on(65); h.run(0.05); h.cc(64, 63); h.run(0.05)
check(h.now("gate") == 1 and abs(h.now("pitch") - 65) < 1e-3, "pedal up, key still down")
h.off(65); h.run(0.05)
check(h.now("gate") == 0, "then released")
h.cc(64, 127); h.on(60); h.off(60); h.run(0.05); h.cc(64, 0); h.run(0.05)
check(h.now("gate") == 0, "pedal up releases")
h.close()

# All Notes Off and All Sound Off
h = fresh(damping=90)
h.on(60); h.on(64); h.cc(64, 127); h.run(0.2); h.cc(123, 0); h.run(0.1)
check(h.now("gate") == 0, "all notes off")
check(rms(h.run(0.2)) > 0.01, "... leaves the tail")
h.off(60); h.on(60); h.run(0.05); h.off(60); h.run(0.05)
check(h.now("gate") == 0, "pedal forgotten after all notes off")
h.set(hold=1); h.run(0.2); h.changed()
h.cc(120, 0)
y = h.run(0.5)
check(h.now("gate") == 0 and np.abs(y[256:]).max() == 0.0, "all sound off is immediate %g" % np.abs(y[256:]).max())
check(h.get("hold") == "Off" and h.changed() == "hold" and h.changed() is None, "all sound off releases HOLD")
h.on(62); y = h.run(0.3)
check(rms(y) > 0.01, "plays again afterwards")
h.cc(120, 0)
check(h.changed() is None, "nothing to report without HOLD")
h.close()

# release: Damping sets how long it rings, in every resonator
for model in (MODAL, STRING, STRINGS):
    rings = []
    for damping in (10, 50, 90):
        y = render(8.0, hold_for=0.1, model=model, damping=damping, space=0)[:, 1]
        w = SR // 100
        loud = [i for i in range(len(y) // w) if rms(y[i * w:(i + 1) * w]) > 0.002]
        rings.append((loud[-1] + 1) * w / SR)
    check(rings[0] < rings[1] * 0.8 and rings[1] < rings[2] * 0.8,
          "model %d ring grows with Damping: %s s" % (model, rings))
    print("model %d rings %s s at Damping 10 / 50 / 90" % (model, rings))

# PLAY
h = fresh()
h.set(play=1)
check(h.get("play") == "On", "play lamp")
h.run(0.5)
check(h.now("gate") == 1 and h.now("strikes") == 1, "play tap")
h.run(0.2)
check(h.now("gate") == 0 and h.get("play") == "Off", "play tap ends")
h.set(play=1); h.set(play=0); h.run(0.3)
check(h.now("gate") == 1 and h.now("strikes") == 2, "the release of the screen button is ignored")
h.set(play=1); h.run(0.3)
check(h.now("strikes") == 3, "a second tap strikes again")
y = h.run(1.0)
h.on(72); h.run(0.05); h.set(play=1); h.run(1.0)
check(h.now("gate") == 1 and abs(h.now("pitch") - 72) < 1e-3, "play over a held key")
h.close()
h = fresh()
h.set(play=1)
y = h.run(1.0)
check(rms(y) > 0.02 and abs(h.now("pitch") - 60) < 1e-3, "play sounds middle C before any key")
h.close()

# HOLD
h = fresh()
h.set(hold=1); h.run(2.0)
check(h.now("gate") == 1 and h.now("strikes") == 1, "hold gates")
h.on(67); h.run(0.1)
check(h.now("strikes") == 2, "a key over HOLD strikes")
h.off(67); h.run(0.1)
check(h.now("gate") == 1 and abs(h.now("pitch") - 67) < 1e-3, "HOLD carries on at the last note")
h.set(hold=0); h.run(0.1)
check(h.now("gate") == 0, "hold off")
h.on(60); h.run(0.1); h.set(hold=1); h.run(0.1)
check(h.now("strikes") == 3, "HOLD under a key does not strike")
h.off(60); h.run(0.1)
check(h.now("gate") == 1, "HOLD keeps the key's note going")
h.set(hold=0); h.set(play=1); h.set(hold=1); h.set(hold=0); h.run(0.1)
check(h.now("gate") == 0, "HOLD off ends everything")
h.close()
h = fresh(newnote=1)
h.set(hold=1); h.run(0.1); h.on(64); h.run(0.1)
check(h.now("strikes") == 1 and abs(h.now("pitch") - 64) < 1e-3, "slur over HOLD")
h.close()

# an LFO on Play
hz2 = 100 * np.log(2 / 0.02) / np.log(30 / 0.02)
h = fresh(lfo16_dest=PLAY, lfo16_shape=2, lfo16_speed=hz2)
y = h.run(4.0)
n = h.now("strikes")
check(8 <= n <= 9 and rms(y) > 0.01, "2 Hz LFO plays twice a second: %d" % n)
h.close()
for kw in (dict(lfo1_amount=0), dict(lfo1_dest=0)):
    h = fresh(**dict(dict(lfo1_dest=PLAY, lfo1_shape=2, lfo1_speed=hz2), **kw))
    y = h.run(2.0)
    check(h.now("strikes") == 0 and np.abs(y).max() == 0, "no playing with %s" % kw)
    h.close()
h = fresh(lfo1_dest=PLAY, lfo1_shape=2, lfo1_speed=hz2, lfo2_dest=PLAY, lfo2_shape=2, lfo2_speed=0, lfo2_amount=100)
h.run(2.0)
check(h.now("strikes") == 1 and h.now("gate") == 1, "stacked Play LFOs add up: %d" % h.now("strikes"))
h.close()
h = fresh(lfo1_dest=PLAY, lfo1_mode=2, lfo1_speed=100, bow=60)
y = h.run(1.0)
check(np.isfinite(y).all() and h.now("strikes") > 200, "audio-rate gating: %d" % h.now("strikes"))
h.close()

# ---- velocity and strength
for velknob, vel, want in ((50, 100, 0.5), (50, 127, 0.5 + 27 / 254), (50, 1, 0.5 - 99 / 254), (0, 1, 0.5),
                           (0, 127, 0.5), (100, 127, 0.5 + 27 / 127), (100, 1, 0.0)):
    h = fresh(velocity=velknob)
    h.on(60, vel); h.run(0.2)
    check(abs(h.now("strength") - max(0.0, want)) < 1e-3, "velocity %d %d: %g" % (velknob, vel, h.now("strength")))
    h.close()
for knob, want in ((0, 0.0), (25, 0.25), (100, 0.9999)):
    h = fresh(strength=knob)
    h.on(60); h.run(0.2)
    check(abs(h.now("strength") - want) < 1e-3, "strength %d: %g" % (knob, h.now("strength")))
    h.close()
soft, mid, hard = (rms(render(1.0, velocity=v)) for v in (30, 90, 127))
check(soft < mid * 0.8 and mid < hard * 0.9, "harder is louder: %g %g %g" % (soft, mid, hard))
h = fresh(lfo1_dest=STRENGTH, **SQUARE_HELD)
h.on(60); h.run(0.2)
check(abs(h.now("strength") - 0.9999) < 1e-3, "LFO raises strength: %g" % h.now("strength"))
h.set(lfo1_amount=40); h.run(0.2)
check(abs(h.now("strength") - 0.7) < 1e-3, "by its amount: %g" % h.now("strength"))
h.close()

# ---- the host's block size does not change the result
kw = dict(lfo1_dest=1, fm=30, lfo2_dest=7, att_geometry=60, lfo3_dest=PLAY, lfo3_shape=2, lfo3_speed=75,
          lfo4_dest=11, att_space=50, lfo4_mode=2, bow=30, blow=30)
for model in range(4):
    ref = None
    for block in (128, 1, 7, 64, 333, 1024):
        y = render(1.0, model=model, block=block, **kw)
        if ref is None:
            ref = y
        else:
            check(np.abs(ref - y).max() <= 1.01 / 32768, "model %d block %d differs by %g" % (model, block, np.abs(ref - y).max()))
    check(rms(ref) > 0.005, "block test makes sound, model %d" % model)

# ---- modulation
base_kw = dict(bow=40, blow=40, strike=70, contour=70)
base = render(1.5, **base_kw)
check(np.array_equal(base, render(1.5, **base_kw)), "the test itself repeats")
for dest in range(FM, STRENGTH):
    att = "fm" if dest == FM else "att_" + SOUND[dest - 2]
    kw = dict(base_kw, lfo1_dest=dest, lfo1_amount=100, lfo1_speed=80)
    check(np.array_equal(base, render(1.5, **kw)), "att 0: %s" % DEST[dest])
    kw[att] = 70
    check(not np.allclose(base, render(1.5, **kw), atol=1e-3), "att 70 changes %s" % DEST[dest])
    check(np.array_equal(base, render(1.5, **dict(kw, lfo1_amount=0))), "amount 0: %s" % DEST[dest])
    check(np.array_equal(base, render(1.5, **dict(kw, lfo1_dest=0))), "dest None: %s" % DEST[dest])
kw = dict(base_kw, lfo1_dest=STRENGTH, lfo1_amount=80, lfo1_speed=80)
check(not np.allclose(base, render(1.5, **kw), atol=1e-3), "strength modulation changes the sound")
check(np.array_equal(base, render(1.5, **dict(kw, lfo1_amount=0))), "amount 0: Strength")
for n in range(1, 17):
    y = render(1.0, **dict(base_kw, att_brightness=80, **{"lfo%d_dest" % n: 8, "lfo%d_speed" % n: 80}))
    check(not np.allclose(base[:len(y)], y, atol=1e-3), "lfo %d reaches the sound" % n)
for dest in range(FM, PLAY):                     # every destination, at audio rate, in every model
    att = {} if dest == STRENGTH else {("fm" if dest == FM else "att_" + SOUND[dest - 2]): 100}
    for model in range(4):
        y = render(0.4, hold_for=0.3, model=model, lfo5_dest=dest, lfo5_mode=2, lfo5_follow=dest % 2,
                   lfo5_speed=70, lfo5_amount=100, **dict(base_kw, **att))
        check(np.isfinite(y).all() and np.abs(y).max() <= 1.0, "audio rate on %s model %d" % (DEST[dest], model))

# attenuverter law (square of the knob): a held +1 at 50 % adds 25 points, at -50 % takes them away
for k, name in enumerate(SOUND):
    dest = 2 + k
    top = 2.0 if name == "space" else (0.995 if name == "strike_timbre" else 0.9995)
    for knob, att, want in ((40, 50, 0.65), (40, -50, 0.15), (40, 100, min(1.4, top)), (40, -100, 0.0),
                            (100, 100, top), (40, 0, 0.4)):
        h = fresh(**dict({name: knob, "att_" + name: att, "lfo1_dest": dest}, **SQUARE_HELD))
        h.on(60); h.run(2.0)
        check(abs(h.now(name) - want) < 2e-3, "%s knob %d att %d -> %g, want %g" % (name, knob, att, h.now(name), want))
        h.close()
    # two LFOs at half amount equal one at full
    h = fresh(**{name: 40, "att_" + name: 50, "lfo1_dest": dest, "lfo1_shape": 2, "lfo1_speed": 0, "lfo1_amount": 50,
                 "lfo9_dest": dest, "lfo9_shape": 2, "lfo9_speed": 0, "lfo9_amount": 50})
    h.on(60); h.run(2.0)
    check(abs(h.now(name) - 0.65) < 2e-3, "stacked on %s: %g" % (name, h.now(name)))
    h.close()

# FM: fourth power, +-60 semitones
for att, amount, want in ((100, 100, 60), (-100, 100, -60), (50, 100, 3.75), (-50, 100, -3.75), (66.874, 100, 12.0),
                          (100, 25, 15), (0, 100, 0)):
    h = fresh(fm=att, lfo1_dest=FM, lfo1_shape=2, lfo1_speed=0, lfo1_amount=amount)
    h.on(60); h.run(1.0)
    check(abs(h.now("pitch") - 60 - want) < 0.02, "fm %g %g -> %g" % (att, amount, h.now("pitch") - 60))
    h.close()
h = fresh(fm=100, lfo1_dest=FM, lfo1_shape=2, lfo1_speed=0, lfo1_amount=100,
          lfo2_dest=FM, lfo2_shape=2, lfo2_speed=0, lfo2_amount=100)
h.on(60); h.run(1.0)
check(abs(h.now("pitch") - 120) < 0.02, "FM stops at +60: %g" % h.now("pitch"))
h.close()
y = render(1.2, hold_for=1.2, space=0, damping=75, fm=66.874, lfo1_dest=FM, lfo1_shape=2, lfo1_speed=0, lfo1_amount=100)
c = cents(y[4000:, 1], 523.25)
check(abs(c) < 25, "an octave of FM is heard: %.1f cents" % c)

# audio-rate FM that follows the note adds sidebands around it
h_kw = dict(hold_for=1.0, space=0, damping=80, bow=70, contour=80, strike=0)
clean = render(1.0, **h_kw)
dirty = render(1.0, fm=45, lfo1_dest=FM, lfo1_mode=2, lfo1_follow=1, lfo1_speed=100 * 4 / 13, lfo1_amount=100, **h_kw)
check(not np.allclose(clean, dirty, atol=1e-2), "audio-rate FM changes the tone")

# ---- tempo sync: a square on Play, half a note long (2 beats = 1 s at 120), follows the song
sync = dict(lfo1_dest=PLAY, lfo1_shape=2, lfo1_mode=1, lfo1_speed=100 * 5 / 16)


def strike_times(h, seconds, **transport):
    out, last = [], h.now("strikes")
    for i in range(int(seconds * SR / 128)):
        kw = dict(transport)
        if "ppq" in kw:
            kw["ppq"] = kw["ppq"] + i * 128 * kw["bpm"] / 60.0 / SR
        h.run(128.0 / SR, **kw)
        if h.now("strikes") != last:
            last = h.now("strikes")
            out.append((i + 1) * 128 / SR)
    return np.array(out)


for start in (0.5, 1.0, 32.5):
    h = fresh(**sync)
    check(h.get("lfo1_speed_display") == "1/2", "division text")
    t = strike_times(h, 4.0, bpm=120.0, ppq=start, playing=True)
    h.close()
    first = (np.ceil(start / 2.0) * 2.0 - start) / 2.0
    want = np.arange(first, 3.99, 1.0)
    if start % 2.0 < 1.0:
        want = np.concatenate([[0.0], want])               # the transport starts inside a high half
    check(len(t) == len(want) and np.allclose(t, want, atol=0.012), "locked to the song from %g: %s want %s" % (start, np.round(t, 3), np.round(want, 3)))
h = fresh(**sync)
t = strike_times(h, 8.0, bpm=60.0, playing=False, ppq=0.7)
h.close()
check(len(t) >= 4 and np.allclose(np.diff(t), 2.0, atol=0.01), "stopped: free at the tempo %s" % t)

# ---- switching while running
h = fresh()
keys = [p for p in params if p.get("display") != "string"]
bad = None
for i in range(1500):
    if i % 3 == 0:
        p = keys[int(rng.integers(len(keys)))]
        h.set(**{p["key"]: int(rng.integers(len(p["options"]))) if "options" in p
                 else float(rng.uniform(p["min"], p["max"]))})
    if i % 17 == 0:
        h.set(model=int(rng.integers(4)))
    if i % 5 == 0:
        h.on(int(rng.integers(128)), int(rng.integers(1, 128)))
    if i % 7 == 0:
        h.off(int(rng.integers(128)))
    if i % 41 == 0:
        h.cc(123, 0)
    y = h.run(512 / SR)
    if not np.isfinite(y).all() or np.abs(y).max() > 1.0:
        bad = i
        break
check(bad is None, "random switching failed at %s" % bad)
h.cc(120, 0)
h.set(state="alloy1;")
h.on(60)
y = h.run(1.0)
check(rms(y) > 0.02, "still sounds after all that: %g" % rms(y))
h.close()

# ---- two instances do not disturb each other (a struck mallet draws no random numbers)
alone = render(1.0)
E.api().seed(21)
a, b = E.Alloy(), E.Alloy(model=DARK, bow=50)
a.snap()
b.on(40)
a.on(60)
parts = []
for i in range(int(0.6 * SR) // 128 + 1):
    b.run(128 / SR)
    parts.append(a.run(128 / SR))
a.close(); b.close()
got = np.vstack(parts)
n = int(0.59 * SR)
check(np.abs(alone[:n] - got[:n]).max() <= 1.01 / 32768, "instances independent %g" % np.abs(alone[:n] - got[:n]).max())

print("behaviour_test: %d checks, %d failed" % (checks, failed))
sys.exit(failed != 0)
