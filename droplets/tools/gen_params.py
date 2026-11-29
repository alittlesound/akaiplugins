#!/usr/bin/env python3
"""Writes params.json, layout.conf and the placeholder pictures for Droplets. Parameter order is the VST index:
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
HEADER = open(os.path.join(ROOT, "src", "droplets_params.h"), encoding="utf-8").read()


def c_list(name):
    """A list of strings from droplets_params.h, so that the screen and the engine cannot disagree."""
    body = re.search(r"static const char\* const %s\[[^\]]*\] = \{(.*?)\};" % name, HEADER, re.S).group(1)
    return re.findall(r'"([^"]*)"', body)


# key, name, min, max, default, whole number: the engine's own table
KNOB_NAMES = {"drywet": "Dry Wet", "input": "Input Level", "output": "Output Level", "root": "Root Note"}


def knobs():
    rows = re.findall(r'\{ "(\w+)", (-?\d+), (-?\d+), (-?\d+), (true|false) \}', HEADER)
    assert len(rows) == 19, len(rows)
    out = []
    for key, lo, hi, d, whole in rows:
        base = key[4:] if key.startswith("att_") else key
        name = KNOB_NAMES.get(base, base.title()) + (" Atten" if key.startswith("att_") else "")
        out.append((key, name, int(lo), int(hi), int(d), whole == "true"))
    return out


DESTS = c_list("kDestNames")
SHAPES = c_list("kShapeNames")
LFO_MODES = c_list("kLfoModeNames")
OFF_ON = c_list("kOffOn")
QUALITIES = c_list("kQualityNames")
SEED_MODES = c_list("kSeedModeNames")
CHANNELS = c_list("kChannelNames")
VIEWS = c_list("kViewKeys")
VIEW_LETTERS = c_list("kViewNames")
VIEW_COUNT = dict(zip(VIEWS, [int(n) for n in re.search(r"kViewOptions\[VIEW_LAST\] = \{(.*?)\}", HEADER).group(1).split(",")]))
assert VIEWS == list(M.STATE) and set(DESTS[1:]) >= set(M.NOTES)
LFOS = 12
LFO_FIRST = (1, 5, 9)
PAGES = (("Grains", M.grains_page, M.QL_GRAINS), ("Mix", M.mix_page, M.QL_MIX))
# Q-Link columns of the control pages, four knobs each ("-": empty slot)
QLINKS = {
    "Grains": ["time", "att_time", "density", "att_density",
               "size", "att_size", "shape", "att_shape",
               "pitch", "att_pitch", "drywet", "att_drywet"],
    "Mix": ["feedback", "att_feedback", "reverb", "att_reverb",
            "input", "output", "root", "-"],
}
# one toolkit "look" per drawing style, so that each style gets a picture strip of its own
LOOKS = {("main", M.INK): "moog", ("main", M.AMBER): "chicken", ("main", M.TEAL): "metal",
         ("main", M.CRIMSON): "cap", ("centre", M.INK): "hardware", ("atten", M.INK): "chrome",
         ("atten", M.AMBER): "bakelite", ("atten", M.TEAL): "davies", ("atten", M.CRIMSON): "rubber",
         "speed": "prophet", "amount": "taper"}
SEGMENTS = {"seed_mode": 2, "quality": 4, "channels": 2}


def placed(page):
    """The moving parts of one control page, as the mockup draws them."""
    dict((n, f) for n, f, _ in PAGES)[page]()
    return M.PLACED[page]


def note_box(column):
    return 32 + 316 * column, 364, 268, 22


def params():
    out = []
    for key, name, lo, hi, d, whole in knobs():
        p = {"key": key, "name": name, "min": lo, "max": hi, "default": d, "dynamic_display": True}
        if whole:
            p["display"] = "int"
        out.append(p)
    # refresh_display: some readouts' text depends on these, so the screen must re-read them
    out.append({"key": "seed_mode", "name": "Seed Mode", "options": SEED_MODES, "default": 0,
                "refresh_display": True})
    # a tap seeds; debounce so the two presses MPC reports for one tap count once
    out.append({"key": "seed", "name": "Seed", "options": OFF_ON, "default": 0, "momentary": True,
                "hold_ms": 150, "debounce_ms": 150})
    out.append({"key": "freeze", "name": "Freeze", "options": OFF_ON, "default": 0, "refresh_display": True})
    out.append({"key": "quality", "name": "Quality", "options": QUALITIES, "default": 0, "refresh_display": True})
    out.append({"key": "channels", "name": "Buffer", "options": CHANNELS, "default": 0, "refresh_display": True})
    # which wording the labels show; the engine sets these
    for key in VIEWS:
        out.append({"key": key, "name": key.replace("_", " ").title(),
                    "options": VIEW_LETTERS[:VIEW_COUNT[key]], "default": 0, "automatable": False})
    for n in range(1, LFOS + 1):
        k, t = "lfo%d_" % n, "LFO %d " % n
        out += [
            {"key": k + "dest", "name": t + "Destination", "options": DESTS, "default": 0},
            {"key": k + "shape", "name": t + "Shape", "options": SHAPES, "default": 0},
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
            if item["kind"] == "dyn":
                for o in range(VIEW_COUNT[item["view"]]):
                    box(picture_file(item["key"], o), item["w"], item["h"])
    for dest in M.NOTES:
        box(note_file(dest), *note_box(0)[2:])


def layout():
    L = ["# generated by tools/gen_params.py", "qlink_bounds=column", "theme_bg=F4F3EF", "theme_ink=202427",
         "theme_ink_dim=0F6A5F", "theme_accent=23282B", "theme_seg_active=23282B", "theme_seg_active_tx=FFFFFF",
         "theme_seg_inactive=FFFFFF", "theme_lcd=FFFFFF", "theme_line=23282B", ""]

    def knob(key, x, y, size, look):
        assert size <= 126      # MPC takes strip height // 127 as the frame height: wrong from 127 px up
        L.append("knob cx=%d cy=%d r=%d key=%s ns=0 vs=0 bw=%d look=%s" % (
            x + size // 2, y + size // 2 + Y, (size - 10) // 2, key, size, look))

    def readout(key, x, y, w, h, size, weight="semibold", color="0F6A5F", align="center"):
        L.append("readout cx=%d cy=%d w=%d h=%d key=%s box=0 tsize=%d tcolor=%s talign=%s tweight=%s tpad=0" % (
            x + w // 2, y + h // 2 + Y, w, h, key, size, color, align, weight))

    def picture(box, key, files):
        x, y, w, h = box
        L.append("picture x=%d y=%d w=%d h=%d key=%s files=%s fit=stretch" % (x, y + Y, w, h, key, ",".join(files)))

    for page, _, _ in PAGES:
        items = placed(page)
        L.append("[tab %s]" % page)
        for i in items:       # pictures first: everything else is drawn over them
            if i["kind"] == "dyn":
                picture((i["x"], i["y"], i["w"], i["h"]), i["view"],
                        [picture_file(i["key"], o) for o in range(VIEW_COUNT[i["view"]])])
        for i in items:
            kind, key = i["kind"], i["key"]
            if kind == "knob":
                knob(key, i["x"], i["y"], i["size"], LOOKS[(i["style"], i["color"])])
            elif kind == "readout":
                readout(key, i["x"], i["y"], i["w"], i["h"], 22)
            elif kind == "play":
                L.append('button cx=%d cy=%d w=%d h=%d key=seed label="SEED"' % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
            elif kind == "toggle":
                L.append("toggle cx=%d cy=%d key=freeze look=led w=%d h=%d ns=0" % (
                    i["x"] + i["w"] // 2, i["y"] + i["h"] // 2 + Y, i["w"], i["h"]))
        for key, count in SEGMENTS.items():
            found = [i for i in items if i["key"] == key and i["kind"] == "segment"]
            if found:
                assert len(found) == count
                # skin_art.py moves each segment to its place and gives it its own size
                L.append("enum_h cx=%d cy=%d sw=%d sh=%d key=%s options=%s" % (
                    640, 400 + Y, found[0]["w"], found[0]["h"], key, ",".join("abcd"[:count])))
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
            knob(k + "speed", X + 10, 388, 112, LOOKS["speed"])
            knob(k + "amount", X + 146, 388, 112, LOOKS["amount"])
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
    json.dump({"name": "Droplets", "params": params()},
              open(os.path.join(ROOT, "params.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    placeholders()
    open(os.path.join(ROOT, "layout.conf"), "w").write(layout())
    print("%d params" % len(params()))
