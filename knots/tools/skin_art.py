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
import gen_params as P       # noqa: E402

INK, CARD, BG, LINE = "#23282B", "#F5F3EE", "#E6E3DC", "#CFCBC1"
PINK = M.PINK
KNOB_COLOURS = {"ink": INK, "pink": M.PINK, "blue": M.TEAL}

WAVES = [path for _, path in M.M.SHAPES]
DESTS = M.DESTS
ROW, COL = 52, 268          # drop-down option size: one column
LIST_TOP = 148
PANEL = (COL + 4, len(DESTS) * ROW + 4)
CELL = (153, 93)            # one model in the full-screen list


def cell_place(i):
    return 13 + 157 * (i % 8), 44 + 97 * (i // 8)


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
                              ".k{position:static !important}</style>%s" % (self.css, html))
        self.page.evaluate("document.fonts.ready")
        png = self.page.screenshot(omit_background=True, full_page=True)
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        assert im.width >= w and im.height >= h, (im.size, w, h)
        return im.crop((0, 0, w, h))

    # ---- page backgrounds: the mockup minus everything that moves ----
    def full_page(self, html):
        """A page from gen_mockups exactly as drawn."""
        html = re.sub(r"<script[^>]*>.*?</script>|<link[^>]*>", "", html, flags=re.S)
        self.page.set_viewport_size({"width": 1280, "height": 628})
        self.page.set_content(html.replace("<style>", "<style>" + self.css, 1))
        self.page.evaluate("document.fonts.ready")
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    def page_picture(self, html, note=None):
        """html: a page from gen_mockups. note: (column, text), an explanation under that LFO's mode buttons.
        The model-dependent descriptions are left blank: the plugin writes them."""
        if note:       # inside the page's frame, so it gets the page's font
            assert M.M.TAIL.startswith("</div>") and html.endswith(M.M.TAIL)
            html = html[:-len(M.M.TAIL)] + M.text(32 + 316 * note[0], 366, note[1], 15, 600, 268, "#4A5055") + M.M.TAIL
        html = re.sub(r"<script[^>]*>.*?</script>|<link[^>]*>", "", html, flags=re.S)
        self.page.set_viewport_size({"width": 1280, "height": 628})
        self.page.set_content(html.replace("<style>", "<style>" + self.css, 1))
        self.page.evaluate("""() => {
          const gone = s => document.querySelectorAll(s).forEach(e => e.remove());
          gone('svg.k'); gone('.val'); gone('button:not(.dd)');
          document.querySelectorAll('div').forEach(e => {
            if ((e.getAttribute('style') || '').includes('#D2691E')) e.remove(); });
          document.querySelectorAll('.hint').forEach(e => { e.textContent = ''; });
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
            if style in ("atten", "atten_blue", "centre") and abs(v - 0.5) < 0.006:
                v = 0.5                       # the middle frames show a clean centre
            if style in ("atten", "atten_blue"):
                M.M.RED = M.TEAL if style == "atten_blue" else PINK
                svg = M.M.knob(0, 0, size, v, "atten")
                M.M.RED = PINK
            elif style == "centre":
                svg = M.knob(0, 0, size, v, INK, "centre")
            elif style in KNOB_COLOURS:
                svg = M.knob(0, 0, size, v, KNOB_COLOURS[style])
            else:                             # the LFO pages' speed and amount knobs
                svg = M.M.knob(0, 0, size, v, "amount" if style == "amount" else "teal")
            cells.append(svg.strip())
        # render in slices: very tall pages are not captured reliably
        strip = Image.new("RGBA", (size, size * frames))
        per = 1000 // size
        for at in range(0, frames, per):
            part = cells[at:at + per]
            strip.paste(self.shot("".join(part), size, size * len(part)), (0, size * at))
        return strip

    # ---- buttons ----
    def box(self, w, h, border, fill, ink, inner, extra=""):
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border-radius:8px;border:2px solid %s;'
                         'background:%s;color:%s;display:flex;align-items:center;justify-content:center;font-weight:700;'
                         'font-size:18px;white-space:nowrap;overflow:hidden;%s">%s</div>'
                         % (w, h, border, fill, ink, extra, inner), w, h)

    def button(self, w, h, on, inner, off_fill=CARD, extra=""):
        fill, ink = (INK, "#FFFFFF") if on else (off_fill, INK)
        return self.box(w, h, INK, fill, ink, inner, extra)

    def play(self, w, h, on):
        return self.box(w, h, INK, INK if on else "#FFFFFF", "#FFFFFF" if on else INK, "PLAY",
                        "font-size:30px;letter-spacing:3px;border-radius:85px;")

    def hold(self, w, h, on):
        return self.box(w, h, PINK, PINK if on else "#FFFFFF", "#FFFFFF" if on else PINK, "HOLD",
                        "font-size:28px;letter-spacing:3px;")

    def follow(self, on):
        badge = ("background:%s;color:#FFFFFF" % PINK) if on else ("background:%s;color:#4A5055" % BG)
        return self.shot('<div style="box-sizing:border-box;width:268px;height:52px;border-radius:8px;border:2px solid %s;'
                         'background:#FFFFFF;color:%s;display:flex;align-items:center;justify-content:space-between;'
                         'padding:0 16px;font-weight:700;font-size:18px"><span>PITCH FOLLOW</span><span style="%s;'
                         'border-radius:6px;padding:2px 0;width:62px;text-align:center">%s</span></div>'
                         % (PINK, PINK, badge, "ON" if on else "OFF"), 268, 52)

    def option(self, text, on, last):
        fill, ink = (INK, "#FFFFFF") if on else ("#FFFFFF", INK)
        border = "" if last else "border-bottom:1px solid %s;" % LINE
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;background:%s;color:%s;%s'
                         'display:flex;align-items:center;padding:0 16px;font-size:21px;font-weight:600;'
                         'white-space:nowrap">%s</div>' % (COL, ROW, fill, ink, border, text), COL, ROW)

    def panel(self):
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border:2px solid %s;'
                         'border-radius:8px;background:#FFFFFF"></div>' % (PANEL + (INK,)), *PANEL)


SEGMENT_TYPE = {"voices": 26, "range": 19}


def column_x(lfo):
    return 32 + 316 * ((lfo - 1) % 4)


def lfo_page(first):
    html = M.M.HEAD % "LFO"
    for c in range(4):
        html += M.M.lfo(c, first + c, "None", 0, 0, False, 0.5, "SPEED", "", 0.5)
    return html + M.M.TAIL


def main(skin):
    for root, _, files in os.walk(skin):
        if "TUI.json" in files:
            folder = root
            break
    else:
        raise SystemExit("no TUI.json under " + skin)
    keys = [p["key"] for p in json.load(open(os.path.join(HERE, "..", "params.json")))["params"]]
    keys += [k + "__open" for k in keys if k == "model" or k.endswith("_dest")]   # the wrapper's hidden list flags

    tui = json.load(open(os.path.join(folder, "TUI.json")))
    defs = {e["key"]: e["value"] for e in tui["pageData"]["componentDefinitions"]["localComponentDefinitions"]}

    def set_bounds(node, x=None, y=None, w=None, h=None):
        b = [int(n) for n in node["bounds"]["bounds"].split()]
        for n, value in enumerate((x, y, w, h)):
            if value is not None:
                b[n] = value
        node["bounds"]["bounds"] = "%d %d %d %d" % tuple(b)

    def components(definition, kind):
        return [c for c in definition["componentsData"] if c["componentData"]["type"] == kind]

    # what each picture file was drawn as: a file shared by two different drawings would be a mistake
    written, counts = {}, {}

    def save(name, what, draw, size=None):
        if name in written:
            assert written[name] == what, ("one picture, two drawings", name, written[name], what)
            return
        written[name] = what
        path = os.path.join(folder, name)
        if size is None:
            size = Image.open(path).size
        image = draw()
        assert image.size == size, (name, image.size, size)
        image.save(path, optimize=True)

    def count(kind):
        counts[kind] = counts.get(kind, 0) + 1

    draw_page = {name: draw for name, draw, _ in P.PAGES}
    control_html = {name: draw() for name, draw, _ in P.PAGES}
    placed = {name: list(M.PLACED[name]) for name, _, _ in P.PAGES}
    lfo_html = {"LFO %d-%d" % (f, f + 3): lfo_page(f) for f in P.LFO_FIRST}

    def drawn_with(name, key, option):
        """A control page with one of its settings changed."""
        before = M.STATE[key]
        M.STATE[key] = option
        html = draw_page[name]()
        M.STATE[key] = before
        return html

    def spot(page, key, option=None):
        found = [i for i in placed[page] if i["key"] == key and i["kind"] not in ("hint", "readout", "display", "picture")
                 and (option is None or i.get("option") == option)]
        assert len(found) == 1, (page, key, option, found)
        return found[0]

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        r = Renderer(browser.new_page())

        # the full-screen list of models, with no cell and with every cell marked as chosen
        M.PLACED.setdefault("list", [])
        list_off = r.full_page(M.model_page(None))
        list_on = r.full_page(M.model_page("all"))

        # page backgrounds, and the pieces of them that change with a setting
        pictures = {}          # what -> picture of a whole page in that state
        for tab in tui["pageData"]["tabs"]:
            name = tab["componentName"].split("|")[0]
            control = name in control_html
            for c in defs[tab["componentName"]]["componentsData"]:
                if c["componentData"]["type"] != "Image":
                    continue
                image, label = c["componentData"]["data"]["image"], c["componentData"]["name"]
                if label == "Background":
                    save(image, ("background", name),
                         lambda: r.page_picture(control_html[name] if control else lfo_html[name]))
                    count("background")
                elif label == "Mode":
                    handle = c["bounds"]["additionalInvalidatingHandles"][0]
                    option, _, index = re.match(r"IndexedEnabling/(\d+)/(\d+)/Parameter (\d+)", handle).groups()
                    key, option = keys[int(index)], int(option)
                    if name in control_html:
                        what = ("setting", name, key, option)
                        if what not in pictures:
                            pictures[what] = r.page_picture(drawn_with(name, key, option))
                        # exactly the box the mockup draws it in: Attack and Decay meet without overlapping
                        shown = [i for i in placed[name] if i["kind"] in ("display", "picture")
                                 and P.PICTURE_KEY.get((name, i["key"]), i["key"]) == key]
                        assert len(shown) == 1, (name, key, shown)
                        set_bounds(c, x=shown[0]["x"], y=shown[0]["y"], w=shown[0]["w"], h=shown[0]["h"])
                    else:
                        n = int(re.match(r"lfo(\d+)_dest$", key).group(1))
                        what = ("note", name, (n - 1) % 4, option)
                        if what not in pictures:
                            pictures[what] = r.page_picture(lfo_html[name],
                                                            note=((n - 1) % 4, P.NOTES[DESTS[option]]))
                    x, y, w, h = (int(v) for v in c["bounds"]["bounds"].split())
                    save(image, what + (x, y, w, h), lambda: pictures[what].crop((x, y, x + w, y + h)), size=(w, h))
                    count("mode")

        for tab in tui["pageData"]["tabs"]:
            name = tab["componentName"].split("|")[0]
            for c in defs[tab["componentName"]]["componentsData"]:
                mapping = {m["key"]: int(m["value"].split()[-1]) for m in c["handle remapping"]["map"]}
                if "Data" not in mapping:
                    continue
                key = keys[mapping["Data"]]
                ctype = c["componentData"]["type"]
                definition = defs[ctype]

                if ctype.startswith("shKnob"):
                    for knob in components(definition, "Knob"):
                        data = knob["componentData"]["data"]
                        image = data["filmStrip"]
                        frames = Image.open(os.path.join(folder, image)) if image not in written else None
                        if name in control_html:
                            style = spot(name, key)["style"]
                        else:
                            style = "amount" if key.endswith("_amount") else "speed"
                        size = Image.open(os.path.join(folder, image)).width
                        n = Image.open(os.path.join(folder, image)).height // size
                        del frames
                        if image not in written:
                            save(image, ("knob", style, size), lambda: r.knob_strip(style, size, n))
                            count("knob")
                        else:
                            assert written[image] == ("knob", style, size), (image, written[image], style, size)

                elif ctype.startswith("shSeg_"):
                    i = int(ctype.rsplit("_", 1)[1])
                    node = components(definition, "Button")[0]
                    data = node["componentData"]["data"]
                    if name in control_html:
                        s = spot(name, key, i)
                        x, y, w, h = s["x"], s["y"], s["w"], s["h"]
                        set_bounds(c, x=x, y=y, w=w, h=h)
                        set_bounds(node, w=w, h=h)
                        label = s["label"]
                        draw = [lambda on=on: r.button(w, h, on, label, "#FFFFFF",
                                                       "font-size:%dpx;" % SEGMENT_TYPE.get(key, 21))
                                for on in (True, False)]
                    else:
                        m = re.match(r"lfo(\d+)_(shape|mode)$", key)
                        x = column_x(int(m.group(1)))
                        shape = m.group(2) == "shape"
                        x, y = (x + (0, 54, 109, 163, 218)[i], 164) if shape else (x + 92 * i, 236)
                        set_bounds(c, x=x, y=y)
                        w, h = Image.open(os.path.join(folder, data["offImage"])).size if data["offImage"] not in written \
                            else ((50, 52) if shape else (84, 52))
                        label = ('<svg width="32" height="20" viewBox="0 0 32 20" fill="none" stroke="currentColor" '
                                 'stroke-width="2.5"><path d="%s"/></svg>' % WAVES[i]) if shape \
                            else ("FREE", "SYNC", "AUDIO")[i]
                        draw = [lambda on=on: r.button(w, h, on, label) for on in (True, False)]
                    for on, image, d in ((True, data["onImage"], draw[0]), (False, data["offImage"], draw[1])):
                        save(image, ("segment", label, w, h, on), d, size=(w, h))
                    count("segment")

                elif ctype.startswith("shToggle"):
                    data = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        if key == "hold":
                            s = spot(name, key)
                            set_bounds(c, x=s["x"], y=s["y"])
                            save(image, ("hold", on), lambda: r.hold(s["w"], s["h"], on))
                        else:
                            save(image, ("follow", on), lambda: r.follow(on))
                    count("toggle")

                elif ctype.startswith("shTrig"):
                    data = components(definition, "Button")[0]["componentData"]["data"]
                    s = spot(name, key)
                    set_bounds(c, x=s["x"], y=s["y"])
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        save(image, ("play", on), lambda: r.play(s["w"], s["h"], on))
                    count("play")

                elif ctype.startswith("shPopField") and key.split("__")[0] == "model":
                    # the segment display itself is the button: its text label is made invisible
                    for lab in components(definition, "Label"):
                        lab["componentData"]["data"]["textStyle"]["colour"] = "00000000"
                        set_bounds(lab, y=-400, h=20)       # and outside its box, where nothing is drawn
                    count("model_field")

                elif ctype.startswith("shPopPanel") and key.split("__")[0] == "model":
                    set_bounds(c, x=0, y=0, w=1280, h=628)
                    img = components(definition, "Image")[0]
                    set_bounds(img, w=1280, h=628)
                    save(img["componentData"]["data"]["image"], ("model_panel",), lambda: list_off, size=(1280, 628))
                    count("model_panel")

                elif ctype.startswith("shPopOpt") and key.split("__")[0] == "model":
                    i = int(ctype.rsplit("_", 1)[1])
                    x, y = cell_place(i)
                    set_bounds(c, x=x, y=y, w=CELL[0], h=CELL[1])
                    node = components(definition, "Button")[0]
                    set_bounds(node, w=CELL[0], h=CELL[1])
                    data = node["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        whole = list_on if on else list_off
                        save(image, ("model_cell", i, on),
                             lambda: whole.crop((x, y, x + CELL[0], y + CELL[1])), size=CELL)
                    count("model_option")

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
                    save(img["componentData"]["data"]["image"], ("panel",), r.panel, size=PANEL)

                elif ctype.startswith("shPopOpt"):
                    i = int(ctype.rsplit("_", 1)[1])
                    lfo = int(re.match(r"lfo(\d+)_", key).group(1))
                    set_bounds(c, x=column_x(lfo), y=LIST_TOP + 2 + ROW * i, w=COL, h=ROW)
                    node = components(definition, "Button")[0]
                    set_bounds(node, w=COL, h=ROW)
                    data = node["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        save(image, ("option", i, on),
                             lambda: r.option(DESTS[i], on, i == len(DESTS) - 1), size=(COL, ROW))
                    count("option")
                else:
                    assert ctype.startswith("shReadout"), "unexpected control %s %s" % (ctype, key)
        browser.close()

    # MPC cuts each knob picture strip into frames of (height // numFrames) pixels: that must be the knob's size
    for definition in defs.values():
        for c in components(definition, "Knob"):
            data = c["componentData"]["data"]
            w, h = Image.open(os.path.join(folder, data["filmStrip"])).size
            assert h // data["numFrames"] == w, ("MPC would draw this knob split", data["filmStrip"], w, h)

    # Q-Link outlines around the knobs each column moves (as drawn in the mockup)
    outlines = {"%s|%s" % (name, name): boxes for name, _, boxes in P.PAGES}
    for tab in tui["pageData"]["tabs"]:
        if tab["componentName"] in outlines:
            assert len(tab["qlinkBoundsData"]) == len(outlines[tab["componentName"]]), tab["qlinkBoundsData"]
            tab["qlinkBoundsData"] = outlines.pop(tab["componentName"])
    assert not outlines, outlines

    # every control of the layout was found
    pictured = sum(P.option_count(P.PICTURE_KEY.get((name, i["key"]), i["key"]))
                   for name in placed for i in placed[name] if i["kind"] in ("display", "picture"))
    expected = {"background": 5, "mode": pictured + P.LFOS * len(P.NOTES), "knob": counts.get("knob"),
                "segment": 3 * 4 + 6 + 5 + P.LFOS * 8, "toggle": 3 + P.LFOS, "play": 3,
                "option": P.LFOS * len(DESTS), "model_field": 1, "model_panel": 1, "model_option": len(P.MODELS)}
    assert counts == expected, (counts, expected)
    json.dump(tui, open(os.path.join(folder, "TUI.json"), "w"), indent=1)
    print("skin_art: replaced artwork", counts)


if __name__ == "__main__":
    main(sys.argv[1])
