#!/usr/bin/env python3
"""Writes Alloy's screen mockups (1280 x 628, same visual language as Halo and Mist) as Design artboards.
python3 gen_mockups.py <out dir>"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_base as M     # noqa: E402  shared helpers: knob, button, text, card, page head and tail, LFO strip

text, button = M.text, M.button
INK, TRACK, WHITE = "#23282B", "#CFCBC1", "#FFFFFF"
PINK, TEAL = "#C4244F", "#00808C"          # the two exciter colours of the module's panel
GREY = "#4A5055"
ORANGE = "#D2691E"

ORNAMENT = "#CBC8C0"


def head(title):
    return M.HEAD % title


# Where each moving part of the control pages is: page -> [dict]. The skin (gen_params.py, skin_art.py) is built
# from this, so that it matches these drawings exactly.
PLACED = {}
_page = None


def start(page):
    global _page
    _page = page
    PLACED[page] = []


def place(kind, key, **info):
    PLACED[_page].append(dict(info, kind=kind, key=key))


# The controls whose description depends on the resonator model: key -> text for Modal, String, Sympathetic
# Strings, Dark Voice
HINTS = {
    "bow": ["bowing"] * 3 + ["osc 2 detune"],
    "blow": ["breath noise"] * 3 + ["osc 1 level"],
    "strike": ["hit level"] * 3 + ["osc 2 level"],
    "flow": ["air colour"] * 3 + ["osc 1 ratio"],
    "mallet": ["kind of hit"] * 3 + ["osc 2 ratio"],
    "bow_timbre": ["bow grain"] * 3 + ["feedback"],
    "blow_timbre": ["air pitch"] * 3 + ["osc 1 FM"],
    "strike_timbre": ["hard \u00b7 bright"] * 3 + ["osc 2 FM"],
    "geometry": ["plate \u25b8 bell", "stiffness", "chord", "filter shape"],
    "brightness": ["wood \u25b8 glass"] * 3 + ["filter cutoff"],
    "damping": ["short \u25b8 long ring"] * 3 + ["filter envelope"],
    "position": ["where it\u2019s hit"] * 3 + ["stereo motion"],
}


def ornament(cx, cy, r):
    """A ring of small hexagons behind a main knob: a crystal lattice, for Alloy."""
    out = []
    for i in range(18):
        a = math.radians(i * 20)
        if math.sin(a) > 0.7:
            continue
        x, y, s = cx + r * math.cos(a), cy + r * math.sin(a), 7.4 if i % 2 == 0 else 5
        pts = " ".join("%.1f,%.1f" % (x + s * math.cos(a + math.radians(60 * k)), y + s * math.sin(a + math.radians(60 * k)))
                       for k in range(6))
        out.append('<polygon points="%s"/>' % pts)
    size = 2 * (r + 9)
    return ('<svg style="position:absolute;left:%dpx;top:%dpx" width="%d" height="%d" viewBox="%.1f %.1f %d %d" '
            'fill="none" stroke="%s" stroke-width="1.8" aria-hidden="true">%s</svg>\n'
            % (cx - size // 2, cy - size // 2, size, size, cx - size / 2, cy - size / 2, size, size, ORNAMENT, "".join(out)))


def knob(x, y, size, value, color=INK, look="main"):
    """look: main (arc from the left) or centre (arc from noon)."""
    angle = -135 + 270 * value
    ring = ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="7" stroke-dasharray="207 277" '
            'transform="rotate(135 48 48)"/>' % TRACK)
    if look == "centre":
        d = value - 0.5
        if abs(d) > 0.004:
            tf = "rotate(-90 48 48)" if d > 0 else "translate(96 0) scale(-1 1) rotate(-90 48 48)"
            ring += ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="7" stroke-dasharray="%d 277" '
                     'transform="%s"/>' % (color, round(abs(d) * 207.3), tf))
    elif value > 0.005:
        ring += ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="7" stroke-dasharray="%d 277" '
                 'transform="rotate(135 48 48)"/>' % (color, round(207.3 * value)))
    body = ('%s<circle cx="48" cy="48" r="35" fill="%s"/><line x1="48" y1="40" x2="48" y2="18" stroke="#FFFFFF" '
            'stroke-width="5.5" stroke-linecap="round" transform="rotate(%d 48 48)"/>' % (ring, INK, round(angle)))
    return ('<svg class="k" style="left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 96 96" aria-hidden="true">'
            '%s</svg>\n' % (x, y, size, size, body))


def hint_text(x, y, w, key, hint, size=16):
    if key not in HINTS:
        return text(x, y, hint, size, 600, w, GREY)
    assert hint == HINTS[key][0], (key, hint)
    place("hint", key, x=x + 2, y=y - 1, w=w - 4, h=23)
    return text(x, y, hint, size, 600, w, GREY, kind="hint")


def heading(x, y, w, name, hint, pill=None, size=22, key=None):
    if not pill:
        out = text(x, y + 3, name, size, 700, w, space=2)
    else:
        out = ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;display:flex;justify-content:center">'
               '<span style="background:%s;color:#FFFFFF;border-radius:8px;font-size:%dpx;font-weight:700;letter-spacing:2px;'
               'line-height:%dpx;padding:0 14px;white-space:nowrap">%s</span></div>\n'
               % (x, y + 3, w, pill, size, size + 8, name))
    return out + hint_text(x, y + size + 12, w, key, hint)


def dial(key, x, y, size, value, color=INK, look="main"):
    style = look if look == "centre" else {INK: "ink", PINK: "pink", TEAL: "blue"}[color]
    place("knob", key, x=x, y=y, size=size, style=style)
    return knob(x, y, size, value, color, look)


def atten_dial(key, x, y, size, value):
    place("knob", key, x=x, y=y, size=size, style="atten")
    return M.knob(x, y, size, value, "atten")


def readout(key, cx, y, shown):
    place("readout", key, x=cx - 70, y=y + 3, w=140, h=22)   # starts below the knob's box
    return text(cx - 70, y, shown, 20, 600, 140, "#0F6A5F", kind="val")


def cell(box, key, name, hint, value, shown, atten=None, pill=None, look="main", ring=0, size=118, att=74, gap=24):
    """One control: heading, main knob with its value, and the attenuverter beside it when the module has one."""
    x, y, w, h = box
    color = pill or INK
    top = y + h - size - 22                      # the value text sits in the last 24 px of the cell
    out = heading(x, y, w, name, hint, pill, key=key)
    if atten is None:
        kx = x + (w - size) // 2
        out += dial(key, kx, top, size, value, color, look)
    else:
        kx = x + (w - size - gap - att) // 2
        if ring:
            out += ornament(kx + size // 2, top + size // 2, ring)
        out += dial(key, kx, top, size, value, color, look)
        ax, ay = kx + size + gap, top + (size - att) // 2 - 4
        out += atten_dial("att_" + key, ax, ay, att, atten)
        out += text(ax - 8, ay + att - 1, "\u2212 ATT +", 15, 600, att + 16, GREY)
    return out + readout(key, kx + size // 2, y + h - 24, shown)


def divider(x, y0, y1):
    pts = []
    n = int((y1 - y0) // 23)
    for i in range(n + 1):
        y = y0 + i * (y1 - y0) / n
        r = 6 if i % 2 == 0 else 3.5
        pts.append('<polygon points="%s"/>' % " ".join(
            "%.1f,%.1f" % (x + r * math.sin(math.radians(60 * k)), y + r * math.cos(math.radians(60 * k)))
            for k in range(6)))
    return ('<svg style="position:absolute;left:0;top:0" width="1280" height="628" viewBox="0 0 1280 628" fill="none" '
            'stroke="#B9B5AC" stroke-width="1.6" aria-hidden="true">%s</svg>\n' % "".join(pts))


def rail():
    """The module's one button, in the same place on both control pages."""
    out = divider(207, 18, 610)
    place("play", "play", x=12, y=18, w=176, h=176)
    place("hold", "hold", x=12, y=214, w=176, h=112)
    out += button(12, 18, 176, 176, "PLAY", False,
                  ";font-size:30px;letter-spacing:3px;background:#FFFFFF;border-radius:88px")
    out += button(12, 214, 176, 112, "HOLD", False,
                  ";font-size:28px;letter-spacing:3px;background:#FFFFFF;border-color:%s;color:%s" % (PINK, PINK))
    return out


def name_plate(x, y, w, sub):
    return text(x, y, "ALLOY", 46, 700, w, space=7) + text(x, y + 60, sub, 16, 600, w, TEAL, space=3)


def outline(x, y, w, h):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;box-sizing:border-box;'
            'border:3px solid %s;border-radius:16px"></div>\n' % (x, y, w, h, ORANGE))


def control_head(title):
    return head(title).replace("background:#E6E3DC", "background:#F4F2ED")


# Q-Link columns of each control page (outline boxes, in column order); the first one is drawn in the mockup
QL_EXCITER = ["216 2 1060 208", "216 210 530 416", "747 210 264 416", "1011 210 265 416"]
QL_RESONATOR = ["216 2 1060 176", "216 180 1060 176", "216 358 706 178", "922 358 354 178"]


def box_x(i):
    return 220 + 263 * i


def exciter_page():
    start("Exciter")
    h = control_head("Alloy exciter page") + rail()
    rows = [6, 214, 422]

    def box(c, r):
        return (box_x(c), rows[r], 263, 200)

    h += cell(box(0, 0), "contour", "CONTOUR", "pluck \u25b8 sustain", 0.5, "50 %", size=118)
    h += cell(box(1, 0), "bow", "BOW", "bowing", 0.0, "0 %")
    h += cell(box(2, 0), "blow", "BLOW", "breath noise", 0.0, "0 %", pill=PINK)
    h += cell(box(3, 0), "strike", "STRIKE", "hit level", 0.8, "80 %", pill=TEAL)
    h += cell(box(0, 1), "velocity", "VELOCITY", "key response", 0.5, "50 %")
    h += cell(box(1, 1), "strength", "STRENGTH", "accent", 0.5, "0.0 dB", look="centre")
    h += cell(box(2, 1), "flow", "FLOW", "air colour", 0.5, "50 %", 0.5, PINK, ring=64)
    h += cell(box(3, 1), "mallet", "MALLET", "kind of hit", 0.38, "38 %", 0.5, TEAL, ring=64)
    h += cell(box(1, 2), "bow_timbre", "BOW TIMBRE", "bow grain", 0.5, "50 %", 0.5)
    h += cell(box(2, 2), "blow_timbre", "BLOW TIMBRE", "air pitch", 0.5, "50 %", 0.5, PINK)
    h += cell(box(3, 2), "strike_timbre", "STRIKE TIMBRE", "hard \u00b7 bright", 0.66, "66 %", 0.72, TEAL)
    h += name_plate(box_x(0), 478, 263, "EXCITER")
    h += text(12, 400, "NEW NOTE", 21, 700, 176, space=2)
    h += text(12, 432, "while one is held", 16, 600, 176, GREY)
    place("segment", "newnote", option=0, x=12, y=466, w=176, h=66, label="Strike again")
    place("segment", "newnote", option=1, x=12, y=542, w=176, h=66, label="Slur")
    h += button(12, 466, 176, 66, "Strike again", True, ";font-size:21px")
    h += button(12, 542, 176, 66, "Slur", False, ";font-size:21px;background:#FFFFFF")
    x, y, w, ht = (int(n) for n in QL_EXCITER[0].split())
    return h + outline(x, y, w, ht) + M.TAIL


def resonator_page():
    start("Resonator")
    h = control_head("Alloy resonator page") + rail()
    h += name_plate(0, 428, 200, "RESONATOR")
    top = (6, 182, 358)
    h += cell((box_x(0), top[0], 263, 170), "coarse", "COARSE", "semitones", 0.5, "0 st", look="centre", size=96)
    h += cell((box_x(1), top[0], 263, 170), "fine", "FINE", "\u00b1 2 semitones", 0.5, "+0.00", look="centre", size=96)
    x = box_x(2)
    h += heading(x, top[0], 263, "FM", "pitch mod depth")
    h += atten_dial("fm", x + 86, top[0] + 56, 90, 0.5)
    h += text(x + 62, top[0] + 146, "\u2212 ATT +", 17, 600, 140, GREY)
    h += cell((box_x(3), top[0], 263, 170), "volume", "VOLUME", "output", 0.9, "0.0 dB", size=96)
    for i, (name, hint, value, shown, att) in enumerate((("GEOMETRY", "plate \u25b8 bell", 0.2, "20 %", 0.5),
                                                        ("BRIGHTNESS", "wood \u25b8 glass", 0.55, "55 %", 0.34))):
        x, y = 220 + 526 * i, top[1]
        h += text(x + 14, y + 58, name, 23, 700, 220, space=2)
        key = name.lower()
        h += hint_text(x + 14, y + 92, 220, key, hint, 17)
        kx, ky = x + 268, y + 36
        h += ornament(kx + 55, ky + 55, 66)
        h += dial(key, kx, ky, 110, value)
        h += readout(key, kx + 55, y + 148, shown)
        h += atten_dial("att_" + key, x + 420, ky + 14, 76, att)
        h += text(x + 412, ky + 89, "\u2212 ATT +", 15, 600, 92, GREY)
    for i, args in enumerate((("DAMPING", "short \u25b8 long ring", 0.6, "60 %", 0.5),
                              ("POSITION", "where it\u2019s hit", 0.3, "30 %", 0.5),
                              ("SPACE", "width \u25b8 reverb", 0.55, "55 %", 0.5))):
        h += cell((220 + 351 * i, top[2], 350, 174), args[0].lower(), *args, size=96, att=72, gap=28)
    h += '<div style="position:absolute;left:224px;top:540px;width:1048px;height:2px;background:#CFCBC1"></div>\n'
    h += text(224, 564, "MODEL", 18, 700, space=3)
    bx = 316
    for i, (name, w) in enumerate((("Modal", 205), ("String", 205), ("Sympathetic Strings", 300), ("Dark Voice", 210))):
        place("segment", "model", option=i, x=bx, y=553, w=w, h=64, label=name)
        h += button(bx, 553, w, 64, name, i == 0, ";font-size:22px%s" % ("" if i == 0 else ";background:#FFFFFF"))
        bx += w + 12
    x, y, w, ht = (int(n) for n in QL_RESONATOR[0].split())
    return h + outline(x, y, w, ht) + M.TAIL


DESTS = ["None", "FM (Pitch)", "Bow Timbre", "Flow", "Blow Timbre", "Mallet", "Strike Timbre",
         "Geometry", "Brightness", "Damping", "Position", "Space", "Strength", "Play"]
NOTES = {"Play": "plays while the wave is high", "FM (Pitch)": "depth set by the FM knob",
         "Strength": "adds to the Strength knob"}


def lfo(col, n, dest, shape, mode, follow, speed, caption, speed_text, amount):
    out = M.lfo(col, n, dest, shape, mode, follow, speed, caption, speed_text, amount)
    if dest in NOTES:
        out += text(32 + 316 * col, 366, NOTES[dest], 15, 600, 268, GREY, kind="hint")
    return out


def lfo_page():
    h = head("Alloy LFO 1 to 4")
    h += lfo(0, 1, "Geometry", 0, 0, False, 0.30, "SPEED", "0.18 Hz", 0.60)
    h += lfo(1, 2, "Play", 2, 1, False, 0.50, "DIVISION", "1/4", 0.50)
    h += lfo(2, 3, "FM (Pitch)", 1, 2, True, 0.5, "RATIO", "× 2.00", 0.35)
    h += lfo(3, 4, "Strength", 4, 1, False, 0.69, "DIVISION", "1/16", 0.45)
    return h + M.TAIL


def lfo_open_page():
    h = head("Alloy LFO 13 to 16, drop-down open")
    h += lfo(0, 13, "Space", 0, 0, False, 0.22, "SPEED", "0.10 Hz", 0.40)
    h += lfo(1, 14, "Position", 3, 1, False, 0.38, "DIVISION", "1/2", 0.55)
    h += lfo(2, 15, "Mallet", 4, 1, False, 0.5, "DIVISION", "1/4", 0.50)
    h += lfo(3, 16, "None", 0, 2, False, 0.5, "SPEED", "141 Hz", 0.50)
    x = 664
    h += ('<div style="position:absolute;left:%dpx;top:148px;width:272px;height:368px;box-sizing:border-box;'
          'background:#FFFFFF;border:2px solid #23282B;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18)">'
          '</div>\n' % (x - 2))
    for i, name in enumerate(DESTS):
        c, r = divmod(i, 7)
        on = name == "Mallet"
        h += button(x + 134 * c, 150 + 52 * r, 134, 52, name, on,
                    ";border:0;border-bottom:1px solid #CFCBC1;border-radius:0;justify-content:flex-start;padding:0 12px;"
                    "font-size:19px;font-weight:600%s" % ("" if on else ";background:#FFFFFF"))
    return h + M.TAIL


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, page in (("AlloyExciter", exciter_page()), ("AlloyResonator", resonator_page()),
                       ("AlloyLfoA", lfo_page()), ("AlloyLfoD", lfo_open_page())):
        open(os.path.join(out, name + ".dc.html"), "w").write(page)
    print("wrote 4 artboards to", out)
