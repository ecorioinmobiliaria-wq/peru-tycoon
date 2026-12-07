"""
Árboles de Peru Tycoon: especies peruanas dibujadas por código, 7 etapas de crecimiento cada una.
Etapas (como en el juego): 0-2 creciendo, 3 adulto, 4-5 secándose, 6 seco.
Genera una hoja por zoom: 62 especies x 7 etapas = 434 sprites, que reemplazan los árboles originales.
"""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "gfx")
W, H, BX, BY = 40, 64, 20, 61       # lienzo a 1x y punto de apoyo del tronco
SS = 4                              # dibujamos a 4x


def col(c, f=1.0, a=255):
    return (max(0, min(255, int(c[0] * f))), max(0, min(255, int(c[1] * f))), max(0, min(255, int(c[2] * f))), a)


def blob(d, cx, cy, r, base, rng, n=9, light=(-0.45, -0.55)):
    """Copa: varias esferas sombreadas (luz arriba-izquierda) con borde oscuro."""
    pts = []
    for i in range(n):
        a = rng.uniform(0, 2 * math.pi); rr = r * rng.uniform(0.15, 0.7)
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.8, r * rng.uniform(0.45, 0.7)))
    pts.sort(key=lambda p: p[1])
    for x, y, rad in pts:   # contorno
        d.ellipse([x - rad - 1.2 * SS, y - rad - 1.2 * SS, x + rad + 1.2 * SS, y + rad + 1.2 * SS], fill=col(base, 0.35))
    for x, y, rad in pts:
        for k in range(6, 0, -1):
            f = 0.62 + 0.09 * (6 - k)
            rr = rad * k / 6
            ox, oy = light[0] * (rad - rr), light[1] * (rad - rr)
            d.ellipse([x + ox - rr, y + oy - rr, x + ox + rr, y + oy + rr], fill=col(base, f))


def trunk(d, x, y0, y1, w, c, lean=0.0):
    pts = [(x - w / 2, y0), (x + w / 2, y0), (x + w * 0.35 + lean, y1), (x - w * 0.35 + lean, y1)]
    d.polygon(pts, fill=col(c, 0.8), outline=col(c, 0.4))
    d.line([(x - w * 0.15, y0), (x - w * 0.1 + lean, y1)], fill=col(c, 1.15), width=max(1, int(w * 0.25)))


def palm_leaf(d, x, y, ang, L, c, droop=0.5):
    pts = []
    for i in range(9):
        t = i / 8
        px = x + math.cos(ang) * L * t
        py = y + math.sin(ang) * L * t + droop * L * t * t
        pts.append((px, py))
    for i in range(1, len(pts)):
        w = int(SS * 2.6 * (1 - i / 10))
        d.line([pts[i - 1], pts[i]], fill=col(c, 0.4), width=w + SS)
    for i in range(1, len(pts)):
        w = int(SS * 2.6 * (1 - i / 10))
        d.line([pts[i - 1], pts[i]], fill=col(c, 0.85 + 0.25 * math.cos(ang + 2.2)), width=max(SS, w))


# ------------------------------------------------------------------ especies
def aguaje(d, s, rng, leaf=(60, 140, 55), tronco=(120, 95, 70)):
    h = 46 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top, 3.2 * SS * max(0.5, s), tronco, lean=rng.uniform(-3, 3) * SS)
    for i in range(10):
        ang = -math.pi / 2 + (i - 4.5) * 0.36 + rng.uniform(-0.1, 0.1)
        palm_leaf(d, BX * SS, top, ang, 15 * SS * s, leaf, droop=0.55)


def ceibo(d, s, rng, leaf=(70, 135, 50), tronco=(150, 140, 120)):
    h = 50 * s
    top = BY * SS - h * SS
    # aletones del tronco
    x = BX * SS
    d.polygon([(x - 6 * SS * s, BY * SS), (x + 6 * SS * s, BY * SS), (x + 2 * SS * s, BY * SS - 10 * SS * s), (x - 2 * SS * s, BY * SS - 10 * SS * s)], fill=col(tronco, 0.75), outline=col(tronco, 0.4))
    trunk(d, x, BY * SS - 8 * SS * s, top + 8 * SS * s, 3.4 * SS * max(0.5, s), tronco)
    for dx in (-9, 0, 9):
        blob(d, x + dx * SS * s, top + 4 * SS * s + abs(dx) * 0.4 * SS * s, 9 * SS * s, leaf, rng, n=7)


def shihuahuaco(d, s, rng, leaf=(35, 95, 45), tronco=(95, 70, 50)):
    h = 54 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top + 10 * SS * s, 3.6 * SS * max(0.5, s), tronco)
    blob(d, BX * SS, top + 10 * SS * s, 13 * SS * s, leaf, rng, n=12)
    blob(d, BX * SS + 3 * SS * s, top + 4 * SS * s, 8 * SS * s, col(leaf, 1.1)[:3], rng, n=6)


def cetico(d, s, rng, leaf=(110, 160, 80), tronco=(200, 200, 190)):
    h = 44 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top, 2.6 * SS * max(0.5, s), tronco)
    for i in range(5):
        ang = -math.pi / 2 + (i - 2) * 0.6
        ex, ey = BX * SS + math.cos(ang) * 8 * SS * s, top + math.sin(ang) * 6 * SS * s + 6 * SS * s
        d.line([(BX * SS, top + 4 * SS * s), (ex, ey)], fill=col(tronco, 0.7), width=SS)
        blob(d, ex, ey, 4.5 * SS * s, leaf, rng, n=4)


def platano(d, s, rng, leaf=(95, 165, 60), tronco=(120, 140, 70)):
    h = 26 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top, 3.0 * SS * max(0.5, s), tronco)
    for i in range(7):
        ang = -math.pi / 2 + (i - 3) * 0.55
        palm_leaf(d, BX * SS, top, ang, 13 * SS * s, leaf, droop=0.25)


def eucalipto(d, s, rng, leaf=(110, 140, 120), tronco=(185, 170, 150)):
    h = 58 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top + 6 * SS * s, 2.4 * SS * max(0.5, s), tronco)
    for k in range(4):
        y = top + (6 + k * 9) * SS * s
        blob(d, BX * SS + rng.uniform(-2, 2) * SS * s, y, (5 + k * 1.2) * SS * s, leaf, rng, n=5)


def quenua(d, s, rng, leaf=(70, 110, 60), tronco=(165, 90, 60)):
    h = 26 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top + 6 * SS * s, 3.0 * SS * max(0.5, s), tronco, lean=4 * SS * s)
    blob(d, BX * SS + 3 * SS * s, top + 6 * SS * s, 9 * SS * s, leaf, rng, n=8)


def molle(d, s, rng, leaf=(120, 165, 80), tronco=(110, 85, 60)):
    h = 34 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top + 8 * SS * s, 3.0 * SS * max(0.5, s), tronco)
    blob(d, BX * SS, top + 10 * SS * s, 11 * SS * s, leaf, rng, n=10)
    for i in range(12):   # ramas colgantes
        x = BX * SS + rng.uniform(-10, 10) * SS * s
        y = top + rng.uniform(10, 16) * SS * s
        d.line([(x, y), (x + rng.uniform(-1, 1) * SS, y + rng.uniform(4, 8) * SS * s)], fill=col(leaf, 0.8), width=SS)


def huarango(d, s, rng, leaf=(125, 140, 85), tronco=(105, 80, 60)):
    h = 26 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, top + 6 * SS * s, 3.2 * SS * max(0.5, s), tronco, lean=-3 * SS * s)
    for dx in (-10, -4, 3, 9):
        blob(d, BX * SS + dx * SS * s, top + 6 * SS * s, 6 * SS * s, leaf, rng, n=5, light=(-0.3, -0.7))


def sanpedro(d, s, rng, leaf=(90, 140, 85), tronco=None):
    x = BX * SS
    for dx, hh in ((0, 30), (-5, 20), (5, 24)):
        hh = hh * s
        x0 = x + dx * SS * s
        w = 3.4 * SS * max(0.5, s)
        d.rounded_rectangle([x0 - w / 2, BY * SS - hh * SS, x0 + w / 2, BY * SS], radius=w / 2, fill=col(leaf, 0.9), outline=col(leaf, 0.4), width=SS)
        d.line([(x0 - w * 0.15, BY * SS - hh * SS + w / 2), (x0 - w * 0.15, BY * SS)], fill=col(leaf, 1.2), width=SS)


def pino(d, s, rng, leaf=(40, 90, 60), tronco=(90, 65, 45)):
    h = 50 * s
    top = BY * SS - h * SS
    trunk(d, BX * SS, BY * SS, BY * SS - 8 * SS * s, 2.4 * SS * max(0.5, s), tronco)
    for k in range(5):
        y0 = top + k * 8 * SS * s
        wdt = (4 + k * 2.6) * SS * s
        d.polygon([(BX * SS, y0), (BX * SS + wdt, y0 + 12 * SS * s), (BX * SS - wdt, y0 + 12 * SS * s)], fill=col(leaf, 0.8 + 0.05 * k), outline=col(leaf, 0.35))


ESPECIES = {
    "aguaje": aguaje, "ceibo": ceibo, "shihuahuaco": shihuahuaco, "cetico": cetico, "platano": platano,
    "eucalipto": eucalipto, "quenua": quenua, "molle": molle, "huarango": huarango, "sanpedro": sanpedro, "pino": pino,
}

# Asignación de los 62 árboles originales (en orden de ID) a especies peruanas
# 0x00-0x0B templado (12), 0x0C-0x13 ártico (8), 0x14-0x1A selva (7), 0x1B cactus, 0x1C-0x1F subtropical (4), resto juguete.
def asignacion(n_bases):
    """Especie para cada uno de los 62 árboles originales (índice k = (id - 0x628) / 7)."""
    esp = {}
    templ = ["molle", "eucalipto", "huarango", "molle", "eucalipto", "quenua", "pino"]
    for k in range(0, 19): esp[k] = templ[k % len(templ)]                       # 0x628-0x6a6 templado
    artic = ["pino", "quenua", "eucalipto", "pino"]
    for k in range(19, 27): esp[k] = artic[k % len(artic)]                      # 0x6ad-0x6de ártico
    for k in range(27, 35): esp[k] = ["molle", "cetico", "platano"][k % 3]     # 0x6e5-0x716 juguete
    def k_of(h): return (h - 0x628) // 7
    selva = {0x72b: "aguaje", 0x732: "ceibo", 0x739: "shihuahuaco", 0x740: "cetico", 0x747: "aguaje",
             0x74e: "ceibo", 0x755: "shihuahuaco", 0x76a: "cetico", 0x786: "aguaje", 0x78d: "shihuahuaco", 0x794: "ceibo",
             0x71d: "platano", 0x724: "huarango", 0x75c: "platano", 0x763: "huarango", 0x771: "molle",
             0x778: "sanpedro", 0x77f: "sanpedro"}
    for h, e in selva.items(): esp[k_of(h)] = e
    for k in range(n_bases):
        if k not in esp: esp[k] = ["pino", "quenua", "eucalipto"][k % 3]       # variantes con nieve, etc.
    return [esp[k] for k in range(n_bases)]


ESTACION = {   # color de hojas por etapa (6 = seco)
    4: 0.85, 5: 0.7,
}


def dibujar(especie, etapa, seed):
    rng = random.Random(seed)
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = 0.72 * [0.35, 0.55, 0.78, 1.0, 1.0, 1.0, 0.95][etapa]
    f = ESPECIES[especie]
    import inspect
    defaults = inspect.signature(f).parameters
    kw = {}
    if etapa >= 4 and "leaf" in defaults:
        base = defaults["leaf"].default
        mezcla = (150, 120, 60) if etapa == 5 else (170, 150, 90)
        t = 0.45 if etapa == 4 else 0.8
        kw["leaf"] = tuple(int(base[i] * (1 - t) + mezcla[i] * t) for i in range(3))
    if etapa == 6 and especie == "sanpedro":
        sanpedro(d, 0.6, rng, leaf=(150, 125, 80))
    elif etapa == 6:
        # árbol seco: solo tronco y ramas
        tr = defaults["tronco"].default if "tronco" in defaults and defaults["tronco"].default else (110, 90, 70)
        trunk(d, BX * SS, BY * SS, BY * SS - 22 * SS, 2.4 * SS, tr)
        for a in (-0.9, -0.4, 0.5, 1.0):
            d.line([(BX * SS, BY * SS - 16 * SS), (BX * SS + math.sin(a) * 7 * SS, BY * SS - 16 * SS - math.cos(a) * 7 * SS)], fill=col(tr, 0.6), width=SS)
    else:
        f(d, s, rng, **kw)
    # sombra en el suelo
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([BX * SS - 9 * SS * s, BY * SS - 2 * SS * s, BX * SS + 11 * SS * s, BY * SS + 2.5 * SS * s], fill=(0, 0, 0, 70))
    sh.alpha_composite(img)
    return sh


def generar():
    n = 62
    especies = asignacion(n)
    hoja4 = Image.new("RGBA", (7 * (W + 1) * 4, n * H * 4), (0, 0, 0, 0))
    hoja1 = Image.new("RGBA", (7 * (W + 1), n * H), (0, 0, 0, 0))
    for i, esp in enumerate(especies):
        for e in range(7):
            big = dibujar(esp, e, seed=i * 31 + e)            # 4x de supermuestreo sobre 1x
            s4 = big                                          # ya es 4x
            s1 = big.resize((W, H), Image.LANCZOS)
            a = s1.getchannel("A").point(lambda v: 255 if v > 120 else 0)
            s1.putalpha(a)
            hoja4.paste(s4, (e * (W + 1) * 4, i * H * 4))
            hoja1.paste(s1, (e * (W + 1), i * H))
    hoja4.save(os.path.join(OUT, "arboles_4x.png"))
    hoja1.save(os.path.join(OUT, "arboles_1x.png"))
    return especies


if __name__ == "__main__":
    print(generar()[:30])
