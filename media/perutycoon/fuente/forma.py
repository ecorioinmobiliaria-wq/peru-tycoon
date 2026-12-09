"""
Formas redondeadas para los vehículos de Peru Tycoon.

Todo se describe en coordenadas del vehículo: a = a lo largo (hacia adelante), s = al costado, z = altura.
  loft(...)   une dos contornos horizontales (abajo y arriba): carrocerías con esquinas redondeadas,
              parabrisas inclinados y techos curvos.
  tubo(...)   cilindro a lo largo del vehículo con radio variable (fuselajes, tanques).
  rueda(...)  rueda redonda con aro.
Las caras se sombrean según su orientación respecto a la luz, como en los gráficos del juego.
"""
import math
from iso import Scene, shade

VISTA = (1.0, 1.0, 1.15)          # hacia donde mira el espectador (en el mundo)
LUZ = (0.35, -0.55, 0.9)          # luz desde arriba a la izquierda de la pantalla
_n = math.sqrt(sum(c * c for c in LUZ))
LUZ = tuple(c / _n for c in LUZ)


def rrect(largo, ancho, r, n=4, a0=0.0, s0=0.0):
    """Rectángulo con esquinas redondeadas (lista de puntos (a, s)), en sentido antihorario."""
    r = min(r, largo / 2 - 1e-3, ancho / 2 - 1e-3)
    hl, hw = largo / 2 - r, ancho / 2 - r
    pts = []
    for cx, cy, t0 in ((hl, hw, 0), (-hl, hw, 90), (-hl, -hw, 180), (hl, -hw, 270)):
        for k in range(n + 1):
            t = math.radians(t0 + 90 * k / n)
            pts.append((a0 + cx + r * math.cos(t), s0 + cy + r * math.sin(t)))
    return pts


def proa(largo, ancho, punta=0.35, n=6, a0=0.0):
    """Contorno de casco de barco: popa recta redondeada y proa en punta curva."""
    hl, hw = largo / 2, ancho / 2
    pts = []
    for k in range(n + 1):                      # costado derecho hacia la proa
        t = k / n
        a = -hl + t * largo
        s = hw * (1 - max(0, (t - (1 - punta)) / punta) ** 2)
        pts.append((a0 + a, s))
    for k in range(n, -1, -1):                  # costado izquierdo de vuelta
        t = k / n
        a = -hl + t * largo
        s = hw * (1 - max(0, (t - (1 - punta)) / punta) ** 2)
        pts.append((a0 + a, -s))
    return pts


def encoger(pts, da_frente=0.0, da_atras=0.0, ds=0.0):
    """Encoge un contorno: recorta adelante/atrás y a los costados (para parabrisas y techos curvos)."""
    amax = max(p[0] for p in pts)
    amin = min(p[0] for p in pts)
    out = []
    for a, s in pts:
        if a > 0:
            a = a - da_frente * (a / amax if amax else 0)
        else:
            a = a + da_atras * (a / amin if amin else 0)
        s = s - math.copysign(ds, s) if abs(s) > ds else 0.0
        out.append((a, s))
    return out


class Modelo:
    def __init__(self, ang):
        self.s = Scene()
        self.ux, self.uy = math.cos(ang), math.sin(ang)
        self.vx, self.vy = -self.uy, self.ux

    def w(self, a, s, z):
        return (self.ux * a + self.vx * s, self.uy * a + self.vy * s, z)

    def cara(self, pts_w, color, borde=True, bias=0.0, plana=False, centro=None):
        # normal por Newell (robusta para polígonos de muchos puntos)
        nx = ny = nz = 0.0
        m = len(pts_w)
        for i in range(m):
            x0, y0, z0 = pts_w[i]
            x1, y1, z1 = pts_w[(i + 1) % m]
            nx += (y0 - y1) * (z0 + z1)
            ny += (z0 - z1) * (x0 + x1)
            nz += (x0 - x1) * (y0 + y1)
        L = math.sqrt(nx * nx + ny * ny + nz * nz)
        if L < 1e-9:
            return
        nx, ny, nz = nx / L, ny / L, nz / L
        if centro is not None:
            cx = sum(p[0] for p in pts_w) / m - centro[0]
            cy = sum(p[1] for p in pts_w) / m - centro[1]
            cz = sum(p[2] for p in pts_w) / m - centro[2]
            if nx * cx + ny * cy + nz * cz < 0:
                nx, ny, nz = -nx, -ny, -nz
        if nx * VISTA[0] + ny * VISTA[1] + nz * VISTA[2] < 0:
            if plana:
                nx, ny, nz = -nx, -ny, -nz
            else:
                return
        luz = nx * LUZ[0] + ny * LUZ[1] + nz * LUZ[2]
        f = 0.62 + 0.45 * max(-0.2, luz)
        c = shade(color, f)
        self.s.quad(pts_w, c, shade(color, 0.42) if borde else None, bias)

    def loft(self, abajo, z0, arriba, z1, color, techo=None, borde=True, tapa=True, bias=0.0):
        """Une el contorno 'abajo' (a altura z0) con 'arriba' (a z1). Ambos con la misma cantidad de puntos."""
        n = len(abajo)
        ca = sum(p[0] for p in abajo + arriba) / (2 * n)
        cs = sum(p[1] for p in abajo + arriba) / (2 * n)
        centro = self.w(ca, cs, (z0 + z1) / 2)
        for i in range(n):
            j = (i + 1) % n
            q = [self.w(*abajo[i], z0), self.w(*abajo[j], z0), self.w(*arriba[j], z1), self.w(*arriba[i], z1)]
            self.cara(q, color, borde=False, bias=bias, centro=centro)
        if tapa:
            self.cara([self.w(a, s, z1) for a, s in arriba], techo or color, borde=borde, bias=bias + 0.02, centro=centro)

    def bloque(self, plano, z0, z1, color, techo=None, borde=True, bias=0.0):
        self.loft(plano, z0, plano, z1, color, techo, borde, bias=bias)

    def tubo(self, a0, a1, radio, zc, s0=0.0, color=(240, 240, 240), lados=12, perfil=None, borde=False, bias=0.0):
        """Cilindro a lo largo de 'a' entre a0 y a1. perfil(t) da el factor de radio (0..1) en t de 0 a 1."""
        segs = 10 if perfil else 1
        perfil = perfil or (lambda t: 1.0)
        anillos = []
        for k in range(segs + 1):
            t = k / segs
            a = a0 + (a1 - a0) * t
            r = radio * perfil(t)
            anillos.append([(a, s0 + r * math.cos(2 * math.pi * i / lados), zc + r * math.sin(2 * math.pi * i / lados))
                            for i in range(lados)])
        for k in range(segs):
            ac = (anillos[k][0][0] + anillos[k + 1][0][0]) / 2
            centro = self.w(ac, s0, zc)
            for i in range(lados):
                j = (i + 1) % lados
                p = [anillos[k][i], anillos[k + 1][i], anillos[k + 1][j], anillos[k][j]]
                self.cara([self.w(*q) for q in p], color, borde=borde, bias=bias, centro=centro)
        centro = self.w((a0 + a1) / 2, s0, zc)
        for anillo in (anillos[0], anillos[-1]):
            self.cara([self.w(*q) for q in anillo], color, borde=False, bias=bias, centro=centro)

    def rueda(self, a, s, r=0.85, ancho=0.55, z=None, color=(30, 30, 32), aro=(170, 172, 178), bias=0.0):
        """Rueda redonda vista de costado (eje a lo largo de s)."""
        zc = r if z is None else z
        lados = 12
        for lado in (-1, 1):
            s1 = s + lado * ancho / 2
            pts = [(a + r * math.cos(2 * math.pi * i / lados), s1, zc + r * math.sin(2 * math.pi * i / lados)) for i in range(lados)]
            self.cara([self.w(*p) for p in pts], color, borde=False, plana=True, bias=bias + 0.1)
            pa = [(a + r * 0.5 * math.cos(2 * math.pi * i / 8), s1 + lado * 0.02, zc + r * 0.5 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
            self.cara([self.w(*p) for p in pa], aro, borde=False, plana=True, bias=bias + 0.12)
        for i in range(lados):
            j = (i + 1) % lados
            p = [(a + r * math.cos(2 * math.pi * i / lados), s - ancho / 2, zc + r * math.sin(2 * math.pi * i / lados)),
                 (a + r * math.cos(2 * math.pi * j / lados), s - ancho / 2, zc + r * math.sin(2 * math.pi * j / lados)),
                 (a + r * math.cos(2 * math.pi * j / lados), s + ancho / 2, zc + r * math.sin(2 * math.pi * j / lados)),
                 (a + r * math.cos(2 * math.pi * i / lados), s + ancho / 2, zc + r * math.sin(2 * math.pi * i / lados))]
            self.cara([self.w(*q) for q in p], color, borde=False, bias=bias + 0.05, centro=self.w(a, s, zc))

    def render(self, w, h, ox, oy, zoom=1, ss=4):
        """Como Scene.render, más un contorno oscuro de 1 píxel alrededor de la silueta."""
        img = self.s.render(w, h, ox, oy, zoom=zoom, ss=ss)
        px = img.load()
        W, H = img.size
        borde = []
        for y in range(H):
            for x in range(W):
                if px[x, y][3] == 0:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if xx < 0 or yy < 0 or xx >= W or yy >= H or px[xx, yy][3] == 0:
                        borde.append((x, y))
                        break
        f = 0.55 if zoom == 1 else 0.5
        for x, y in borde:
            r, g, b, a = px[x, y]
            px[x, y] = (int(r * f), int(g * f), int(b * f), a)
        return img

    def plano(self, pts, z, color, borde=True, bias=0.3):
        """Superficie horizontal delgada (alas, cubiertas)."""
        self.cara([self.w(a, s, z) for a, s in pts], color, borde=borde, plana=True, bias=bias)

    def franja(self, plano, z0, z1, color, salida=0.04, bias=0.35):
        """Franja de color pintada sobre la carrocería (un poco hacia afuera)."""
        p = encoger(plano, -salida, -salida, -salida)
        self.loft(p, z0, p, z1, color, borde=False, tapa=False, bias=bias)

    def frente(self, a, s0, s1, z0, z1, color, bias=0.6):
        """Detalle plano en una cara de adelante/atrás (luces, parrilla, puertas traseras)."""
        self.cara([self.w(a, s0, z0), self.w(a, s1, z0), self.w(a, s1, z1), self.w(a, s0, z1)], color, borde=False, bias=bias,
                  centro=self.w(0, (s0 + s1) / 2, (z0 + z1) / 2))

    def costado(self, a0, a1, s, z0, z1, color, bias=0.6):
        """Detalle plano en un costado (puertas, ventanas, logos), en ambos lados si s>0."""
        for ss in (s, -s):
            self.cara([self.w(a0, ss, z0), self.w(a1, ss, z0), self.w(a1, ss, z1), self.w(a0, ss, z1)], color, borde=False, bias=bias,
                      centro=self.w((a0 + a1) / 2, 0, (z0 + z1) / 2))
