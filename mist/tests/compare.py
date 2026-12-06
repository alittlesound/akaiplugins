#!/usr/bin/env python3
"""Plays random sessions through Mist's engine and replays everything it did to its granular processor through the
module's unchanged code (Emilie Gillet's eurorack repository at f4cfa7697095a28d292bff758beb51deb49b5a86, with stmlib at
e3bd7c9cc00e4364166f9905c0509b6ffd0535ec), checking
that every sample agrees. Two lines of the original are built as the module runs them: see as_run().   python3 tests/compare.py [sessions]   (EURORACK: the original code; OUT: build folder)"""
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
SOURCES = ["clouds/dsp/correlator.cc", "clouds/dsp/granular_processor.cc", "clouds/dsp/mu_law.cc",
           "clouds/dsp/pvoc/frame_transformation.cc", "clouds/dsp/pvoc/phase_vocoder.cc", "clouds/dsp/pvoc/stft.cc",
           "clouds/resources.cc", "stmlib/dsp/units.cc", "stmlib/dsp/atan.cc", "stmlib/utils/random.cc"]


def as_run():
    """The original as the module runs it, where this computer would run it differently. Returns the include folder
    to put first and the correlator source to build.
    - correlator.cc shifts a 32-bit word by 32 when the offset is 0. The module's processor gives 0 for that; this
      computer's gives the word unchanged.
    - window.h lost the line `done_ = false;` in 2023, when two clean-up commits each removed one of a doubled line
      and both were merged. The module's firmware has it."""
    folder = os.path.join(OUT, "as-run")
    os.makedirs(os.path.join(folder, "clouds", "dsp"), exist_ok=True)
    edits = {
        "correlator.cc": ("destination_bits |= destination[i + 1] >> (32 - offset_bits);",
                          "destination_bits |= offset_bits ? destination[i + 1] >> (32 - offset_bits) : 0;"),
        "window.h": ("    phase_ = 0;\n    regenerated_ = false;",
                     "    phase_ = 0;\n    done_ = false;\n    regenerated_ = false;"),
    }
    for name, (old, new) in edits.items():
        text = open(os.path.join(MODULE, "clouds", "dsp", name)).read()
        assert text.count(old) == 1, name
        open(os.path.join(folder, "clouds", "dsp", name), "w").write(text.replace(old, new))
    return folder, os.path.join(folder, "clouds", "dsp", "correlator.cc")


def main():
    sessions = sys.argv[1] if len(sys.argv) > 1 else "16"
    os.makedirs(OUT, exist_ok=True)
    engine = os.path.join(ROOT, "third_party")
    first, correlator = as_run()
    compile_side("module", [os.path.join(HERE, "compare_module.cc"), correlator]
                 + [os.path.join(MODULE, s) for s in SOURCES if not s.endswith("correlator.cc")],
                 [first, MODULE, HERE], os.path.join(OUT, "module"))
    compile_side("engine", [os.path.join(HERE, "compare_engine.cc")]
                 + [os.path.join(engine, s) for s in SOURCES],
                 [engine, os.path.join(ROOT, "src"), os.path.join(MPCVST, "wrapper"), HERE], os.path.join(OUT, "engine"))
    played = subprocess.run([executable(os.path.join(OUT, "engine")), sessions], capture_output=True, check=True).stdout
    result = subprocess.run([executable(os.path.join(OUT, "module"))], input=played, capture_output=True)
    sys.stdout.write(result.stdout.decode())
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
