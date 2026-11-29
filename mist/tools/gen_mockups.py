#!/usr/bin/env python3
"""Writes Mist's screen mockups (1280 x 628, the same visual language as Halo) as Design artboards.
python3 gen_mockups.py <project dir>"""
import os
import sys

HEAD = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>%s</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700&display=swap" rel="stylesheet">
<style>
body{margin:0}
.card{position:absolute;box-sizing:border-box;background:#F5F3EE;border:1px solid #CFCBC1;border-radius:14px}
.t{position:absolute;white-space:nowrap;line-height:1.2}
.c{text-align:center}
.k{position:absolute;display:block}
button{position:absolute;box-sizing:border-box;border-radius:8px;border:2px solid #23282B;background:#F5F3EE;color:#23282B;font-family:inherit;font-size:18px;font-weight:700;padding:0;cursor:pointer;display:flex;align-items:center;justify-content:center}
.on{background:#23282B;color:#FFFFFF}
</style>
</helmet>
<div style="position:relative;width:1280px;height:628px;overflow:hidden;background:#E6E3DC;color:#202427;font-family:'Titillium Web',sans-serif">
'''
TAIL = '''</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{"$preview":{"width":1280,"height":628}}'>
class Component extends DCLogic { renderVals() { return {}; } }
</script>
</body>
</html>
'''
TEAL, RED, TRACK, INK = "#12806F", "#A8321F", "#CFCBC1", "#23282B"
ORANGE = "#D2691E"
# Highlighted names: the panel colours the original puts behind these controls.
AQUA, MAGENTA = "#007F8C", "#C4245A"
HIGHLIGHT = {"POSITION": MAGENTA, "SIZE": AQUA, "DENSITY": MAGENTA, "TEXTURE": AQUA, "DRY / WET": AQUA}


def text(x, y, s, size=18, weight=700, w=None, color=None, space=0, kind=None):
    st = "left:%dpx;top:%dpx;font-size:%dpx;font-weight:%d" % (x, y, size, weight)
    if space:
        st += ";letter-spacing:%spx" % space
    if color:
        st += ";color:%s" % color
    cls = "t"
    if w:
        st += ";width:%dpx" % w
        cls = "t c"
    if kind:
        cls += " " + kind
    return '<div class="%s" style="%s">%s</div>\n' % (cls, st, s)


def knob(x, y, size, value, look="teal"):
    """value 0..1. look: teal / amount (arc from the left), atten (arc from the centre, white cap), centre."""
    angle = -135 + 270 * value
    if look == "atten":
        arc = ""
        d = value - 0.5
        if abs(d) > 0.005:
            length = abs(d) * 270 / 360 * 182.2
            tf = "rotate(-90 32 32)" if d > 0 else "translate(64 0) scale(-1 1) rotate(-90 32 32)"
            arc = ('<circle cx="32" cy="32" r="29" fill="none" stroke="%s" stroke-width="5" '
                   'stroke-dasharray="%d 183" transform="%s"/>' % (RED, round(length), tf))
        body = ('<circle cx="32" cy="32" r="29" fill="none" stroke="%s" stroke-width="5" stroke-dasharray="137 183" '
                'transform="rotate(135 32 32)"/>%s<circle cx="32" cy="32" r="22" fill="#FFFFFF" stroke="%s" '
                'stroke-width="2.5"/><line x1="32" y1="27" x2="32" y2="13" stroke="%s" stroke-width="4" '
                'stroke-linecap="round" transform="rotate(%d 32 32)"/>' % (TRACK, arc, INK, RED, round(angle)))
        box = 64
    else:
        arc = ""
        color = {"teal": TEAL, "amount": RED}.get(look)
        if color and value > 0.005:
            arc = ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="6" stroke-dasharray="%d 277" '
                   'transform="rotate(135 48 48)"/>' % (color, round(207.3 * value)))
        body = ('<circle cx="48" cy="48" r="44" fill="none" stroke="%s" stroke-width="6" stroke-dasharray="207 277" '
                'transform="rotate(135 48 48)"/>%s<circle cx="48" cy="48" r="35" fill="%s"/><line x1="48" y1="40" '
                'x2="48" y2="18" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" '
                'transform="rotate(%d 48 48)"/>' % (TRACK, arc, INK, round(angle)))
        box = 96
    return ('<svg class="k" style="left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 %d %d" '
            'aria-hidden="true">%s</svg>\n' % (x, y, size, size, box, box, body))


def button(x, y, w, h, label, on=False, extra="", aria=None, cls=""):
    return '<button class="%s" style="left:%gpx;top:%dpx;width:%dpx;height:%dpx%s"%s>%s</button>\n' % (
        " ".join(c for c in ("on" if on else "", cls) if c), x, y, w, h, extra,
        ' aria-label="%s"' % aria if aria else "", label)


def card(x, y, w, h):
    return '<div class="card" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"></div>\n' % (x, y, w, h)


def pill(x, y, w, name, colour):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;display:flex;justify-content:center">'
            '<span style="background:%s;color:#FFFFFF;border-radius:7px;font-size:20px;font-weight:700;letter-spacing:2px;'
            'line-height:26px;padding:0 10px 0 12px;white-space:nowrap">%s</span></div>\n' % (x, y, w, colour, name))


# ---------------------------------------------------------------- main page

def cell(col, row, name, hint, value, text_value, atten):
    x, y = 16 + 250 * col, 16 + 204 * row
    out = card(x, y, 242, 196)
    if name in HIGHLIGHT:
        out += pill(x, y + 7, 242, name, HIGHLIGHT[name])
    else:
        out += text(x, y + 8, name, 21, 700, 242, space=2)
    out += text(x, y + 35, hint, 15, 600, 242, "#4A5055", kind="hint")
    out += knob(x + 20, y + 58, 104, value)
    out += text(x + 20, y + 164, text_value, 19, 600, 104, "#0F6A5F", kind="val")
    out += knob(x + 148, y + 72, 70, atten, "atten")
    out += text(x + 138, y + 146, "− ATTEN +", 15, 600, 90, "#4A5055")
    return out


def main_page():
    h = HEAD % "Mist main page"
    h += cell(0, 0, "POSITION", "grain start", 0.30, "30 %", 0.5)
    h += cell(1, 0, "SIZE", "grain length", 0.62, "62 %", 0.72)
    h += cell(2, 0, "PITCH", "transpose", 0.5, "0 st", 0.5)
    h += cell(3, 0, "DENSITY", "steady ◂ off ▸ random", 0.74, "74 %", 0.5)
    h += cell(0, 1, "TEXTURE", "shape, then smear", 0.55, "55 %", 0.34)
    h += cell(1, 1, "DRY / WET", "mix", 0.65, "65 %", 0.5)
    h += cell(2, 1, "SPREAD", "stereo width", 0.40, "40 %", 0.5)
    h += cell(3, 1, "FEEDBACK", "repeats", 0.28, "28 %", 0.5)
    h += cell(4, 0, "REVERB", "space", 0.35, "35 %", 0.5)
    # input level and the note Pitch Follow tracks
    x, y = 1016, 220
    h += card(x, y, 242, 196)
    for dx, name, v, t, look in ((8, "INPUT", 0.75, "0.0 dB", "teal"), (126, "ROOT", 0.5, "C3", "centre")):
        h += text(x + dx, y + 24, name, 19, 700, 108, space=2)
        h += knob(x + dx + 12, y + 62, 84, v, look)
        h += text(x + dx, y + 158, t, 19, 600, 108, "#0F6A5F", kind="val")
    # mode, quality, freeze, trigger
    h += card(16, 424, 1248, 188)
    h += text(32, 432, "MODE", 15, 700, space=3)
    for i, name in enumerate(("Granular", "Stretch", "Looping Delay", "Spectral")):
        h += button(32 + 204 * i, 456, 196, 54, name, i == 0)
    h += text(32, 518, "QUALITY · BUFFER LENGTH", 15, 700, space=3)
    for i, name in enumerate(("Stereo 1 s", "Mono 2 s", "Stereo lo-fi 4 s", "Mono lo-fi 8 s")):
        h += button(32 + 204 * i, 542, 196, 54, name, i == 0)
    h += button(860, 456, 130, 140, "FREEZE", False, ";font-size:22px;letter-spacing:2px;border-color:#A8321F;color:#A8321F;background:#FFFFFF")
    h += button(1000, 456, 100, 140, "TRIG", False, ";font-size:22px;letter-spacing:2px;background:#FFFFFF")
    h += text(1116, 480, "MIST", 46, 700, 136, space=8)
    h += text(1116, 540, "TEXTURE CLOUD", 14, 600, 136, "#0F6A5F", space=2)
    # first Q-Link column
    h += ('<div style="position:absolute;left:12px;top:12px;width:500px;height:204px;box-sizing:border-box;'
          'border:3px solid %s;border-radius:16px"></div>\n' % ORANGE)
    return h + TAIL


# ---------------------------------------------------------------- LFO pages

SHAPES = [
    ("Sine", "M2 10C6-1 12-1 16 10S26 21 30 10"),
    ("Triangle", "M2 10L9 2L23 18L30 10"),
    ("Square", "M2 18V2H16V18H30V2"),
    ("Saw", "M2 18L16 2V18L30 2V18"),
    ("Sample and hold", "M2 14H8V4H14V16H20V8H26V12H30"),
]
DESTS = ["None", "Position", "Size", "Pitch", "Density", "Texture",
         "Dry / Wet", "Spread", "Feedback", "Reverb", "Freeze", "Trigger"]


def lfo(col, n, dest, shape, mode, follow, speed, caption, speed_text, amount):
    x = 32 + 316 * col
    h = card(x - 16, 16, 300, 596)
    h += text(x, 26, "LFO %d" % n, 28, 700, space=3)
    h += text(x, 68, "DESTINATION", 15, 700, color="#4A5055", space=2)
    h += button(x, 92, 268, 52, "<span>%s</span><span aria-hidden=\"true\">▾</span>" % dest, False,
                ";justify-content:space-between;padding:0 16px;font-size:21px;background:#FFFFFF", cls="dd")
    for i, (name, path) in enumerate(SHAPES):
        icon = ('<svg width="32" height="20" viewBox="0 0 32 20" fill="none" stroke="currentColor" stroke-width="2.5" '
                'aria-hidden="true"><path d="%s"/></svg>' % path)
        h += button(x + 54.5 * i, 164, 50, 52, icon, i == shape, aria=name)
    for i, name in enumerate(("FREE", "SYNC", "AUDIO")):
        h += button(x + 92 * i, 236, 84, 52, name, i == mode)
    if mode == 2:
        pill = ('<span>PITCH FOLLOW</span><span style="background:%s;color:%s;border-radius:6px;padding:2px 14px">%s</span>'
                % ((RED, "#FFFFFF", "ON") if follow else ("#E6E3DC", "#4A5055", "OFF")))
        h += button(x, 308, 268, 52, pill, False,
                    ";justify-content:space-between;padding:0 16px;border-color:#A8321F;color:#A8321F;background:#FFFFFF")
    if dest in ("Freeze", "Trigger"):
        note = "on while the wave is high" if dest == "Freeze" else "fires each time the wave rises"
        h += text(x, 366, note, 15, 600, 268, "#4A5055", kind="hint")
    h += knob(x + 10, 388, 112, speed)
    h += knob(x + 146, 388, 112, amount, "amount")
    h += text(x + 2, 510, caption, 18, 700, 128, space=1.5, kind="val")
    h += text(x + 2, 538, speed_text, 20, 600, 128, "#0F6A5F", kind="val")
    h += text(x + 138, 510, "AMOUNT", 18, 700, 128, space=1.5)
    h += text(x + 138, 538, "%d %%" % round(amount * 100), 20, 600, 128, "#0F6A5F", kind="val")
    return h


def lfo_page():
    h = HEAD % "Mist LFO 1 to 4"
    h += lfo(0, 1, "Position", 0, 0, False, 0.30, "SPEED", "0.18 Hz", 0.60)
    h += lfo(1, 2, "Trigger", 2, 1, False, 0.69, "DIVISION", "1/16", 0.50)
    h += lfo(2, 3, "Texture", 1, 2, True, 0.5, "RATIO", "× 2.00", 0.35)
    h += lfo(3, 4, "Freeze", 2, 1, False, 0.19, "DIVISION", "1 bar", 0.50)
    return h + TAIL


def lfo_open_page():
    h = HEAD % "Mist LFO 9 to 12, drop-down open"
    h += lfo(0, 9, "Reverb", 0, 0, False, 0.22, "SPEED", "0.10 Hz", 0.40)
    h += lfo(1, 10, "Dry / Wet", 3, 1, False, 0.38, "DIVISION", "1/2", 0.55)
    h += lfo(2, 11, "Pitch", 4, 1, False, 0.5, "DIVISION", "1/4", 0.50)
    h += lfo(3, 12, "None", 0, 2, False, 0.5, "SPEED", "141 Hz", 0.50)
    x = 664
    h += ('<div style="position:absolute;left:%dpx;top:148px;width:272px;height:316px;box-sizing:border-box;'
          'background:#FFFFFF;border:2px solid #23282B;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18)">'
          '</div>\n' % (x - 2))
    for i, name in enumerate(DESTS):
        col, row = divmod(i, 6)
        on = name == "Pitch"
        h += button(x + 134 * col, 150 + 52 * row, 134, 52, name, on,
                    ";border:0;border-bottom:1px solid #CFCBC1;border-radius:0;justify-content:flex-start;padding:0 14px;"
                    "font-size:19px;font-weight:600%s" % ("" if on else ";background:#FFFFFF"))
    return h + TAIL


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, page in (("MistMain", main_page()), ("MistLfoA", lfo_page()), ("MistLfoC", lfo_open_page())):
        open(os.path.join(out, name + ".dc.html"), "w").write(page)
    print("wrote 3 artboards to", out)
