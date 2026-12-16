"""Compara 3 jeitos de emendar duas tomadas do filme do condomínio (P05 -> P12), em movimento."""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import importlib.util
spec = importlib.util.spec_from_file_location("bc", Path(__file__).with_name("build_condo.py"))

# reaproveita funções sem rodar o build inteiro
src = Path(__file__).with_name("build_condo.py").read_text(encoding="utf-8")
src = src.split("n_d, beats = build(")[0]
ns = {}
exec(compile(src, "build_condo_funcs", "exec"), ns)

W, H = 1280, 720
OUT = Path(r"C:/Users/grano/Downloads/Projetos/tour-casa/qa/emendas")
OUT.mkdir(parents=True, exist_ok=True)


def shot(key, dx, dy):
    img = cv2.cvtColor(cv2.imread(str(ns["P"][key])), cv2.COLOR_BGR2RGB)
    dep = ns["depth"](img)
    img, dep = ns["crop_to"](img, dep, W / H)
    return ns["render"](img, dep, 64, W, H, dx, dy)


A = shot("P05", 0.015, 0.0)
B = shot("P12", -0.015, 0.0)
N = 16


def sm(x):
    return x * x * (3 - 2 * x)


def dissolve(a, b, j):
    w = sm((j + 1) / (N + 1))
    return (a * (1 - w) + b * w).astype(np.uint8)


def wipe(a, b, j):
    w = sm((j + 1) / (N + 1))
    xs = np.linspace(0, 1, W)[None, :, None]
    pos = 1.15 - 1.3 * w                                   # borda entra pela direita
    m = np.clip((xs - pos) / 0.15 + 0.5, 0, 1)
    return (a * (1 - m) + b * m).astype(np.uint8)


def zoomblur(a, b, j):
    w = (j + 1) / (N + 1)
    def zb(img, amount):
        acc = np.zeros_like(img, dtype=np.float32)
        k = 6
        for s in range(k):
            z = 1 + amount * s / k
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
            acc += cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        return acc / k
    if w < 0.5:
        t = w / 0.5
        fr = zb(a.astype(np.float32), 0.12 * sm(t))
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1 + 0.10 * sm(t))
        fr = cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        bl = zb(b.astype(np.float32), 0.12)
        mix = sm(t) * 0.5
        return (fr * (1 - mix) + bl * mix).astype(np.uint8)
    t = (w - 0.5) / 0.5
    fb = zb(b.astype(np.float32), 0.12 * (1 - sm(t)))
    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1.10 - 0.10 * sm(t))
    fb = cv2.warpAffine(fb, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    fa = zb(a.astype(np.float32), 0.12)
    mix = 0.5 + sm(t) * 0.5
    return (fa * (1 - mix) + fb * mix).astype(np.uint8)


for name, fn in [("1_dissolve_em_movimento", dissolve), ("2_cortina_lateral", wipe), ("3_zoom_atravessando", zoomblur)]:
    seq = list(A[:-N]) + [fn(A[-N + j].astype(np.float32) if fn is not zoomblur else A[-N + j], B[j].astype(np.float32) if fn is not zoomblur else B[j], j) for j in range(N)] + list(B[N:])
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "24", "-i", "-",
                          "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / f"{name}.mp4")], stdin=subprocess.PIPE)
    for f in seq:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close(); p.wait()
    print("ok", name)
