import numpy as np
import engine as E

# dry path: unity and delay
for q in range(4):
    h = E.Mist(drywet=0, reverb=0, feedback=0, quality=q)
    h.snap()
    x = E.sine(220, 1.0, 0.4)
    y = h.run(x)
    seg = y[22050:33075, 0]
    ref = x[:, 0]
    lags = range(0, 1200)
    err = [np.mean((seg - ref[22050 - l:33075 - l]) ** 2) for l in lags]
    l = int(np.argmin(err))
    print("quality", q, "dry rms %.4f (in %.4f)" % (E.rms(seg), E.rms(x)), "lag", l, "err", err[l] ** .5, "underruns", h.get("underruns"))
    h.close()
# impulse latency
h = E.Mist(drywet=0, reverb=0, feedback=0); h.snap()
x = E.silence(0.2); x[1000] = 0.8
y = h.run(x); print("impulse delay", int(np.argmax(np.abs(y[:, 0]))) - 1000)
h.close()
# every mode makes sound; underruns at odd block sizes
for mode in range(4):
    for q in range(4):
        for block in (128, 1, 37, 128 * 9):
            h = E.Mist(mode=mode, quality=q, drywet=100, reverb=0)
            h.snap()
            y = h.run(E.noise(4.0 if block > 1 else 0.5), block=block)
            if block == 128:
                print("mode", mode, "q", q, "wet rms %.4f" % E.rms(y[-20000:]), "peak %.3f" % np.abs(y).max())
            assert h.get("underruns") == "0", (mode, q, block, h.get("underruns"))
            h.close()
print("ok")
