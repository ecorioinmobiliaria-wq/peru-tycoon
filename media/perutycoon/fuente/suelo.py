"""
Suelo de Peru Tycoon para el clima tropical: pasto, tierra, sierra (ichu y piedras), puna rocosa y arenal costero.

Reemplaza los juegos de 19 sprites (uno por pendiente) del suelo base:
  3924 tierra pelada, 3943 / 3962 / 3981 pasto 1/3, 2/3, lleno
  4000 terreno áspero (sierra) + 4019-4022 cuatro variantes planas
  4023 / 4042 rocas (puna)
  4493 / 4512 / 4531 / 4550 desierto 1/4 .. lleno
Genera gfx/suelo_1x.png, gfx/suelo_4x.png y suelo_plantilla.nml (plantillas NML).
"""
import json
import math
import numpy as np
from PIL import Image

TILE = 16.0
HZ = 8.0  # altura de un nivel en unidades de pantalla (1x)

# Pendientes en el orden de los sprites: 0..14 = bits (W=1, S=2, E=4, N=8), luego empinadas 29, 23, 27, 30
SLOPES = list(range(15)) + [29, 23, 27, 30]
W_, S_, E_, N_ = 1, 2, 4, 8
STEEP = 16


def alturas(slope):
    """Alturas (en niveles) de las esquinas N, W, E, S."""
    def h(bit):
        return 1 if slope & bit else 0
    hN, hW, hE, hS = h(N_), h(W_), h(E_), h(S_)
    if slope & STEEP:
        # la esquina opuesta a la que falta sube a 2
        faltante = [b for b in (W_, S_, E_, N_) if not slope & b][0]
        opuesta = {W_: E_, E_: W_, N_: S_, S_: N_}[faltante]
        if opuesta == N_: hN = 2
        if opuesta == W_: hW = 2
        if opuesta == E_: hE = 2
        if opuesta == S_: hS = 2
    return hN, hW, hE, hS


def superficie(slope):
    """Función z(x, y) por triángulos, igual que el motor (diagonal entre esquinas de igual altura)."""
    hN, hW, hE, hS = alturas(slope)
    # esquinas: N=(0,0) W=(16,0) E=(0,16) S=(16,16)
    if hW == hE and hN != hS:
        diag = "WE"
    elif hN == hS and hW != hE:
        diag = "NS"
    elif slope in (W_ | E_,):
        diag = "WE"
    else:
        diag = "NS"

    def z(x, y):
        u, v = x / TILE, y / TILE
        if diag == "NS":
            # triángulos N-W-S (u >= v) y N-E-S (u < v)
            zw = hN + (hW - hN) * (u - v) + (hS - hN) * v
            ze = hN + (hE - hN) * (v - u) + (hS - hN) * u
            return np.where(u >= v, zw, ze) * HZ
        else:
            # triángulos W-N-E (u + v <= 1) y W-S-E
            za = hN + (hW - hN) * u + (hE - hN) * v
            zb = hS + (hE - hS) * (1 - u) + (hW - hS) * (1 - v)
            return np.where(u + v <= 1, za, zb) * HZ
    return z, max(hN, hW, hE, hS)


# ---------------- ruido periódico (se repite cada casilla) ----------------

def ruido_periodico(seed, celdas):
    rng = np.random.default_rng(seed)
    g = rng.random((celdas, celdas))

    def f(u, v):
        x = (u % 1.0) * celdas
        y = (v % 1.0) * celdas
        x0 = np.floor(x).astype(int) % celdas
        y0 = np.floor(y).astype(int) % celdas
        x1 = (x0 + 1) % celdas
        y1 = (y0 + 1) % celdas
        fx = x - np.floor(x)
        fy = y - np.floor(y)
        fx = fx * fx * (3 - 2 * fx)
        fy = fy * fy * (3 - 2 * fy)
        a = g[x0, y0] * (1 - fx) + g[x1, y0] * fx
        b = g[x0, y1] * (1 - fx) + g[x1, y1] * fx
        return a * (1 - fy) + b * fy
    return f


def fbm(seed, u, v, octavas=(4, 8, 16, 32), pesos=(0.45, 0.3, 0.17, 0.08)):
    total = 0
    for i, (c, p) in enumerate(zip(octavas, pesos)):
        total = total + ruido_periodico(seed * 31 + i, c)(u, v) * p
    return total / sum(pesos)


_UMBRALES = {}


def cubrir(seed, u, v, cobertura):
    """Máscara 0..1 que cubre la fracción 'cobertura' de la casilla, con borde suave."""
    if cobertura >= 1:
        return np.ones_like(u)
    if cobertura <= 0:
        return np.zeros_like(u)
    if (seed, cobertura) not in _UMBRALES:
        g = np.linspace(0, 1, 128, endpoint=False)
        U, V = np.meshgrid(g, g)
        _UMBRALES[(seed, cobertura)] = np.quantile(fbm(seed, U, V, (4, 8), (0.6, 0.4)), 1 - cobertura)
    m = fbm(seed, u, v, (4, 8), (0.6, 0.4))
    return np.clip((m - _UMBRALES[(seed, cobertura)]) * 12 + 0.5, 0, 1)


def mezcla(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return np.asarray(a, np.float32) * (1 - t) + np.asarray(b, np.float32) * t


def puntos(seed, u, v, celdas, radio, densidad):
    """Manchas pequeñas (matas, piedras) repartidas al azar, periódicas. Devuelve intensidad 0..1 y un valor aleatorio por mata."""
    rng = np.random.default_rng(seed)
    cx = rng.random((celdas, celdas))
    cy = rng.random((celdas, celdas))
    on = rng.random((celdas, celdas)) < densidad
    val = rng.random((celdas, celdas))
    x = (u % 1.0) * celdas
    y = (v % 1.0) * celdas
    ix = np.floor(x).astype(int)
    iy = np.floor(y).astype(int)
    best = np.zeros_like(u)
    bval = np.zeros_like(u)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            jx = (ix + dx) % celdas
            jy = (iy + dy) % celdas
            px = ix + dx + cx[jx, jy]
            py = iy + dy + cy[jx, jy]
            d = np.sqrt((x - px) ** 2 + (y - py) ** 2) / (radio)
            k = np.clip(1 - d, 0, 1) * on[jx, jy]
            sel = k > best
            best = np.where(sel, k, best)
            bval = np.where(sel, val[jx, jy], bval)
    return best, bval


# ---------------- texturas por tipo de suelo ----------------

TIERRA = (120, 104, 68)
TIERRA_OSC = (96, 82, 54)
PASTO = (86, 128, 52)
PASTO_CLARO = (118, 152, 62)
PASTO_OSC = (58, 96, 40)
ICHU = (190, 162, 92)
ICHU_OSC = (150, 124, 66)
SIERRA = (142, 112, 76)
PIEDRA = (150, 144, 134)
PIEDRA_OSC = (92, 86, 80)
PUNA = (132, 120, 98)
ARENA = (222, 192, 138)
ARENA_OSC = (196, 162, 108)


def tex_tierra(u, v, seed):
    n = fbm(seed, u, v)
    c = mezcla(TIERRA_OSC, TIERRA, n * 1.4 - 0.2)
    p, _ = puntos(seed + 5, u, v, 24, 0.35, 0.35)
    return mezcla(c, PIEDRA_OSC, p * 0.6)


def tex_pasto(u, v, seed, cobertura):
    base = tex_tierra(u, v, seed)
    n = fbm(seed + 1, u, v)
    hierba = mezcla(PASTO_OSC, PASTO, n * 1.5 - 0.15)
    claro = fbm(seed + 2, u, v, (8, 16), (0.6, 0.4))
    hierba = mezcla(hierba, PASTO_CLARO, (claro - 0.55) * 2.5)
    # briznas finas
    b = ruido_periodico(seed + 3, 64)(u, v)
    hierba = hierba * (0.9 + 0.2 * b)[..., None]
    return mezcla(base, hierba, cubrir(seed + 4, u, v, cobertura))


def tex_sierra(u, v, seed):
    n = fbm(seed, u, v)
    c = mezcla(TIERRA_OSC, SIERRA, n * 1.3)
    pasto_seco = fbm(seed + 9, u, v, (4, 8), (0.6, 0.4))
    c = mezcla(c, (150, 140, 84), (pasto_seco - 0.45) * 1.6)
    m, val = puntos(seed + 1, u, v, 20, 0.55, 0.55)
    mata = mezcla(ICHU_OSC, ICHU, val)
    c = mezcla(c, mata, np.clip(m * 2.2, 0, 1))
    p, pv = puntos(seed + 2, u, v, 16, 0.4, 0.25)
    piedra = mezcla(PIEDRA_OSC, PIEDRA, pv)
    return mezcla(c, piedra, np.clip(p * 2.5, 0, 1))


def tex_puna(u, v, seed):
    n = fbm(seed, u, v)
    c = mezcla((104, 96, 82), PUNA, n * 1.3)
    r, rv = puntos(seed + 1, u, v, 8, 0.75, 0.6)
    roca = mezcla(PIEDRA_OSC, PIEDRA, np.clip(rv * 0.6 + r * 0.6, 0, 1))
    c = mezcla(c, roca, np.clip(r * 3, 0, 1))
    m, mv = puntos(seed + 2, u, v, 24, 0.5, 0.4)
    c = mezcla(c, mezcla(ICHU_OSC, ICHU, mv), np.clip(m * 2.2, 0, 1) * (r < 0.2))
    return c


def tex_arena(u, v, seed, cobertura):
    n = fbm(seed, u, v)
    # ondas de arena en diagonal
    onda = 0.5 + 0.5 * np.sin((u * 3 + v * 5) * 2 * math.pi + n * 4)
    arena = mezcla(ARENA_OSC, ARENA, n * 0.9 + onda * 0.35)
    if cobertura >= 1:
        return arena
    resto = tex_sierra(u, v, seed + 7)
    return mezcla(resto, arena, cubrir(seed + 4, u, v, cobertura))


# ---------------- render de una casilla ----------------

def render(slope, textura, escala):
    z, hmax = superficie(slope)
    # extensión en pantalla (1x): x de -32 a 32; y de -8*hmax a 32
    xofs = -31 * escala
    ymin = int(math.floor(-HZ * hmax)) - 1
    yofs = ymin * escala
    ancho = 64 * escala
    alto = int((32 - ymin + 1) * escala)
    ss = 3  # supermuestreo
    cols = (np.arange(ancho * ss) + 0.5) / ss + xofs
    rows = (np.arange(alto * ss) + 0.5) / ss + yofs
    SX, SY = np.meshgrid(cols / escala, rows / escala)
    # invertir proyección: sx = (y - x) * 2 ; sy = x + y - z
    d = SX / 2.0
    zz = np.zeros_like(SX)
    for _ in range(12):
        s = SY + zz
        x = (s - d) / 2
        y = (s + d) / 2
        zz = 0.5 * zz + 0.5 * z(np.clip(x, 0, TILE), np.clip(y, 0, TILE))
    s = SY + zz
    x = (s - d) / 2
    y = (s + d) / 2
    eps = 0.35
    dentro = (x >= -eps) & (x <= TILE + eps) & (y >= -eps) & (y <= TILE + eps)
    xc, yc = np.clip(x, 0, TILE), np.clip(y, 0, TILE)
    u, v = xc / TILE, yc / TILE
    col = textura(u, v)
    # luz según la pendiente local
    h = 0.25
    zx = (z(np.clip(xc + h, 0, TILE), yc) - z(np.clip(xc - h, 0, TILE), yc)) / (2 * h)
    zy = (z(xc, np.clip(yc + h, 0, TILE)) - z(xc, np.clip(yc - h, 0, TILE))) / (2 * h)
    # normal = (-zx, -zy, 1); luz desde arriba a la izquierda de la pantalla (+x, -y)
    L = np.array([0.45, -0.35, 1.0])
    L = L / np.linalg.norm(L)
    nrm = np.sqrt(zx ** 2 + zy ** 2 + 1)
    luz = (-zx * L[0] - zy * L[1] + L[2]) / nrm
    luz0 = L[2]
    f = 1.0 + (luz - luz0) * 1.1
    col = col * np.clip(f, 0.6, 1.3)[..., None]
    rgba = np.zeros(SX.shape + (4,), np.float32)
    rgba[..., :3] = np.clip(col, 0, 255)
    rgba[..., 3] = dentro * 255.0
    # reducir supermuestreo
    rgba = rgba.reshape(alto, ss, ancho, ss, 4)
    a = rgba[..., 3].mean(axis=(1, 3))
    rgb = (rgba[..., :3] * (rgba[..., 3:4] / 255.0)).sum(axis=(1, 3)) / np.maximum(rgba[..., 3].sum(axis=(1, 3))[..., None] / 255.0, 1e-6)
    out = np.zeros((alto, ancho, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = np.where(a >= 96, 255, 0).astype(np.uint8)  # bordes duros, como el suelo original
    return Image.fromarray(out, "RGBA"), xofs, yofs


def juegos():
    """Lista de (nombre, primer_sprite, pendientes, función de textura)."""
    J = []
    J.append(("tierra", 3924, SLOPES, lambda u, v: tex_pasto(u, v, 10, 0.12)))
    J.append(("pasto13", 3943, SLOPES, lambda u, v: tex_pasto(u, v, 10, 0.34)))
    J.append(("pasto23", 3962, SLOPES, lambda u, v: tex_pasto(u, v, 10, 0.67)))
    J.append(("pasto", 3981, SLOPES, lambda u, v: tex_pasto(u, v, 10, 1.0)))
    J.append(("sierra", 4000, SLOPES, lambda u, v: tex_sierra(u, v, 20)))
    J.append(("sierra_v", 4019, [0, 0, 0, 0], None))  # 4 variantes planas, abajo
    J.append(("puna1", 4023, SLOPES, lambda u, v: tex_puna(u, v, 30)))
    J.append(("puna2", 4042, SLOPES, lambda u, v: tex_puna(u, v, 31)))
    J.append(("arena14", 4493, SLOPES, lambda u, v: tex_arena(u, v, 40, 0.25)))
    J.append(("arena24", 4512, SLOPES, lambda u, v: tex_arena(u, v, 40, 0.5)))
    J.append(("arena34", 4531, SLOPES, lambda u, v: tex_arena(u, v, 40, 0.75)))
    J.append(("arena", 4550, SLOPES, lambda u, v: tex_arena(u, v, 40, 1.0)))
    return J


def generar():
    nml = []
    for escala, sufijo in ((1, "1x"), (4, "4x")):
        filas = []
        for nombre, primero, pend, tex in juegos():
            sprites = []
            for i, s in enumerate(pend):
                if tex is None:
                    t = (lambda k: (lambda u, v: tex_sierra(u, v, 21 + k)))(i)
                else:
                    t = tex
                sprites.append(render(s, t, escala))
            filas.append((nombre, primero, sprites))
        # hoja: una fila por juego
        ancho = max(sum(im.width + escala for im, _, _ in sp) for _, _, sp in filas)
        alto = sum(max(im.height for im, _, _ in sp) + escala for _, _, sp in filas)
        hoja = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        y = 0
        for nombre, primero, sprites in filas:
            x = 0
            tmpl = []
            for im, xo, yo in sprites:
                hoja.paste(im, (x, y))
                tmpl.append("[%d, %d, %d, %d, %d, %d]" % (x, y, im.width, im.height, xo, yo))
                x += im.width + escala
            nml.append((sufijo, nombre, primero, tmpl))
            y += max(im.height for im, _, _ in sprites) + escala
        hoja.save("gfx/suelo_%s.png" % sufijo)
    # plantillas NML
    lineas = ["/* Generado por suelo.py: suelo peruano para el clima tropical */"]
    for sufijo, nombre, primero, tmpl in nml:
        lineas.append("template tmpl_suelo_%s_%s() { %s }" % (nombre, sufijo, " ".join(tmpl)))
    lineas.append("if (climate == CLIMATE_TROPICAL) {")
    for sufijo, nombre, primero, tmpl in nml:
        if sufijo != "1x":
            continue
        lineas.append('    replace suelo_%s(%d, "gfx/suelo_8bpp.png") { tmpl_suelo_%s_1x() }' % (nombre, primero, nombre))
        lineas.append('    alternative_sprites(suelo_%s, ZOOM_LEVEL_NORMAL, BIT_DEPTH_32BPP, "gfx/suelo_1x.png") { tmpl_suelo_%s_1x() }' % (nombre, nombre))
        lineas.append('    alternative_sprites(suelo_%s, ZOOM_LEVEL_IN_4X, BIT_DEPTH_32BPP, "gfx/suelo_4x.png") { tmpl_suelo_%s_4x() }' % (nombre, nombre))
    lineas.append("}")
    open("suelo_plantilla.nml", "w", encoding="utf-8").write("\n".join(lineas) + "\n")
    print("ok")


if __name__ == "__main__":
    generar()
