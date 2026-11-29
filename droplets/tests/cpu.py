"""Processor load with the effect working hard, on this PC (for comparing settings and plugins)."""
import time

import engine as E

x = E.noise(4.0)
res = []
for q in range(4):
    for c in range(2):
        for name, kw in (("dense grains", dict(density=100, size=75, shape=70, reverb=60, feedback=60, drywet=60)),
                         ("dense, 12 LFOs", dict(density=100, size=75, reverb=60, pitch=80, att_pitch=40, att_time=60,
                                                 **{"lfo%d_%s" % (n, k): v for n in range(1, 13) for k, v in
                                                    (("dest", 1 + (n - 1) % 10), ("mode", 2), ("speed", 80))})),
                         ("delay", dict(size=100, density=20, time=100, reverb=60, feedback=60, pitch=80))):
            h = E.Droplets(quality=q, channels=c, **kw)
            h.snap()
            h.run(x)
            worst = 0
            for _ in range(3):
                t = time.time()
                h.run(x)
                worst = max(worst, (time.time() - t) / 4 * 100)
            h.set(input=-60, feedback=0, drywet=0)                  # fading values must not slow things
            h.run(E.silence(8.0))
            t = time.time()
            h.run(x)
            quiet = (time.time() - t) / 4 * 100
            res.append((worst, quiet, "q%d c%d %s" % (q, c, name)))
            h.close()
res.sort(reverse=True)
for w, q, n in res[:6]:
    print("%.2f %%  (after fading out %.2f %%)  %s" % (w, q, n))
print("average %.2f %%, heaviest after fading out %.2f %%" % (sum(r[0] for r in res) / len(res), max(r[1] for r in res)))
