"""Logo de Peru Tycoon para la pantalla de inicio: 7 piezas de 60x60 (1x) y 240x240 (4x).
Se colocan en los sprites base 4836-4842 y el juego los dibuja uno al lado del otro."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "gfx")
FONT = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
S = 4
W, H = 420 * S, 60 * S


def logo():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Emblema: sol inca detrás de los Andes, con vía férrea
    cx, cy, r = 32 * S, 30 * S, 26 * S
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(18, 70, 40, 255), outline=(255, 205, 80, 255), width=3 * S)
    d.ellipse([cx - 12 * S, cy - 16 * S, cx + 12 * S, cy + 8 * S], fill=(255, 196, 60, 255))
    d.polygon([(cx - 22 * S, cy + 14 * S), (cx - 8 * S, cy - 6 * S), (cx + 1 * S, cy + 4 * S), (cx + 10 * S, cy - 9 * S), (cx + 23 * S, cy + 14 * S)], fill=(90, 170, 105, 255))
    d.polygon([(cx - 8 * S, cy - 6 * S), (cx - 4 * S, cy - 1 * S), (cx - 11 * S, cy - 2 * S)], fill=(245, 250, 248, 255))
    d.polygon([(cx + 10 * S, cy - 9 * S), (cx + 14 * S, cy - 4 * S), (cx + 6 * S, cy - 4 * S)], fill=(245, 250, 248, 255))
    d.polygon([(cx - 7 * S, cy + 24 * S), (cx - 1 * S, cy + 10 * S), (cx + 1 * S, cy + 10 * S), (cx + 7 * S, cy + 24 * S)], fill=(200, 150, 80, 255))
    # Texto
    f = ImageFont.truetype(FONT, 46 * S)
    texto = "PERU TYCOON"
    x0, y0 = 66 * S, 2 * S
    # sombra y contorno
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).text((x0 + 2 * S, y0 + 3 * S), texto, font=f, fill=(0, 0, 0, 170))
    sombra = sombra.filter(ImageFilter.GaussianBlur(2 * S))
    img.alpha_composite(sombra)
    d.text((x0, y0), texto, font=f, fill=(255, 210, 80, 255), stroke_width=3 * S, stroke_fill=(14, 55, 30, 255))
    # brillo: degradado dorado sobre las letras
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((x0, y0), texto, font=f, fill=255)
    grad = Image.new("RGBA", (W, H))
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        t = y / H
        c = (int(255 - 20 * t), int(232 - 80 * t), int(120 - 90 * t), 255)
        gd.line([(0, y), (W, y)], fill=c)
    img.paste(grad, (0, 0), mask)
    return img


def main():
    big = logo()
    small = big.resize((420, 60), Image.LANCZOS)
    a = small.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    small.putalpha(a)
    big.save(os.path.join(OUT, "logo_4x.png"))
    small.save(os.path.join(OUT, "logo_1x.png"))
    print("ok")


if __name__ == "__main__":
    main()
