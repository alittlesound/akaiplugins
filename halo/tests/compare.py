#!/usr/bin/env python3
"""Plays random cases through Halo's engine and the same resonator input through the module's unchanged code
(Emilie Gillet's eurorack repository at f4cfa7697095a28d292bff758beb51deb49b5a86, with stmlib at
e3bd7c9cc00e4364166f9905c0509b6ffd0535ec), and checks that every sample
agrees.   python3 tests/compare.py [cases]   (EURORACK: the original code; OUT: build folder)"""
import os
import subprocess
import sys


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODULE = os.environ.get("EURORACK", os.path.join(ROOT, "..", "..", "eurorack"))
MPCVST = os.environ.get("MPCVST", os.path.join(ROOT, "..", "..", "mpc-vst-plugins"))
OUT = os.environ.get("OUT", os.path.join(ROOT, "build", "compare"))
FLAGS = [os.environ.get("CXX", "c++"), "-O1", "-std=gnu++14", "-DTEST", "-w"]


def compile_side(side, sources, includes, output, force_include=None):
    subprocess.run(FLAGS + ["-I" + i for i in includes] + sources + ["-o", output, "-lm"], check=True)


def executable(path):
    return path
SOURCES = ["rings/dsp/part.cc", "rings/dsp/resonator.cc", "rings/dsp/string.cc", "rings/dsp/fm_voice.cc",
           "rings/resources.cc", "stmlib/dsp/units.cc", "stmlib/utils/random.cc"]


def main():
    cases = sys.argv[1] if len(sys.argv) > 1 else "72"
    os.makedirs(OUT, exist_ok=True)
    engine = os.path.join(ROOT, "third_party")
    compile_side("module", [os.path.join(HERE, "compare_module.cc")]
                 + [os.path.join(MODULE, s) for s in SOURCES],
                 [MODULE, HERE], os.path.join(OUT, "module"))
    compile_side("engine", [os.path.join(HERE, "compare_engine.cc")]
                 + [os.path.join(engine, s) for s in SOURCES],
                 [engine, os.path.join(ROOT, "src"), os.path.join(MPCVST, "wrapper"), HERE], os.path.join(OUT, "engine"))
    played = subprocess.run([executable(os.path.join(OUT, "engine")), cases], capture_output=True, check=True).stdout
    result = subprocess.run([executable(os.path.join(OUT, "module"))], input=played, capture_output=True)
    sys.stdout.write(result.stdout.decode())
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
