#!/usr/bin/env python3
"""compare.py with both the plugin's engine and the module's code compiled for the MPC's processor (run under qemu).
Run tests/compare.py first (it writes a header both builds need).   python3 tests/compare_arm.py [cases per setting]"""
import os
import subprocess
import sys

import numpy as np

import compare as c

ARM = os.path.join(c.ROOT, "build", "arm")


def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    os.makedirs(ARM, exist_ok=True)
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=c.ROOT + "/.zig-cache", ZIG_LOCAL_CACHE_DIR=c.ROOT + "/.zig-cache")
    third = c.ROOT + "/third_party"
    third = c.ROOT + "/third_party"
    base = ["python3", "-m", "ziglang", "c++", "-target", "aarch64-linux-gnu.2.31", "-O2", "-fwrapv", "-ffp-contract=off",
            "-fno-sanitize=undefined", "-fno-strict-aliasing", "-std=gnu++14", "-fno-exceptions", "-fno-rtti",
            "-fno-threadsafe-statics", "-DNDEBUG", "-DTEST", "-w", "-I" + c.ROOT + "/tests", "-I" + c.ROOT + "/src"]
    # the plugin's engine, with the compiler settings of build.sh
    subprocess.run(base + ["-I" + third, "-I" + c.ROOT + "/build", "-I" + c.MPCVST + "/wrapper",
                           c.ROOT + "/tests/compare_engine.cc"] + [os.path.join(third, s) for s in c.SOURCES]
                   + ["-lm", "-o", ARM + "/compare_engine"], check=True, env=env)
    # the module's unchanged code, built for the same processor (which, like the module's, gets through its division
    # by zero)
    subprocess.run(base + ["-I" + c.MODULE, "-I" + c.OUT, c.ROOT + "/tests/compare_module.cc"]
                   + [os.path.join(c.MODULE, s) for s in c.SOURCES] + ["-lm", "-o", ARM + "/compare_module"],
                   check=True, env=env)
    todo = c.cases(per)
    extra = c.cases(30)[127]            # the one that divides by zero in the module's unchanged code
    todo.append(extra)
    differ, worst = [], 0.0
    for i, case in enumerate(todo):
        text = (" ".join(map(str, case)) + "\n").encode()
        qemu = ["qemu-aarch64", "-L", "/usr/aarch64-linux-gnu"]
        p = subprocess.run(qemu + [ARM + "/compare_module"], input=text, capture_output=True, check=True)
        q = subprocess.run(qemu + [ARM + "/compare_engine"], input=text, capture_output=True, check=True)
        a, b = np.frombuffer(p.stdout, np.float32), np.frombuffer(q.stdout, np.float32)
        assert len(a) == len(b) and np.isfinite(b).all(), case
        if not np.array_equal(a, b):
            differ.append((i, float(np.abs(a - b).max()), int(np.nonzero(a != b)[0][0]), int((a != b).sum()), case))
            worst = max(worst, differ[-1][1])
    print("ARM: %d cases, %d differ; largest difference %.3g" % (len(todo), len(differ), worst))
    for item in differ[:10]:
        print("  case %d: max diff %.3g, first at %d, %d samples; %s" % item)
    sys.exit(1 if differ else 0)


if __name__ == "__main__":
    main()
