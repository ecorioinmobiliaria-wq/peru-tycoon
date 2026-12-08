"""
Mapa regional de Peru Tycoon: Huánuco, Tingo María y Pucallpa (2048 x 2048, unos 185 m por casilla).

Entradas:
  region.json        - caja geográfica, ciudades, industrias, atractivos turísticos, bonos de turismo, lagos
  datos/relieve.tif  - relieve en metros de la NOAA para la caja de region.json. Se baja de:
      https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_global_mosaic/ImageServer/exportImage?bbox=-77.3,-11.0,-73.9,-7.6&bboxSR=4326&imageSR=4326&size=2048,2048&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image
Salidas (carpeta salida/):
  <archivo>.png, <archivo>.zonas   - mapa de alturas y zonas (mismos códigos que src/landscape.cpp)
  region_huanuco.nut               - datos para el Game Script DinamicasTingo
  vista_previa.png

Los ríos salen del propio relieve (acumulación de flujo), así siguen los valles reales a esta escala.
Conversión de píxel a casilla (rotación antihoraria): casilla x = N-1-col, y = fila.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

N = 2048
AQUI = os.path.dirname(os.path.abspath(__file__))
Z_NORMAL, Z_DESIERTO, Z_SELVA, Z_SIERRA, Z_PUNA, Z_RIO, Z_LAGO = range(7)

R = json.load(open(os.path.join(AQUI, "region.json"), encoding="utf-8"))
W, E, NORTE, SUR = R["caja"]["W"], R["caja"]["E"], R["caja"]["N"], R["caja"]["S"]
DX, DY = (E - W) / N, (NORTE - SUR) / N
KM_X = 111.32 * math.cos(math.radians((NORTE + SUR) / 2)) * DX
KM_Y = 110.57 * DY
KM2_PX = KM_X * KM_Y


def px(lon, lat):
    return ((lon - W) / DX, (NORTE - lat) / DY)


def nivel(m):
    """Metros -> altura de casilla (los mismos tramos que el mapa del Perú)."""
    m = np.asarray(m, dtype=np.float32)
    tramos = [(0, 1), (400, 4), (2500, 24), (4500, 40), (6800, 52)]
    out = np.ones_like(m)
    for (m0, n0), (m1, n1) in zip(tramos, tramos[1:]):
        sel = (m > m0) & (m <= m1)
        out[sel] = n0 + (m[sel] - m0) / (m1 - m0) * (n1 - n0)
    out[m > tramos[-1][0]] = tramos[-1][1]
    return out


def rellenar_hoyos(h):
    """Priority-flood con pendiente mínima (Barnes 2014): todo píxel drena hacia el borde del mapa."""
    import heapq
    eps = 1e-4
    f = h.ravel().copy()
    hecho = np.zeros(N * N, bool)
    cola = []
    for r in range(N):
        for c in (0, N - 1):
            i = r * N + c
            hecho[i] = True
            cola.append((f[i], i))
    for c in range(1, N - 1):
        for r in (0, N - 1):
            i = r * N + c
            hecho[i] = True
            cola.append((f[i], i))
    heapq.heapify(cola)
    vec = (-N - 1, -N, -N + 1, -1, 1, N - 1, N, N + 1)
    pop, push = heapq.heappop, heapq.heappush
    while cola:
        z, i = pop(cola)
        r, c = divmod(i, N)
        for dv in vec:
            j = i + dv
            if j < 0 or j >= N * N or hecho[j]:
                continue
            rj, cj = divmod(j, N)
            if abs(rj - r) > 1 or abs(cj - c) > 1:
                continue
            hecho[j] = True
            if f[j] <= z:
                f[j] = z + eps
            push(cola, (f[j], j))
    return f.reshape(N, N)


def entradas_de_rios(dem):
    """Ríos grandes que entran desde fuera del mapa (Natural Earth, líneas de la naciente a la desembocadura).
    Devuelve una lista de (fila, col, km² de cuenca aguas arriba)."""
    ruta = os.path.join(AQUI, "datos_ne", "ne_10m_rivers_lake_centerlines.geojson")
    if not os.path.exists(ruta):
        return []
    cuenca = {1: 150000, 2: 150000, 3: 60000, 4: 30000}
    out = []
    for f in json.load(open(ruta, encoding="utf-8"))["features"]:
        g = f["geometry"]
        rank = int(f["properties"].get("scalerank") or 9)
        lineas = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        for ln in lineas:
            for (x0, y0), (x1, y1) in zip(ln, ln[1:]):
                fuera = not (W <= x0 <= E and SUR <= y0 <= NORTE)
                dentro = W <= x1 <= E and SUR <= y1 <= NORTE
                if fuera and dentro:
                    c, r = px(x1, y1)
                    c, r = int(c), int(r)
                    r0, r1, c0, c1 = max(r - 20, 0), min(r + 21, N), max(c - 20, 0), min(c + 21, N)
                    sub = dem[r0:r1, c0:c1]
                    rr, cc = np.unravel_index(np.argmin(sub), sub.shape)
                    out.append((r0 + rr, c0 + cc, cuenca.get(rank, 8000)))
                    print("entrada de río", f["properties"].get("name"), (y1, x1))
    return out


def nivel_suave(m):
    """Metros -> altura de casilla para el mapa regional: pocos niveles, montañas más bajas y anchas."""
    m = np.asarray(m, dtype=np.float32)
    tramos = [(0, 1), (400, 2), (1500, 6), (2500, 10), (4000, 15), (6700, 20)]
    out = np.ones_like(m)
    for (m0, n0), (m1, n1) in zip(tramos, tramos[1:]):
        sel = (m > m0) & (m <= m1)
        out[sel] = n0 + (m[sel] - m0) / (m1 - m0) * (n1 - n0)
    out[m > tramos[-1][0]] = tramos[-1][1]
    return out


def aplanar_pueblos(lev):
    """Llano alrededor de cada pueblo, con borde suave."""
    radios = {"grande": 34, "mediana": 22, "pequeña": 14}
    yy, xx = np.mgrid[0:N, 0:N]
    out = lev.copy()
    for c in R["ciudades"]:
        x, y = px(c["lon"], c["lat"])
        r = radios[c["tam"]]
        r0, r1 = int(max(y - r * 2, 0)), int(min(y + r * 2, N))
        c0, c1 = int(max(x - r * 2, 0)), int(min(x + r * 2, N))
        sub = out[r0:r1, c0:c1]
        d = np.sqrt((yy[r0:r1, c0:c1] - y) ** 2 + (xx[r0:r1, c0:c1] - x) ** 2)
        dentro = d <= r
        if not dentro.any():
            continue
        h = np.median(sub[dentro])
        t = np.clip((d - r) / r, 0, 1)  # 0 dentro, 1 a 2r
        out[r0:r1, c0:c1] = h * (1 - t) + sub * t
    return out


def acumulacion(dem):
    """Área de drenaje (en píxeles) por dirección de máxima pendiente (D8) sobre el relieve suavizado."""
    h = rellenar_hoyos(ndimage.gaussian_filter(dem, 2.0).astype(np.float64))
    mejor = np.zeros((N, N))
    plano = np.arange(N * N).reshape(N, N)
    dest = plano.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            vec = np.roll(np.roll(h, -dy, 0), -dx, 1)
            caida = (h - vec) / (math.sqrt(2) if dx and dy else 1.0)
            idx = np.roll(np.roll(plano, -dy, 0), -dx, 1)
            sel = caida > mejor
            mejor = np.where(sel, caida, mejor)
            dest = np.where(sel, idx, dest)
    # bordes: el agua sale del mapa
    for sl in (np.s_[0, :], np.s_[-1, :], np.s_[:, 0], np.s_[:, -1]):
        dest[sl] = plano[sl]
    dest = dest.ravel()
    orden = np.argsort(-h.ravel(), kind="stable")
    acc = np.ones(N * N)
    for i in orden:
        d = dest[i]
        if d != i:
            acc[d] += acc[i]
    return acc.reshape(N, N)


def main():
    os.makedirs(os.path.join(AQUI, "salida"), exist_ok=True)
    im = Image.open(os.path.join(AQUI, "datos", "relieve.tif"))
    dem = np.asarray(im.convert("F") if im.mode != "F" else im, dtype=np.float32).copy()
    if dem.shape != (N, N):
        dem = np.asarray(Image.fromarray(dem).resize((N, N), Image.BILINEAR))
    dem = np.maximum(dem, 1.0)

    print("acumulación de flujo...")
    acc = acumulacion(dem) * KM2_PX  # km²
    rio_grande = acc > 12000          # Ucayali, Huallaga, Pachitea
    rio_medio = acc > 2500            # Aguaytía, Monzón, Pozuzo, Tulumayo...
    rio_chico = acc > 900
    rio = ndimage.binary_dilation(rio_grande, iterations=2) | ndimage.binary_dilation(rio_medio, iterations=1) | rio_chico
    # El Ucayali viene de fuera del mapa y corre por un llano donde el relieve no marca bien el cauce:
    # se dibuja con la línea de Natural Earth (a ~3 km de la posición real en Pucallpa).
    ucayali = Image.new("L", (N, N), 0)
    du = ImageDraw.Draw(ucayali)
    for f in json.load(open(os.path.join(AQUI, "datos_ne", "ne_10m_rivers_lake_centerlines.geojson"), encoding="utf-8"))["features"]:
        if f["properties"].get("name") != "Ucayali":
            continue
        g = f["geometry"]
        for ln in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]):
            du.line([px(x, y) for x, y in ln], fill=255, width=6)
    ucayali = np.asarray(ucayali) > 0
    rio_grande = rio_grande | ucayali
    rio |= ucayali
    # en la puna y las quebradas empinadas no se dibujan ríos (el motor no pone agua en pendientes fuertes)
    rio &= dem < 3600

    lago = np.zeros((N, N), bool)
    img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(img)
    for L in R.get("lagos", []):
        cx, cy = px(L["lon"], L["lat"])
        a = L["largo_km"] / 2 / KM_X
        b = L["ancho_km"] / 2 / KM_Y
        ang = math.radians(L["angulo"])
        pts = [(cx + a * math.cos(t) * math.cos(ang) - b * math.sin(t) * math.sin(ang),
                cy - (a * math.cos(t) * math.sin(ang) + b * math.sin(t) * math.cos(ang))) for t in np.linspace(0, 2 * math.pi, 64)]
        d.polygon(pts, fill=255)
    lago = np.asarray(img) > 0
    rio &= ~lago

    # Relieve más suave para jugar: se suaviza el relieve y se comprime la altura (menos niveles),
    # y se aplana el terreno alrededor de cada pueblo para que tenga espacio para crecer.
    suave = ndimage.gaussian_filter(dem, 3.0)
    lev = nivel_suave(suave)
    lev = aplanar_pueblos(lev)
    minimo = ndimage.minimum_filter(lev, size=7)
    lev = np.where(rio, np.maximum(minimo, 1), lev)
    if lago.any():
        et, n = ndimage.label(lago)
        for k in range(1, n + 1):
            sel = et == k
            borde = ndimage.binary_dilation(sel, iterations=2) & ~sel
            lev[sel] = max(np.floor(np.percentile(lev[borde], 20)), 1)
    lev = np.clip(np.floor(lev), 1, 255).astype(np.uint8)

    regional = ndimage.gaussian_filter(dem, 40)
    zonas = np.full((N, N), Z_NORMAL, np.uint8)
    selva = (dem < 2300) & (regional < 1800)
    sierra = ~selva & (dem >= 1700) & (dem < 3900)
    puna = ~selva & (dem >= 3900)
    zonas[selva] = Z_SELVA
    zonas[sierra] = Z_SIERRA
    zonas[puna] = Z_PUNA
    zonas[rio] = Z_RIO
    zonas[lago] = Z_LAGO

    base = R["archivo"]
    Image.fromarray(lev, "L").save(os.path.join(AQUI, "salida", base + ".png"), optimize=True)
    np.ascontiguousarray(zonas[:, ::-1]).tofile(os.path.join(AQUI, "salida", base + ".zonas"))
    print("niveles", int(lev.min()), int(lev.max()), "rio", int(rio.sum()), "lago", int(lago.sum()))

    seco = ~rio & ~lago

    def casilla(lat, lon, radio=15):
        x, y = px(lon, lat)
        col, row = int(round(x)), int(round(y))
        col = min(max(col, 0), N - 1)
        row = min(max(row, 0), N - 1)
        if not seco[row, col]:
            mejor = None
            for rr in range(-radio, radio + 1):
                for cc in range(-radio, radio + 1):
                    r2, c2 = row + rr, col + cc
                    if 0 <= r2 < N and 0 <= c2 < N and seco[r2, c2]:
                        dd = rr * rr + cc * cc
                        if mejor is None or dd < mejor[0]:
                            mejor = (dd, r2, c2)
            if mejor:
                _, row, col = mejor
        return col, row

    tam = {"grande": "GSTown.TOWN_SIZE_LARGE", "mediana": "GSTown.TOWN_SIZE_MEDIUM", "pequeña": "GSTown.TOWN_SIZE_SMALL"}
    ciudades, puntos = [], []
    for c in R["ciudades"]:
        col, row = casilla(c["lat"], c["lon"])
        puntos.append((c, col, row))
        ciudades.append('\t\t{ n = "%s", x = %d, y = %d, tam = %s, ciudad = %s },' % (
            c["n"], N - 1 - col, row, tam[c["tam"]], "true" if c["ciudad"] else "false"))
    industrias = []
    for i in R["industrias"]:
        col, row = casilla(i["lat"], i["lon"])
        industrias.append('\t\t{ tipo = "%s", x = %d, y = %d },' % (i["tipo"], N - 1 - col, row))
    atractivos = []
    for a in R["atractivos"]:
        col, row = casilla(a["lat"], a["lon"])
        atractivos.append('\t\t{ n = "%s", x = %d, y = %d },' % (a["n"], N - 1 - col, row))
    turismo = ['\t\t{ n = "%s", bono = %d },' % (t["n"], t["bono"]) for t in R["turismo"]]

    # Puntos de control: casillas de río grande (agua) y de tierra seca lejos de ríos
    control = []
    rg = np.argwhere(ndimage.binary_erosion(ndimage.binary_dilation(rio_grande, iterations=2) & rio, iterations=1))
    rng = np.random.default_rng(1)
    for k in rng.choice(len(rg), 3, replace=False):
        r0, c0 = rg[k]
        control.append("\t\t{ x = %d, y = %d, agua = true }," % (N - 1 - c0, r0))
    tierra_lejos = ndimage.binary_erosion(seco, iterations=6) & (dem < 3500)
    tl = np.argwhere(tierra_lejos)
    for k in rng.choice(len(tl), 3, replace=False):
        r0, c0 = tl[k]
        control.append("\t\t{ x = %d, y = %d, agua = false }," % (N - 1 - c0, r0))

    nut = "﻿/* Mapa regional %s (%dx%d, relieve real). Generado por mapa_region/generar_region.py */\n" % (R["nombre"], N, N)
    nut += "REGION_HUANUCO <- {\n\tnombre = \"%s\",\n\tinicio = \"%s\",\n" % (R["nombre"], R["ciudades"][1]["n"] if False else "Tingo María")
    nut += "\tcontrol = [\n" + "\n".join(control) + "\n\t],\n"
    nut += "\tciudades = [\n" + "\n".join(ciudades) + "\n\t],\n"
    nut += "\tindustrias = [\n" + "\n".join(industrias) + "\n\t],\n"
    nut += "\tatractivos = [\n" + "\n".join(atractivos) + "\n\t],\n"
    nut += "\tturismo = [\n" + "\n".join(turismo) + "\n\t]\n};\n"
    open(os.path.join(AQUI, "salida", "region_huanuco.nut"), "w", encoding="utf-8").write(nut)

    vista(lev, zonas, puntos, [(a, *casilla(a["lat"], a["lon"])) for a in R["atractivos"]],
          [(i, *casilla(i["lat"], i["lon"])) for i in R["industrias"]])


def vista(lev, zonas, puntos, atractivos, industrias):
    col = np.zeros((N, N, 3), np.float32)
    colores = {Z_NORMAL: (122, 140, 78), Z_SELVA: (48, 110, 52), Z_SIERRA: (150, 128, 92),
               Z_PUNA: (176, 164, 136), Z_RIO: (52, 110, 170), Z_LAGO: (52, 110, 170)}
    for z, c in colores.items():
        col[zonas == z] = c
    l = lev.astype(np.float32)
    gx = np.zeros_like(l); gx[:, 1:] = l[:, 1:] - l[:, :-1]
    gy = np.zeros_like(l); gy[1:, :] = l[1:, :] - l[:-1, :]
    col = np.clip(col * np.clip(1.0 - (gx + gy) * 0.25, 0.55, 1.4)[..., None], 0, 255).astype(np.uint8)
    img = Image.fromarray(col, "RGB")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        f = fs = ImageFont.load_default()
    for i, x, y in industrias:
        d.rectangle([x - 5, y - 5, x + 5, y + 5], fill=(90, 90, 90), outline=(0, 0, 0))
    for a, x, y in atractivos:
        d.polygon([(x, y - 9), (x + 8, y + 6), (x - 8, y + 6)], fill=(250, 120, 40), outline=(0, 0, 0))
        d.text((x + 10, y + 2), a["n"], fill=(255, 225, 190), font=fs, stroke_width=2, stroke_fill=(0, 0, 0))
    for c, x, y in puntos:
        r = 8 if c["tam"] == "grande" else (6 if c["tam"] == "mediana" else 4)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 205, 60), outline=(0, 0, 0))
        d.text((x + 10, y - 14), c["n"], fill=(255, 255, 255), font=f if c["tam"] != "pequeña" else fs, stroke_width=3, stroke_fill=(0, 0, 0))
    img.save(os.path.join(AQUI, "salida", "vista_previa.png"))


if __name__ == "__main__":
    main()
