#!/usr/bin/env python3
"""Plays the same settings through the module's unchanged code and through the plugin's voice and checks that
every sample agrees.   python3 tests/compare.py [cases per model]"""
import os
import random
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.environ.get("EURORACK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "eurorack"))
MPCVST = os.environ.get("MPCVST", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "mpc-vst-plugins"))
OUT = os.path.join(ROOT, "build", "compare")
FLAGS = ["g++", "-O1", "-std=gnu++14", "-fwrapv", "-ffp-contract=off", "-fno-strict-aliasing", "-DTEST", "-w"]
SOURCES = ["analog_oscillator.cc", "digital_oscillator.cc", "macro_oscillator.cc", "quantizer.cc", "resources.cc"]
BLOCKS = 2000


def build():
    os.makedirs(OUT, exist_ok=True)
    subprocess.run(FLAGS + ["-I" + MODULE, "-I" + os.path.join(ROOT, "tests"), os.path.join(ROOT, "tests", "compare_module.cc")]
                   + [os.path.join(MODULE, "braids", s) for s in SOURCES]
                   + [os.path.join(MODULE, "stmlib", "utils", "random.cc"), "-o", os.path.join(OUT, "module")], check=True)
    third = os.path.join(ROOT, "third_party")
    subprocess.run(FLAGS + ["-I" + third, "-I" + os.path.join(ROOT, "src"), "-I" + MPCVST + "/wrapper",
                            "-I" + os.path.join(ROOT, "tests"), os.path.join(ROOT, "tests", "compare_engine.cc")]
                   + [os.path.join(third, "braids", s) for s in SOURCES]
                   + [os.path.join(third, "stmlib", "utils", "random.cc"),
                      "-o", os.path.join(OUT, "engine"), "-lm"], check=True)


def cases(per_model):
    r = random.Random(20261128)
    out = []
    for model in range(48):
        for n in range(per_model):
            plain = n == 0
            amount = lambda: 0 if plain or r.random() < 0.6 else r.randrange(16)
            c = [model, r.randrange(36, 97), 0 if plain else r.randrange(-12, 13), 0 if plain else r.randrange(-100, 101),
                 r.randrange(32768), r.randrange(32768), r.randrange(16), r.randrange(16),
                 0 if plain else r.randrange(2), amount(), amount(), amount(),
                 6 if plain else r.randrange(7), 6 if plain else r.randrange(7), 0 if plain else r.randrange(5),
                 0 if plain else r.randrange(5), 0 if plain else r.randrange(2), 0 if plain else r.randrange(49),
                 r.randrange(12), 2 if plain else r.randrange(1, 4), r.randrange(1, 2 ** 31)]
            out.append(c)
    return out


def past_a_table(c):
    """The two places where the original reads past the end of a table and the plugin stops at the end instead:
    "Flute" above note 127, and "Wave line" at the very top of Timbre."""
    model, note, coarse, timbre, env_t, env_fm, octave = c[0], c[1], c[2], c[4], c[9], c[11], c[19]
    if model == 31:
        return note + 7 + coarse + (octave - 2) * 12 + (65535 * env_fm >> 7) / 128.0 + 1 >= 128
    return model == 39 and min(32767, timbre + (65535 * env_t >> 5)) >= 32256


def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    build()
    todo = cases(per)
    text = "".join(" ".join(map(str, c)) + "\n" for c in todo).encode()
    got = {}
    for name in ("module", "engine"):
        p = subprocess.run([os.path.join(OUT, name)], input=text, capture_output=True, check=True)
        got[name] = np.frombuffer(p.stdout, np.int16).reshape(len(todo), BLOCKS * 24)
    differ = [i for i in range(len(todo)) if not np.array_equal(got["module"][i], got["engine"][i])]
    bad = [i for i in differ if not past_a_table(todo[i])]
    silent = sorted({todo[i][0] for i in range(len(todo))
                     if todo[i][8] == 0 and np.abs(got["module"][i].astype(int)).max() == 0})
    print("%d cases, %d samples each: %d differ unexpectedly (%d where the original reads past a table); peak %d; "
          "models silent with the level open: %s" % (len(todo), BLOCKS * 24, len(bad), len(differ) - len(bad),
                                                     np.abs(got["module"].astype(int)).max(), silent))
    for i in bad[:10]:
        d = np.nonzero(got["module"][i] != got["engine"][i])[0]
        print("  case", i, todo[i], "first differs at sample", d[0], "count", len(d))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
