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

INK, LINE = M.INK, "#CFCBC1"
WAVES = [path for _, path in M.M.SHAPES]
DESTS = P.DESTS
ROW, COL = 52, 134          # drop-down option size: two columns
PER_COL = (len(DESTS) + 1) // 2
LIST_TOP = 148
PANEL = (2 * COL + 4, PER_COL * ROW + 4)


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
    def load(self, html):
        html = re.sub(r"<script[^>]*>.*?</script>|<link[^>]*>", "", html, flags=re.S)
        self.page.set_viewport_size({"width": 1280, "height": 628})
        self.page.set_content(html.replace("<style>", "<style>" + self.css, 1))
        self.page.evaluate("document.fonts.ready")

    def shoot_page(self):
        self.page.evaluate("document.fonts.ready")
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    def strip_moving_parts(self, blank_labels):
        self.page.evaluate("""blank => {
          const gone = s => document.querySelectorAll(s).forEach(e => e.remove());
          gone('svg.k'); gone('.val'); gone('button:not(.dd)');
          document.querySelectorAll('div').forEach(e => {
            if ((e.getAttribute('style') || '').includes('#D2691E')) e.remove(); });
          if (blank) document.querySelectorAll('.hint').forEach(e => { e.textContent = ''; });
          document.querySelectorAll('button.dd').forEach(e => {
            const s = e.querySelectorAll('span'); s[0].textContent = ''; s[1].textContent = '\\u25BE'; });
        }""", blank_labels)

    def background(self, html):
        """The page without anything that moves or changes its wording."""
        self.load(html)
        self.strip_moving_parts(True)
        return self.shoot_page()

    def labelled(self, html):
        """The same with the labels that change, as worded in this state."""
        self.load(html)
        self.strip_moving_parts(False)
        return self.shoot_page()

    # ---- knobs ----
    def knob_strip(self, what, size, frames):
        cells = []
        for i in range(frames):
            v = i / (frames - 1)
            if what[0] in ("atten", "centre") and abs(v - 0.5) < 0.006:
                v = 0.5                       # the middle frames show a clean centre
            if what[0] in ("speed", "amount"):
                svg = M.M.knob(0, 0, size, v, "amount" if what[0] == "amount" else "teal")
            else:
                M.start("strip")
                style, colour = what
                svg = (M.atten("x", 0, 0, size, v, colour) if style == "atten"
                       else M.knob("x", 0, 0, size, v, colour, style))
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

    def button(self, w, h, on, inner, off_fill="#FFFFFF", extra=""):
        fill, ink = (INK, "#FFFFFF") if on else (off_fill, INK)
        return self.box(w, h, INK, fill, ink, inner, extra)

    def seed(self, w, h, on):
        inner = ('<span style="text-align:center;line-height:1.1">SEED<br><span style="font-size:15px;'
                 'letter-spacing:1px">tap</span></span>')
        return self.box(w, h, INK, INK if on else "#FFFFFF", "#FFFFFF" if on else INK, inner,
                        "font-size:32px;letter-spacing:3px;border-radius:74px;")

    def freeze(self, w, h, on):
        return self.box(w, h, M.TEAL, M.TEAL if on else "#FFFFFF", "#FFFFFF" if on else M.TEAL, "FREEZE",
                        "font-size:28px;letter-spacing:3px;")

    def follow(self, on):
        badge = ("background:%s;color:#FFFFFF" % M.CRIMSON) if on else "background:#E6E3DC;color:#4A5055"
        return self.shot('<div style="box-sizing:border-box;width:268px;height:52px;border-radius:8px;border:2px solid %s;'
                         'background:#FFFFFF;color:%s;display:flex;align-items:center;justify-content:space-between;'
                         'padding:0 16px;font-weight:700;font-size:18px"><span>PITCH FOLLOW</span><span style="%s;'
                         'border-radius:6px;padding:2px 0;width:62px;text-align:center">%s</span></div>'
                         % (M.CRIMSON, M.CRIMSON, badge, "ON" if on else "OFF"), 268, 52)

    def option(self, text, on, last):
        fill, ink = (INK, "#FFFFFF") if on else ("#FFFFFF", INK)
        border = "" if last else "border-bottom:1px solid %s;" % LINE
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;background:%s;color:%s;%s'
                         'display:flex;align-items:center;padding:0 16px;font-size:21px;font-weight:600;'
                         'white-space:nowrap">%s</div>' % (COL, ROW, fill, ink, border, text), COL, ROW)

    def panel(self):
        return self.shot('<div style="box-sizing:border-box;width:%dpx;height:%dpx;border:2px solid %s;'
                         'border-radius:8px;background:#FFFFFF"></div>' % (PANEL + (INK,)), *PANEL)


def segment_label(page_html, x, y):
    """The inside of the mockup's button at this place."""
    found = re.findall(r'<button class="[^"]*" style="left:%dpx;top:%dpx;[^>]*>(.*?)</button>' % (x, y), page_html, re.S)
    assert len(found) == 1, (x, y, found)
    return found[0]


SEGMENT_TYPE = {"seed_mode": 20, "quality": 17, "channels": 18}


def column_x(lfo):
    return 32 + 316 * ((lfo - 1) % 4)


def lfo_html(first, note=None):
    """An LFO page. note: (column, text), the explanation under that LFO's mode buttons."""
    html = M.head("LFO")
    for c in range(4):
        html += M.M.lfo(c, first + c, "None", 0, 0, False, 0.5, "SPEED", "", 0.5)
    if note:
        html += M.text(32 + 316 * note[0], 366, note[1], 15, 600, 268, "#4A5055")
    return html + M.M.TAIL


def main(skin):
    for root, _, files in os.walk(skin):
        if "TUI.json" in files:
            folder = root
            break
    else:
        raise SystemExit("no TUI.json under " + skin)
    keys = [p["key"] for p in json.load(open(os.path.join(HERE, "..", "params.json")))["params"]]
    keys += [k + "__open" for k in keys if k.endswith("_dest")]   # the wrapper's hidden list flags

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
    lfo_first = {"LFO %d-%d" % (f, f + 3): f for f in P.LFO_FIRST}

    def drawn_with(name, view, option):
        """A control page with one of its labels' settings changed."""
        before = M.STATE[view]
        M.STATE[view] = option
        html = draw_page[name]()
        M.STATE[view] = before
        return html

    def spot(page, key, option=None):
        found = [i for i in placed[page] if i["key"] == key and i["kind"] not in ("dyn", "readout")
                 and (option is None or i.get("option") == option)]
        assert len(found) == 1, (page, key, option, found)
        return found[0]

    used_labels = set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        r = Renderer(browser.new_page())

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
                         lambda: r.background(control_html[name] if control else lfo_html(lfo_first[name])))
                    count("background")
                    continue
                assert label == "Mode", label
                handle = c["bounds"]["additionalInvalidatingHandles"][0]
                option, _, index = re.match(r"IndexedEnabling/(\d+)/(\d+)/Parameter (\d+)", handle).groups()
                key, option = keys[int(index)], int(option)
                x, y, w, h = (int(v) for v in c["bounds"]["bounds"].split())
                if control:
                    # the toolkit puts all of one setting's labels on a page into one picture: show only the
                    # labels' own boxes, and leave the rest of it clear
                    what = ("setting", name, key, option)
                    if what not in pictures:
                        pictures[what] = r.labelled(drawn_with(name, key, option))
                    boxes = [i for i in placed[name] if i["kind"] == "dyn" and i["view"] == key]
                    assert boxes, (name, key)
                    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    for i in boxes:
                        bx, by, bw, bh = i["x"], i["y"], i["w"], i["h"]
                        assert x <= bx and y <= by and bx + bw <= x + w and by + bh <= y + h, (name, i, (x, y, w, h))
                        layer.paste(pictures[what].crop((bx, by, bx + bw, by + bh)), (bx - x, by - y))
                        used_labels.add((name, i["key"], option))
                    save(image, what + (x, y, w, h), lambda: layer, size=(w, h))
                else:
                    n = int(re.match(r"lfo(\d+)_dest$", key).group(1))
                    what = ("note", name, (n - 1) % 4, option)
                    if what not in pictures:
                        pictures[what] = r.labelled(lfo_html(lfo_first[name],
                                                           note=((n - 1) % 4, M.NOTES[DESTS[option]])))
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
                        if name in control_html:
                            s = spot(name, key)
                            what = (s["style"], s["color"])
                        else:
                            what = ("amount",) if key.endswith("_amount") else ("speed",)
                        if image not in written:
                            size, tall = Image.open(os.path.join(folder, image)).size
                            save(image, ("knob", what, size), lambda: r.knob_strip(what, size, tall // size))
                            count("knob")
                        else:
                            size = written[image][2]
                            assert written[image] == ("knob", what, size), (image, written[image], what)

                elif ctype.startswith("shSeg_"):
                    i = int(ctype.rsplit("_", 1)[1])
                    node = components(definition, "Button")[0]
                    data = node["componentData"]["data"]
                    if name in control_html:
                        s = spot(name, key, i)
                        x, y, w, h = s["x"], s["y"], s["w"], s["h"]
                        set_bounds(c, x=x, y=y, w=w, h=h)
                        set_bounds(node, w=w, h=h)
                        label = segment_label(control_html[name], x, y)
                        draw = [lambda on=on: r.button(w, h, on, label, "#FFFFFF",
                                                       "font-size:%dpx;" % SEGMENT_TYPE[key])
                                for on in (True, False)]
                    else:
                        m = re.match(r"lfo(\d+)_(shape|mode)$", key)
                        x = column_x(int(m.group(1)))
                        shape = m.group(2) == "shape"
                        x, y = (x + (0, 54, 109, 163, 218)[i], 164) if shape else (x + 92 * i, 236)
                        set_bounds(c, x=x, y=y)
                        w, h = (50, 52) if shape else (84, 52)
                        label = ('<svg width="32" height="20" viewBox="0 0 32 20" fill="none" stroke="currentColor" '
                                 'stroke-width="2.5"><path d="%s"/></svg>' % WAVES[i]) if shape \
                            else ("FREE", "SYNC", "AUDIO")[i]
                        draw = [lambda on=on: r.button(w, h, on, label, "#F5F3EE") for on in (True, False)]
                    for on, image, d in ((True, data["onImage"], draw[0]), (False, data["offImage"], draw[1])):
                        save(image, ("segment", label, w, h, on), d, size=(w, h))
                    count("segment")

                elif ctype.startswith("shToggle"):
                    data = components(definition, "Button")[0]["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        if key == "freeze":
                            s = spot(name, key)
                            set_bounds(c, x=s["x"], y=s["y"])
                            save(image, ("freeze", on), lambda: r.freeze(s["w"], s["h"], on), size=(s["w"], s["h"]))
                        else:
                            assert key.endswith("_follow"), key
                            save(image, ("follow", on), lambda: r.follow(on), size=(268, 52))
                    count("toggle")

                elif ctype.startswith("shTrig"):
                    data = components(definition, "Button")[0]["componentData"]["data"]
                    s = spot(name, key)
                    set_bounds(c, x=s["x"], y=s["y"])
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        save(image, ("seed", on), lambda: r.seed(s["w"], s["h"], on), size=(s["w"], s["h"]))
                    count("seed")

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
                    col, row = divmod(i, PER_COL)
                    set_bounds(c, x=column_x(lfo) + COL * col, y=LIST_TOP + 2 + ROW * row, w=COL, h=ROW)
                    node = components(definition, "Button")[0]
                    set_bounds(node, w=COL, h=ROW)
                    data = node["componentData"]["data"]
                    for on, image in ((True, data["onImage"]), (False, data["offImage"])):
                        save(image, ("option", i, on),
                             lambda: r.option(DESTS[i], on, row == PER_COL - 1), size=(COL, ROW))
                    count("option")
                else:
                    assert ctype.startswith("shReadout"), "unexpected control %s %s" % (ctype, key)
        browser.close()

    # MPC cuts each knob picture strip into frames of (height // numFrames) pixels: that must be the knob's size
    strips = 0
    for definition in defs.values():
        for c in components(definition, "Knob"):
            data = c["componentData"]["data"]
            w, h = Image.open(os.path.join(folder, data["filmStrip"])).size
            assert h // data["numFrames"] == w, ("MPC would draw this knob split", data["filmStrip"], w, h)
            strips += 1

    # Q-Link outlines around the knobs each column moves (as drawn in the mockup)
    outlines = {"%s|%s" % (name, name): ["%d %d %d %d" % box for box in boxes]
                for name, _, boxes in P.PAGES}
    for tab in tui["pageData"]["tabs"]:
        if tab["componentName"] in outlines:
            assert len(tab["qlinkBoundsData"]) == len(outlines[tab["componentName"]]), tab["qlinkBoundsData"]
            tab["qlinkBoundsData"] = outlines.pop(tab["componentName"])
    assert not outlines, outlines

    # every control of the layout was found
    wanted = {(name, i["key"], o) for name in placed for i in placed[name] if i["kind"] == "dyn"
              for o in range(P.VIEW_COUNT[i["view"]])}
    assert used_labels == wanted, wanted ^ used_labels
    views = {(name, i["view"]) for name in placed for i in placed[name] if i["kind"] == "dyn"}
    expected = {"background": 5, "mode": sum(P.VIEW_COUNT[v] for _, v in views) + P.LFOS * len(M.NOTES),
                "knob": counts.get("knob"), "segment": 2 * 2 + 4 + 2 + P.LFOS * 8, "toggle": 2 + P.LFOS, "seed": 2,
                "option": P.LFOS * len(DESTS)}
    assert counts == expected, (counts, expected)
    json.dump(tui, open(os.path.join(folder, "TUI.json"), "w"), indent=1)
    print("skin_art: replaced artwork", counts, "knobs checked:", strips)


if __name__ == "__main__":
    main(sys.argv[1])
