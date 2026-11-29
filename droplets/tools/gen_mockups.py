#!/usr/bin/env python3
"""Writes Droplets' screen mockups (1280 x 628, same visual language as the rest of this plugin family) as Design
artboards.  python3 gen_mockups.py <out dir>"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_base as M     # noqa: E402  shared helpers: knob, button, text, card, LFO strip

TEAL, AMBER, CRIMSON = "#007F8C", "#B86E00", "#C4245A"      # the panel's three control colours
INK, TRACK, WHITE, GREY = "#23282B", "#CFCBC1", "#FFFFFF", "#4A5055"
SLATE = "#8C959C"
PANEL, RIPPLE, ORANGE = "#F4F3EF", "#C9CDD0", "#D2691E"
M.TEAL, M.RED = TEAL, CRIMSON
text, button = M.text, M.button

PLACED = {}
_page = None


# Which wording each label shows (the plugin's "view" parameters; skin_art.py draws one picture per choice).
STATE = {"view": 0, "view_density": 0, "view_att_time": 0, "view_att_pitch": 0, "view_att_size": 0,
         "view_att_shape": 0}
HINTS = {"time": ["newest ◂ ▸ oldest audio", "multiple of the base time"],
         "pitch": ["± 2 octaves, notched", "pitch shifter"],
         "size": ["reverse ◂ ▸ forward · ∞", "fully right: delay mode"],
         "shape": ["grain envelope", "echo volume shape"],
         "density": ["grain rate · off at noon", "divider ◂ ▸ chance", "base delay time", "clock ratio"]}
HINT_VIEW = {"time": "view", "pitch": "view", "size": "view", "shape": "view", "density": "view_density"}
# the module's attenuverters: grains, grains with an LFO, delay mode, delay mode with an LFO
_RANDOM = [("RANDOM", "− mostly subtle · even +"), ("LFO", "− random · depth +"), ("DRIFT", "− slow · fast +"),
           ("LFO", "− drift · depth +")]
_FILTER = ("FILTER", "− low-pass · high-pass +")
ATT_TEXT = {"time": _RANDOM, "pitch": _RANDOM, "shape": _RANDOM, "size": _RANDOM[:2] + [_FILTER, _FILTER]}


def start(page):
    global _page
    _page = page
    PLACED[page] = []


def place(kind, key, **info):
    PLACED[_page].append(dict(info, kind=kind, key=key))


def head(title):
    return (M.HEAD % title).replace("background:#E6E3DC", "background:" + PANEL)


def svg(body):
    return ('<svg style="position:absolute;left:0;top:0;pointer-events:none" width="1280" height="628" '
            'viewBox="0 0 1280 628" fill="none" aria-hidden="true">%s</svg>\n' % body)


# ---------------------------------------------------------------- ornaments: water

def drop(cx, cy, r, color=RIPPLE, filled=False):
    d = ("M%.1f %.1fC%.1f %.1f %.1f %.1f %.1f %.1fA%.1f %.1f 0 1 1 %.1f %.1fC%.1f %.1f %.1f %.1f %.1f %.1fZ"
         % (cx, cy - 1.9 * r, cx + 0.35 * r, cy - 1.2 * r, cx + r, cy - 0.65 * r, cx + r, cy,
            r, r, cx - r, cy, cx - r, cy - 0.65 * r, cx - 0.35 * r, cy - 1.2 * r, cx, cy - 1.9 * r))
    return '<path d="%s" %s/>' % (d, 'fill="%s"' % color if filled else 'stroke="%s" stroke-width="1.6"' % color)


def rain(x0, x1, y):
    """A band of falling drops between two water lines."""
    body = []
    for line, amp in ((y - 9, 2.2), (y + 11, 2.2)):
        pts = ["%d %.1f" % (x, line + amp * math.sin(x / 11.0)) for x in range(x0, x1 + 1, 4)]
        body.append('<path d="M%s" stroke="%s" stroke-width="1.6"/>' % ("L".join(pts), RIPPLE))
    for i, x in enumerate(range(x0 + 12, x1 - 6, 26)):
        body.append(drop(x, y + (3 if i % 2 else 0), 3.6 if i % 2 else 2.6, RIPPLE, True))
    return svg("".join(body))


def ripples(cx, cy, radii, wobble=0.0, lobes=0):
    body = []
    for k, r in enumerate(radii):
        pts = []
        for i in range(181):
            a = 2 * math.pi * i / 180
            q = r + wobble * math.sin(lobes * a + 1.3 * k) if lobes else r
            pts.append("%.1f %.1f" % (cx + q * math.cos(a), cy + q * math.sin(a)))
        body.append('<path d="M%sZ" stroke="%s" stroke-width="%.1f" opacity="%.2f"/>'
                    % ("L".join(pts), RIPPLE, 1.8 - 0.3 * k, 1.0 - 0.18 * k))
    return svg("".join(body))


# ---------------------------------------------------------------- controls

def knob(key, x, y, size, value, color=INK, look="main"):
    """look: main (arc from the left) or centre (arc from noon)."""
    place("knob", key, x=x, y=y, size=size, style=look, color=color)
    angle = -135 + 270 * value
    ring = ('<circle cx="48" cy="48" r="35" fill="%s"/><circle cx="48" cy="48" r="44" fill="none" stroke="%s" '
            'stroke-width="7" stroke-dasharray="207 277" transform="rotate(135 48 48)"/>' % (INK, TRACK))
    if look == "centre":
        d = value - 0.5
        if abs(d) > 0.004:
            tf = "rotate(-90 48 48)" if d > 0 else "translate(96 0) scale(-1 1) rotate(-90 48 48)"
            ring += ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="7" stroke-dasharray="%d 277" '
                     'transform="%s"/>' % (color, round(abs(d) * 207.3), tf))
    elif value > 0.005:
        ring += ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="7" stroke-dasharray="%d 277" '
                 'transform="rotate(135 48 48)"/>' % (color, round(207.3 * value)))
    body = ('%s<line x1="48" y1="40" x2="48" y2="18" stroke="#FFFFFF" stroke-width="5.5" stroke-linecap="round" '
            'transform="rotate(%d 48 48)"/>' % (ring, round(angle)))
    return ('<svg class="k" style="left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 96 96" aria-hidden="true">'
            '%s</svg>\n' % (x, y, size, size, body))


def atten(key, x, y, size, value, color=INK):
    place("knob", key, x=x, y=y, size=size, style="atten", color=color)
    M.RED = color
    out = M.knob(x, y, size, value, "atten")
    M.RED = CRIMSON
    return out


def pill(x, y, w, name, color, size=23):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;display:flex;justify-content:center">'
            '<span style="background:%s;color:#FFFFFF;border-radius:8px;font-size:%dpx;font-weight:700;letter-spacing:2px;'
            'line-height:%dpx;padding:0 14px;white-space:nowrap">%s</span></div>\n' % (x, y, w, color, size, size + 9, name))


def hint(key, x, y, w, s, size=16, view=None):
    """view: the parameter that changes this label; without it the label is part of the background."""
    if view:
        place("dyn", key, view=view, x=x + 2, y=y - 1, w=w - 4, h=size + 7)
    return text(x, y, s, size, 600, w, GREY, kind="hint" if view else None)


def readout(key, cx, y, shown, w=190):
    place("readout", key, x=cx - w // 2, y=y + 3, w=w, h=26)
    return text(cx - w // 2, y, shown, 22, 600, w, "#0F6A5F", kind="val")


def cell(col, row):
    return 214 + 354 * col, 30 + 296 * row


def sound(col, row, key, name, value, shown, color=INK, knob_color=INK, look="main", att=0.5, sub=None):
    """One module control: name, hint, knob, value, and its attenuverter on the right."""
    x, y = cell(col, row)
    out = pill(x + 6, y + 6, 340, name, color)
    view = HINT_VIEW.get(key)
    out += hint(key + "_hint", x + 6, y + 46, 340, HINTS[key][STATE[view]] if view else sub, view=view)
    out += knob(key, x + 44, y + 90, 124, value, knob_color, look)
    out += readout(key, x + 106, y + 240, shown, 150)
    out += atten("att_" + key, x + 224, y + 106, 88, att, color)
    if key in ATT_TEXT:
        view = "view_att_" + key
        first, second = ATT_TEXT[key][STATE[view]]
    else:           # an attenuverter the module does not have: it sets how far the LFOs move the control
        view, first, second = None, "LFO DEPTH", "− inverted · normal +"
    out += hint("att_" + key + "_a", x + 180, y + 202, 176, first, 17, view=view)
    out += hint("att_" + key + "_b", x + 180, y + 232, 176, second, 15, view=view)
    return out


def rail(latched=True):
    place("toggle", "freeze", x=12, y=30, w=176, h=108)
    place("play", "seed", x=12, y=154, w=176, h=148)
    out = '<div style="position:absolute;left:203px;top:20px;width:3px;height:590px;background:#D9DAD6"></div>\n'
    out += button(12, 30, 176, 108, "FREEZE", False,
                  ";font-size:28px;letter-spacing:3px;background:#FFFFFF;border-color:%s;color:%s" % (TEAL, TEAL))
    out += button(12, 154, 176, 148, "<span style=\"text-align:center;line-height:1.1\">SEED<br><span style=\"font-size:15px;"
                  "letter-spacing:1px\">tap</span></span>", False,
                  ";font-size:32px;letter-spacing:3px;background:#FFFFFF;border-radius:74px")
    out += text(12, 316, "SEED MODE", 17, 700, 176, space=2)
    for i, name in enumerate(("LATCHED", "GATED")):
        on = (i == 0) == latched
        place("segment", "seed_mode", option=i, x=12, y=344 + 62 * i, w=176, h=54, label=name)
        out += button(12, 344 + 62 * i, 176, 54, name, on, ";font-size:20px%s" % ("" if on else ";background:#FFFFFF"))
    place("dyn", "delay_badge", view="view", x=12, y=478, w=176, h=50)
    if STATE["view"]:
        out += ('<div class="t c" style="left:12px;top:480px;width:176px;line-height:44px;font-size:19px;font-weight:700;'
                'letter-spacing:2px;color:#FFFFFF;background:%s;border-radius:8px">DELAY MODE</div>\n' % CRIMSON)
    out += text(12, 548, "DROPLETS", 31, 700, 176, space=3)
    out += text(12, 592, "GRAIN ECHOES", 13, 600, 176, TEAL, space=3)
    return out


def outline(x, y, w, h):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;box-sizing:border-box;'
            'border:3px solid %s;border-radius:16px"></div>\n' % (x, y, w, h, ORANGE))


# Q-Link groups of each control page (x, y, w, h), in Q-Link column order; the first one is drawn in the mockup
QL_GRAINS = [(214, 28, 706, 294), (214, 326, 706, 296), (922, 28, 354, 594)]
QL_MIX = [(214, 28, 706, 294), (214, 326, 1062, 296)]


# ---------------------------------------------------------------- pages

def shape_marks(x, y):
    """The envelope shapes the Shape knob runs through, set around it."""
    marks = [(x + 2, y + 166, "M0 18V2H26V18"), (x + 4, y + 96, "M0 18V0L28 18"),
             (x + 176, y + 96, "M0 18C9 18 8 0 14 0S19 18 28 18"), (x + 178, y + 166, "M0 18L28 0V18")]
    return svg("".join('<path transform="translate(%d %d)" d="%s" stroke="%s" stroke-width="2.4" '
                       'stroke-linejoin="round"/>' % (mx, my, d, SLATE) for mx, my, d in marks))


def grains_page():
    start("Grains")
    h = head("Droplets grains page") + rain(214, 1274, 14) + rail()
    tx, ty = cell(0, 0)
    h += ripples(tx + 106, ty + 152, (71, 77, 83), 2.4, 11)
    px, py = cell(2, 0)
    h += ripples(px + 106, py + 152, (70, 75, 80, 85))
    h += sound(0, 0, "time", "TIME", 0.12, "12 % back")
    h += sound(1, 0, "density", "DENSITY", 0.3, "steady 4.7/s")
    h += sound(2, 0, "pitch", "PITCH", 0.5, "0 st", look="centre")
    h += sound(0, 1, "size", "SIZE", 0.65, "140 ms")
    sx, sy = cell(1, 1)
    h += shape_marks(sx, sy)
    h += sound(1, 1, "shape", "SHAPE", 0.7, "70 %")
    h += sound(2, 1, "drywet", "DRY / WET", 0.5, "50 %", AMBER, AMBER, sub="input ◂ ▸ effect")
    return h + outline(*QL_GRAINS[0]) + M.TAIL


def plain(key, x, y, w, name, sub, value, shown, look="main"):
    out = text(x, y + 10, name, 23, 700, w, space=2)
    out += hint(key + "_hint", x, y + 46, w, sub)
    out += knob(key, x + (w - 124) // 2, y + 90, 124, value, INK, look)
    return out + readout(key, x + w // 2, y + 240, shown)


QUALITIES = [("HI-FI", "48 kHz · 16 bit", 4, 8, SLATE), ("COOL DIGITAL", "32 kHz · 12 bit", 8, 16, TEAL),
             ("WARM TAPE", "24 kHz · 12 bit", 10.7, 21, AMBER), ("WORN CASSETTE", "24 kHz · 8 bit · wobble", 16, 32, CRIMSON)]


def mix_page():
    start("Mix")
    h = head("Droplets mix and recording page") + rain(214, 1274, 14) + rail()
    h += sound(0, 0, "feedback", "FEEDBACK", 0.2, "20 %", TEAL, TEAL, sub="output back into the buffer")
    h += sound(1, 0, "reverb", "REVERB", 0.3, "30 %", CRIMSON, CRIMSON, sub="amount and length")
    x, y = cell(2, 0)
    h += text(x, y + 10, "QUALITY", 23, 700, 340, space=2)
    for i, (name, spec, st, mono, color) in enumerate(QUALITIES):
        by = y + 46 + 62 * i
        on = i == 0
        place("segment", "quality", option=i, x=x + 4, y=by, w=342, h=56, label=name)
        label = ('<span style="display:block;width:100%%;text-align:left;padding:0 12px;line-height:1.15">'
                 '<span style="display:flex;justify-content:space-between"><span>%s</span><span>%s s</span></span>'
                 '<span style="display:block;font-size:12px;font-weight:600;opacity:.75">%s</span>'
                 '<span style="display:block;margin-top:2px;height:4px;width:%d%%;background:%s;border-radius:2px"></span></span>'
                 % (name, ("%g" % st).replace("10.7", "11"), spec, round(100 * st / 16), color))
        h += button(x + 4, by, 342, 56, label, on, ";font-size:17px%s" % ("" if on else ";background:#FFFFFF"))
    for col, (key, name, sub, value, shown, look) in enumerate((
            ("input", "INPUT", "level into the effect", 0.75, "0.0 dB", "main"),
            ("output", "OUTPUT", "level out", 0.75, "0.0 dB", "main"),
            ("root", "ROOT NOTE", "pitch for audio-rate LFOs", 0.5, "C3", "centre"))):
        x, y = cell(col, 1)
        h += plain(key, x + 4, y, 340 if col < 2 else 220, name, sub, value, shown, look)
    x, y = cell(2, 1)
    h += text(x + 232, y + 56, "BUFFER", 17, 700, 112, space=2)
    for i, name in enumerate(("STEREO", "MONO")):
        place("segment", "channels", option=i, x=x + 232, y=y + 90 + 66 * i, w=112, h=58, label=name)
        h += button(x + 232, y + 90 + 66 * i, 112, 58, name, i == 0, ";font-size:18px%s" % ("" if i == 0 else ";background:#FFFFFF"))
    h += text(x + 232, y + 228, "mono: 2× time", 14, 600, 112, GREY)
    return h + outline(*QL_MIX[0]) + M.TAIL


DESTS = ("Density", "Time", "Pitch", "Size", "Shape", "Feedback", "Dry / Wet", "Reverb", "Seed", "Freeze")


NOTES = {"Seed": "works like the SEED input jack", "Freeze": "on while the wave is high"}


def lfo_page():
    start("LFO 1-4")
    h = head("Droplets LFO 1-4")
    for col, (dest, shape, mode, follow, speed, caption, speed_text, amount) in enumerate((
            ("Time", 4, 1, False, 0.45, "SPEED", "1/8", 0.6),
            ("Seed", 2, 1, False, 0.55, "SPEED", "1/16", 1.0),
            ("Pitch", 0, 2, True, 0.5, "RATIO", "× 1.00", 0.15),
            ("Reverb", 1, 0, False, 0.2, "SPEED", "0.12 Hz", 0.5))):
        part = M.lfo(col, col + 1, dest, shape, mode, follow, speed, caption, speed_text, amount)
        if dest == "Seed":
            x = 32 + 316 * col
            part += text(x, 366, "works like the SEED input jack", 15, 600, 268, GREY, kind="hint")
        h += part
    return h + M.TAIL


PAGES = [("DropletsGrains", grains_page), ("DropletsMix", mix_page), ("DropletsLfoA", lfo_page)]

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, make in PAGES:
        open(os.path.join(out, name + ".dc.html"), "w").write(make())
    print(len(PAGES), "pages")
