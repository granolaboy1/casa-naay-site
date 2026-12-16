"""Fotos dos carrosséis dos quartos, mais nítidas (custo zero).

Original do WhatsApp (960x1280) -> Real-ESRGAN x4 (local, GPU) misturado com a ampliação comum
-> 1,5x do original (1440 px no lado menor) em WebP q84. O carrossel mostra até ~1150 px reais.
"""
import subprocess
from pathlib import Path

from PIL import Image

ATT = Path(r"C:/Users/grano/AppData/Local/hermes/attachments")
SITE = Path(__file__).resolve().parent
ESRGAN = Path(r"C:/Users/grano/AppData/Local/Temp/esrgan/realesrgan-ncnn-vulkan.exe")
WORK = SITE.parent / "hires" / "quartos"
KEYS = ["P19", "P20", "P22", "P23", "P26", "P27", "P29", "P30", "P31", "P37", "P39", "P40", "P41", "P44"]
MIX = 0.75

fs = sorted(ATT.glob("WhatsApp Image 2026-12-15*"))
P = {f"P{i + 1:02d}": f for i, f in enumerate(fs)}
src, up = WORK / "src", WORK / "up"
src.mkdir(parents=True, exist_ok=True)
up.mkdir(parents=True, exist_ok=True)

for k in KEYS:
    # mesmo recorte/orientação já usados no site (alguns foram girados ou recortados)
    cur = Image.open(SITE / "img" / "quartos" / f"{k}.webp")
    orig = Image.open(P[k]).convert("RGB")
    if orig.size != cur.size:
        print(k, "tamanho do site", cur.size, "≠ original", orig.size, "— usando a versão do site")
        orig = cur.convert("RGB")
    orig.save(src / f"{k}.png")

subprocess.run([str(ESRGAN), "-i", str(src), "-o", str(up), "-n", "realesrgan-x4plus", "-f", "png"],
               cwd=ESRGAN.parent, check=True, capture_output=True)

for k in KEYS:
    o = Image.open(src / f"{k}.png").convert("RGB")
    size = (o.width * 3 // 2, o.height * 3 // 2)
    u = Image.open(up / f"{k}.png").convert("RGB").resize(size, Image.LANCZOS)
    out = Image.blend(o.resize(size, Image.LANCZOS), u, MIX)
    out.save(SITE / "img" / "quartos" / f"{k}.webp", quality=84, method=6)
    print(k, size)
