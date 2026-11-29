"""ctypes access to Droplets' engine (x86 test build)."""
import ctypes as C
import os
import subprocess

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPCVST = os.environ.get("MPCVST", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "mpc-vst-plugins"))
SR = 44100
I16 = C.POINTER(C.c_int16)


def build():
    out = os.path.join(ROOT, "build", "x86")
    lib = os.path.join(out, "engine_test.so")
    objs = [os.path.join(out, f) for f in os.listdir(out) if f.endswith(".o") and f != "vst2_wrap.o"]
    subprocess.run(["python3", "-m", "ziglang", "c++", "-target", "x86_64-linux-gnu.2.31", "-mcpu=x86_64_v2", "-shared",
                    "-fPIC", "-I" + os.path.join(MPCVST, "wrapper"), "-x", "c", os.path.join(ROOT, "tests", "shim.c"),
                    "-x", "c++", "-DTEST", "-I" + os.path.join(ROOT, "third_party"), os.path.join(ROOT, "tests", "seed.cc"),
                    "-x", "none"] + objs + ["-lm", "-o", lib], check=True)
    return lib


class Api(C.Structure):
    _fields_ = [
        ("create", C.CFUNCTYPE(C.c_void_p, C.c_char_p)),
        ("destroy", C.CFUNCTYPE(None, C.c_void_p)),
        ("midi", C.CFUNCTYPE(None, C.c_void_p, C.POINTER(C.c_uint8), C.c_int)),
        ("set_param", C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_char_p)),
        ("get_param", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_char_p, C.c_char_p, C.c_int)),
        ("render", C.CFUNCTYPE(None, C.c_void_p, I16, C.c_int)),
        ("process", C.CFUNCTYPE(None, C.c_void_p, I16, I16, C.c_int)),
        ("song_pos", C.CFUNCTYPE(None, C.c_void_p, C.c_double, C.c_double, C.c_int, C.c_int)),
    ]


_api = None


def api():
    global _api
    if _api is None:
        dll = C.CDLL(build())
        dll.test_engine.restype = C.POINTER(Api)
        _api = dll.test_engine().contents
        _api.seed = dll.test_seed
        _api.changed = dll.test_changed
        _api.changed.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
    return _api


class Droplets:
    def __init__(self, **params):
        self.a = api()
        self.h = self.a.create(None)
        assert self.h
        self.set(**params)

    def close(self):
        if self.h:
            self.a.destroy(self.h)
            self.h = None

    def set(self, **params):
        for k, v in params.items():
            self.a.set_param(self.h, k.encode(), str(v).encode())

    def changed(self):
        buf = C.create_string_buffer(64)
        return buf.value.decode() if self.a.changed(self.h, buf, 64) > 0 else None

    def snap(self):
        """jump the smoothed knobs to their settings, as a project load does"""
        self.set(state=self.get("state"))

    def get(self, key, size=8192):
        buf = C.create_string_buffer(size)
        n = self.a.get_param(self.h, key.encode(), buf, size)
        return buf.value.decode() if n > 0 else None

    def now(self, what):
        return float(self.get("now_" + what))

    def midi(self, *msg):
        data = (C.c_uint8 * len(msg))(*msg)
        self.a.midi(self.h, data, len(msg))

    def on(self, note, velocity=100):
        self.midi(0x90, note, velocity)

    def off(self, note):
        self.midi(0x80, note, 0)

    def cc(self, number, value):
        self.midi(0xB0, number, value)

    def run(self, x, bpm=None, ppq=None, playing=False, block=128):
        """x: float (frames, 2) in -1..1 -> the effect's output, the same shape"""
        pcm = np.ascontiguousarray(np.clip(np.round(x * 32768.0), -32768, 32767).astype(np.int16))
        out = np.zeros_like(pcm)
        pos = 0
        while pos < len(pcm):
            n = min(block, len(pcm) - pos)
            if bpm is not None:
                p = -1.0 if ppq is None else ppq + pos * bpm / 60.0 / SR
                self.a.song_pos(self.h, p, bpm, int(playing), n)
            self.a.process(self.h, pcm[pos:].ctypes.data_as(I16), out[pos:].ctypes.data_as(I16), n)
            pos += n
        return out.astype(np.float64) / 32768.0


def spectrum(x):
    w = np.hanning(len(x))
    n = 1 << 18
    mag = np.abs(np.fft.rfft(x * w, n))
    return np.fft.rfftfreq(n, 1.0 / SR), mag


def peak(x, lo=20.0, hi=20000.0):
    """the strongest frequency between lo and hi"""
    f, m = spectrum(x)
    i = int(np.argmax(np.where((f >= lo) & (f <= hi), m, 0)))
    if i == 0:                                      # silence
        return 0.0
    a, b, c = np.log(m[i - 1:i + 2] + 1e-20)
    d = 0.5 * (a - c) / (a - 2 * b + c)
    return f[i] + d * (f[1] - f[0])


def rms(x):
    return float(np.sqrt((np.asarray(x) ** 2).mean()))


def silence(seconds):
    return np.zeros((int(seconds * SR), 2))


def sine(hz, seconds, amp=0.5):
    t = np.arange(int(seconds * SR)) / SR
    s = amp * np.sin(2 * np.pi * hz * t)
    return np.stack([s, s], 1)


def noise(seconds, amp=0.25, seed=1):
    return np.random.default_rng(seed).uniform(-amp, amp, (int(seconds * SR), 2))
