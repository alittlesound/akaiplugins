#!/usr/bin/env python3
"""Replaces the toolkit's generic skin pictures with ones rendered from the approved mockups, and moves the
buttons and the destination drop-down to the mockups' positions. gen_vst.py runs it after building the skin
(vst.json "skin_post"):  python3 tools/skin_art.py <skin folder>
Coordinates are the plugin area's (1280 x 628)."""
import base64
import io
import json
import os
import re
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
INK, CARD, BG, LINE = "#23282B", "#F5F3EE", "#E6E3DC", "#CFCBC1"
TEAL, TEAL_TEXT, RED = "#12806F", "#0F6A5F", "#A8321F"
TABS = ["Main", "LfoA", "LfoB"]

MODELS = ["Modal", "Sympathetic Strings", "Inharmonic String", "FM Voice", "Quantized Chords", "String + Reverb"]
DESTS = ["None", "Frequency", "Structure", "Brightness", "Damping", "Position"]
WAVES = ["M2 10C6-1 12-1 16 10S26 21 30 10", "M2 10L9 2L23 18L30 10", "M2 18V2H16V18H30V2",
         "M2 18L16 2V18L30 2V18", "M2 14H8V4H14V16H20V8H26V12H30"]
ROW = 52          # drop-down row height
LIST_TOP = 148


def font_css():
    css = ""
    for weight in (400, 600, 700):
        data = open(os.path.join(HERE, "fonts", "titillium-web-latin-%d-normal.woff2" % weight), "rb").read()
        css += ("@font-face{font-family:'Titillium Web';font-weight:%d;src:url(data:font/woff2;base64,%s)}"
                % (weight, base64.b64encode(data).decode()))
    return css


class Renderer:
    def __init__(self, page):
        self.page = page
        self.css = font_css()

    def shot(self, html, w, h):
        self.page.set_viewport_size({"width": max(w, 1), "height": min(max(h, 1), 1200)})
        self.page.set_content("<!doctype html><meta charset=utf-8><style>%s html,body{margin:0;padding:0;"
                              "background:transparent;font-family:'Titillium Web',sans-serif}svg{display:block}"
                              "</style>%s" % (self.css, html))
        self.page.evaluate("document.fonts.ready")
        png = self.page.screenshot(omit_background=True, full_page=True)
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        assert im.width >= w and im.height >= h, (im.size, w, h)
        return im.crop((0, 0, w, h))

    # ---- page backgrounds: the mockup minus everything that moves ----
    def background(self, name):
        html = open(os.path.join(HERE, "mockup", name + ".html"), encoding="utf-8").read()
        self.page.set_viewport_size({"width": 1280, "height": 628})
        self.page.set_content(html.replace("<style>", "<style>" + self.css, 1))
        self.page.evaluate("""() => {
          const gone = s => document.querySelectorAll(s).forEach(e => e.remove());
          gone('svg.k'); gone('.opt'); gone('.val'); gone('button:not(.dd)');
          document.querySelectorAll('div').forEach(e => {
            const s = e.getAttribute('style') || '';
            if (s.includes('#D2691E') || s.includes('box-shadow')) e.remove(); });
          document.querySelectorAll('.t.cap').forEach(e => {
            if (['SPEED', 'RATIO', 'DIVISION'].includes(e.textContent.trim())) e.remove(); });
          document.querySelectorAll('button.dd').forEach(e => {
            const s = e.querySelectorAll('span'); s[0].textContent = ''; s[1].textContent = '\\u25BE'; });
        }""")
        self.page.evaluate("document.fonts.ready")
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    # ---- knobs ----
    def knob_strip(self, style, size, frames):
        cells = []
        for i in range(frames):
            v = i / (frames - 1)
            if style in ("atten", "center") and abs(v - 0.5) < 0.006:
                v = 0.5                       # the middle frames show a clean centre
            angle = -135 + 270 * v
            if style == "atten":
                arc = ""
                length = abs(v - 0.5) * 137.4
                if length > 0.3:
                    start = -90 if v >= 0.5 else -90 - abs(v - 0.5) * 270
                    arc = ('<circle cx="32" cy="32" r="29" fill="none" stroke="%s" stroke-width="5" '
                           'stroke-dasharray="%.2f 183" transform="rotate(%.2f 32 32)"/>' % (RED, length, start))
                svg = ('<svg width="%d" height="%d" viewBox="0 0 64 64">'
                       '<circle cx="32" cy="32" r="29" fill="none" stroke="%s" stroke-width="5" '
                       'stroke-dasharray="137 183" transform="rotate(135 32 32)"/>%s'
                       '<circle cx="32" cy="32" r="22" fill="#FFFFFF" stroke="%s" stroke-width="2.5"/>'
                       '<line x1="32" y1="27" x2="32" y2="13" stroke="%s" stroke-width="4" stroke-linecap="round" '
                       'transform="rotate(%.2f 32 32)"/></svg>' % (size, size, LINE, arc, INK, RED, angle))
            else:
                colour = RED if style == "amount" else TEAL
                if style == "center":
                    length = abs(v - 0.5) * 207.35
                    start = -90 if v >= 0.5 else -90 - abs(v - 0.5) * 270
                else:
                    length, start = v * 207.35, 135
                arc = ""
                if length > 0.3:
                    arc = ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="6" '
                           'stroke-dasharray="%.2f 277" transform="rotate(%.2f 48 48)"/>' % (colour, length, start))
                svg = ('<svg width="%d" height="%d" viewBox="0 0 96 96">'
                       '<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="6" '
                       'stroke-dasharray="207 277" transform="rotate(135 48 48)"/>%s'
                       '<circle cx="48" cy="48" r="35" fill="%s"/>'
                       '<line x1="48" y1="40" x2="48" y2="18" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" '
                       'transform="rotate(%.2f 48 48)"/></svg>' % (size, size, LINE, arc, INK, angle))
            cells.append(svg)
        # render in slices: very tall pages are not captured reliably
        strip = Image.new("RGBA", (size, size * frames))
        per = 1000 // size
        for at in range(0, frames, per):
            part = cells[at:at + per]
            strip.paste(self.shot("".join(part), size, size * len(part)), (0, size * at))
        return strip

    # ---- buttons ----
    def button(self, w, h, on, inner, extra=""):
        fill, ink = (INK, "#FFFFFF") if on else (CARD, INK)
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border-radius:8px;border:2px solid %s;'
                         'background:%s;color:%s;display:flex;align-items:center;justify-content:center;font-weight:700;'
                         'font-size:18px;white-space:nowrap;overflow:hidden;%s">%s</div>'
                         % (w, h, INK, fill, ink, extra, inner), w, h)

    def toggle(self, on):
        badge = ("background:%s;color:#FFFFFF" % RED) if on else ("background:%s;color:#4A5055" % BG)
        return self.shot('<div style="box-sizing:border-box;width:268px;height:52px;border-radius:8px;border:2px solid %s;'
                         'background:#FFFFFF;color:%s;display:flex;align-items:center;justify-content:space-between;'
                         'padding:0 16px;font-weight:700;font-size:18px"><span>PITCH FOLLOW</span><span style="%s;'
                         'border-radius:6px;padding:2px 0;width:62px;text-align:center">%s</span></div>'
                         % (RED, RED, badge, "ON" if on else "OFF"), 268, 52)

    def option(self, text, on, last):
        fill, ink = (INK, "#FFFFFF") if on else ("#FFFFFF", INK)
        border = "" if last else "border-bottom:1px solid %s;" % LINE
        return self.shot('<div style="box-sizing:border-box;width:268px;height:%dpx;background:%s;color:%s;%s'
                         'display:flex;align-items:center;padding:0 16px;font-size:19px;font-weight:600">%s</div>'
                         % (ROW, fill, ink, border, text), 268, ROW)

    def panel(self):
        h = ROW * len(DESTS) + 4
        return self.shot('<div style="box-sizing:border-box;width:272px;height:%dpx;border:2px solid %s;'
                         'border-radius:8px;background:#FFFFFF"></div>' % (h, INK), 272, h)


def knob_style(key):
    if key.startswith("att_"):
        return "atten"
    if key.endswith("_amount"):
        return "amount"
    if key == "fine":
        return "center"
    return "teal"


def segment_position(key, i):
    """Mockup position of option i of a segmented control -> (x, y)"""
    if key == "model":
        return 972, 114 + 58 * i
    if key == "voices":
        return 972 + 95 * i, 516
    m = re.match(r"lfo(\d)_(shape|mode)$", key)
    column = 32 + 316 * ((int(m.group(1)) - 1) % 4)
    if m.group(2) == "shape":
        return column + (0, 54, 109, 163, 218)[i], 164
    return column + 92 * i, 236


def main(skin):
    for root, _, files in os.walk(skin):
        if "TUI.json" in files:
            folder = root
            break
    else:
        raise SystemExit("no TUI.json under " + skin)
    keys = [p["key"] for p in json.load(open(os.path.join(HERE, "..", "params.json")))["params"]]
    keys += [k + "__open" for k in keys if k.endswith("_dest")]       # the wrapper's hidden drop-down flags

    tui = json.load(open(os.path.join(folder, "TUI.json")))
    defs = {e["key"]: e["value"] for e in tui["pageData"]["componentDefinitions"]["localComponentDefinitions"]}
    pages = [defs[t["componentName"]] for t in tui["pageData"]["tabs"]] if "tabs" in tui["pageData"] else \
        [v for k, v in defs.items() if "|" in k]

    def set_bounds(node, x=None, y=None, w=None, h=None):
        b = [int(n) for n in node["bounds"]["bounds"].split()]
        for n, value in enumerate((x, y, w, h)):
            if value is not None:
                b[n] = value
        node["bounds"]["bounds"] = "%d %d %d %d" % tuple(b)

    def components(definition, kind):
        return [c for c in definition["componentsData"] if c["componentData"]["type"] == kind]

    def save(image, name, size=None):
        path = os.path.join(folder, name)
        if size is None:
            size = Image.open(path).size
        assert image.size == size, (name, image.size, size)
        image.save(path, optimize=True)

    done, strips, counts = set(), {}, {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        r = Renderer(browser.new_page())

        for t, name in enumerate(TABS):
            save(r.background(name), "sh_bg_%d.png" % t)

        for page in pages:
            for c in page["componentsData"]:
                mapping = {m["key"]: int(m["value"].split()[-1]) for m in c["handle remapping"]["map"]}
                if "Data" not in mapping:
                    continue
                key = keys[mapping["Data"]]
                ctype = c["componentData"]["type"]
                definition = defs[ctype]
                label = c["componentData"]["name"]

                if ctype.startswith("shKnob"):
                    for knob in components(definition, "Knob"):
                        data = knob["componentData"]["data"]
                        image, frames = data["filmStrip"], Image.open(os.path.join(folder, data["filmStrip"]))
                        style = knob_style(key)
                        assert strips.setdefault(image, style) == style, "one knob picture, two styles: " + image
                        if image not in done:
                            done.add(image)
                            size = frames.width
                            save(r.knob_strip(style, size, frames.height // size), image)
                            counts["knob"] = counts.get("knob", 0) + 1

                elif ctype.startswith("shSeg_"):
                    i = int(ctype.rsplit("_", 1)[1])
                    x, y = segment_position(key, i)
                    set_bounds(c, x=x, y=y)
                    button = components(definition, "Button")[0]["componentData"]["data"]
                    for state, image in (("on", button["onImage"]), ("off", button["offImage"])):
                        w, h = Image.open(os.path.join(folder, image)).size
                        on = state == "on"
                        if key == "model":
                            pic = r.button(w, h, on, MODELS[i], "justify-content:flex-start;padding:0 14px;"
                                           "font-size:19px;font-weight:600;")
                        elif key == "voices":
                            pic = r.button(w, h, on, "124"[i], "font-size:19px;")
                        elif key.endswith("_shape"):
                            pic = r.button(w, h, on, '<svg width="32" height="20" viewBox="0 0 32 20" fill="none" '
                                           'stroke="currentColor" stroke-width="2.5"><path d="%s"/></svg>' % WAVES[i])
                        else:
                            pic = r.button(w, h, on, ("FREE", "SYNC", "AUDIO")[i])
                        save(pic, image)
                    counts["button"] = counts.get("button", 0) + 1

                elif ctype.startswith("shToggle"):
                    button = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, button["onImage"]), (False, button["offImage"])):
                        if image not in done:
                            done.add(image)
                            save(r.toggle(on), image)

                elif ctype.startswith("shPopField"):
                    for lab in components(definition, "Label"):
                        style = lab["componentData"]["data"]["textStyle"]
                        style["font"]["height"] = 22.0
                        style["font"]["style"] = "Bold"
                        style["justification"] = "left verticallyCentred"
                        set_bounds(lab, x=18, w=210)

                elif ctype.startswith("shPopPanel"):
                    panel_h = ROW * len(DESTS) + 4
                    column = int(c["bounds"]["bounds"].split()[0])
                    set_bounds(c, x=column - 2 if column >= 2 else column, y=LIST_TOP, w=272, h=panel_h)
                    img = components(definition, "Image")[0]
                    set_bounds(img, w=272, h=panel_h)
                    save(r.panel(), img["componentData"]["data"]["image"], size=(272, panel_h))

                elif ctype.startswith("shPopOpt"):
                    i = int(ctype.rsplit("_", 1)[1])
                    lfo = int(re.match(r"lfo(\d)_", key).group(1))
                    set_bounds(c, x=32 + 316 * ((lfo - 1) % 4), y=LIST_TOP + 2 + ROW * i, w=268, h=ROW)
                    node = components(definition, "Button")[0]
                    set_bounds(node, w=268, h=ROW)
                    data = node["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        if image not in done:
                            done.add(image)
                            save(r.option(DESTS[i], on, i == len(DESTS) - 1), image, size=(268, ROW))
                    counts["option"] = counts.get("option", 0) + 1
                else:
                    assert ctype.startswith("shReadout"), "unexpected control %s %s" % (ctype, label)
        browser.close()

    # the first Q-Link outline: the four main knobs, as drawn in the mockup (not their value text too)
    tui["pageData"]["tabs"][0]["qlinkBoundsData"][0] = "240 28 124 572"

    # every control of the layout was found
    assert counts == {"knob": 7, "button": 6 + 3 + 8 * 8, "option": 8 * 6}, counts
    json.dump(tui, open(os.path.join(folder, "TUI.json"), "w"), indent=1)
    print("skin_art: replaced artwork", counts)


if __name__ == "__main__":
    main(sys.argv[1])
