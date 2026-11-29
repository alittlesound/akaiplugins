#!/usr/bin/env python3
"""Writes Knots' screen mockups (1280 x 628, same visual language as Halo, Mist and Alloy) as Design artboards.
python3 gen_mockups.py <out dir>"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glyphs as G        # noqa: E402  the module's display characters and codes, taken from its source
import mock_base as M     # noqa: E402  shared helpers: knob, button, text, card, page head and tail, LFO strip

TEAL, PINK = "#00808C", "#C4244F"          # the two control colours of the module's panel
M.TEAL, M.RED = TEAL, PINK
text, button = M.text, M.button
INK, TRACK, WHITE = "#23282B", "#CFCBC1", "#FFFFFF"
GREY = "#4A5055"
ORANGE = "#D2691E"
LIT, UNLIT, GLASS = "#3CF26B", "#13301B", "#0A0F0B"
ORNAMENT = "#C9CBC8"
PANEL = "#F4F3EF"

# The 48 models, in the module's order: (name, what Timbre does, what Color does)
_TRIPLE = ("osc 2 interval", "osc 3 interval")
_SYNC = ("sync interval", "oscillator mix")
_FILTER = ("cutoff", "saw ▸ square ▸ tri")
_FM = ("FM amount", "FM ratio")
_SUB = ("sub level · octave",)
MODELS = [
    ("Classic synth saw", "notch width", "notch depth · polarity"),
    ("Morphing waveform", "triangle ▸ saw ▸ pulse", "tone · grit"),
    ("Saw and square", "phase · pulse width", "saw ▸ square"),
    ("Wavefolder", "fold amount", "sine ▸ triangle"),
    ("Buzz", "sine ▸ comb", "detune"),
    ("Square with sub", "pulse width") + _SUB,
    ("Saw with sub", "wave shape") + _SUB,
    ("Square hard sync",) + _SYNC,
    ("Saw hard sync",) + _SYNC,
    ("Triple saw",) + _TRIPLE,
    ("Triple square",) + _TRIPLE,
    ("Triple triangle",) + _TRIPLE,
    ("Triple sine",) + _TRIPLE,
    ("Triple ring mod",) + _TRIPLE,
    ("Saw swarm", "detune", "high-pass"),
    ("Saw comb", "comb pitch", "feedback"),
    ("Circuit-bent toy", "clock rate", "bit glitches"),
    ("Filter wave: low-pass",) + _FILTER,
    ("Filter wave: peak",) + _FILTER,
    ("Filter wave: band-pass",) + _FILTER,
    ("Filter wave: high-pass",) + _FILTER,
    ("VOSIM formant", "formant 1", "formant 2"),
    ("Vowel", "vowel a ▸ u", "formant shift"),
    ("Vowel FOF", "vowel a ▸ u", "formant shift"),
    ("Harmonics", "spectrum centre", "spectrum shape"),
    ("FM",) + _FM,
    ("Feedback FM",) + _FM,
    ("Chaotic FM",) + _FM,
    ("Plucked string", "damping", "pluck position"),
    ("Bowed string", "bow friction", "bow position"),
    ("Reed", "air pressure", "geometry"),
    ("Flute", "air pressure", "geometry"),
    ("Struck bell", "damping", "inharmonicity"),
    ("Struck drum", "damping", "brightness"),
    ("Kick drum", "decay", "brightness"),
    ("Cymbal", "filter cutoff", "tone ▸ noise"),
    ("Snare drum", "tone", "snappiness"),
    ("Wavetables", "position", "which table"),
    ("Wave map", "map left ▸ right", "map down ▸ up"),
    ("Wave line", "position", "smoothing"),
    ("Four-note waves", "wave", "chord"),
    ("Filtered noise", "resonance", "low ▸ high-pass"),
    ("Twin-peak noise", "resonance", "peak spacing"),
    ("Clocked noise", "loop length", "levels"),
    ("Granular cloud", "density", "pitch scatter"),
    ("Particle noise", "density", "pitch scatter"),
    ("Digital modem", "bit rate", "data byte"),
    ("Secret: Morse code", "Morse speed", "static"),
]
CODES = list(G.ALGO_VALUES) + ["????"]
assert len(MODELS) == len(CODES) == 48

# What the pictures that change with a setting show; the skin generator draws each page in every state
STATE = {"shown": 0, "attack": 4, "decay": 9, "bits": 6, "rate": 6, "drift": 0, "signature": 0, "octave": 2,
         "scale": 0, "root": 0}
# The module's own display code for each value of the Setup page's settings
SETUP_CODES = {"bits": G.BITS_VALUES, "rate": G.RATES_VALUES, "drift": G.INTENSITY_VALUES,
               "signature": G.INTENSITY_VALUES, "octave": G.OCTAVE_VALUES, "scale": G.QUANTIZATION_VALUES,
               "root": G.NOTE_VALUES}

# Envelope times per setting, from the module's increment table (one envelope step every 0.25 ms)
ENV_MS = [0.75, 2.57, 7.08, 16.7, 35.3, 68.4, 124, 212, 346, 543, 825, 1219, 1756, 2475, 3422, 4648]
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "third_party", "braids", "resources.cc")


def table(name):
    s = open(SOURCE).read()
    i = s.index(name + "[]")
    return [int(v) for v in re.findall(r"-?\d+", s[s.index("{", i) + 1:s.index("};", i)])]


def ms(v):
    t = ENV_MS[v]
    return "%.1f ms" % t if t < 10 else "%d ms" % round(t) if t < 800 else "%.1f s" % (t / 1000)


# Where each moving part of the control pages is: page -> [dict]. The skin is built from this, so that it matches
# these drawings exactly.
PLACED = {}
_page = None


def start(page):
    global _page
    _page = page
    PLACED[page] = []


def place(kind, key, **info):
    PLACED[_page].append(dict(info, kind=kind, key=key))


# ---------------------------------------------------------------- the segment display

_T = 15          # segment thickness in a 100 x 180 character cell


def _hbar(x0, x1, y):
    h = _T / 2
    return [(x0, y), (x0 + h, y - h), (x1 - h, y - h), (x1, y), (x1 - h, y + h), (x0 + h, y + h)]


def _vbar(x, y0, y1):
    h = _T / 2
    return [(x, y0), (x + h, y0 + h), (x + h, y1 - h), (x, y1), (x - h, y1 - h), (x - h, y0 + h)]


def _diag(x0, y0, x1, y1, w=13):
    d = math.hypot(x1 - x0, y1 - y0)
    px, py = -(y1 - y0) / d * w / 2, (x1 - x0) / d * w / 2
    return [(x0 + px, y0 + py), (x1 + px, y1 + py), (x1 - px, y1 - py), (x0 - px, y0 - py)]


SHAPE = {
    "a": _hbar(12, 88, 10), "d": _hbar(12, 88, 170), "p": _hbar(12, 49, 90), "k": _hbar(51, 88, 90),
    "f": _vbar(10, 12, 89), "e": _vbar(10, 91, 168), "b": _vbar(90, 12, 89), "c": _vbar(90, 91, 168),
    "h": _vbar(50, 19, 82), "m": _vbar(50, 98, 161),
    "g": _diag(23, 25, 40, 76), "j": _diag(77, 25, 60, 76), "n": _diag(23, 155, 40, 104), "l": _diag(77, 155, 60, 104),
}


def seg_width(h, n=4):
    s = h / 180.0
    return n * 100 * s + (n - 1) * 26 * s + 20 * s


def segments(x, y, h, code, color=LIT, dim=UNLIT):
    """Four characters of the 14-segment display, h pixels high, top left at (x, y)."""
    s = h / 180.0
    code = (code + "    ")[:4]
    on, off = [], []
    for i, ch in enumerate(code):
        lit = "" if ch == " " else G.SEGMENTS[ch]
        for name, pts in SHAPE.items():
            p = " ".join("%.1f,%.1f" % (px + 126 * i, py) for px, py in pts)
            (on if name in lit else off).append('<polygon points="%s"/>' % p)
    w = seg_width(h)
    return ('<svg style="position:absolute;left:%dpx;top:%dpx" width="%d" height="%d" viewBox="0 0 %.1f %d" '
            'aria-hidden="true"><g transform="translate(19 0) skewX(-6)"><g fill="%s">%s</g><g fill="%s">%s</g></g></svg>\n'
            % (x, y, math.ceil(w), h, w / s, 180, dim, "".join(off), color, "".join(on)))


def glass(x, y, w, h, radius=12):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;background:%s;border-radius:%dpx"></div>\n'
            % (x, y, w, h, GLASS, radius))


# ---------------------------------------------------------------- ornaments: knots and rope

def _strand(points, w=9, color=ORNAMENT, fill=PANEL):
    d = "M" + "L".join("%.1f %.1f" % p for p in points)
    return ('<path d="%s" stroke="%s" stroke-width="%.1f"/><path d="%s" stroke="%s" stroke-width="%.1f"/>'
            % (d, color, w, d, fill, w - 3.6))


def knot(cx, cy, r, w=13, turn=0):
    """A trefoil knot drawn as rope, with its crossings over and under."""
    n = 360
    pts, z = [], []
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        x = (math.sin(t) + 2 * math.sin(2 * t)) * r / 3
        y = (math.cos(t) - 2 * math.cos(2 * t)) * r / 3
        pts.append((cx + c * x - s * y, cy + s * x + c * y))
        z.append(-math.sin(3 * t))
    runs, start_ = [], 0
    for i in range(1, n + 1):
        if i == n or (z[i] > 0) != (z[start_ + 1] > 0):
            runs.append((z[start_ + 1] > 0, pts[start_:i + 1]))
            start_ = i
    body = "".join(_strand(p, w) for over, p in sorted(runs, key=lambda r_: r_[0]))
    return ('<svg style="position:absolute;left:0;top:0;pointer-events:none" width="1280" height="628" '
            'viewBox="0 0 1280 628" fill="none" aria-hidden="true">%s</svg>\n' % body)


def rope(x0, x1, y, amp=7, period=72, w=7.5):
    """Two cords twisted together."""
    body = []
    half = period / 2
    k = 0
    a = x0
    while a < x1:
        b = min(a + half, x1)
        strands = []
        for sign in (1, -1):
            p = []
            for i in range(13):
                x = a + (b - a) * i / 12
                p.append((x, y + sign * amp * math.cos(math.pi * (x - x0) / half)))
            strands.append(_strand(p, w))
        body.append(strands[k % 2] + strands[1 - k % 2])
        a, k = b, k + 1
    return ('<svg style="position:absolute;left:0;top:0;pointer-events:none" width="1280" height="628" '
            'viewBox="0 0 1280 628" fill="none" aria-hidden="true">%s</svg>\n' % "".join(body))


# ---------------------------------------------------------------- controls

def head(title):
    return (M.HEAD % title).replace("background:#E6E3DC", "background:" + PANEL)


def knob(x, y, size, value, color=INK, look="main"):
    """look: main (arc from the left) or centre (arc from noon)."""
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


def dial(key, x, y, size, value, color=INK, look="main"):
    style = look if look == "centre" else {INK: "ink", PINK: "pink", TEAL: "blue"}[color]
    place("knob", key, x=x, y=y, size=size, style=style)
    return knob(x, y, size, value, color, look)


def atten_dial(key, x, y, size, value, color=PINK):
    place("knob", key, x=x, y=y, size=size, style="atten" if color == PINK else "atten_blue")
    M.RED = color                      # the arc and pointer take the colour of the control they belong to
    out = M.knob(x, y, size, value, "atten")
    M.RED = PINK
    return out


def readout(key, cx, y, shown, w=140):
    place("readout", key, x=cx - w // 2, y=y + 3, w=w, h=22)
    return text(cx - w // 2, y, shown, 20, 600, w, "#0F6A5F", kind="val")


def pill(x, y, w, name, color, size=20):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;display:flex;justify-content:center">'
            '<span style="background:%s;color:#FFFFFF;border-radius:8px;font-size:%dpx;font-weight:700;letter-spacing:2px;'
            'line-height:%dpx;padding:0 12px;white-space:nowrap">%s</span></div>\n' % (x, y, w, color, size, size + 8, name))


def hint(x, y, w, s, key=None):
    if key:
        place("hint", key, x=x + 2, y=y - 1, w=w - 4, h=23)
    return text(x, y, s, 16, 600, w, GREY, kind="hint" if key else None)


def cell(box, key, name, sub, value, shown, color=None, look="main", size=96):
    """Heading, hint, knob and value, stacked and centred in the box."""
    x, y, w, h = box
    out = pill(x, y, w, name, color) if color else text(x, y + 2, name, 21, 700, w, space=2)
    out += hint(x, y + 30, w, sub)
    top = y + h - size - 24
    out += dial(key, x + (w - size) // 2, top, size, value, color or INK, look)
    return out + readout(key, x + w // 2, y + h - 25, shown)


def segment_group(key, options, x, y, w, h, on=0, gap=10, size=21):
    out = ""
    bw = (w - gap * (len(options) - 1)) / len(options)
    for i, name in enumerate(options):
        place("segment", key, option=i, x=int(x + i * (bw + gap)), y=y, w=int(bw), h=h, label=name)
        out += button(int(x + i * (bw + gap)), y, int(bw), h, name, i == on,
                      ";font-size:%dpx%s" % (size, "" if i == on else ";background:#FFFFFF"))
    return out


def rail(voices=1, plate=True):
    """Play, hold and the voice count: the same place on every control page."""
    place("play", "play", x=12, y=30, w=176, h=170)
    place("hold", "hold", x=12, y=216, w=176, h=96)
    out = ('<div style="position:absolute;left:203px;top:20px;width:3px;height:590px;background:#D9DAD6"></div>\n')
    out += button(12, 30, 176, 170, "PLAY", False,
                  ";font-size:30px;letter-spacing:3px;background:#FFFFFF;border-radius:85px")
    out += button(12, 216, 176, 96, "HOLD", False,
                  ";font-size:28px;letter-spacing:3px;background:#FFFFFF;border-color:%s;color:%s" % (PINK, PINK))
    out += text(12, 332, "VOICES", 21, 700, 176, space=2)
    out += text(12, 362, "notes at once", 16, 600, 176, GREY)
    for i in range(4):
        x, y = 12 + 92 * (i % 2), 394 + 74 * (i // 2)
        place("segment", "voices", option=i, x=x, y=y, w=84, h=64, label=str(i + 1))
        out += button(x, y, 84, 64, str(i + 1), i == voices - 1,
                      ";font-size:26px%s" % ("" if i == voices - 1 else ";background:#FFFFFF"))
    if plate:
        out += text(12, 552, "KNOTS", 40, 700, 176, space=6)
        out += text(12, 598, "DIGITAL VOICE", 13, 600, 176, TEAL, space=3)
    return out


def outline(box):
    x, y, w, h = (int(n) for n in box.split())
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;box-sizing:border-box;'
            'border:3px solid %s;border-radius:16px"></div>\n' % (x, y, w, h, ORANGE))


# Q-Link columns of each control page (outline boxes, in column order); the first one is drawn in the mockup
QL_OSC = ["710 28 566 210", "212 242 800 180", "212 424 1064 198"]
QL_ENV = ["214 240 528 200", "744 240 530 200"]
QL_SETUP = ["214 28 1060 296", "214 328 797 294"]


# ---------------------------------------------------------------- pages

def oscillator_page():
    start("Oscillator")
    h = head("Knots oscillator page") + rope(214, 1274, 13) + rail(plate=False)
    h += knot(515, 505, 82, 13, 90) + knot(1055, 505, 82, 13, -90)

    # display, model, level
    place("display", "model", x=220, y=36, w=468, h=150)
    h += glass(220, 36, 468, 150)
    h += segments(int(220 + (468 - seg_width(112)) / 2), 55, 112, CODES[STATE["shown"]])
    place("hint", "model_name", x=222, y=198, w=300, h=24)
    h += text(222, 196, MODELS[0][0], 22, 700, kind="hint")
    h += text(458, 200, "tap the display to choose", 15, 600, 230, GREY)
    h += ('<div style="position:absolute;left:694px;top:110px;width:26px;border-top:4px dotted %s"></div>\n' % INK)
    h += text(722, 40, "MODEL", 21, 700, 132, space=2)
    h += hint(722, 66, 132, "turn to browse")
    h += dial("model", 735, 98, 106, 0.0)
    h += readout("model", 788, 207, "1 / 48", 120)
    h += text(860, 40, "MODEL MOD", 18, 700, 128, space=1)
    h += hint(860, 66, 128, "LFO depth")
    h += atten_dial("att_model", 884, 112, 80, 0.5)
    h += text(860, 196, "− ATT +", 15, 600, 128, GREY)
    h += cell((996, 38, 138, 192), "velocity", "VELOCITY", "touch ▸ level", 0.0, "0 %", size=96)
    h += cell((1134, 38, 140, 192), "volume", "VOLUME", "output", 0.9, "0.0 dB", size=96)

    # tuning row
    h += cell((220, 246, 260, 172), "fine", "FINE", "± 1 semitone", 0.5, "+0.00", look="centre")
    h += cell((480, 246, 260, 172), "coarse", "COARSE", "± 4 octaves", 0.5, "0 st", look="centre")
    h += text(740, 248, "FM", 21, 700, 260, space=2)
    h += hint(740, 276, 260, "pitch mod depth")
    h += atten_dial("fm", 822, 298, 96, 0.5)
    h += text(800, 393, "− ATT +", 17, 600, 140, GREY)
    h += text(1016, 284, "KNOTS", 58, 700, 256, space=8)
    h += text(1016, 358, "48 WAYS TO TIE A WAVE", 14, 600, 256, TEAL, space=2)

    # timbre and colour
    for x, key, name, color, desc, value in ((220, "timbre", "TIMBRE", TEAL, MODELS[0][1], 0.5),
                                             (780, "color", "COLOR", PINK, MODELS[0][2], 0.28)):
        h += pill(x, 476, 200, name, color, 24)
        h += hint(x, 520, 200, desc, key)
        h += dial(key, x + 230, 440, 130, value, color)
        h += readout(key, x + 295, 586, "%d %%" % round(value * 100))
    h += atten_dial("att_timbre", 636, 462, 92, 0.72, TEAL)
    h += text(612, 553, "− ATT +", 15, 600, 140, GREY)
    h += pill(606, 580, 152, "MODULATION", TEAL, 16)
    h += atten_dial("att_color", 1164, 462, 92, 0.5)
    h += text(1140, 553, "− ATT +", 15, 600, 140, GREY)
    h += pill(1136, 580, 148, "COLOR MOD", PINK, 16)
    return h + outline(QL_OSC[0]) + M.TAIL


def model_page(selected=0):
    """selected: the cell with the orange frame, "all" for every cell, None for none."""
    h = head("Knots model list") + text(0, 6, "CHOOSE A MODEL", 22, 700, 1280, space=4)
    for i, code in enumerate(CODES):
        c, r = i % 8, i // 8
        x, y = 13 + 157 * c, 44 + 97 * r
        on = selected == "all" or i == selected
        h += glass(x, y, 153, 93, 10)
        if on:
            h += ('<div style="position:absolute;left:%dpx;top:%dpx;width:153px;height:93px;box-sizing:border-box;'
                  'border:4px solid %s;border-radius:10px"></div>\n' % (x, y, ORANGE))
        h += segments(int(x + (153 - seg_width(50)) / 2), y + 10, 50, code)
        name = MODELS[i][0]
        small = ";letter-spacing:-0.3px" if len(name) > 19 else ""
        h += ('<div class="t c" style="left:%dpx;top:%dpx;width:153px;font-size:14px;font-weight:600;color:#C9D6CC%s">%s</div>\n'
              % (x, y + 68, small, name))
    return h + M.TAIL


def curve(x0, x1, y0, y1, rising):
    """The envelope's own curve shape between two points."""
    expo = table("lut_env_expo")
    pts = []
    for i in range(65):
        v = expo[i * 4] / 65535.0
        level = v if rising else 1 - v
        pts.append((x0 + (x1 - x0) * i / 64, y1 - (y1 - y0) * level))
    return pts


def envelope_page():
    start("Envelope")
    attack, decay = STATE["attack"], STATE["decay"]
    h = head("Knots envelope page") + rope(214, 1274, 13) + rail()
    h += glass(220, 30, 1048, 200)
    peak, top, base = 656, 62, 208
    place("picture", "attack", x=236, y=54, w=peak - 236, h=162)
    place("picture", "decay", x=peak, y=54, w=1252 - peak, h=162)
    wa = 10 + (peak - 246) * attack / 15.0
    wd = 10 + (1244 - peak - 10) * decay / 15.0
    pts = [(240, base)] + curve(peak - wa, peak, top, base, True) + curve(peak, peak + wd, top, base, False) + [(1248, base)]
    d = "M" + "L".join("%.1f %.1f" % p for p in pts)
    h += ('<svg style="position:absolute;left:0;top:0" width="1280" height="628" viewBox="0 0 1280 628" fill="none" '
          'aria-hidden="true"><line x1="%d" y1="48" x2="%d" y2="218" stroke="%s" stroke-width="2" stroke-dasharray="4 7"/>'
          '<path d="%s" stroke="%s" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/></svg>\n'
          % (peak, peak, "#2C6B3D", d, LIT))
    h += text(240, 40, "ATTACK", 15, 700, color="#9CC7A8", space=2)
    h += text(1120, 40, "DECAY", 15, 700, 128, "#9CC7A8", space=2)

    for i, (key, name, sub, value, shown, color) in enumerate((
            ("attack", "ATTACK", "0 – 15", attack / 15, "%d · %s" % (attack, ms(attack)), None),
            ("decay", "DECAY", "0 – 15", decay / 15, "%d · %s" % (decay, ms(decay)), None),
            ("trig_delay", "DELAY", "before the strike", 1 / 6, "125 µs", None),
            ("env_fm", "▸ PITCH", "envelope amount", 0.0, "0", INK),
            ("env_timbre", "▸ TIMBRE", "envelope amount", 6 / 15, "6", TEAL),
            ("env_color", "▸ COLOR", "envelope amount", 0.0, "0", PINK))):
        h += cell((220 + 175 * i + (2 if i > 2 else 0), 248, 172, 186), key, name, sub, value, shown, color)
    h += '<div style="position:absolute;left:224px;top:448px;width:1044px;height:2px;background:#CFCBC1"></div>\n'
    for i, (key, name, sub, options, on) in enumerate((
            ("level", "LEVEL", "how loudness is shaped", ("Key gate", "Envelope"), 1),
            ("trig", "TRIGGER", "Auto: also on pitch changes", ("Notes", "Auto"), 0),
            ("newnote", "NEW NOTE", "1 voice, while a key is held", ("Strike again", "Slur"), 0))):
        x = 220 + 352 * i
        h += text(x, 464, name, 21, 700, 344, space=2)
        h += hint(x, 496, 344, sub)
        h += segment_group(key, options, x + 4, 530, 336, 76, on)
    return h + outline(QL_ENV[0]) + M.TAIL


def mini(key, cx, y, code, h=44):
    w = int(seg_width(h)) + 28
    place("display", key, x=cx - w // 2, y=y, w=w, h=h + 20)
    return glass(cx - w // 2, y, w, h + 20, 8) + segments(int(cx - seg_width(h) / 2), y + 10, h, code)


def setup_page():
    start("Setup")
    h = head("Knots setup page") + rope(214, 1274, 13) + rail()

    def setting(c, r, key, name, sub, value, extra=None):
        code = SETUP_CODES[key][STATE[key]]
        x, y = 220 + 263 * c, 36 + 300 * r
        out = text(x, y + 2, name, 22, 700, 263, space=2) + hint(x, y + 32, 263, sub)
        out += mini(key, x + 131, y + 60, code)
        out += dial(key, x + 79, y + 134, 104, value)
        if extra:
            out += readout(key, x + 131, y + 244, extra, 220)
        return out

    h += setting(0, 0, "bits", "BITS", "bit depth", 1.0)
    h += setting(1, 0, "rate", "RATE", "sample rate", 1.0)
    h += setting(2, 0, "drift", "DRIFT", "wandering pitch", 0.0)
    h += setting(3, 0, "signature", "SIGNATURE", "adds its own distortion", 0.0)
    h += setting(0, 1, "octave", "OCTAVE", "transpose", 0.5)
    h += setting(1, 1, "scale", "SCALE", "notes snap to it", 0.0, "Off")
    h += setting(2, 1, "root", "ROOT", "of the scale", 0.0)
    x = 220 + 263 * 3
    h += '<div style="position:absolute;left:%dpx;top:340px;width:2px;height:268px;background:#CFCBC1"></div>\n' % (x - 2)
    h += text(x, 338, "RANGE", 22, 700, 260, space=2)
    h += hint(x, 368, 260, "pitch or slow wobble")
    h += segment_group("range", ("Normal", "440 Hz", "LFO"), x + 8, 400, 246, 62, 0, 8, 19)
    h += text(x, 486, "FLATTEN", 22, 700, 260, space=2)
    h += hint(x, 516, 260, "vintage tuning at the extremes")
    h += segment_group("flatten", ("Off", "On"), x + 8, 548, 246, 62, 0, 8, 21)
    return h + outline(QL_SETUP[0]) + M.TAIL


# ---------------------------------------------------------------- LFO pages

DESTS = ["None", "FM (Pitch)", "Timbre", "Color", "Model", "Trigger"]
NOTES = {"FM (Pitch)": "depth set by the FM knob", "Model": "depth set by the Model Mod knob",
         "Timbre": "depth: Amount × Modulation knob", "Color": "depth: Amount × Color Mod knob"}


def lfo(col, n, dest, shape, mode, follow, speed, caption, speed_text, amount):
    out = M.lfo(col, n, dest, shape, mode, follow, speed, caption, speed_text, amount)
    if dest in NOTES:
        out += text(32 + 316 * col, 366, NOTES[dest], 15, 600, 268, GREY, kind="hint")
    return out


def lfo_page():
    h = M.HEAD % "Knots LFO 1 to 4"
    h += lfo(0, 1, "Timbre", 0, 0, False, 0.30, "SPEED", "0.18 Hz", 0.60)
    h += lfo(1, 2, "Trigger", 2, 1, False, 0.69, "DIVISION", "1/16", 0.50)
    h += lfo(2, 3, "FM (Pitch)", 1, 2, True, 0.5, "RATIO", "× 2.00", 0.35)
    h += lfo(3, 4, "Model", 3, 1, False, 0.38, "DIVISION", "1/2", 0.45)
    return h + M.TAIL


def lfo_open_page():
    h = M.HEAD % "Knots LFO 5 to 8, drop-down open"
    h += lfo(0, 5, "Color", 0, 0, False, 0.22, "SPEED", "0.10 Hz", 0.40)
    h += lfo(1, 6, "Timbre", 3, 1, False, 0.38, "DIVISION", "1/2", 0.55)
    h += lfo(2, 7, "Color", 4, 1, False, 0.5, "DIVISION", "1/4", 0.50)
    h += lfo(3, 8, "None", 0, 2, False, 0.5, "SPEED", "141 Hz", 0.50)
    x = 664
    h += ('<div style="position:absolute;left:%dpx;top:148px;width:272px;height:316px;box-sizing:border-box;'
          'background:#FFFFFF;border:2px solid #23282B;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18)">'
          '</div>\n' % (x - 2))
    for i, name in enumerate(DESTS):
        on = name == "Color"
        h += button(x, 150 + 52 * i, 268, 52, name, on,
                    ";border:0;border-bottom:1px solid #CFCBC1;border-radius:0;justify-content:flex-start;padding:0 16px;"
                    "font-size:21px;font-weight:600%s" % ("" if on else ";background:#FFFFFF"))
    return h + M.TAIL


PAGES = (("KnotsOscillator", oscillator_page), ("KnotsModels", model_page), ("KnotsEnvelope", envelope_page),
         ("KnotsSetup", setup_page), ("KnotsLfoA", lfo_page), ("KnotsLfoB", lfo_open_page))

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, page in PAGES:
        open(os.path.join(out, name + ".dc.html"), "w").write(page())
    print("wrote %d artboards to" % len(PAGES), out)
