"""Gera assets/raiox.ico (o mesmo desenho do raiox/web/icone.svg). Precisa do Pillow."""

import os
import sys

from PIL import Image, ImageDraw

LADO = 1024


def desenhar():
    img = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    fundo = Image.new("RGBA", (LADO, LADO))
    d = ImageDraw.Draw(fundo)
    topo, base = (0x2F, 0x80, 0xFF), (0x12, 0x3F, 0x9C)
    for y in range(LADO):
        t = y / (LADO - 1)
        d.line([(0, y), (LADO, y)], fill=tuple(int(topo[i] + (base[i] - topo[i]) * t) for i in range(3)) + (255,))
    mascara = Image.new("L", (LADO, LADO), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, LADO - 1, LADO - 1], radius=LADO * 14 // 64, fill=255)
    img.paste(fundo, (0, 0), mascara)

    d = ImageDraw.Draw(img)
    u = LADO / 64
    cx = cy = 27 * u
    r = 14 * u
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline="white", width=int(5 * u))
    d.line([(37.5 * u, 37.5 * u), (50 * u, 50 * u)], fill="white", width=int(7 * u))
    for px, py in ((37.5, 37.5), (50, 50)):
        d.ellipse([(px - 3.5) * u, (py - 3.5) * u, (px + 3.5) * u, (py + 3.5) * u], fill="white")
    d.line([(20 * u, 27 * u), (34 * u, 27 * u)], fill=(0x8B, 0xE9, 0xFF), width=int(3.2 * u))
    for px in (20, 34):
        d.ellipse([(px - 1.6) * u, (27 - 1.6) * u, (px + 1.6) * u, (27 + 1.6) * u], fill=(0x8B, 0xE9, 0xFF))
    return img


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "raiox.ico")
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    desenhar().save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Ícone salvo em", os.path.abspath(destino))
