"""Behaviour of the whole instrument: notes, gates, envelope, sound, modulation, parameters, state."""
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
DEST = ["None", "FM (Pitch)", "Timbre", "Color", "Model", "Trigger"]
NONE, FM, TIMBRE, COLOR, MODEL, TRIGGER = range(6)
SINE, TRIANGLE, SQUARE, SAW, SH = range(5)
CSAW, MORPH, BELL, DRUM, KICK, SNARE, PLUCK, NOISE, SECRET = 0, 1, 32, 33, 34, 36, 28, 41, 47
RINGS = (28, 32, 33, 34, 36)
ENV_MS = [0.75, 2.57, 7.08, 16.7, 35.3, 68.4, 124, 212, 346, 543, 825, 1219, 1756, 2475, 3422, 4648]
NOT_SAVED = ("play", "hold", "shown")
SQUARE_HELD = {"lfo1_shape": SQUARE, "lfo1_speed": 0, "lfo1_amount": 100}      # +1 for the first 25 s

params = json.load(open(os.path.join(E.ROOT, "params.json")))["params"]
rng = np.random.default_rng(3)
MODELS = next(p for p in params if p["key"] == "model")["options"]


def fresh(**kw):
    E.api().seed(21)
    h = E.Knots(**kw)
    h.snap()
    for k in ("play", "hold"):
        if k in kw:
            h.set(**{k: kw[k]})
    return h


def render(seconds=1.0, note=57, velocity=100, hold_for=0.6, block=128, **kw):
    """one note: held for hold_for seconds, then released"""
    h = fresh(**kw)
    h.on(note, velocity)
    a = h.run(hold_for, block=block)
    h.off(note)
    b = h.run(seconds - hold_for, block=block)
    h.close()
    return np.vstack([a, b])[:, 0]


def ints(h, key):
    return int(float(h.get(key)))


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12.0)


def pitch_of(x, expect):
    """the strongest frequency near the expected one"""
    return E.peak(x, expect * 0.7, expect * 1.4)


def cents(a, b):
    return 1200 * np.log2(a / b)


# ---- every parameter is answered, defaults agree with params.json, display text exists
h = E.Knots()
for p in params:
    v = h.get(p["key"])
    check(v is not None, "no value for " + p["key"])
    if p["key"] == "shown":
        check(v == MODELS[0], "shown %r" % v)
    elif "options" in p:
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
h.set(hold=0)
h.set(timbre=999, color=-5, volume="nan", att_color=-500, coarse=12.6, fine=1e9, model=99, voices=-3, env_fm=40)
check(h.get("timbre") == "100" and h.get("color") == "0" and h.get("volume") == "0" and h.get("att_color") == "-100"
      and h.get("coarse") == "13" and h.get("fine") == "100" and h.get("env_fm") == "15", "clamping")
check(h.get("model") == MODELS[47] and h.get("voices") == "1", "option clamping")
for key in ("lfo0_speed", "lfo9_speed", "lfo12_speed", "lfo1speed", "lfo01_speed", "lfo_dest", "lfo1_x",
            "nothing", "now_att_flow", "now_nothing", "timbre_displayx", "now_volume"):
    h.set(**{key: 3})
    check(h.get(key) is None, "unknown key answered: " + key)
check(h.get("lfo1_speed") == "50" and h.get("lfo8_speed") == "50", "unknown keys changed nothing")
for key, table in (("coarse", ((-48, "-48 st"), (0, "0 st"), (7, "+7 st"), (48, "+48 st"))),
                   ("fine", ((-100, "-1.00 st"), (0, "0.00 st"), (50, "+0.50 st"), (100, "+1.00 st"))),
                   ("volume", ((-60, "Off"), (0, "0.0 dB"), (6, "+6.0 dB"), (-12, "-12.0 dB"))),
                   ("fm", ((-100, "-100 %"), (0, "0 %"), (40, "+40 %"))),
                   ("att_model", ((-7, "-7 %"), (0, "0 %"), (100, "+100 %"))),
                   ("env_timbre", ((0, "0"), (15, "15"))),
                   ("velocity", ((0, "0 %"), (100, "100 %"))),
                   ("timbre", ((0, "0 %"), (33.4, "33 %"), (100, "100 %")))):
    for x, text in table:
        h.set(**{key: x})
        check(h.get(key + "_display") == text, "%s text %s %r" % (key, x, h.get(key + "_display")))
for mode, follow, cap, disp in ((0, 0, "SPEED", "0.77 Hz"), (1, 0, "DIVISION", "1/4"), (2, 0, "SPEED", "141 Hz"),
                                (2, 1, "RATIO", "x 2.00"), (1, 1, "DIVISION", "1/4"), (0, 1, "SPEED", "0.77 Hz")):
    h.set(lfo8_mode=mode, lfo8_follow=follow, lfo8_speed=50)
    check(h.get("lfo8_caption") == cap, "caption %d %d %s" % (mode, follow, h.get("lfo8_caption")))
    check(h.get("lfo8_speed_display") == disp, "speed text %d %s" % (mode, h.get("lfo8_speed_display")))
for i, name in enumerate(DEST):
    h.set(lfo3_dest=i)
    check(h.get("lfo3_dest") == name, "destination %d %r" % (i, h.get("lfo3_dest")))
for i in range(48):
    h.set(model=i)
    h.run(0.01)
    check(h.get("model_pos") == "%d / 48" % (i + 1) and h.get("model_name") == MODELS[i] and h.get("shown") == MODELS[i]
          and 0 < len(h.get("timbre_hint")) <= 30 and 0 < len(h.get("color_hint")) <= 30, "model %d texts" % i)
h.close()

# ---- state round trip with every parameter changed (PLAY and HOLD are not part of a project)
a, b = E.Knots(), E.Knots()
for p in params:
    if p["key"] in NOT_SAVED:
        continue
    if "options" in p:
        a.set(**{p["key"]: int(rng.integers(len(p["options"])))})
    elif p.get("display") != "string":
        a.set(**{p["key"]: int(rng.integers(int(p["min"]), int(p["max"]) + 1))})
a.set(hold=1, timbre=33.25)
state = a.get("state")
check(len(state) < 4000, "state size %d" % len(state))
b.set(hold=1, model=3)
b.on(60)
b.run(0.1)
b.set(state=state)
for p in params:
    if p["key"] in NOT_SAVED or p.get("display") == "string":
        continue
    check(a.get(p["key"]) == b.get(p["key"]), "state %s %r %r" % (p["key"], a.get(p["key"]), b.get(p["key"])))
check(b.get("hold") == "Off" and b.get("play") == "Off" and b.get("now_gated") == "0", "a project opens silent")
b.run(0.2)
check(b.changed() == "shown", "the screen is told the model after loading")
b.set(state="garbage")
check(b.get("timbre") == "33.25", "garbage state ignored")
b.set(state="knots1;")
check(b.get("timbre") == "50" and b.get("model") == MODELS[0] and b.get("lfo2_speed") == "50", "empty state: defaults")
b.set(state="knots1;timbre=7;;=;x;hold=1;play=1;" + "z" * 300 + ";color=9")
check(b.get("timbre") == "7" and b.get("color") == "9" and b.get("hold") == "Off", "messy state")
a.close()
b.close()

# ---- silence, notes and pitch
h = fresh()
check(np.abs(h.run(0.3)).max() == 0 and h.get("now_active") == "0", "silent before the first note")
h.midi(0xF8)
h.midi(0xC0, 4)
h.off(60)
check(np.abs(h.run(0.1)).max() == 0, "other messages are harmless")
h.close()
for note in (24, 36, 45, 57, 69, 81, 93, 105):
    x = render(note=note, seconds=1.0, hold_for=1.0)
    check(abs(cents(pitch_of(x, hz(note)), hz(note))) < 8, "pitch of note %d: %.2f" % (note, pitch_of(x, hz(note))))
    check(rms(x) > 0.1, "note %d level %.3f" % (note, rms(x)))
for note in (0, 127):
    for model in range(48):
        x = render(note=note, model=model, seconds=0.2, hold_for=0.1)
        check(np.isfinite(x).all() and np.abs(x).max() <= 1.0, "extreme note %d model %d" % (note, model))
for kw, want in (({"coarse": 12}, hz(69)), ({"coarse": -12}, hz(45)), ({"octave": 3}, hz(69)), ({"octave": 0}, hz(33)),
                 ({"fine": 100}, hz(58)), ({"fine": -100}, hz(56)), ({"range": 1}, 440.0),
                 ({"range": 1, "coarse": 7}, 440.0)):
    x = render(hold_for=1.0, **kw)
    check(abs(cents(pitch_of(x, want), want)) < 8, "pitch %s: %.2f want %.2f" % (kw, pitch_of(x, want), want))
x = render(note=93, range=2, hold_for=1.0)
check(abs(cents(pitch_of(x, hz(57)), hz(57))) < 10, "LFO range is three octaves down: %.2f" % pitch_of(x, hz(57)))
for bend, want in ((0x3FFF, hz(59)), (0, hz(55)), (0x2000, hz(57))):
    h = fresh()
    h.midi(0xE0, bend & 127, bend >> 7)
    h.on(57)
    x = h.run(1.0)[:, 0]
    check(abs(cents(pitch_of(x, want), want)) < 8, "bend %d: %.2f" % (bend, pitch_of(x, want)))
    h.close()
# the scale snaps notes; fine tune and the wheel still move the pitch afterwards
h = fresh(scale=2, root=0)
h.on(61)
h.run(0.2)
snapped = ints(h, "now_pitch")
check(snapped in (60 * 128, 62 * 128), "C# snaps to C major: %d" % snapped)
h.set(fine=50)
h.run(0.2)
check(ints(h, "now_pitch") == snapped + 64, "fine after the scale: %d" % ints(h, "now_pitch"))
h.midi(0xE0, 0, 0x50)
h.run(0.1)
check(ints(h, "now_pitch") == snapped + 64 + 64, "wheel after the scale: %d" % ints(h, "now_pitch"))
h.close()

# ---- Key gate: sound while the key is down, quickly silent after; struck sounds ring out
for model in range(48):
    h = fresh(model=model)
    h.on(57)
    a = h.run(1.0)[:, 0]
    h.off(57)
    h.run(0.03)
    b = h.run(0.3)[:, 0]
    check(rms(a) > 0.005, "model %d is heard %.4f" % (model, rms(a)))
    if model == PLUCK:
        check(rms(b) > 0.003, "the plucked string rings after release %.5f" % rms(b))
    elif model not in RINGS:
        check(np.abs(b).max() == 0 and h.get("now_active") == "0", "model %d silent after release %.5f" % (model, rms(b)))
    h.close()
for model in (BELL, DRUM, KICK, SNARE):
    h = fresh(model=model, timbre=80)
    h.on(57)
    h.run(0.03)
    h.off(57)
    b = h.run(0.25)[:, 0]
    check(rms(b) > 0.003, "struck model %d rings after a short note %.5f" % (model, rms(b)))
    h.run(30.5)
    check(h.get("now_active") == "0" and np.abs(h.run(0.1)).max() == 0, "struck model %d ends" % model)
    h.close()
x = render(seconds=1.0, hold_for=0.001)
check(rms(x[:441]) > 0.02 and np.abs(x[2000:]).max() == 0, "a very short note is still heard")

# ---- the envelope: the module's attack and decay times
h = fresh(level=1, attack=0, decay=5)
h.on(57)
a = h.run(0.5)[:, 0]
check(rms(a[:2000]) > 0.05 and np.abs(a[11025:]).max() == 0, "Envelope level: a percussive note, silent while held")
check(h.get("now_active") == "0", "and the voice rests")
h.close()


def env_trace(attack, decay, seconds, step=32):
    h = fresh(level=1, attack=attack, decay=decay, trig_delay=0)
    h.on(57)
    v = []
    for _ in range(int(seconds * SR / step)):
        h.run(step / SR, block=step)
        v.append(ints(h, "now_env"))
    h.close()
    return np.array(v), step * 1000.0 / SR


for s in range(16):
    v, dt = env_trace(s, 8, ENV_MS[s] / 1000 + 0.05)
    t = np.argmax(v >= 64000) * dt
    # the curve is within 2.5 % of its top somewhat before the segment ends
    check(v.max() >= 64000 and 0.70 * ENV_MS[s] - 2 <= t <= ENV_MS[s] + 2.5, "attack %d: %.1f ms, module %.1f" % (s, t, ENV_MS[s]))
    mid = v[min(len(v) - 1, int(ENV_MS[s] / 2 / dt))]
    if s >= 5:
        check(50000 < mid < 65000, "attack %d curve: %d half way" % (s, mid))
for s in range(16):
    v, dt = env_trace(0, s, ENV_MS[s] / 1000 + 0.08)
    top = np.argmax(v)
    end = (top + np.argmax(v[top:] == 0)) * dt
    check(v[-1] == 0 and abs(end - (ENV_MS[0] + ENV_MS[s])) <= 0.02 * ENV_MS[s] + 3,
          "decay %d: %.1f ms, module %.1f" % (s, end, ENV_MS[s]))
for setting, ms in ((0, 0.0), (1, 0.25), (4, 2.0), (6, 8.0)):       # what the firmware really waits
    h = fresh(trig_delay=setting, level=1)
    h.on(57)
    n = 0
    while ints(h, "now_strikes") == 0 and n < 2000:
        h.run(8 / SR, block=8)
        n += 1
    t = n * 8000.0 / SR
    check(ms - 0.4 <= t <= ms + 1.2, "trigger delay %d: %.2f ms" % (setting, t))
    h.close()
# envelope to pitch, timbre and colour
for key, what, step in (("env_timbre", "now_timbre", 20000), ("env_color", "now_color", 20000), ("env_fm", "now_pitch", 3000)):
    h = fresh(**{key: 15, "attack": 8, "decay": 8, "timbre": 20, "color": 20})
    h.on(57)
    h.run(0.01)
    v0 = ints(h, what)
    h.run(0.34)
    v1 = ints(h, what)
    h.run(1.0)
    v2 = ints(h, what)
    check(v1 - v0 > step and v1 - v2 > step, "%s moves %s: %d %d %d" % (key, what, v0, v1, v2))
    h.close()

# ---- one voice: the latest key wins, earlier ones come back
h = fresh()
h.on(60)
h.run(0.01)
h.on(64)
h.run(0.1)
check(h.get("now_notes").startswith("64,") and h.get("now_gated") == "1" and ints(h, "now_strikes") == 2, "latest key")
h.off(64)
h.run(0.1)
check(h.get("now_notes").startswith("60,") and h.get("now_gated") == "1" and ints(h, "now_strikes") == 2, "key comes back")
h.off(60)
h.run(0.1)
check(h.get("now_gated") == "0" and h.get("now_active") == "0", "all up")
h.on(60)
h.on(64)
h.off(60)
h.run(0.05)
check(h.get("now_notes").startswith("64,") and h.get("now_gated") == "1", "lifting the earlier key changes nothing")
h.off(64)
h.run(0.05)
check(h.get("now_gated") == "0", "released")
h.close()
h = fresh(newnote=1)
h.on(60)
h.run(0.05)
h.on(64)
h.run(0.05)
check(ints(h, "now_strikes") == 1 and h.get("now_notes").startswith("64,"), "slur: no second strike")
h.off(64)
h.off(60)
h.run(0.05)
h.on(62)
h.run(0.05)
check(ints(h, "now_strikes") == 2, "slur: a note after silence strikes")
h.close()

# ---- several voices
h = fresh(voices=3)
for i, n in enumerate((48, 52, 55, 59)):
    h.on(n)
    h.run(0.02)
check(h.get("now_gated") == "15" and h.get("now_notes") == "48,52,55,59" and ints(h, "now_strikes") == 4, "four voices")
x = h.run(0.5)[:, 0]
for n in (48, 52, 55, 59):
    check(abs(cents(E.peak(x, hz(n) * 0.97, hz(n) * 1.03), hz(n))) < 10, "chord note %d" % n)
h.on(62)
h.run(0.02)
check(h.get("now_notes") == "62,52,55,59", "the oldest note is taken: " + h.get("now_notes"))
h.off(55)
h.off(52)
h.run(0.1)
check(h.get("now_gated") == "9" and h.get("now_active") == "9", "two released %s" % h.get("now_gated"))
h.on(65)
h.run(0.02)
check(h.get("now_notes") == "62,52,65,59", "the longest-released voice is used: " + h.get("now_notes"))
h.on(65)
h.run(0.02)
check(h.get("now_notes") == "62,52,65,59", "a repeated note keeps its voice")
for n in (62, 65, 59):
    h.off(n)
h.run(0.1)
check(h.get("now_active") == "0" and np.abs(h.run(0.1)).max() == 0, "chord released")
for n in (48, 52, 55, 59):
    h.on(n)
h.set(voices=1)
h.run(0.1)
check(h.get("now_gated") == "0" and h.get("now_active") == "0", "changing voices releases the keys")
h.close()
h = fresh(voices=1)
h.on(60)
h.on(64)
h.on(67)
h.run(0.1)
check(h.get("now_gated") == "3" and h.get("now_notes").startswith("67,64"), "two voices: " + h.get("now_notes"))
h.close()
loud = []
for model in (1, 5, 10, 43):
    h = fresh(model=model, voices=3, volume=6)
    for n in (36, 48, 55, 64):
        h.on(n)
    x = h.run(1.0)
    loud.append(np.abs(x).max())
    check(np.isfinite(x).all() and np.abs(x).max() <= 1.0, "four loud voices stay in range %.3f" % np.abs(x).max())
    h.close()
h = fresh(voices=3)
for n in (48, 55, 64, 71):
    h.on(n)
x = h.run(1.0)
check(np.abs(x).max() < 0.9, "four saws at 0 dB: %.3f" % np.abs(x).max())
h.close()

# ---- sustain pedal, All Notes Off, All Sound Off
for voices in (0, 3):
    h = fresh(voices=voices)
    h.cc(64, 127)
    h.on(60)
    h.on(64)
    h.off(60)
    h.off(64)
    h.run(0.2)
    check(h.get("now_gated") != "0" and rms(h.run(0.1)) > 0.02, "pedal holds (%d)" % voices)
    h.cc(64, 0)
    h.run(0.1)
    check(h.get("now_gated") == "0" and h.get("now_active") == "0", "pedal lets go (%d)" % voices)
    h.on(60)
    h.cc(123, 0)
    h.run(0.1)
    check(h.get("now_gated") == "0", "All Notes Off (%d)" % voices)
    h.set(hold=1, model=BELL)
    h.on(60)
    h.run(0.05)
    h.cc(120, 0)
    h.run(0.01)                                          # the rate converter's last few samples
    check(np.abs(h.run(0.1)).max() == 0 and h.get("hold") == "Off", "All Sound Off (%d)" % voices)
    check("hold" in (h.changed(), h.changed()), "the screen hears HOLD went off")
    h.on(60)
    check(rms(h.run(0.1)) > 0.003, "and plays again")
    h.close()

# ---- PLAY and HOLD
h = fresh()
h.set(play=1)
h.set(play=0)
a = h.run(0.55)[:, 0]
check(rms(a) > 0.1 and h.get("play") == "On" and h.get("now_notes").startswith("60,"), "PLAY sounds middle C")
h.run(0.1)
check(h.get("play") == "Off" and np.abs(h.run(0.2)).max() == 0, "a tap lasts 0.6 s")
h.on(45)
h.run(0.1)
h.off(45)
h.run(0.1)
h.set(play=1)
h.run(0.05)
check(h.get("now_notes").startswith("45,"), "PLAY repeats the last note")
h.run(1.0)
h.set(hold=1)
a = h.run(3.0)[:, 0]
check(rms(a[-4410:]) > 0.1 and h.get("now_latched") == "1", "HOLD plays the last note and stays")
h.set(hold=0)
h.run(0.05)
check(np.abs(h.run(0.1)).max() == 0, "HOLD off")
h.on(50)
h.set(hold=1)
h.off(50)
h.run(0.5)
check(h.get("now_latched") == "1" and rms(h.run(0.1)) > 0.1, "HOLD keeps the key that was down")
h.on(55)
h.off(55)
h.run(0.2)
check(h.get("now_notes").startswith("55,") and rms(h.run(0.1)) > 0.1, "a new note replaces the held one")
h.set(hold=0)
h.run(0.05)
check(h.get("now_active") == "0", "released")
h.close()
h = fresh(level=1, decay=4)
h.set(hold=1)
a = h.run(1.0)[:, 0]
check(rms(a[-4410:]) > 0.1, "HOLD in Envelope level is a drone %.3f" % rms(a[-4410:]))
h.set(hold=0)
h.run(0.5)
check(np.abs(h.run(0.1)).max() == 0 and h.get("now_active") == "0", "drone off")
h.close()
h = fresh(voices=3)
for n in (48, 55):
    h.on(n)
h.set(hold=1)
h.off(48)
h.off(55)
h.run(0.5)
check(h.get("now_latched") == "3" and h.get("now_gated") == "3", "HOLD keeps a chord")
h.set(voices=0)
h.set(hold=0)
h.run(0.1)
check(h.get("now_active") == "0", "nothing left behind")
h.close()

# ---- Auto trigger
for trig, extra in ((0, 0), (1, 1)):
    h = fresh(trig=trig, newnote=1)
    h.on(60)
    h.run(0.1)
    h.on(64)
    h.run(0.1)
    check(ints(h, "now_strikes") == 1 + extra, "Auto on a slur %d: %d" % (trig, ints(h, "now_strikes")))
    h.set(coarse=5)
    h.run(0.1)
    check(ints(h, "now_strikes") == 1 + 2 * extra, "Auto on Coarse %d: %d" % (trig, ints(h, "now_strikes")))
    n = ints(h, "now_strikes")
    h.set(fine=80)
    h.midi(0xE0, 0, 0)
    h.run(0.1)
    check(ints(h, "now_strikes") == n, "fine and wheel do not trigger")
    h.off(64)
    h.off(60)
    h.run(0.1)
    h.set(coarse=-5)
    h.run(0.1)
    check(ints(h, "now_strikes") == n and h.get("now_active") == "0", "Auto leaves released voices alone")
    h.close()
for voices in (0, 3):
    h = fresh(voices=voices, trig=1)
    h.on(60)
    h.run(0.05)
    h.on(67)
    h.run(0.05)
    want = 2
    check(ints(h, "now_strikes") == want, "Auto does not double-strike new notes (%d): %d" % (voices, ints(h, "now_strikes")))
    h.close()

# ---- velocity and volume
soft, hard = render(velocity=1), render(velocity=127)
check(abs(rms(soft) - rms(hard)) < 1e-4, "velocity 0 %: all notes alike")
h = fresh(velocity=100)
h.on(57, 64)
a = rms(h.run(0.5)[11025:])
h.off(57)
h.run(0.2)
h.on(57, 127)
b = rms(h.run(0.5)[11025:])
check(abs(a / b - 64 / 127) < 0.03, "velocity 100 %%: %.3f" % (a / b))
h.close()
base = rms(render())
check(rms(render(volume=-60)) == 0, "volume off")
check(abs(rms(render(volume=-12)) / base - 0.251) < 0.01, "volume -12 dB")
check(rms(render(volume=6)) / base > 1.7, "volume +6 dB")

# ---- the converter settings
for key, value in (("bits", 0), ("rate", 0), ("signature", 4)):
    a, b = render(model=12), render(model=12, **{key: value})
    check(rms(a - b) > 0.01, "%s changes the sound %.4f" % (key, rms(a - b)))
f, m = E.spectrum(render(model=12, hold_for=1.0))
f2, m2 = E.spectrum(render(model=12, rate=0, hold_for=1.0))
hi = (f > 3500) & (f < 9000)
check(m2[hi].sum() > 5 * m[hi].sum(), "4 kHz rate adds images")
h = fresh(drift=4)
h.on(57)
seen = set()
for _ in range(200):
    h.run(0.1)
    seen.add(ints(h, "now_pitch"))
check(len(seen) > 2 and max(seen) - min(seen) < 40, "drift wanders a little: %d values" % len(seen))
h.close()

# ---- LFOs
def watch(h, what, seconds=2.0, step=0.01):
    v = []
    for _ in range(int(seconds / step)):
        h.run(step)
        v.append(ints(h, what))
    return np.array(v)


for dest, att, what, span in ((TIMBRE, "att_timbre", "now_timbre", 32767), (COLOR, "att_color", "now_color", 32767),
                              (FM, "fm", "now_pitch", 7680)):
    h = fresh(lfo1_dest=dest, lfo1_speed=80, lfo1_amount=100, **{att: 0})
    h.on(57)
    h.run(0.1)
    v = watch(h, what)
    check(v.max() - v.min() == 0, "%s: attenuverter at zero, no movement" % att)
    h.set(**{att: 100})
    h.run(0.2)
    v = watch(h, what)
    check(v.max() - v.min() > 0.9 * min(span, v.max() - v.min() + 1) and v.max() - v.min() > span * 0.9,
          "%s full movement %d" % (att, v.max() - v.min()))
    h.set(lfo1_amount=0)
    h.run(0.2)
    v = watch(h, what, 0.5)
    check(v.max() == v.min(), "%s: amount zero" % att)
    h.close()
    # a square wave held high: the value is the knob plus amount x attenuverter, and two LFOs add
    h = fresh(lfo1_dest=dest, timbre=50, color=50, **SQUARE_HELD, **{att: 40})
    h.on(57)
    h.run(0.2)
    one = ints(h, what)
    h.set(lfo2_dest=dest, lfo2_shape=SQUARE, lfo2_speed=0, lfo2_amount=50)
    h.run(0.2)
    two = ints(h, what)
    h.set(**{att: -40})
    h.run(0.2)
    neg = ints(h, what)
    zero = 57 * 128 if dest == FM else int(0.5 * 32767)
    if dest == FM:
        want = [zero + 0.4 * 0.4 * 3840, zero + min(1.0, 1.5 * 0.4 * 0.4) * 3840]
        want.append(2 * zero - want[1])
    else:                       # like a knob, the sum stops at the ends
        want = [min(32767, max(0, 32767 * (0.5 + x))) for x in (0.4, 0.6, -0.6)]
    got = [one, two, neg]
    check(all(abs(g - w) < 20 for g, w in zip(got, want)), "%s stacking: %s want %s" % (att, got, np.round(want)))
    h.set(**{att: 20})
    h.run(0.2)
    if dest != FM:
        check(abs(ints(h, what) - 32767 * 0.8) < 20, "%s: two LFOs add inside the range %d" % (att, ints(h, what)))
    h.close()
h = fresh(lfo1_dest=FM, fm=100, range=1, **SQUARE_HELD)
h.on(57)
h.run(0.2)
check(ints(h, "now_pitch") == 69 * 128, "no FM in the 440 Hz range, as on the module")
h.close()
# model sweep
h = fresh(model=5, lfo1_dest=MODEL, lfo1_speed=60, lfo1_amount=100, lfo1_shape=SINE, att_model=100)
h.on(57)
seen, reports = set(), 0
for _ in range(600):
    x = h.run(0.01)
    seen.add(h.get("shown"))
    check(np.isfinite(x).all(), "swept sound")
    k = h.changed()
    reports += k == "shown"
check(MODELS[0] in seen and MODELS[46] in seen and MODELS[47] not in seen and len(seen) > 30, "sweep %d" % len(seen))
check(30 < reports <= 61, "the screen follows at most 10 times a second: %d in 6 s" % reports)
check(h.get("model") == MODELS[5] and h.get("model_pos") == "6 / 48", "the selection stays")
h.set(att_model=0)
h.run(0.3)
check(h.get("shown") == MODELS[5], "attenuverter at zero")
h.set(att_model=100, model=SECRET)
h.run(0.3)
check(h.get("shown") == MODELS[SECRET], "the secret model is not swept")
h.set(model=40, lfo1_shape=SQUARE, lfo1_speed=0)
h.set(state=h.get("state"))
h.on(57)
h.run(0.3)
check(h.get("shown") == MODELS[46], "clamped at the last one: " + h.get("shown"))
h.set(att_model=-100)
h.run(0.3)
check(h.get("shown") == MODELS[0], "and at the first")
h.close()
# trigger
for level in (0, 1):
    h = fresh(level=level, lfo1_dest=TRIGGER, lfo1_shape=SQUARE, lfo1_speed=63.1, lfo1_amount=100, decay=4)
    rate = float(h.get("lfo1_speed_display").split()[0])
    x = h.run(10.0)[:, 0]
    n = ints(h, "now_strikes")
    check(abs(n - 10 * rate) <= 1.5, "LFO strikes %d at %.2f Hz" % (n, rate))
    env = np.array([rms(x[i:i + 441]) for i in range(0, len(x) - 441, 441)])
    check(env.max() > 0.1 and (env < 0.001).mean() > 0.2, "LFO trigger pulses with no key (%d) %.2f" % (level, (env < 0.001).mean()))
    h.set(lfo1_amount=0)
    h.run(1.0)
    check(np.abs(h.run(0.5)).max() == 0, "trigger stops")
    h.close()
h = fresh(voices=3, level=1, lfo1_dest=TRIGGER, lfo1_shape=SQUARE, lfo1_speed=63.1)
for n in (48, 55, 60):
    h.on(n)
h.run(0.001)
n0 = ints(h, "now_strikes")
h.run(5.0)
rate = float(h.get("lfo1_speed_display").split()[0])
check(abs((ints(h, "now_strikes") - n0) / 3.0 - 5 * rate) <= 1.5, "all held voices are struck: %d" % (ints(h, "now_strikes") - n0))
h.close()
# tempo sync, locked to the song
h = fresh(lfo1_dest=TRIGGER, lfo1_shape=SQUARE, lfo1_mode=1, lfo1_speed=50, level=1, decay=3)
check(h.get("lfo1_speed_display") == "1/4", "quarter notes")
x = h.run(4.0, bpm=150, ppq=0.5, playing=True)[:, 0]
env = np.abs(x)
starts = [i for i in range(1, len(env)) if env[i] > 0.05 and env[max(0, i - 2000):i].max() < 0.05]
want = [(k - 0.5) * 60 / 150 for k in range(1, 11)]
got = [s / SR for s in starts]
check(len(got) >= 9 and all(min(abs(g - w) for g in got) < 0.008 for w in want[:9]), "strikes on the beat %s" % np.round(got, 3))
h.close()
# audio rate and pitch follow
a = render(model=1, lfo1_dest=TIMBRE, lfo1_mode=2, lfo1_speed=50, att_timbre=60)
b = render(model=1, lfo1_dest=TIMBRE, lfo1_mode=2, lfo1_speed=50, att_timbre=60, lfo1_follow=1)
c = render(model=1)
check(rms(a - c) > 0.02 and rms(a - b) > 0.02, "audio-rate modulation and pitch follow")
for dest in range(1, 6):
    x = render(lfo1_dest=dest, lfo1_mode=2, lfo1_speed=100, lfo1_amount=100, lfo1_shape=SH, fm=100, att_timbre=100,
               att_color=-100, att_model=100, voices=3)
    check(np.isfinite(x).all() and rms(x) > 0.005, "audio rate into %s" % DEST[dest])

# ---- the same sound whatever the host's block size
for kw in ({"model": CSAW}, {"model": NOISE, "voices": 3}, {"model": PLUCK, "level": 1, "decay": 9},
           {"lfo1_dest": MODEL, "att_model": 50, "lfo1_speed": 80}):
    a, b, c = render(block=128, **kw), render(block=1, **kw), render(block=37, **kw)
    check(np.array_equal(a, b) and np.array_equal(a, c), "block size %s" % kw)

print("behaviour_test: %d checks, %d failed" % (checks, failed))
sys.exit(1 if failed else 0)
