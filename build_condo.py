"""Filme do condomínio, gratuito: movimento de câmera 2.5D a partir das fotos reais.

Para cada foto: mapa de profundidade (Depth Anything V2 small, ONNX, local) -> câmera avança
devagar com paralaxe (perto anda mais que longe). As tomadas se emendam em movimento, sem parar:
a última parte de uma tomada e o começo da seguinte se misturam enquanto a câmera ainda avança.

Saída: site/frames_condo/d (1920x1080) e site/frames_condo/m (720x1280) em WebP + condo.json
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image

ATT = Path(r"C:/Users/grano/AppData/Local/hermes/attachments")
SITE = Path(r"C:/Users/grano/Downloads/Projetos/tour-casa/site")
MODEL = Path(r"C:/Users/grano/AppData/Local/hermes/cache/scratch/depth/model.onnx")  # Depth Anything V2 small (onnx-community)
fs = sorted(ATT.glob("WhatsApp Image 2026-12-15*"))
P = {f"P{i + 1:02d}": f for i, f in enumerate(fs)}
P["P08"] = Path(r"C:/Users/grano/Downloads/Projetos/tour-casa/keyframes/_P08_clean_src.jpg")

# (foto, legenda, deriva horizontal, deriva vertical) — deriva em fração da largura, ao longo da tomada
SHOTS = [
    ("P04", "Rio lento", 0.00, -0.02),
    ("P05", "Piscinas", 0.015, 0.0),
    ("P12", "Deck", -0.015, 0.0),
    ("P08", "Prainha", 0.01, 0.0),
    ("P10", "Bicicletário", 0.0, 0.0),
    ("P07", "Rooftop", -0.015, 0.0),
]
PER_SHOT = 64        # quadros por tomada
BLEND = 14           # quadros em que duas tomadas se sobrepõem, ainda em movimento
PUSH = 0.16          # avanço total da câmera por tomada (zoom no plano mais próximo)

# nitidez: fotos do WhatsApp (960x1280) ampliadas 4x com Real-ESRGAN (grátis, local),
# misturadas com a ampliação comum para não ficar com cara de pintura
ESRGAN = Path(r"C:/Users/grano/AppData/Local/Temp/esrgan/up")   # saída do realesrgan-x4plus por foto
HIRES = SITE.parent / "hires" / "condo"
MIX = 0.8


def hires(key, small):
    out = HIRES / f"{key}.png"
    if out.exists():
        return cv2.cvtColor(cv2.imread(str(out)), cv2.COLOR_BGR2RGB)
    up = cv2.cvtColor(cv2.imread(str(ESRGAN / f"{key}.png")), cv2.COLOR_BGR2RGB)
    base = cv2.resize(small, (up.shape[1], up.shape[0]), interpolation=cv2.INTER_LANCZOS4)
    big = cv2.addWeighted(up, MIX, base, 1 - MIX, 0)
    HIRES.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(big, cv2.COLOR_RGB2BGR))
    return big


sess = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
inp = sess.get_inputs()[0].name


def depth(img):
    x = cv2.resize(img, (518, 518), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    d = sess.run(None, {inp: x})[0].squeeze()
    d = cv2.resize(d, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)          # 1 = perto
    d = cv2.GaussianBlur(d, (0, 0), sigmaX=img.shape[1] / 120)
    return d.astype(np.float32)


def crop_to(img, dep, aspect):
    h, w = img.shape[:2]
    if w / h > aspect:
        cw = int(h * aspect); x0 = (w - cw) // 2
        return img[:, x0:x0 + cw], dep[:, x0:x0 + cw]
    ch = int(w / aspect); y0 = (h - ch) // 2
    return img[y0:y0 + ch], dep[y0:y0 + ch]


def ease(t):
    return t  # velocidade constante dentro da tomada; a rolagem controla o ritmo


def render(img, dep, n, out_w, out_h, dx, dy):
    h, w = img.shape[:2]
    margin = 1.10                       # folga para a paralaxe não mostrar borda
    ys, xs = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    cx, cy = out_w / 2, out_h / 2
    sx_base = w / (out_w * margin)
    sy_base = h / (out_h * margin)
    dep_o = cv2.resize(dep, (out_w, out_h))
    frames = []
    for i in range(n):
        t = ease(i / (n - 1))
        z = 1 + PUSH * t * (0.35 + 0.65 * dep_o)          # perto avança mais
        ox = dx * t * out_w * (0.4 + 0.6 * dep_o)
        oy = dy * t * out_h * (0.4 + 0.6 * dep_o)
        mx = ((xs - cx - ox) / z) * sx_base + w / 2
        my = ((ys - cy - oy) / z) * sy_base + h / 2
        fr = cv2.remap(img, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        frames.append(fr)
    return frames


def build(set_name, out_w, out_h):
    out = SITE / "frames_condo" / set_name
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.webp"):
        f.unlink()
    seq, beats = [], []
    for k, (key, cap, dx, dy) in enumerate(SHOTS):
        small = cv2.cvtColor(cv2.imread(str(P[key])), cv2.COLOR_BGR2RGB)
        img = hires(key, small)
        dep = cv2.resize(depth(small), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
        img, dep = crop_to(img, dep, out_w / out_h * 1.0)
        fr = render(img, dep, PER_SHOT, out_w, out_h, dx, dy)
        if seq:
            # emenda em movimento: as duas tomadas seguem andando enquanto se misturam
            for j in range(BLEND):
                a = seq[-BLEND + j].astype(np.float32)
                b = fr[j].astype(np.float32)
                w_ = (j + 1) / (BLEND + 1)
                w_ = w_ * w_ * (3 - 2 * w_)
                seq[-BLEND + j] = (a * (1 - w_) + b * w_).astype(np.uint8)
            start = len(seq) - BLEND
            seq.extend(fr[BLEND:])
        else:
            start = 0
            seq.extend(fr)
        beats.append({"key": key, "caption": cap, "start": start})
    for i, fr in enumerate(seq):
        Image.fromarray(fr).save(out / f"f{i + 1:03d}.webp", quality=80, method=6)
    return len(seq), beats


n_d, beats = build("d", 1920, 1080)
n_m, _ = build("m", 720, 1280)
assert n_d == n_m
(SITE / "condo.json").write_text(json.dumps({"count": n_d, "beats": beats}), encoding="utf-8")
print("quadros", n_d, beats)
