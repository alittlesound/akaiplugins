#!/usr/bin/env python3
"""Replaces the toolkit's generic skin pictures with ones rendered from the approved mockups
(tools/gen_mockups.py), and moves the buttons and the destination drop-down to the mockups' positions.
gen_vst.py runs it after building the skin (vst.json "skin_post"):  python3 tools/skin_art.py <skin folder>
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
sys.path.insert(0, HERE)
import gen_mockups as M      # noqa: E402

INK, CARD, BG, LINE = "#23282B", "#F5F3EE", "#E6E3DC", "#CFCBC1"
TEAL, RED = "#12806F", "#A8321F"

WAVES = [path for _, path in M.SHAPES]
DESTS = M.DESTS
MODES = ["Granular", "Stretch", "Looping Delay", "Spectral"]
QUALITIES = ["Stereo 1 s", "Mono 2 s", "Stereo lo-fi 4 s", "Mono lo-fi 8 s"]
# What the first five knobs do in each mode (the words under their names).
HINTED = ["POSITION", "SIZE", "PITCH", "DENSITY", "TEXTURE"]
HINTS = [
    ["grain start", "grain length", "transpose", "steady \u25C2 off \u25B8 random", "shape, then smear"],
    ["play position", "window length", "transpose", "smear", "low-pass \u25C2 open \u25B8 high-pass"],
    ["delay time", "loop length", "transpose", "smear", "low-pass \u25C2 open \u25B8 high-pass"],
    ["stored slice", "frequency warp", "transpose", "refresh, then blur", "quantize \u25C2 off \u25B8 warp"],
]
GATE_NOTES = {"Freeze": "on while the wave is high", "Trigger": "fires each time the wave rises"}
ROW, COL = 52, 134          # drop-down option size: two columns of six
LIST_TOP = 148
PANEL = (2 * COL + 4, 6 * ROW + 4)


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
    def page_picture(self, html, hints=None, note=None):
        """html: a page from gen_mockups. hints: texts for the five mode-dependent descriptions (else blank).
        note: (column, text), a gate explanation under that LFO's mode buttons."""
        if note:       # inside the page's frame, so it gets the page's font
            assert M.TAIL.startswith("</div>") and html.endswith(M.TAIL)
            html = html[:-len(M.TAIL)] + M.text(32 + 316 * note[0], 366, note[1], 15, 600, 268, "#4A5055") + M.TAIL
        html = re.sub(r"<script[^>]*>.*?</script>|<link[^>]*>", "", html, flags=re.S)
        self.page.set_viewport_size({"width": 1280, "height": 628})
        self.page.set_content(html.replace("<style>", "<style>" + self.css, 1))
        self.page.evaluate("""([names, hints]) => {
          const gone = s => document.querySelectorAll(s).forEach(e => e.remove());
          gone('svg.k'); gone('.val'); gone('button:not(.dd)');
          document.querySelectorAll('div').forEach(e => {
            if ((e.getAttribute('style') || '').includes('#D2691E')) e.remove(); });
          const dynamic = [...document.querySelectorAll('.hint')];
          if (names) {
            if (dynamic.length < 5) throw new Error('hints not found');
            // the first five cells are drawn in the order Position, Size, Pitch, Density, Texture
            names.forEach((n, i) => { dynamic[i].textContent = hints ? hints[i] : ''; });
          }
          document.querySelectorAll('button.dd').forEach(e => {
            const s = e.querySelectorAll('span'); s[0].textContent = ''; s[1].textContent = '\\u25BE'; });
        }""", [HINTED if hints is not False else None, hints or None])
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
                if style == "plain":
                    length, start = 0, 135
                elif style == "center":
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
        return self.box(w, h, INK, fill, ink, inner, extra)

    def box(self, w, h, border, fill, ink, inner, extra=""):
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border-radius:8px;border:2px solid %s;'
                         'background:%s;color:%s;display:flex;align-items:center;justify-content:center;font-weight:700;'
                         'font-size:18px;white-space:nowrap;overflow:hidden;%s">%s</div>'
                         % (w, h, border, fill, ink, extra, inner), w, h)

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
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;background:%s;color:%s;%s'
                         'display:flex;align-items:center;padding:0 14px;font-size:19px;font-weight:600;'
                         'white-space:nowrap">%s</div>' % (COL, ROW, fill, ink, border, text), COL, ROW)

    def panel(self):
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border:2px solid %s;'
                         'border-radius:8px;background:#FFFFFF"></div>' % (PANEL + (INK,)), *PANEL)


def knob_style(key):
    if key.startswith("att_"):
        return "atten"
    if key.endswith("_amount"):
        return "amount"
    if key == "root":
        return "plain"
    return "teal"


def column_x(lfo):
    return 32 + 316 * ((lfo - 1) % 4)


def segment_position(key, i):
    """Mockup position of option i of a segmented control -> (x, y)"""
    if key == "mode":
        return 32 + 204 * i, 456
    if key == "quality":
        return 32 + 204 * i, 542
    m = re.match(r"lfo(\d+)_(shape|mode)$", key)
    x = column_x(int(m.group(1)))
    if m.group(2) == "shape":
        return x + (0, 54, 109, 163, 218)[i], 164
    return x + 92 * i, 236


def lfo_page(first):
    html = M.HEAD % "LFO"
    for c in range(4):
        html += M.lfo(c, first + c, "None", 0, 0, False, 0.5, "SPEED", "", 0.5)
    return html + M.TAIL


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
    pages = [defs[t["componentName"]] for t in tui["pageData"]["tabs"]]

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

    def count(kind):
        counts[kind] = counts.get(kind, 0) + 1

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        r = Renderer(browser.new_page())

        # page backgrounds (the main page has a second tab entry for its second Q-Link bank: same picture)
        main_html = M.main_page()
        lfo_html = {name: lfo_page(first) for name, first in (("LFO 1-4", 1), ("LFO 5-8", 5), ("LFO 9-12", 9))}
        modes = {}          # (parameter key, option) -> picture of the whole page in that state
        for tab in tui["pageData"]["tabs"]:
            name = tab["componentName"].split("|")[0]
            for c in defs[tab["componentName"]]["componentsData"]:
                kind = c["componentData"]["type"]
                if kind != "Image":
                    continue
                data = c["componentData"]["data"]
                image, label = data["image"], c["componentData"]["name"]
                if label == "Background":
                    if image not in done:
                        done.add(image)
                        save(r.page_picture(main_html) if name == "Main"
                             else r.page_picture(lfo_html[name], hints=False), image)
                        count("background")
                elif label == "Mode":
                    if image in done:
                        continue
                    done.add(image)
                    handle = c["bounds"]["additionalInvalidatingHandles"][0]
                    option, _, index = re.match(r"IndexedEnabling/(\d+)/(\d+)/Parameter (\d+)", handle).groups()
                    key, option = keys[int(index)], int(option)
                    if (key, option) not in modes:
                        if key == "mode":
                            modes[key, option] = r.page_picture(main_html, hints=HINTS[option])
                        else:
                            n = int(re.match(r"lfo(\d+)_dest$", key).group(1))
                            modes[key, option] = r.page_picture(lfo_html[name], hints=False,
                                                                note=((n - 1) % 4, GATE_NOTES[DESTS[option]]))
                    x, y, w, h = (int(v) for v in c["bounds"]["bounds"].split())
                    save(modes[key, option].crop((x, y, x + w, y + h)), image)
                    count("mode")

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
                            count("knob")

                elif ctype.startswith("shSeg_"):
                    i = int(ctype.rsplit("_", 1)[1])
                    x, y = segment_position(key, i)
                    set_bounds(c, x=x, y=y)
                    button = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, button["onImage"]), (False, button["offImage"])):
                        w, h = Image.open(os.path.join(folder, image)).size
                        if key == "mode":
                            pic = r.button(w, h, on, MODES[i])
                        elif key == "quality":
                            pic = r.button(w, h, on, QUALITIES[i])
                        elif key.endswith("_shape"):
                            pic = r.button(w, h, on, '<svg width="32" height="20" viewBox="0 0 32 20" fill="none" '
                                           'stroke="currentColor" stroke-width="2.5"><path d="%s"/></svg>' % WAVES[i])
                        else:
                            pic = r.button(w, h, on, ("FREE", "SYNC", "AUDIO")[i])
                        save(pic, image)
                    count("segment")

                elif ctype.startswith("shToggle"):
                    button = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, button["onImage"]), (False, button["offImage"])):
                        if image not in done:
                            done.add(image)
                            if key == "freeze":
                                pic = r.box(130, 140, RED, RED if on else "#FFFFFF", "#FFFFFF" if on else RED,
                                            "FREEZE", "font-size:22px;letter-spacing:2px;")
                            else:
                                pic = r.toggle(on)
                            save(pic, image)
                            count("toggle picture")

                elif ctype.startswith("shTrig"):
                    button = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, button["onImage"]), (False, button["offImage"])):
                        save(r.box(100, 140, INK, INK if on else "#FFFFFF", "#FFFFFF" if on else INK, "TRIG",
                                   "font-size:22px;letter-spacing:2px;"), image)
                    count("trigger")

                elif ctype.startswith("shPopField"):
                    for lab in components(definition, "Label"):
                        style = lab["componentData"]["data"]["textStyle"]
                        style["font"]["height"] = 22.0
                        style["font"]["style"] = "Bold"
                        style["justification"] = "left verticallyCentred"
                        set_bounds(lab, x=18, w=210)

                elif ctype.startswith("shPopPanel"):
                    lfo = int(re.match(r"lfo(\d+)_", key).group(1))
                    set_bounds(c, x=column_x(lfo) - 2, y=LIST_TOP, w=PANEL[0], h=PANEL[1])
                    img = components(definition, "Image")[0]
                    set_bounds(img, w=PANEL[0], h=PANEL[1])
                    save(r.panel(), img["componentData"]["data"]["image"], size=PANEL)

                elif ctype.startswith("shPopOpt"):
                    i = int(ctype.rsplit("_", 1)[1])
                    lfo = int(re.match(r"lfo(\d+)_", key).group(1))
                    col, row = divmod(i, 6)
                    set_bounds(c, x=column_x(lfo) + COL * col, y=LIST_TOP + 2 + ROW * row, w=COL, h=ROW)
                    node = components(definition, "Button")[0]
                    set_bounds(node, w=COL, h=ROW)
                    data = node["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        if image not in done:
                            done.add(image)
                            save(r.option(DESTS[i], on, row == 5), image, size=(COL, ROW))
                    count("option")
                else:
                    assert ctype.startswith("shReadout"), "unexpected control %s %s" % (ctype, label)
        browser.close()

    # Q-Link outlines around the cells the knobs are in (as drawn in the mockup)
    outlines = {"Main|Main": ["12 12 500 204", "512 12 500 204", "12 216 500 204", "512 216 500 204"],
                "Main|Main 2": ["1012 12 250 408"]}
    for tab in tui["pageData"]["tabs"]:
        if tab["componentName"] in outlines:
            assert len(tab["qlinkBoundsData"]) == len(outlines[tab["componentName"]])
            tab["qlinkBoundsData"] = outlines.pop(tab["componentName"])
    assert not outlines, outlines

    # every control of the layout was found (the main page appears once per Q-Link bank)
    expected = {"background": counts.get("background"), "mode": 4 + 12 * 2, "knob": 6, "trigger": 2,
                "toggle picture": 4, "segment": 2 * 8 + 12 * 8, "option": 12 * 12}
    assert counts == expected, (counts, expected)
    json.dump(tui, open(os.path.join(folder, "TUI.json"), "w"), indent=1)
    print("skin_art: replaced artwork", counts)


if __name__ == "__main__":
    main(sys.argv[1])
