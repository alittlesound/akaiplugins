#!/usr/bin/env python3
"""Plays the same settings through the module's unchanged code and through the plugin's engine and checks that
every sample agrees.   python3 tests/compare.py [cases per quality and buffer setting]"""
import os
import random
import re
import signal
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.environ.get("EURORACK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "eurorack"))
MPCVST = os.environ.get("MPCVST", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "mpc-vst-plugins"))
OUT = os.path.join(ROOT, "build", "compare")
FLAGS = ["g++", "-O1", "-std=gnu++14", "-fwrapv", "-ffp-contract=off", "-fno-strict-aliasing", "-DTEST", "-w"]
SOURCES = ["beads/dsp/delay_clock.cc", "beads/dsp/delay_controller.cc", "beads/dsp/mu_law.cc",
           "beads/dsp/processor.cc", "beads/dsp/trigger_generator.cc", "beads/resources.cc", "stmlib/dsp/units.cc",
           "stmlib/utils/random.cc"]
BLOCKS = 24000
RATE = [48000, 32000, 48000, 24000]


def build():
    os.makedirs(OUT, exist_ok=True)
    header = open(os.path.join(MODULE, "beads", "cv_reader.h")).read()
    cut = header[header.index("class PotChannel {"):header.index("class CvReader {")]
    cut = cut.replace("PotChannel();", "PotChannel() { }").replace("~PotChannel();", "~PotChannel() { }")
    open(os.path.join(OUT, "pot_channel.h"), "w").write(
        '#include <algorithm>\n#include <math.h>\nnamespace beads {\n' + cut + "}\n")
    tests, src = os.path.join(ROOT, "tests"), os.path.join(ROOT, "src")
    subprocess.run(FLAGS + ["-I" + MODULE, "-I" + tests, "-I" + src, "-I" + OUT, os.path.join(tests, "compare_module.cc")]
                   + [os.path.join(MODULE, s) for s in SOURCES] + ["-o", os.path.join(OUT, "module"), "-lm"], check=True)
    # A second build of the module, with only the guard against its division by zero (see the engine's copy).
    guarded = os.path.join(OUT, "delay_controller_guarded.cc")
    original = open(os.path.join(MODULE, "beads", "dsp", "delay_controller.cc")).read()
    line = "const int num_slices = max_delay_ / slice_duration;"
    assert original.count(line) == 1
    open(guarded, "w").write(original.replace(
        line, "const int num_slices = slice_duration ? max_delay_ / slice_duration : 0;"))
    subprocess.run(FLAGS + ["-I" + MODULE, "-I" + tests, "-I" + src, "-I" + OUT, os.path.join(tests, "compare_module.cc"), guarded]
                   + [os.path.join(MODULE, s) for s in SOURCES if not s.endswith("delay_controller.cc")]
                   + ["-o", os.path.join(OUT, "module_guarded"), "-lm"], check=True)
    third = os.path.join(ROOT, "third_party")
    subprocess.run(FLAGS + ["-I" + third, "-I" + src, "-I" + os.path.join(MPCVST, "wrapper"), "-I" + os.path.join(ROOT, "build"),
                            "-I" + tests, os.path.join(tests, "compare_engine.cc")]
                   + [os.path.join(third, s) for s in SOURCES] + ["-o", os.path.join(OUT, "engine"), "-lm"], check=True)


def exact(raw, attenuverter):
    """Whether a knob setting reads as exactly raw / 65536 in the plugin's single-precision arithmetic."""
    f = np.float32
    want = f(raw) / f(65536)
    pot_max = f(65535) / f(65536)
    knob = f((float(want) - 0.5) * 200 if attenuverter else float(want) / float(pot_max) * 100)
    for _ in range(64):
        got = f(0.5) + knob * f(0.005) if attenuverter else knob * f(0.01) * pot_max
        if attenuverter:
            got = min(max(got, f(0)), pot_max)
        if got == want:
            return True
        knob = np.nextafter(knob, f(1000 if got < want else -1000))
    return False


def snap(raw, attenuverter=False):
    step = 1 if raw < 32768 else -1
    while not exact(raw, attenuverter):
        raw += step
    return raw


def cases(per):
    r = random.Random(20261128)
    raw = lambda: r.choice([0, 65535, 32768, r.randrange(65536), r.randrange(65536), r.randrange(65536)])
    out = []
    for quality in range(4):
        for mono in range(2):
            for n in range(per):
                delay, modulated = n % 3 == 1, n % 2 == 1
                c = [quality, mono, r.randrange(2)]
                knobs = [raw() for _ in range(8)]
                knobs[6] = r.randrange(30000, 65536)          # enough effect in the mix to compare
                if delay:
                    knobs[3] = 65535
                elif knobs[3] > 64000:
                    knobs[3] = 40000
                atts = [32768 if r.random() < 0.4 else r.randrange(65536) for _ in range(8)]
                c += [snap(v) for v in knobs] + [snap(v, True) for v in atts]
                lfos = r.randrange(1, 5) if modulated else 0
                c.append(lfos)
                for i in range(lfos):
                    dest = r.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 10])
                    mode = r.choice([0, 0, 2])
                    c += [dest, r.randrange(5), mode, r.randrange(2), r.randrange(101), r.randrange(10, 101)]
                moves = r.randrange(3)
                c.append(moves)
                for i in range(moves):
                    control = r.choice([0, 1, 2, 4, 5, 6, 7, 9, 11])
                    c += [r.randrange(1000, BLOCKS), control, snap(raw(), control >= 8)]
                freeze = r.random() < 0.4
                on = r.randrange(6000, 16000) if freeze else -1
                c += [on, on + r.randrange(2000, 7000) if freeze and r.random() < 0.6 else -1]
                taps = r.random() < 0.4
                first = r.randrange(500, 9000) if taps else -1
                c += [first, first + r.randrange(1500, 8000) if taps else -1, r.randrange(1, 2 ** 31)]
                out.append(c)
    return out


def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    build()
    todo = cases(per)
    differ, quiet, peak, worst, stopped = [], 0, 0.0, 0.0, 0
    for i, c in enumerate(todo):
        text = (" ".join(map(str, c)) + "\n").encode()
        got = {}
        for name in ("module", "engine"):
            p = subprocess.run([os.path.join(OUT, name)], input=text, capture_output=True)
            if name == "module" and p.returncode == -signal.SIGFPE:
                stopped += 1
                p = subprocess.run([os.path.join(OUT, "module_guarded")], input=text, capture_output=True)
            assert p.returncode == 0, (name, p.returncode, c)
            got[name] = np.frombuffer(p.stdout, np.float32)
            assert len(got[name]) == BLOCKS * 2 * (RATE[c[0]] // 4000), (name, len(got[name]))
        a, b = got["module"], got["engine"]
        assert np.isfinite(a).all() and np.isfinite(b).all(), c
        peak = max(peak, float(np.abs(a).max()))
        quiet += float(np.abs(a[len(a) // 2:]).max()) < 0.01
        d = float(np.abs(a - b).max())
        worst = max(worst, d)
        if not np.array_equal(a, b):
            differ.append((i, d, int(np.nonzero(a != b)[0][0]), int((a != b).sum()), c))
    print("%d cases, 6 s each: %d differ; largest difference %.2g; peak %.3f; %d cases nearly silent in their second half"
          % (len(todo), len(differ), worst, peak, quiet))
    print("%d cases divide by zero in the module's unchanged code on this computer; those used the guarded build" % stopped)
    for item in differ[:12]:
        print("  case %d: max diff %.3g, first at %d, %d samples; %s" % item)
    sys.exit(1 if differ else 0)


if __name__ == "__main__":
    main()
