"""
Mapa del Perú para Peru Tycoon (2048 x 2048), hecho con el relieve real.

Entradas (carpeta datos/):
  relieve.tif  - relieve en metros (NOAA DEM global mosaic), caja W=-84.6 E=-65.4 N=0.6 S=-18.6. Se baja de:
                 https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_global_mosaic/ImageServer/exportImage?bbox=-84.6,-18.6,-65.4,0.6&bboxSR=4326&imageSR=4326&size=2048,2048&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image
  ne_10m_admin_0_countries.geojson, ne_10m_lakes.geojson, ne_10m_rivers_lake_centerlines.geojson
               - Natural Earth (dominio público): https://github.com/nvkelso/natural-earth-vector/tree/master/geojson
Salidas (carpeta salida/):
  peru_costa_sierra_selva.png   - mapa de alturas (gris = altura de la casilla)
  peru_costa_sierra_selva.zonas - una zona por casilla (desierto, selva, sierra, puna, río, lago)
  ciudades_peru.nut             - ciudades para el Game Script DinamicasTingo
  vista_previa.png              - vista del mapa con ciudades

Conversión de píxel a casilla del juego (rotación antihoraria): casilla x = N-1-col, y = fila.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

N = 2048
W, E, NORTE, SUR = -84.6, -65.4, 0.6, -18.6
DX = (E - W) / N
DY = (NORTE - SUR) / N
AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "datos")
SALIDA = os.path.join(AQUI, "salida")

# Zonas (mismos códigos que src/landscape.cpp)
Z_NORMAL, Z_DESIERTO, Z_SELVA, Z_SIERRA, Z_PUNA, Z_RIO, Z_LAGO = range(7)


def px(lon, lat):
    return ((lon - W) / DX, (NORTE - lat) / DY)


def nivel(m):
    """Metros sobre el mar -> altura de casilla. Más detalle en la costa y la selva, Andes comprimidos."""
    m = np.asarray(m, dtype=np.float32)
    tramos = [(0, 1), (400, 4), (2500, 24), (4500, 40), (6800, 52)]
    out = np.zeros_like(m)
    for (m0, n0), (m1, n1) in zip(tramos, tramos[1:]):
        sel = (m > m0) & (m <= m1) if m0 > 0 else (m > 0) & (m <= m1)
        out[sel] = n0 + (m[sel] - m0) / (m1 - m0) * (n1 - n0)
    out[m > tramos[-1][0]] = tramos[-1][1]
    return out


def geometrias(nombre):
    with open(os.path.join(DATOS, nombre), encoding="utf-8") as f:
        return json.load(f)["features"]


def anillos(geom):
    if geom["type"] == "Polygon":
        yield geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        yield from geom["coordinates"]


def lineas(geom):
    if geom["type"] == "LineString":
        yield geom["coordinates"]
    elif geom["type"] == "MultiLineString":
        yield from geom["coordinates"]


def dentro_caja(coords):
    return any(W - 1 < x < E + 1 and SUR - 1 < y < NORTE + 1 for x, y in coords[:: max(1, len(coords) // 50)])


def mascara_poligonos(feats, filtro):
    img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(img)
    for f in feats:
        if not filtro(f["properties"]):
            continue
        for poly in anillos(f["geometry"]):
            ext = poly[0]
            if not dentro_caja(ext):
                continue
            d.polygon([px(x, y) for x, y in ext], fill=255)
            for hueco in poly[1:]:
                d.polygon([px(x, y) for x, y in hueco], fill=0)
    return np.asarray(img) > 0


def cargar_relieve():
    ruta = os.path.join(DATOS, "relieve.tif")
    im = Image.open(ruta)
    if im.mode != "F":
        im = im.convert("F")
    if im.size != (N, N):
        im = im.resize((N, N), Image.BILINEAR)
    dem = np.asarray(im, dtype=np.float32).copy()
    dem[~np.isfinite(dem)] = 0
    dem[dem < -15000] = 0
    return dem


def componentes_borde(mar):
    """Deja como mar solo el agua conectada al borde del mapa (el Pacífico)."""
    from collections import deque
    vis = np.zeros_like(mar)
    q = deque()
    for i in range(N):
        for (r, c) in ((0, i), (N - 1, i), (i, 0), (i, N - 1)):
            if mar[r, c] and not vis[r, c]:
                vis[r, c] = True
                q.append((r, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < N and 0 <= cc < N and mar[rr, cc] and not vis[rr, cc]:
                vis[rr, cc] = True
                q.append((rr, cc))
    return vis


def main():
    os.makedirs(SALIDA, exist_ok=True)
    dem = cargar_relieve()
    print("relieve", dem.shape, float(dem.min()), float(dem.max()))

    paises = geometrias("ne_10m_admin_0_countries.geojson")
    peru = mascara_poligonos(paises, lambda p: p.get("ADM0_A3") == "PER")
    tierra_paises = mascara_poligonos(paises, lambda p: True)

    # Mar: agua del relieve conectada al Pacífico, y tierra según el polígono de países.
    mar = componentes_borde((dem <= 0) & ~tierra_paises) | (~tierra_paises & (dem <= 5))
    mar = componentes_borde(mar)
    tierra = ~mar
    dem = np.where(tierra, np.maximum(dem, 1.0), 0.0)

    # Lagos (Titicaca y otros grandes)
    lagos_f = geometrias("ne_10m_lakes.geojson")
    lago = mascara_poligonos(lagos_f, lambda p: (p.get("scalerank") or 9) <= 6) & tierra

    # Ríos de la selva y principales (Natural Earth)
    rios_img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(rios_img)
    for f in geometrias("ne_10m_rivers_lake_centerlines.geojson"):
        p = f["properties"]
        rank = p.get("scalerank") or 9
        if rank > 7:
            continue
        nombre = (p.get("name") or "")
        ancho = 4 if nombre in ("Amazonas", "Amazon") or rank <= 2 else (3 if rank <= 4 else 2)
        for ln in lineas(f["geometry"]):
            if not dentro_caja(ln):
                continue
            d.line([px(x, y) for x, y in ln], fill=255, width=ancho)
    rio = (np.asarray(rios_img) > 0) & tierra & ~lago

    lev = nivel(dem)
    lev = np.where(tierra, np.maximum(lev, 1), 0)

    # Ríos: hundidos al mínimo de su vecindario para que el agua quede plana.
    from scipy import ndimage
    minimo = ndimage.minimum_filter(lev, size=7)
    lev = np.where(rio, np.maximum(minimo, 1), lev)
    # Lagos planos al nivel de su orilla más baja
    if lago.any():
        from scipy import ndimage
        etiquetas, n = ndimage.label(lago)
        for k in range(1, n + 1):
            sel = etiquetas == k
            borde = ndimage.binary_dilation(sel, iterations=2) & ~sel
            h = np.floor(np.percentile(lev[borde], 20)) if borde.any() else np.floor(lev[sel].min())
            lev[sel] = max(h, 1)
    lev = np.clip(np.floor(lev), 0, 255).astype(np.uint8)
    lev[mar] = 0

    # Divisoria continental por fila: máximo del relieve suavizado
    suave = ndimage.gaussian_filter(dem, 25)
    oeste = np.zeros((N, N), bool)
    cols = np.arange(N)
    divisoria = np.zeros(N)
    for r in range(N):
        fila = suave[r].copy()
        fila[cols < px(-81.5, 0)[0]] = -1  # no buscar en el mar
        divisoria[r] = np.argmax(fila)
    divisoria = ndimage.gaussian_filter1d(ndimage.median_filter(divisoria, 61), 15)
    for r in range(N):
        oeste[r, :int(divisoria[r])] = True
    lat = NORTE - (np.arange(N) + 0.5) * DY
    LAT = np.repeat(lat[:, None], N, axis=1)

    zonas = np.full((N, N), Z_NORMAL, np.uint8)
    chile = mascara_poligonos(paises, lambda p: p.get("ADM0_A3") == "CHL")
    regional = ndimage.gaussian_filter(dem, 12)
    desierto = tierra & oeste & (peru | chile) & (dem < 2000)
    selva = tierra & ~oeste & (dem < 2700) & (regional < 2100)
    # Selva del norte peruano (Jaén, Bagua) al oeste de la divisoria pero húmeda: dejar normal
    sierra = tierra & ~desierto & ~selva & (dem >= 2000) & (dem < 4200)
    puna = tierra & ~desierto & ~selva & (dem >= 4200)
    zonas[desierto] = Z_DESIERTO
    zonas[selva] = Z_SELVA
    zonas[sierra] = Z_SIERRA
    zonas[puna] = Z_PUNA
    zonas[rio] = Z_RIO
    zonas[lago] = Z_LAGO
    zonas[mar] = Z_NORMAL

    Image.fromarray(lev, "L").save(os.path.join(SALIDA, "peru_costa_sierra_selva.png"), optimize=True)
    # casilla (x, y) = píxel (N-1-x, y): voltear horizontalmente
    np.ascontiguousarray(zonas[:, ::-1]).tofile(os.path.join(SALIDA, "peru_costa_sierra_selva.zonas"))
    print("niveles: max", int(lev.max()), "tierra", int(tierra.sum()), "rio", int(rio.sum()), "lago", int(lago.sum()))

    # Ciudades
    with open(os.path.join(AQUI, "ciudades.json"), encoding="utf-8") as f:
        ciudades = json.load(f)
    tam = {"grande": "GSTown.TOWN_SIZE_LARGE", "mediana": "GSTown.TOWN_SIZE_MEDIUM", "pequeña": "GSTown.TOWN_SIZE_SMALL"}
    ok = tierra & ~rio & ~lago
    filas = []
    puntos = []
    for c in ciudades:
        x, y = px(c["lon"], c["lat"])
        col, row = int(round(x)), int(round(y))
        if not ok[row, col]:
            mejor = None
            for rr in range(-12, 13):
                for cc in range(-12, 13):
                    r2, c2 = row + rr, col + cc
                    if 0 <= r2 < N and 0 <= c2 < N and ok[r2, c2]:
                        dd = rr * rr + cc * cc
                        if mejor is None or dd < mejor[0]:
                            mejor = (dd, r2, c2)
            if mejor:
                _, row, col = mejor
        puntos.append((c, col, row))
        filas.append('\t{ n = "%s", x = %d, y = %d, tam = %s, ciudad = %s },' % (
            c["nombre"], N - 1 - col, row, tam.get(c["tam"], "GSTown.TOWN_SIZE_SMALL"), "true" if c.get("ciudad") else "false"))

    control = []
    seco = tierra & ~rio & ~lago
    for lon, la, agua in ((-79.5, -12.0, True), (-77.5, -16.5, True), (-73.0, -6.0, False), (-70.5, -12.0, False),
                          (-76.5, -11.8, False), (-72.0, -14.0, False)):
        x, y = px(lon, la)
        c0, r0 = int(x), int(y)
        if agua:
            assert mar[r0, c0], (lon, la)
        else:
            # buscar una casilla seca rodeada de tierra seca (lejos de ríos)
            for rr in range(0, 40):
                if seco[r0 + rr - 3:r0 + rr + 4, c0 - 3:c0 + 4].all():
                    r0 += rr
                    break
            else:
                raise SystemExit("sin punto de control seco cerca de %s" % ((lon, la),))
        control.append("\t{ x = %d, y = %d, agua = %s }," % (N - 1 - c0, r0, "true" if agua else "false"))

    nut = "﻿/* Ciudades del mapa del Perú (%dx%d, relieve real). Generado por mapa_peru/generar.py */\n" % (N, N)
    nut += "PERU_CIUDADES <- [\n" + "\n".join(filas) + "\n];\n\n"
    nut += "/* Puntos para comprobar que se cargó el mapa del Perú (agua = mar). */\nPERU_CONTROL <- [\n" + "\n".join(control) + "\n];\n"
    with open(os.path.join(SALIDA, "ciudades_peru.nut"), "w", encoding="utf-8") as f:
        f.write(nut)

    vista_previa(lev, zonas, mar, peru, puntos)


def vista_previa(lev, zonas, mar, peru, puntos):
    col = np.zeros((N, N, 3), np.float32)
    colores = {Z_NORMAL: (122, 140, 78), Z_DESIERTO: (214, 186, 132), Z_SELVA: (48, 110, 52),
               Z_SIERRA: (150, 128, 92), Z_PUNA: (176, 164, 136), Z_RIO: (52, 110, 170), Z_LAGO: (52, 110, 170)}
    for z, c in colores.items():
        col[zonas == z] = c
    col[mar] = (36, 74, 130)
    # sombreado del relieve
    l = lev.astype(np.float32)
    gx = np.zeros_like(l)
    gx[:, 1:] = l[:, 1:] - l[:, :-1]
    gy = np.zeros_like(l)
    gy[1:, :] = l[1:, :] - l[:-1, :]
    sombra = np.clip(1.0 - (gx + gy) * 0.12, 0.55, 1.35)
    col = np.clip(col * sombra[..., None], 0, 255).astype(np.uint8)
    img = Image.fromarray(col, "RGB")
    # frontera del Perú
    borde = np.asarray(Image.fromarray((peru * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES)) > 0
    a = np.asarray(img).copy()
    a[borde] = (255, 255, 255)
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    try:
        fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except OSError:
        fuente = ImageFont.load_default()
    for c, x, y in puntos:
        if c["tam"] == "grande" or c.get("ciudad"):
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 205, 60), outline=(0, 0, 0))
            d.text((x + 9, y - 13), c["nombre"], fill=(255, 255, 255), font=fuente, stroke_width=3, stroke_fill=(0, 0, 0))
        else:
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 205, 60), outline=(0, 0, 0))
    img.save(os.path.join(SALIDA, "vista_previa.png"))


if __name__ == "__main__":
    main()
