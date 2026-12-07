"""Convierte los sprites 32bpp a 8bpp con la paleta DOS de OpenTTD (respaldo para gráficos clásicos)."""
import glob, os
import numpy as np
from PIL import Image
from nml.palette import raw_palette_data

pal = np.array(raw_palette_data[0][:256*3], dtype=np.int32).reshape(256, 3)
# índices utilizables: sin 0 (transparente), sin colores de empresa (0xC6-0xD5) ni animados (0xE3-0xFE), sin 0xFF
ok = [i for i in range(1, 255) if not (0xC6 <= i <= 0xD5) and not (0xE3 <= i <= 0xFE)]
P = pal[ok]

for f in glob.glob("gfx/*_1x.png"):
    im = Image.open(f).convert("RGBA")
    a = np.array(im)
    rgb = a[..., :3].reshape(-1, 1, 3).astype(np.int32)
    d = ((rgb - P[None, :, :]) ** 2).sum(-1)
    idx = np.array(ok)[d.argmin(1)].reshape(a.shape[:2]).astype(np.uint8)
    idx[a[..., 3] < 128] = 0
    out = Image.fromarray(idx, "P")
    out.putpalette(raw_palette_data[0][:768])
    out.save(f.replace("_1x.png", "_8bpp.png"))
print("ok")
