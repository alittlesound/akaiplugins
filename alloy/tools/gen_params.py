#!/usr/bin/env python3
"""Writes params.json, layout.conf and the placeholder pictures for Alloy. Parameter order is the VST index:
only ever append.

Positions come from the approved mockups (gen_mockups.py, 1280 x 628); the layout file adds the 86 px the MPC's
own header takes. The pictures are plain boxes here; tools/skin_art.py draws the real ones over them."""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gen_mockups as M      # noqa: E402

Y = 86
MODELS = ["Modal", "String", "Sympathetic Strings", "Dark Voice"]
NEW_NOTE = ["Strike again", "Slur"]
OFF_ON = ["Off", "On"]
DESTS = M.DESTS
SHAPES = ["Sine", "Triangle", "Square", "Saw", "S&H"]
LFO_MODES = ["Free", "Sync", "Audio"]

# key, name, min, max, default, whole number
SOUND = [("bow_timbre", "Bow Timbre", 50), ("flow", "Flow", 50), ("blow_timbre", "Blow Timbre", 50),
         ("mallet", "Mallet", 50), ("strike_timbre", "Strike Timbre", 50), ("geometry", "Geometry", 25),
         ("brightness", "Brightness", 55), ("damping", "Damping", 60), ("position", "Position", 30),
         ("space", "Space", 55)]
KNOBS = ([(k, n, 0, 100, d, False) for k, n, d in SOUND]
         + [("att_" + k, n + " Atten", -100, 100, 0, False) for k, n, _ in SOUND]
         + [("fm", "FM Atten", -100, 100, 0, False), ("contour", "Contour", 0, 100, 50, False),
            ("bow", "Bow", 0, 100, 0, False), ("blow", "Blow", 0, 100, 0, False),
            ("strike", "Strike", 0, 100, 80, False), ("coarse", "Coarse", -30, 30, 0, True),
            ("fine", "Fine", -100, 100, 0, False), ("strength", "Strength", 0, 100, 50, False),
            ("velocity", "Velocity", 0, 100, 50, False), ("volume", "Volume", -60, 6, 0, False)])
LFOS = 16
PAGES = (("Exciter", M.exciter_page, M.QL_EXCITER), ("Resonator", M.resonator_page, M.QL_RESONATOR))
LFO_FIRST = (1, 5, 9, 13)

# Q-Link columns of the two control pages, four knobs each ("-": empty slot)
QLINKS = {
    "Exciter": ["contour", "bow", "blow", "strike",
                "velocity", "strength", "bow_timbre", "att_bow_timbre",
                "flow", "att_flow", "blow_timbre", "att_blow_timbre",
                "mallet", "att_mallet", "strike_timbre", "att_strike_timbre"],
    "Resonator": ["coarse", "fine", "fm", "volume",
                  "geometry", "att_geometry", "brightness", "att_brightness",
                  "damping", "att_damping", "position", "att_position",
                  "space", "att_space", "-", "-"],
}


def placed(page):
    """The moving parts of one control page, as the mockup draws them."""
    dict((n, f) for n, f, _ in PAGES)[page]()
    return M.PLACED[page]


def note_box(column):
    return 32 + 316 * column, 364, 268, 22


def params():
    out = []
    for key, name, lo, hi, d, whole in KNOBS:
        p = {"key": key, "name": name, "min": lo, "max": hi, "default": d, "dynamic_display": True}
        if whole:
            p["display"] = "int"
        out.append(p)
    out.append({"key": "model", "name": "Resonator", "options": MODELS, "default": 0})
    out.append({"key": "newnote", "name": "New Note", "options": NEW_NOTE, "default": 0})
    # a tap plays; debounce so the two presses MPC reports for one tap count once
    out.append({"key": "play", "name": "Play", "options": OFF_ON, "default": 0, "momentary": True,
                "hold_ms": 150, "debounce_ms": 150})
    out.append({"key": "hold", "name": "Hold", "options": OFF_ON, "default": 0})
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
    # the word under each speed knob (Speed, Ratio or Division): text from the engine
    for n in range(1, LFOS + 1):
        out.append({"key": "lfo%d_caption" % n, "name": "LFO %d Speed Mode" % n, "min": 0, "max": 1,
                    "display": "string", "automatable": False})
    return out


def hint_file(key, model):
    return "build/art/hint_%s_%d.png" % (key, model)


def note_file(dest):
    return "build/art/note_%d.png" % DESTS.index(dest)


def placeholders():
    os.makedirs(os.path.join(ROOT, "build", "art"), exist_ok=True)

    def box(name, w, h):
        Image.new("RGB", (w, h), (0xF4, 0xF2, 0xED)).save(os.path.join(ROOT, name))

    for page, _, _ in PAGES:
        for item in placed(page):
            if item["kind"] == "hint":
                for m in range(len(MODELS)):
                    box(hint_file(item["key"], m), item["w"], item["h"])
    for dest in M.NOTES:
        box(note_file(dest), *note_box(0)[2:])


def layout():
    L = ["# generated by tools/gen_params.py", "qlink_bounds=column", "theme_bg=F4F2ED", "theme_ink=202427",
         "theme_ink_dim=0F6A5F", "theme_accent=23282B", "theme_seg_active=23282B", "theme_seg_active_tx=FFFFFF",
         "theme_seg_inactive=FFFFFF", "theme_lcd=FFFFFF", "theme_line=23282B", ""]

    def knob(key, x, y, size, look):
        L.append("knob cx=%d cy=%d r=%d key=%s ns=0 vs=0 bw=%d look=%s" % (
            x + size // 2, y + size // 2 + Y, (size - 10) // 2, key, size, look))

    def readout(key, x, y, w, h, size, weight="semibold", color="0F6A5F"):
        L.append("readout cx=%d cy=%d w=%d h=%d key=%s box=0 tsize=%d tcolor=%s talign=center tweight=%s tpad=0" % (
            x + w // 2, y + h // 2 + Y, w, h, key, size, color, weight))

    def picture(box, key, files):
        x, y, w, h = box
        L.append("picture x=%d y=%d w=%d h=%d key=%s files=%s fit=stretch" % (x, y + Y, w, h, key, ",".join(files)))

    # one toolkit "look" per drawing style, so that each style gets a picture strip of its own
    knob_looks = {"ink": "moog", "pink": "chicken", "blue": "metal", "centre": "cap", "atten": "prophet"}
    for page, _, _ in PAGES:
        items = placed(page)
        L.append("[tab %s]" % page)
        for i in items:       # pictures first: everything else is drawn over them
            if i["kind"] == "hint":
                picture((i["x"], i["y"], i["w"], i["h"]), "model",
                        [hint_file(i["key"], m) for m in range(len(MODELS))])
        for i in items:
            if i["kind"] == "knob":
                knob(i["key"], i["x"], i["y"], i["size"], knob_looks[i["style"]])
            elif i["kind"] == "readout":
                readout(i["key"], i["x"], i["y"], i["w"], i["h"], 20)
            elif i["kind"] == "play":
                L.append('button cx=%d cy=%d w=%d h=%d key=play label="PLAY"' % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
            elif i["kind"] == "hold":
                L.append("toggle cx=%d cy=%d key=hold look=led w=%d h=%d ns=0" % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
        for key, options, w, h in (("newnote", "a,b", 176, 66), ("model", "a,b,c,d", 210, 64)):
            if any(i["key"] == key and i["kind"] == "segment" for i in items):
                # skin_art.py moves each segment to its place and gives it its own width
                L.append("enum_h cx=%d cy=%d sw=%d sh=%d key=%s options=%s" % (640, 400 + Y, w, h, key, options))
        L.append('qlinks "%s" = %s' % (page, ",".join(QLINKS[page])))
        L.append("")

    for first in LFO_FIRST:
        L.append("[tab LFO %d-%d]" % (first, first + 3))
        for c in range(4):
            n = first + c
            X = 32 + 316 * c
            k = "lfo%d_" % n
            files = [""] * len(DESTS)
            for dest in M.NOTES:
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
    json.dump({"name": "Alloy", "params": params()}, open(os.path.join(ROOT, "params.json"), "w"), indent=1)
    placeholders()
    open(os.path.join(ROOT, "layout.conf"), "w").write(layout())
    print("%d params" % len(params()))
