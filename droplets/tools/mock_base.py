#!/usr/bin/env python3
"""Drawing helpers shared by the screen mockups of this plugin family (1280 x 628): text, knobs, buttons and the
LFO strip. gen_mockups.py builds Alloy's pages from these."""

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


# ---------------------------------------------------------------- LFO pages

SHAPES = [
    ("Sine", "M2 10C6-1 12-1 16 10S26 21 30 10"),
    ("Triangle", "M2 10L9 2L23 18L30 10"),
    ("Square", "M2 18V2H16V18H30V2"),
    ("Saw", "M2 18L16 2V18L30 2V18"),
    ("Sample and hold", "M2 14H8V4H14V16H20V8H26V12H30"),
]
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
                    ";justify-content:space-between;padding:0 16px;border-color:%s;color:%s;background:#FFFFFF" % (RED, RED))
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
