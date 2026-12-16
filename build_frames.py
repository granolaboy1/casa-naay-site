"""Monta o 'voo' contínuo do site a partir dos trechos já gerados (custo zero).

Percurso real e contínuo: piscina (de frente para a casa) -> porta de vidro -> cozinha -> jantar -> sala.
- T02 entra a partir do quadro 71 (o bruto tem um corte seco em 65->66; o trecho antes dele fica de fora)
- quadros duplicados (1 por segundo no MAGI-2) viram a média dos vizinhos
- quadros parados nas emendas são removidos
- grava frames/d (1600 px, 16:9) e frames/m (720 px, 9:16) em WebP
- grava film.json com a distância acumulada de movimento por quadro: o site usa isso para
  manter a câmera em velocidade constante enquanto a pessoa rola (sem para-e-recomeça)
"""
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
TOUR = ROOT.parent
W, H = 1920, 1080


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).copy()


def small(fr):
    return fr[:, ::8, ::8].astype(np.float32).mean(axis=3)


def fix_dups(fr):
    s = small(fr)
    d = np.abs(np.diff(s, axis=0)).mean(axis=(1, 2))
    med = float(np.median(d[: len(d) - 10])) if len(d) > 12 else float(np.median(d))
    for i in range(1, len(fr) - 10):
        if d[i] < 0.2 * med:
            fr[i + 1] = ((fr[i].astype(np.uint16) + fr[i + 2]) // 2).astype(np.uint8)
    return fr


segments = [
    ("piscina", TOUR / "trechos" / "T02_piscina-privativa.mp4", 71),          # já corrigido (fim encaixa em T03)
    ("porta", TOUR / "trechos" / "originais_higgsfield" / "T03_piscina-para-cozinha.mp4", 1),
    ("jantar", TOUR / "trechos" / "originais_higgsfield" / "T04_cozinha-para-jantar.mp4", 1),
    ("sala", TOUR / "trechos" / "originais_higgsfield" / "T05_jantar-para-sala.mp4", 1),
]

frames, seg_of = [], []
for name, path, start in segments:
    fr = load(path)
    if "originais" in str(path):
        fr = fix_dups(fr)
    fr = fr[start:]
    frames.extend(fr)
    seg_of.extend([name] * len(fr))
frames = np.stack(frames)

# motion per frame
s = small(frames)
d = np.abs(np.diff(s, axis=0)).mean(axis=(1, 2))
med = float(np.median(d))
keep = [0] + [i + 1 for i in range(len(d)) if d[i] > 0.25 * med]
frames = frames[keep]
seg_of = [seg_of[i] for i in keep]
s = small(frames)
d = np.abs(np.diff(s, axis=0)).mean(axis=(1, 2))
cum = np.concatenate([[0.0], np.cumsum(d)])
cum = cum / cum[-1]

# nitidez: Real-ESRGAN (grátis, local, GPU via Vulkan) a partir de meia resolução (4x mais rápido),
# misturado com o quadro original para não ficar com cara de pintura
ESRGAN = Path(r"C:/Users/grano/AppData/Local/Temp/esrgan/realesrgan-ncnn-vulkan.exe")
ENH = TOUR / "hires" / "film"
MIX = 0.6                                   # peso do quadro melhorado
lo_dir, up_dir = ENH / "lo", ENH / "up"
lo_dir.mkdir(parents=True, exist_ok=True)
up_dir.mkdir(parents=True, exist_ok=True)
for i, fr in enumerate(frames):
    p = lo_dir / f"{i:04d}.png"
    if not p.exists():
        Image.fromarray(fr).resize((W // 2, H // 2), Image.LANCZOS).save(p)
if len(list(up_dir.glob("*.png"))) < len(frames):
    subprocess.run([str(ESRGAN), "-i", str(lo_dir), "-o", str(up_dir), "-n", "realesrgan-x4plus", "-f", "png"],
                   cwd=ESRGAN.parent, check=True, capture_output=True)

out_d = ROOT / "frames" / "d"
out_m = ROOT / "frames" / "m"
out_d.mkdir(parents=True, exist_ok=True)
out_m.mkdir(parents=True, exist_ok=True)
for f in list(out_d.glob("*.webp")) + list(out_m.glob("*.webp")):
    f.unlink()
DW, DH = 1920, 1080
mw = int(H * 9 / 16)
for i, fr in enumerate(frames):
    im = Image.fromarray(fr)
    up = Image.open(up_dir / f"{i:04d}.png").convert("RGB")          # 3840x2160
    d = Image.blend(im.resize((DW, DH), Image.LANCZOS), up.resize((DW, DH), Image.LANCZOS), MIX)
    d.save(out_d / f"f{i + 1:03d}.webp", quality=80, method=6)
    x0 = (W - mw) // 2
    um = int(up.height * 9 / 16); ux = (up.width - um) // 2
    m = Image.blend(im.crop((x0, 0, x0 + mw, H)).resize((720, 1280), Image.LANCZOS),
                    up.crop((ux, 0, ux + um, up.height)).resize((720, 1280), Image.LANCZOS), MIX)
    m.save(out_m / f"f{i + 1:03d}.webp", quality=80, method=6)

bounds = {}
for i, name in enumerate(seg_of):
    b = bounds.setdefault(name, [i, i])
    b[1] = i
meta = {
    "count": len(frames),
    "cum": [round(float(x), 5) for x in cum],
    "segments": {k: {"frames": v, "dist": [round(float(cum[v[0]]), 4), round(float(cum[v[1]]), 4)]} for k, v in bounds.items()},
    "removed_static_frames": int(len(seg_of) and (sum(1 for _ in range(0)))),
}
(ROOT / "film.json").write_text(json.dumps(meta), encoding="utf-8")
print("frames", len(frames), {k: v for k, v in meta["segments"].items()})
