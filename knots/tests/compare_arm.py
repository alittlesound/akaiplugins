#!/usr/bin/env python3
"""compare.py with the plugin's voice compiled for the MPC's processor (run under qemu) against the module's code.
Run tests/compare.py first (it builds the reference)."""
import os
import subprocess
import sys

import numpy as np

import compare as c

ARM = os.path.join(c.ROOT, "build", "arm")
SOURCES = [os.path.join(c.ROOT, "third_party", "braids", s) for s in c.SOURCES]


def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    os.makedirs(ARM, exist_ok=True)
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=c.ROOT + "/.zig-cache", ZIG_LOCAL_CACHE_DIR=c.ROOT + "/.zig-cache")
    subprocess.run(["python3", "-m", "ziglang", "c++", "-target", "aarch64-linux-gnu.2.31", "-O2", "-fwrapv",
                    "-ffp-contract=off", "-fno-sanitize=undefined", "-fno-strict-aliasing", "-std=gnu++14",
                    "-fno-exceptions", "-fno-rtti", "-DTEST", "-w", "-I" + c.ROOT + "/third_party", "-I" + c.ROOT + "/src",
                    "-I" + c.ROOT + "/tests", "-I" + c.MPCVST + "/wrapper", c.ROOT + "/tests/compare_engine.cc"] + SOURCES
                   + [c.ROOT + "/third_party/stmlib/utils/random.cc", "-lm", "-o", ARM + "/compare_engine"],
                   check=True, env=env)
    todo = c.cases(per)
    text = "".join(" ".join(map(str, x)) + "\n" for x in todo).encode()

    def run(cmd):
        out = subprocess.run(cmd, input=text, capture_output=True, check=True).stdout
        return np.frombuffer(out, np.int16).reshape(len(todo), -1)

    ref = run([c.OUT + "/module"])
    got = run(["qemu-aarch64", "-L", "/usr/aarch64-linux-gnu", ARM + "/compare_engine"])
    differ = [i for i in range(len(todo)) if not np.array_equal(ref[i], got[i])]
    bad = [i for i in differ if not c.past_a_table(todo[i])]
    print("ARM: %d cases, %d differ unexpectedly (%d where the original reads past a table)"
          % (len(todo), len(bad), len(differ) - len(bad)))
    for i in bad[:5]:
        print("  case", todo[i], "first differs at sample", np.nonzero(ref[i] != got[i])[0][0])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
