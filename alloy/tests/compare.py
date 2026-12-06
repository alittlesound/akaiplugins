#!/usr/bin/env python3
"""Plays random sessions through Alloy's engine and replays everything it did to its voice through the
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
SOURCES = ["elements/dsp/part.cc", "elements/dsp/voice.cc", "elements/dsp/exciter.cc",
           "elements/dsp/multistage_envelope.cc", "elements/dsp/ominous_voice.cc", "elements/dsp/resonator.cc",
           "elements/dsp/string.cc", "elements/dsp/tube.cc", "elements/resources.cc", "stmlib/dsp/units.cc",
           "stmlib/utils/random.cc"]


def as_run():
    """The original as the module runs it, where this computer would run it differently. Returns the include folder
    to put first and the string source to build.
    - ominous_voice.h turns a negative float into an unsigned number. The module's processor gives 0 for that (as
      Apple Silicon does); Intel processors wrap it.
    - string.cc can take an index past the end of lut_svf_shift (a strong bow with a short Contour). What the module
      reads there is whatever follows the table in its memory, so nothing can be compared: the copy built here only
      notes when it happens (compare_past_table), and compare_module.cc counts that session apart."""
    folder = os.path.join(OUT, "as-run")
    os.makedirs(os.path.join(folder, "elements", "dsp"), exist_ok=True)
    edits = {
        "ominous_voice.h": [("phase += static_cast<uint32_t>(fm * 2147483648.0f);",
                             "const float fm_phase = fm * 2147483648.0f;\n"
                             "    phase += !(fm_phase > 0.0f) ? 0u : (fm_phase >= 4294967296.0f ? 0xFFFFFFFFu"
                             " : static_cast<uint32_t>(fm_phase));")],
        "string.cc": [("namespace elements {", "extern bool compare_past_table;\n\nnamespace elements {"),
                      ("    float to_infinite = 20.0f * (damping_ - 0.95f);\n",
                       "    float to_infinite = 20.0f * (damping_ - 0.95f);\n"
                       "    if (to_infinite > (255.999f - damping_cutoff) / (128.0f - damping_cutoff))"
                       " compare_past_table = true;\n")],
    }
    for name, changes in edits.items():
        text = open(os.path.join(MODULE, "elements", "dsp", name)).read()
        for old, new in changes:
            assert text.count(old) == 1, (name, old)
            text = text.replace(old, new)
        open(os.path.join(folder, "elements", "dsp", name), "w").write(text)
    return folder, os.path.join(folder, "elements", "dsp", "string.cc")


def main():
    sessions = sys.argv[1] if len(sys.argv) > 1 else "16"
    os.makedirs(OUT, exist_ok=True)
    engine = os.path.join(ROOT, "third_party")
    first, string = as_run()
    compile_side("module", [os.path.join(HERE, "compare_module.cc"), string]
                 + [os.path.join(MODULE, s) for s in SOURCES if not s.endswith("string.cc")],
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
