"""Draws the skin's pages from TUI.json the way the MPC composes them, with the values and value text coming from
the engine. Used to check positions, visibility rules and which parameter each control is bound to.
   python3 preview.py <out dir>"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

import engine as E

SKIN = os.path.join(E.ROOT, "build", "skin", "alittlesound - VST - Mist", "Plugin Skins")
keys = [p for p in json.load(open(os.path.join(E.ROOT, "params.json")))["params"]]
tui = json.load(open(os.path.join(SKIN, "TUI.json")))["pageData"]
defs = {e["key"]: e["value"] for e in tui["componentDefinitions"]["localComponentDefinitions"]}
dest_keys = [p["key"] for p in keys if p["key"].endswith("_dest")]


def font(style, height):
    weight = {"Bold": "Bold", "SemiBold": "SemiBold"}.get(style, "Regular")
    path = os.path.join(E.ROOT, "build", "fonts", weight + ".ttf")
    if not os.path.exists(path):
        from fontTools.ttLib import TTFont
        os.makedirs(os.path.dirname(path), exist_ok=True)
        num = {"Bold": 700, "SemiBold": 600, "Regular": 400}[weight]
        f = TTFont(os.path.join(E.ROOT, "tools", "fonts", "titillium-web-latin-%d-normal.woff2" % num))
        f.flavor = None
        f.save(path)
    return ImageFont.truetype(path, int(round(height * 0.82)))


class State:
    def __init__(self, engine, opened=()):
        self.h = engine
        self.open = set(opened)

    def index_value(self, i):
        """-> (normalised 0..1, option index or None, text)"""
        if i >= len(keys):
            on = dest_keys[i - len(keys)] in self.open
            return float(on), int(on), ""
        p = keys[i]
        v = self.h.get(p["key"])
        if "options" in p:
            o = p["options"].index(v)
            return o / max(1, len(p["options"]) - 1), o, v
        if p.get("display") == "string":
            return 0.0, None, v
        text = self.h.get(p["key"] + "_display") or v
        return (float(v) - p["min"]) / (p["max"] - p["min"]), None, text


def draw_page(t, state):
    page = Image.new("RGBA", (1280, 628))
    d = ImageDraw.Draw(page)
    comps = defs[tui["tabs"][t]["componentName"]]["componentsData"]
    for c in comps:
        x, y, w, h = (int(n) for n in c["bounds"]["bounds"].split())
        mapping = {m["key"]: int(m["value"].split()[-1]) for m in c["handle remapping"]["map"]}
        hidden = False
        for rule in c["bounds"]["additionalInvalidatingHandles"]:
            if rule.startswith("IndexedEnabling/"):
                _, want, count, param = rule.split("/")
                idx = int(param.split()[-1])
                option = state.index_value(idx)[1]
                hidden |= option != int(want)
        if hidden:
            continue
        kind = c["componentData"]["type"]
        if kind == "Image":
            subs = [(c, (0, 0))]
        else:
            subs = [(s, tuple(int(n) for n in s["bounds"]["bounds"].split()[:2])) for s in defs[kind]["componentsData"]]
        for s, (sx, sy) in subs:
            data, st = s["componentData"]["data"], s["componentData"]["type"]
            sw, sh = (int(n) for n in s["bounds"]["bounds"].split()[2:])
            ox, oy = (x + sx, y + sy) if kind != "Image" else (x, y)
            if st == "Image":
                page.alpha_composite(Image.open(os.path.join(SKIN, data["image"])).convert("RGBA"), (ox, oy))
            elif st == "Knob":
                strip = Image.open(os.path.join(SKIN, data["filmStrip"]))
                n = strip.height // strip.width
                frame = int(round(state.index_value(mapping[data["handleName"]])[0] * data["numFrames"]))
                cell = strip.crop((0, frame * strip.width, strip.width, (min(frame, n - 1) + 1) * strip.width))
                page.alpha_composite(cell, (ox, oy))
            elif st == "Button":
                _, option, _ = state.index_value(mapping[data["handleName"]])
                on = option == data["buttonId"]
                img = data["onImage"] if on else data["offImage"]
                page.alpha_composite(Image.open(os.path.join(SKIN, img)).convert("RGBA"), (ox, oy))
            elif st == "Label":
                ts = data["textStyle"]
                _, _, text = state.index_value(mapping[data["handleName"]])
                f = font(ts["font"]["style"], ts["font"]["height"])
                colour = "#" + ts["colour"][2:]
                cy = oy + sh / 2
                if ts["justification"].startswith("left"):
                    d.text((ox, cy), text, font=f, fill=colour, anchor="lm")
                else:
                    d.text((ox + sw / 2, cy), text, font=f, fill=colour, anchor="mm")
    return page.convert("RGB")


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    h = E.Mist(position=30, size=62, density=74, texture=55, drywet=65, spread=40, feedback=28, reverb=35,
               att_size=44, att_texture=-32,
               lfo1_dest=1, lfo1_amount=60, lfo1_speed=30,
               lfo2_dest=11, lfo2_shape=2, lfo2_mode=1, lfo2_speed=87.5,
               lfo3_dest=5, lfo3_shape=1, lfo3_mode=2, lfo3_follow=1, lfo3_amount=35,
               lfo4_dest=10, lfo4_shape=2, lfo4_mode=1, lfo4_speed=19,
               lfo9_dest=9, lfo9_speed=22, lfo9_amount=40, lfo10_dest=6, lfo10_shape=3, lfo10_mode=1, lfo10_speed=31,
               lfo11_dest=3, lfo11_shape=4, lfo11_mode=1, lfo12_mode=2)
    draw_page(0, State(h)).save(os.path.join(out, "main.png"))
    h.set(mode=3, freeze=1, input=-6, root=45, pitch=75)
    draw_page(1, State(h)).save(os.path.join(out, "main_spectral.png"))
    for m in (1, 2):
        h.set(mode=m)
        draw_page(0, State(h)).save(os.path.join(out, "main_mode%d.png" % m))
    draw_page(2, State(h)).save(os.path.join(out, "lfo1.png"))
    draw_page(4, State(h)).save(os.path.join(out, "lfo3.png"))
    draw_page(4, State(h, ["lfo11_dest"])).save(os.path.join(out, "lfo3_open.png"))
    print("wrote", out)
