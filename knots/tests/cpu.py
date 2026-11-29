"""Processor load, four voices with LFOs working, every model, on this PC (for comparing models and plugins)."""
import json
import os
import time

import engine as E

names = next(p for p in json.load(open(os.path.join(E.ROOT, "params.json")))["params"] if p["key"] == "model")["options"]
res = []
for m in range(48):
    h = E.Knots(model=m, voices=3, lfo1_dest=2, att_timbre=50, lfo2_dest=3, att_color=50, lfo3_dest=1, fm=30)
    for l in range(4, 9):
        h.set(**{"lfo%d_dest" % l: 2, "lfo%d_mode" % l: 2})
    h.snap()
    for n in (48, 55, 64, 95):
        h.on(n)
    h.run(0.2)
    worst = 0
    for _ in range(10):
        t = time.time()
        h.run(1.0)
        worst = max(worst, (time.time() - t) * 100)
    # turn everything down: fading values must not slow things
    h.set(att_timbre=0, att_color=0, fm=0, volume=-60)
    h.run(3.0)
    t = time.time()
    h.run(2.0)
    quiet = (time.time() - t) / 2 * 100
    res.append((worst, quiet, names[m]))
    h.close()
res.sort(reverse=True)
print("heaviest:", ", ".join("%s %.1f%%" % (n, w) for w, q, n in res[:4]))
print("average %.1f%%, heaviest after fading out %.1f%%" % (sum(r[0] for r in res) / 48, max(r[1] for r in res)))
