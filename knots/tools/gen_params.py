#!/usr/bin/env python3
"""Writes params.json, layout.conf and the placeholder pictures for Knots. Parameter order is the VST index:
only ever append.

Positions come from the approved mockups (gen_mockups.py, 1280 x 628); the layout file adds the 86 px the MPC's
own header takes. The pictures are plain boxes here; tools/skin_art.py draws the real ones over them."""
import json
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gen_mockups as M      # noqa: E402

Y = 86
HEADER = open(os.path.join(ROOT, "src", "knots_params.h"), encoding="utf-8").read()


def c_list(name):
    """A list of strings from knots_params.h, so that the screen and the engine cannot disagree."""
    body = re.search(r"static const char\* const %s\[[^\]]*\] = \{(.*?)\};" % name, HEADER, re.S).group(1)
    out = []
    for item in re.findall(r'"((?:[^"\\]|\\.)*)"', body):
        out.append(item.encode().decode("unicode_escape").encode("latin-1").decode("utf-8"))
    return out


MODELS = c_list("kModelNames")
assert MODELS[:47] != [] and len(MODELS) == 48

# key, name, min, max, default, whole number
KNOBS = [("timbre", "Timbre", 0, 100, 50, False), ("color", "Color", 0, 100, 50, False),
         ("att_timbre", "Timbre Atten", -100, 100, 0, False), ("att_color", "Color Atten", -100, 100, 0, False),
         ("att_model", "Model Atten", -100, 100, 0, False), ("fm", "FM Atten", -100, 100, 0, False),
         ("coarse", "Coarse", -48, 48, 0, True), ("fine", "Fine", -100, 100, 0, False),
         ("velocity", "Velocity", 0, 100, 0, False), ("volume", "Volume", -60, 6, 0, False),
         ("env_fm", "Env to Pitch", 0, 15, 0, True), ("env_timbre", "Env to Timbre", 0, 15, 0, True),
         ("env_color", "Env to Color", 0, 15, 0, True)]
# key, name, options (list or the header's list name), default
CHOICES = [("model", "Model", "kModelNames", 0), ("voices", "Voices", "kVoiceNames", 0),
           ("attack", "Attack", "kTimeNames", 0), ("decay", "Decay", "kTimeNames", 5),
           ("trig_delay", "Trigger Delay", "kDelayNames", 1), ("level", "Level", "kLevelNames", 0),
           ("trig", "Trigger", "kTrigNames", 0), ("newnote", "New Note", "kNewNoteNames", 0),
           ("bits", "Bits", "kBitsNames", 6), ("rate", "Rate", "kRateNames", 6),
           ("drift", "Drift", "kAmountNames", 0), ("signature", "Signature", "kAmountNames", 0),
           ("octave", "Octave", "kOctaveNames", 2), ("scale", "Scale", "kScaleNames", 0),
           ("root", "Root", "kRootNames", 0), ("range", "Range", "kRangeNames", 0),
           ("flatten", "Flatten", "kOffOn", 0)]
OFF_ON = ["Off", "On"]
DESTS = M.DESTS
NOTES = dict(M.NOTES, Trigger="fires each time the wave rises")
SHAPES = ["Sine", "Triangle", "Square", "Saw", "S&H"]
LFO_MODES = ["Free", "Sync", "Audio"]
LFOS = 8
LFO_FIRST = (1, 5)
PAGES = (("Oscillator", M.oscillator_page, M.QL_OSC), ("Envelope", M.envelope_page, M.QL_ENV),
         ("Setup", M.setup_page, M.QL_SETUP))
# the text readouts the engine writes
STRINGS = [("model_pos", "Model Number"), ("model_name", "Model Name"), ("timbre_hint", "Timbre Does"),
           ("color_hint", "Color Does")]

# Q-Link columns of the control pages, four knobs each ("-": empty slot)
QLINKS = {
    "Oscillator": ["model", "att_model", "velocity", "volume",
                   "fine", "coarse", "fm", "-",
                   "timbre", "att_timbre", "color", "att_color"],
    "Envelope": ["attack", "decay", "trig_delay", "-",
                 "env_fm", "env_timbre", "env_color", "-"],
    "Setup": ["bits", "rate", "drift", "signature",
              "octave", "scale", "root", "-"],
}
# which parameter each picture follows ("display" and "picture" items of the mockup)
PICTURE_KEY = {("Oscillator", "model"): "shown"}


def placed(page):
    """The moving parts of one control page, as the mockup draws them."""
    dict((n, f) for n, f, _ in PAGES)[page]()
    return M.PLACED[page]


def option_count(key):
    if key == "shown":
        return len(MODELS)
    return len(c_list(dict((c[0], c[2]) for c in CHOICES)[key]))


def note_box(column):
    return 32 + 316 * column, 364, 268, 22


def params():
    out = []
    for key, name, lo, hi, d, whole in KNOBS:
        p = {"key": key, "name": name, "min": lo, "max": hi, "default": d, "dynamic_display": True}
        if whole:
            p["display"] = "int"
        out.append(p)
    for key, name, options, d in CHOICES:
        p = {"key": key, "name": name, "options": c_list(options), "default": d}
        if key == "model":
            p["refresh_display"] = True       # the number under the knob follows
        out.append(p)
    # a tap plays; debounce so the two presses MPC reports for one tap count once
    out.append({"key": "play", "name": "Play", "options": OFF_ON, "default": 0, "momentary": True,
                "hold_ms": 150, "debounce_ms": 150})
    out.append({"key": "hold", "name": "Hold", "options": OFF_ON, "default": 0})
    # the model that is sounding, for the display; the engine sets it
    out.append({"key": "shown", "name": "Model Shown", "options": MODELS, "default": 0, "automatable": False})
    for n in range(1, LFOS + 1):
        k, t = "lfo%d_" % n, "LFO %d " % n
        out += [
            {"key": k + "dest", "name": t + "Destination", "options": DESTS, "default": 0},
            {"key": k + "shape", "name": t + "Shape", "options": SHAPES, "default": 0},
            # refresh_display: the speed readout's text depends on these two, so the screen must re-read it
            {"key": k + "mode", "name": t + "Mode", "options": LFO_MODES, "default": 0, "refresh_display": True},
            {"key": k + "follow", "name": t + "Pitch Follow", "options": OFF_ON, "default": 0,
             "refresh_display": True},
            {"key": k + "speed", "name": t + "Speed", "min": 0, "max": 100, "default": 50, "dynamic_display": True},
            {"key": k + "amount", "name": t + "Amount", "min": 0, "max": 100, "default": 50, "dynamic_display": True},
        ]
    for key, name in STRINGS:
        out.append({"key": key, "name": name, "min": 0, "max": 1, "display": "string", "automatable": False})
    # the word under each speed knob (Speed, Ratio or Division): text from the engine
    for n in range(1, LFOS + 1):
        out.append({"key": "lfo%d_caption" % n, "name": "LFO %d Speed Mode" % n, "min": 0, "max": 1,
                    "display": "string", "automatable": False})
    return out


def picture_file(key, option):
    return "build/art/pic_%s_%d.png" % (key, option)


def note_file(dest):
    return "build/art/note_%d.png" % DESTS.index(dest)


def placeholders():
    os.makedirs(os.path.join(ROOT, "build", "art"), exist_ok=True)

    def box(name, w, h):
        Image.new("RGB", (w, h), (0xF4, 0xF3, 0xEF)).save(os.path.join(ROOT, name))

    for page, _, _ in PAGES:
        for item in placed(page):
            if item["kind"] in ("display", "picture"):
                key = PICTURE_KEY.get((page, item["key"]), item["key"])
                for o in range(option_count(key)):
                    box(picture_file(key, o), item["w"], item["h"])
    for dest in NOTES:
        box(note_file(dest), *note_box(0)[2:])


def layout():
    L = ["# generated by tools/gen_params.py", "qlink_bounds=column", "theme_bg=F4F3EF", "theme_ink=202427",
         "theme_ink_dim=0F6A5F", "theme_accent=23282B", "theme_seg_active=23282B", "theme_seg_active_tx=FFFFFF",
         "theme_seg_inactive=FFFFFF", "theme_lcd=FFFFFF", "theme_line=23282B", ""]

    def knob(key, x, y, size, look):
        if size > 126:      # MPC takes strip height // 127 as the frame height: wrong from 127 px up (a split knob)
            x, y, size = x + (size - 126) // 2, y + (size - 126) // 2, 126
        L.append("knob cx=%d cy=%d r=%d key=%s ns=0 vs=0 bw=%d look=%s" % (
            x + size // 2, y + size // 2 + Y, (size - 10) // 2, key, size, look))

    def readout(key, x, y, w, h, size, weight="semibold", color="0F6A5F", align="center"):
        L.append("readout cx=%d cy=%d w=%d h=%d key=%s box=0 tsize=%d tcolor=%s talign=%s tweight=%s tpad=0" % (
            x + w // 2, y + h // 2 + Y, w, h, key, size, color, align, weight))

    def picture(box, key, files):
        x, y, w, h = box
        L.append("picture x=%d y=%d w=%d h=%d key=%s files=%s fit=stretch" % (x, y + Y, w, h, key, ",".join(files)))

    # one toolkit "look" per drawing style, so that each style gets a picture strip of its own
    knob_looks = {"ink": "moog", "pink": "chicken", "blue": "metal", "centre": "cap", "atten": "prophet",
                  "atten_blue": "bakelite"}
    segments = {"voices": 4, "level": 2, "trig": 2, "newnote": 2, "range": 3, "flatten": 2}
    for page, _, _ in PAGES:
        items = placed(page)
        L.append("[tab %s]" % page)
        for i in items:       # pictures first: everything else is drawn over them
            if i["kind"] in ("display", "picture"):
                key = PICTURE_KEY.get((page, i["key"]), i["key"])
                picture((i["x"], i["y"], i["w"], i["h"]), key,
                        [picture_file(key, o) for o in range(option_count(key))])
        for i in items:
            kind, key = i["kind"], i["key"]
            if kind == "knob":
                knob(key, i["x"], i["y"], i["size"], knob_looks[i["style"]])
            elif kind == "readout":
                readout("model_pos" if key == "model" else key, i["x"], i["y"], i["w"], i["h"], 20)
            elif kind == "hint" and key == "model_name":
                readout("model_name", i["x"], i["y"], i["w"], i["h"], 22, "bold", "202427", "left")
            elif kind == "hint":
                readout(key + "_hint", i["x"], i["y"], i["w"], i["h"], 16, "semibold", "4A5055")
            elif kind == "play":
                L.append('button cx=%d cy=%d w=%d h=%d key=play label="PLAY"' % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
            elif kind == "hold":
                L.append("toggle cx=%d cy=%d key=hold look=led w=%d h=%d ns=0" % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
        for key, count in segments.items():
            found = [i for i in items if i["key"] == key and i["kind"] == "segment"]
            if found:
                assert len(found) == count
                # skin_art.py moves each segment to its place and gives it its own size
                L.append("enum_h cx=%d cy=%d sw=%d sh=%d key=%s options=%s" % (
                    640, 400 + Y, found[0]["w"], found[0]["h"], key, ",".join("abcd"[:count])))
        if page == "Oscillator":    # a tap on the display opens the list of models
            d = [i for i in items if i["kind"] == "display"][0]
            L.append("popup cx=%d cy=%d w=%d h=%d key=model cols=8 cw=150" % (
                d["x"] + d["w"] // 2, d["y"] + d["h"] // 2 + Y, d["w"], d["h"]))
        L.append('qlinks "%s" = %s' % (page, ",".join(QLINKS[page])))
        L.append("")

    for first in LFO_FIRST:
        L.append("[tab LFO %d-%d]" % (first, first + 3))
        for c in range(4):
            n = first + c
            X = 32 + 316 * c
            k = "lfo%d_" % n
            files = [""] * len(DESTS)
            for dest in NOTES:
                files[DESTS.index(dest)] = note_file(dest)
            picture(note_box(c), k + "dest", files)
            L.append("enum_h cx=%d cy=%d sw=50 sh=52 key=%sshape options=a,b,c,d,e" % (X + 134, 164 + 26 + Y, k))
            L.append("enum_h cx=%d cy=%d sw=84 sh=52 key=%smode options=Free,Sync,Audio" % (X + 134, 236 + 26 + Y, k))
            L.append("toggle cx=%d cy=%d key=%sfollow look=led w=268 h=52 ns=0 when=%smode:Audio" % (
                X + 134, 308 + 26 + Y, k, k))
            knob(k + "speed", X + 10, 388, 112, "hardware")
            knob(k + "amount", X + 146, 388, 112, "chrome")
            readout(k + "caption", X + 2, 508, 128, 26, 22, weight="bold", color="202427")
            readout(k + "speed", X + 2, 536, 128, 28, 21)
            readout(k + "amount", X + 138, 536, 128, 28, 21)
            L.append("popup cx=%d cy=%d w=268 h=52 key=%sdest cols=1" % (X + 134, 92 + 26 + Y, k))
        keys = []
        for i in range(4):
            keys += ["lfo%d_speed" % (first + i), "lfo%d_amount" % (first + i)]
        L.append('qlinks "LFO %d-%d" = %s' % (first, first + 3, ",".join(keys)))
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    json.dump({"name": "Knots", "params": params()}, open(os.path.join(ROOT, "params.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
    placeholders()
    open(os.path.join(ROOT, "layout.conf"), "w").write(layout())
    print("%d params" % len(params()))
