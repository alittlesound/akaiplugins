"""A first listen: every model held for two seconds, then released; level, pitch, how it dies away, speed."""
import time

import numpy as np

import engine as E
import json, os

E.api()
names = next(p for p in json.load(open(os.path.join(E.ROOT, "params.json")))["params"] if p["key"] == "model")["options"]
for model, name in enumerate(names):
    E.api().seed(1)
    h = E.Knots(model=model)
    h.snap()
    silent = E.rms(h.run(0.2))
    h.on(57)
    t = time.time()
    a = h.run(2.0)[:, 0]
    cpu = (time.time() - t) / 2.0
    long = h.run(6.0)[:, 0]
    h.off(57)
    b = h.run(0.05)[:, 0]
    c = h.run(1.0)[:, 0]
    d = h.run(6.0)[:, 0]
    parts = [a[:4410], a[-22050:], long[-44100:]]
    print("%2d %-22s idle %.0e | start %.3f 2s %.3f 8s %.4f peak %.2f | f %7.1f | after release %.4f %.4f %.5f | now_active %s cpu %4.1f%%" % (
        model, name, silent, *[E.rms(p) for p in parts], max(np.abs(a).max(), np.abs(long).max()),
        E.peak(a, 40, 3000), E.rms(b[-441:]), E.rms(c[-4410:]), E.rms(d[-4410:]), h.get("now_active"), cpu * 100))
    h.close()
