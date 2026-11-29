"""A first listen: every resonator model with each exciter, level, pitch and speed."""
import time

import numpy as np

import engine as E

E.api()
for model in range(4):
    for name, p in (("strike", dict(strike=80)), ("bow", dict(strike=0, bow=80, contour=80)),
                    ("blow", dict(strike=0, blow=70, contour=80))):
        E.api().seed(1)
        h = E.Alloy(model=model, **p)
        h.snap()
        silent = E.rms(h.run(0.2))
        h.on(60)
        t = time.time()
        a = h.run(1.0)
        cpu = (time.time() - t) / 1.0
        h.off(60)
        b = h.run(2.0)
        c = h.run(1.0)
        mono = a.sum(1)
        print("%d %-6s idle %.5f  held rms %.3f peak %.3f  freq %7.1f  tail %.4f %.5f  L/R %.3f %.3f  cpu %4.1f%%" % (
            model, name, silent, E.rms(a), np.abs(a).max(), E.peak(mono, 50, 2000) if E.rms(mono) > 0 else 0, E.rms(b), E.rms(c),
            E.rms(a[:, 0]), E.rms(a[:, 1]), cpu * 100))
        h.close()
