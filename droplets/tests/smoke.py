import numpy as np, ctypes as C
from engine import Droplets, SR

def run(d, x, block=128):
    out = np.zeros_like(x)
    for at in range(0, len(x) - block + 1, block):
        i = np.ascontiguousarray(x[at:at+block]); o = np.zeros((block, 2), np.int16)
        d.a.process(d.h, i.ctypes.data_as(C.POINTER(C.c_int16)), o.ctypes.data_as(C.POINTER(C.c_int16)), block)
        out[at:at+block] = o
    return out

if __name__ == "__main__":
    t = np.arange(SR * 4) / SR
    tone = (8000 * np.sin(2 * np.pi * 440 * t)).astype(np.int16)
    x = np.stack([tone, tone], 1)
    rms = lambda a: float(np.sqrt(np.mean(a.astype(float) ** 2)))
    for q in range(4):
        for ch in range(2):
            d = Droplets(quality=q, channels=ch, drywet=0, reverb=0)
            dry = run(d, x)[SR:]
            d.set(drywet=100)
            wet = run(d, x)[SR:]
            d.set(size=100)
            delay = run(d, x)[2*SR:]
            d.set(freeze=1)
            fr = run(d, np.zeros_like(x))[SR:]
            print("q%d ch%d  in %.0f  dry %.0f  grains %.0f  delay %.0f  frozen %.0f  underruns %s" %
                  (q, ch, rms(x), rms(dry), rms(wet), rms(delay), rms(fr), d.get("underruns")))
            d.close()
