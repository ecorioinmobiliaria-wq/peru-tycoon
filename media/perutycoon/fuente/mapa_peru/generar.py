"""
Mapa de alturas del Perú para Peru Tycoon (1024 x 1024).
Costa desértica baja, cordillera de los Andes, altiplano y selva amazónica con sus ríos.
Escala: 55 píxeles por grado. Píxel (col, fila) -> casilla (1023 - col, fila) con rotación antihoraria.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

N = 1024
PX = 55.0
LON0, LAT0 = -81.6, 0.2
OUT = os.path.dirname(os.path.abspath(__file__))


def xy(lon, lat):
    return ((lon - LON0) * PX, (LAT0 - lat) * PX)


# Costa del Pacífico de norte a sur (incluye tramos de Ecuador y Chile para cerrar el mar)
COSTA = [(-80.6, 0.3), (-80.9, -1.2), (-80.3, -2.6), (-80.45, -3.4), (-80.6, -3.6), (-81.1, -4.2), (-81.3, -4.7),
         (-81.1, -5.4), (-80.9, -6.0), (-79.95, -6.8), (-79.6, -7.2), (-79.1, -8.1), (-78.6, -9.1), (-78.2, -10.0),
         (-77.6, -11.0), (-77.15, -12.05), (-76.9, -12.5), (-76.3, -13.6), (-76.2, -13.9), (-75.6, -14.7),
         (-75.2, -15.2), (-74.4, -15.8), (-73.7, -16.2), (-72.9, -16.6), (-72.4, -17.0), (-71.4, -17.7),
         (-70.4, -18.35), (-70.3, -19.0)]
# Eje de los Andes y altura de cumbre (0-255)
ANDES = [(-79.6, -3.0, 165), (-79.3, -4.6, 170), (-78.9, -6.0, 185), (-78.3, -7.3, 205), (-77.6, -9.0, 235),
         (-77.1, -10.3, 225), (-75.9, -11.8, 225), (-74.6, -13.3, 220), (-72.8, -13.8, 230), (-71.5, -14.6, 220),
         (-70.3, -15.9, 215), (-69.8, -17.2, 225), (-69.4, -18.6, 220)]
# Ríos de la selva (se tallan a nivel del mar)
RIOS = {
    "Huallaga": [(-76.0, -9.3), (-76.11, -8.93), (-76.5, -8.18), (-76.75, -7.18), (-76.35, -6.5), (-76.1, -5.9), (-75.5, -5.1)],
    "Marañón": [(-77.6, -4.6), (-76.4, -4.8), (-75.5, -5.1), (-74.4, -4.8), (-73.6, -4.5)],
    "Ucayali": [(-73.6, -10.9), (-74.3, -9.5), (-74.55, -8.38), (-75.0, -7.33), (-74.6, -6.2), (-73.85, -5.05), (-73.6, -4.5)],
    "Amazonas": [(-73.6, -4.5), (-73.25, -3.75), (-72.4, -3.4), (-71.8, -3.3), (-70.0, -4.2), (-67.5, -3.5), (-63.0, -3.3)],
    "Madre de Dios": [(-71.4, -12.7), (-70.4, -12.7), (-69.2, -12.6), (-68.6, -11.6), (-66.0, -10.5)],
    "Napo": [(-75.4, -1.0), (-74.5, -2.0), (-73.4, -3.2), (-73.2, -3.5)],
}

# Frontera del Perú (para el mapa de vista previa)
PERU = [(-80.45, -3.4), (-80.1, -3.5), (-80.1, -4.3), (-79.4, -4.5), (-79.0, -5.0), (-78.6, -4.5), (-78.3, -3.4),
        (-77.0, -2.8), (-75.6, -1.6), (-75.2, -0.9), (-75.5, -0.1), (-74.8, -0.2), (-73.5, -1.3), (-72.0, -2.4),
        (-70.5, -2.0), (-70.0, -4.2), (-70.9, -4.4), (-72.9, -5.2), (-73.9, -7.4), (-72.8, -9.0), (-70.6, -9.5),
        (-70.5, -11.0), (-69.6, -10.9), (-68.7, -12.5), (-68.9, -13.3), (-69.1, -14.3), (-69.4, -15.3), (-69.0, -16.2),
        (-69.8, -17.3), (-69.5, -17.6), (-70.4, -18.35)] + COSTA[::-1][2:-6]


def poly_mask(pts, fill=255):
    img = Image.new("L", (N, N), 0)
    ImageDraw.Draw(img).polygon([xy(*p) for p in pts], fill=fill)
    return np.array(img) > 0


def polyline_dist(points):
    """Distancia (en píxeles) de cada píxel a una polilínea, y el valor interpolado del tercer campo."""
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    best = np.full((N, N), 1e9, np.float32)
    val = np.zeros((N, N), np.float32)
    side = np.zeros((N, N), np.float32)
    P = [(*xy(p[0], p[1]), p[2] if len(p) > 2 else 0) for p in points]
    for (x0, y0, v0), (x1, y1, v1) in zip(P[:-1], P[1:]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
        px, py = x0 + t * dx, y0 + t * dy
        d = np.hypot(xx - px, yy - py)
        m = d < best
        best[m] = d[m]
        val[m] = (v0 + t * (v1 - v0))[m]
        side[m] = np.sign(dx * (yy - y0) - dy * (xx - x0))[m]   # >0: a la derecha (este, yendo de norte a sur)
    return best, val, side


def ruido(seed, escalas=((256, 1.0), (128, 0.5), (64, 0.25), (32, 0.12), (16, 0.06))):
    rng = np.random.default_rng(seed)
    total = np.zeros((N, N), np.float32)
    for s, a in escalas:
        g = rng.random((N // s + 2, N // s + 2)).astype(np.float32)
        img = Image.fromarray((g * 255).astype(np.uint8)).resize(((N // s + 2) * s, (N // s + 2) * s), Image.BICUBIC)
        total += a * (np.array(img, np.float32)[:N, :N] / 255.0 - 0.5)
    return total


def main():
    # 1. Mar: todo lo que queda al oeste de la costa
    tierra = poly_mask(COSTA + [(-60, -25), (-60, 5)])
    # 2. Distancias a costa y a los Andes
    dcosta, _, _ = polyline_dist([(p[0], p[1]) for p in COSTA])
    dandes, cumbre, lado = polyline_dist(ANDES)
    este = (lado < 0)

    r1 = ruido(7)
    r2 = ruido(11, ((48, 1.0), (24, 0.5), (12, 0.25)))

    h = np.zeros((N, N), np.float32)
    # Vertiente occidental: de la costa baja a la cumbre
    w_frac = np.clip(dcosta / np.maximum(dcosta + dandes, 1), 0, 1)
    occ = 4 + (cumbre - 4) * np.clip((w_frac - 0.12) / 0.6, 0, 1) ** 1.0
    occ = np.where(dcosta < 30, np.minimum(occ, 4 + dcosta * 0.25), occ)     # franja costera baja (desierto)
    # Vertiente oriental: cumbre que baja a la selva alta y luego al llano amazónico
    ancho = 85.0
    selva_base = np.clip(36 - (dandes - 150) * 0.02, 24, 36)
    ori = selva_base + (cumbre - selva_base) * np.exp(-(dandes / ancho) ** 2) + 25 * np.exp(-((dandes - 110) / 35) ** 2)
    h = np.where(este, ori, occ)
    # Altiplano: meseta amplia al sur
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    ax, ay = xy(-70.6, -15.6)
    alti = np.exp(-(((xx - ax) / 70) ** 2 + ((yy - ay) / 45) ** 2))
    h = np.maximum(h, alti * 200)
    # Relieve: más fuerte en la sierra, suave en la selva y la costa
    sierra = np.clip((h - 40) / 120, 0, 1)
    h = h + r1 * (30 * sierra + 6) + r2 * (22 * sierra)
    h = np.clip(h, 3, 255)
    # Valle del Huallaga (Tingo María - Yurimaguas): fondo de valle amplio y llano
    dval, _, _ = polyline_dist(RIOS["Huallaga"])
    h = np.where(dval < 26, np.minimum(h, 30 + np.clip(dval - 8, 0, None) * 4), h)

    # 3. Ríos de la selva tallados a nivel del mar (2-3 píxeles de ancho)
    rios_img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(rios_img)
    for nombre, pts in RIOS.items():
        ancho_r = 4 if nombre in ("Amazonas", "Ucayali", "Marañón") else 3
        d.line([xy(*p) for p in pts], fill=255, width=ancho_r, joint="curve")
    rios = np.array(rios_img) > 0

    h[~tierra] = 0
    h[rios] = 0
    hm = Image.fromarray(h.astype(np.uint8))
    hm.save(os.path.join(OUT, "peru_1024.png"))

    # 4. Vista previa en color
    prev = np.zeros((N, N, 3), np.uint8)
    lv = h
    def mix(c1, c2, t):
        t = np.clip(t, 0, 1)[..., None]
        return (np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)
    prev[:] = mix((214, 190, 140), (196, 168, 120), (lv - 3) / 30)                   # costa desierto
    sel = este & (lv < 70)
    prev[sel] = mix((46, 120, 60), (70, 140, 70), (lv - 20) / 50)[sel]              # selva
    sier = lv >= 70
    prev[sier] = mix((140, 130, 95), (120, 100, 80), (lv - 70) / 100)[sier]       # sierra
    alto = lv >= 190
    prev[alto] = mix((200, 200, 200), (250, 250, 252), (lv - 190) / 50)[alto]      # nevados
    prev[(h == 0) & tierra] = (60, 120, 190)
    prev[~tierra] = (40, 90, 160)
    img = Image.fromarray(prev)
    dr = ImageDraw.Draw(img)
    from PIL import ImageFont
    try:
        fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    except OSError:
        fuente = None
    dr.line([xy(*p) for p in PERU + [PERU[0]]], fill=(255, 255, 255), width=2)
    ciudades = json.load(open(os.path.join(OUT, "ciudades.json"), encoding="utf-8"))
    for c in ciudades:
        x, y = xy(c["lon"], c["lat"])
        r = 6 if c["tam"] == "grande" else 4 if c["tam"] == "mediana" else 3
        dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 215, 80), outline=(40, 30, 10))
        if c["tam"] != "pequeña":
            dr.text((x + 7, y - 8), c["nombre"], fill=(255, 255, 255), font=fuente, stroke_width=2, stroke_fill=(30, 30, 30))
    img.save(os.path.join(OUT, "peru_vista_previa.png"))
    print("costa/sierra/selva listo; tierra %.0f%%" % (100 * tierra.mean()))


if __name__ == "__main__":
    main()
