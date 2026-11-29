"""ctypes access to Halo's engine (x86 test build)."""
import ctypes as C
import os
import subprocess

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPCVST = os.environ.get("MPCVST", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "mpc-vst-plugins"))
SR = 44100


def build():
    out = os.path.join(ROOT, "build", "x86")
    lib = os.path.join(out, "engine_test.so")
    objs = [os.path.join(out, f) for f in os.listdir(out) if f.endswith(".o") and f != "vst2_wrap.o"]
    subprocess.run(["python3", "-m", "ziglang", "c++", "-target", "x86_64-linux-gnu.2.31", "-mcpu=x86_64_v2", "-shared",
                    "-fPIC", "-I" + os.path.join(MPCVST, "wrapper"), "-x", "c", os.path.join(ROOT, "tests", "shim.c"),
                    "-x", "none"] + objs + ["-lm", "-o", lib], check=True)
    return lib


class Api(C.Structure):
    _fields_ = [
        ("create", C.CFUNCTYPE(C.c_void_p, C.c_char_p)),
        ("destroy", C.CFUNCTYPE(None, C.c_void_p)),
        ("midi", C.CFUNCTYPE(None, C.c_void_p, C.POINTER(C.c_uint8), C.c_int)),
        ("set_param", C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_char_p)),
        ("get_param", C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_char_p, C.c_char_p, C.c_int)),
        ("render", C.CFUNCTYPE(None, C.c_void_p, C.POINTER(C.c_int16), C.c_int)),
        ("process", C.c_void_p),
        ("song_pos", C.CFUNCTYPE(None, C.c_void_p, C.c_double, C.c_double, C.c_int, C.c_int)),
    ]


_api = None


def api():
    global _api
    if _api is None:
        dll = C.CDLL(build())
        dll.test_engine.restype = C.POINTER(Api)
        _api = dll.test_engine().contents
    return _api


class Halo:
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

    def get(self, key, size=8192):
        buf = C.create_string_buffer(size)
        n = self.a.get_param(self.h, key.encode(), buf, size)
        return buf.value.decode() if n > 0 else None

    def midi(self, *b):
        arr = (C.c_uint8 * 3)(*b)
        self.a.midi(self.h, arr, 3)

    def note(self, n, v=100):
        self.midi(0x90, n, v)

    def render(self, seconds=None, frames=None, bpm=None, ppq=None, playing=False, block=128):
        """-> float array (frames, 2)"""
        total = frames if frames is not None else int(seconds * SR)
        out = np.zeros((total, 2), np.int16)
        pos = 0
        while pos < total:
            n = min(block, total - pos)
            if bpm is not None:
                p = -1.0 if ppq is None else ppq + pos * bpm / 60.0 / SR
                self.a.song_pos(self.h, p, bpm, int(playing), n)
            self.a.render(self.h, out[pos:].ctypes.data_as(C.POINTER(C.c_int16)), n)
            pos += n
        return out.astype(np.float64) / 32768.0


def spectrum(x):
    w = np.hanning(len(x))
    n = 1 << 18
    mag = np.abs(np.fft.rfft(x * w, n))
    return np.fft.rfftfreq(n, 1.0 / SR), mag


def peak_near(x, hz, semis=0.7):
    """Strongest spectral peak within +-semis of hz -> (freq, magnitude)"""
    f, m = spectrum(x)
    sel = (f >= hz * 2 ** (-semis / 12)) & (f <= hz * 2 ** (semis / 12))
    i = np.argmax(np.where(sel, m, 0))
    if 0 < i < len(m) - 1:
        a, b, c = np.log(m[i - 1:i + 2] + 1e-20)
        d = 0.5 * (a - c) / (a - 2 * b + c)
        return f[i] + d * (f[1] - f[0]), m[i]
    return f[i], m[i]


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12.0)
