"""
Mini motor isométrico para generar sprites de Peru Tycoon (estilo OpenTTD).

Coordenadas del mundo (como OpenTTD):
  x crece hacia abajo-izquierda en pantalla (SW), y hacia abajo-derecha (SE), z hacia arriba.
  Una casilla mide 16 x 16 unidades. A zoom normal (1x): sx = (y - x) * 2, sy = (x + y) - z.
Se dibuja a 4x de supermuestreo y se reduce, para bordes limpios.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from PIL import Image, ImageDraw

LIGHT = {"top": 1.0, "sw": 0.78, "se": 0.60, "ne": 0.9, "nw": 0.7}


def shade(rgb, f):
    return tuple(max(0, min(255, int(round(c * f)))) for c in rgb[:3]) + ((rgb[3],) if len(rgb) == 4 else (255,))


@dataclass
class Poly:
    pts: list            # [(x,y,z), ...] en el mundo
    color: tuple
    depth: float = 0.0
    outline: tuple | None = None


@dataclass
class Scene:
    polys: list = field(default_factory=list)

    def quad(self, pts, color, outline=None, bias=0.0):
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts); cz = sum(p[2] for p in pts) / len(pts)
        self.polys.append(Poly(pts, color, cx + cy + cz * 0.5 + bias, outline))

    def box(self, x0, y0, z0, x1, y1, z1, color, top=None, sides=None, outline=True, bias=0.0, draw_top=True):
        """Caja alineada a los ejes. Solo dibuja caras visibles (arriba, +x=SW, +y=SE)."""
        top = top or color
        ol = shade(color, 0.45) if outline else None
        sw = sides[0] if sides else shade(color, LIGHT["sw"])
        se = sides[1] if sides else shade(color, LIGHT["se"])
        self.quad([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], sw, ol, bias)       # cara +x
        self.quad([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], se, ol, bias)       # cara +y
        if draw_top:
            self.quad([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], shade(top, LIGHT["top"]), ol, bias + 0.01)

    def obox(self, cx, cy, z0, length, width, height, ang, color, top=None, outline=True, bias=0.0):
        """Caja orientada (para vehículos): centro (cx,cy), largo a lo largo del ángulo ang (radianes en el plano x,y)."""
        top = top or color
        ux, uy = math.cos(ang), math.sin(ang)
        vx, vy = -uy, ux
        hl, hw = length / 2, width / 2
        c = [(cx + ux * a * hl + vx * b * hw, cy + uy * a * hl + vy * b * hw) for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
        ol = shade(color, 0.45) if outline else None
        z1 = z0 + height
        # cuatro caras laterales: visibles si su normal apunta a +x o +y (hacia el espectador)
        for i in range(4):
            a, b = c[i], c[(i + 1) % 4]
            nx, ny = (b[1] - a[1]), -(b[0] - a[0])  # normal (sentido según orden)
            mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
            if nx * mx + ny * my < 0:
                nx, ny = -nx, -ny
            view = nx + ny  # el espectador mira desde +x+y
            if view <= 0:
                continue
            f = 0.55 + 0.25 * (nx / (abs(nx) + abs(ny) + 1e-9) + 1) / 2 + 0.1
            self.quad([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], shade(color, f), ol, bias)
        self.quad([(p[0], p[1], z1) for p in c], shade(top, 1.0), ol, bias + 0.01)

    def gable_roof(self, x0, y0, x1, y1, z, h, color, axis="x", over=1.0):
        """Techo a dos aguas (calamina). Cumbrera a lo largo del eje indicado."""
        ol = shade(color, 0.4)
        n0 = len(self.polys)
        x0 -= over; y0 -= over; x1 += over; y1 += over
        if axis == "x":
            ym = (y0 + y1) / 2
            self.quad([(x0, y0, z), (x1, y0, z), (x1, ym, z + h), (x0, ym, z + h)], shade(color, 0.95), ol)   # faldón NE (visible arriba)
            self.quad([(x0, ym, z + h), (x1, ym, z + h), (x1, y1, z), (x0, y1, z)], shade(color, 0.72), ol, 0.02)  # faldón SE
            self.quad([(x1, y0, z), (x1, y1, z), (x1, ym, z + h)], shade(color, 0.6), ol, 0.03)  # hastial SW
        else:
            xm = (x0 + x1) / 2
            self.quad([(x0, y0, z), (x0, y1, z), (xm, y1, z + h), (xm, y0, z + h)], shade(color, 0.95), ol)
            self.quad([(xm, y0, z + h), (xm, y1, z + h), (x1, y1, z), (x1, y0, z)], shade(color, 0.78), ol, 0.02)
            self.quad([(x0, y1, z), (x1, y1, z), (xm, y1, z + h)], shade(color, 0.6), ol, 0.03)
        # ondas de la calamina: franjas finas a lo largo de la pendiente
        dark = shade(color, 0.62)
        if axis == "x":
            ym = (y0 + y1) / 2
            t = x0 + 0.8
            while t < x1 - 0.4:
                self.quad([(t, ym, z + h), (t + 0.22, ym, z + h), (t + 0.22, y1, z), (t, y1, z)], dark, None, 0.05)
                self.quad([(t, y0, z), (t + 0.22, y0, z), (t + 0.22, ym, z + h), (t, ym, z + h)], shade(color, 0.8), None, 0.04)
                t += 1.4
        else:
            xm = (x0 + x1) / 2
            t = y0 + 0.8
            while t < y1 - 0.4:
                self.quad([(xm, t, z + h), (xm, t + 0.22, z + h), (x1, t + 0.22, z), (x1, t, z)], dark, None, 0.05)
                self.quad([(x0, t, z), (x0, t + 0.22, z), (xm, t + 0.22, z + h), (xm, t, z + h)], shade(color, 0.8), None, 0.04)
                t += 1.4
        for p in self.polys[n0:]:
            p.depth += 50

    def render(self, w, h, ox, oy, zoom=1, ss=4):
        """Devuelve una imagen RGBA de w x h (a zoom 1) * zoom. (ox,oy) = posición en pantalla del origen del mundo."""
        S = zoom * ss
        img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for p in sorted(self.polys, key=lambda q: q.depth):
            pts = [((ox + (y - x) * 2) * S, (oy + (x + y) - z) * S) for x, y, z in p.pts]
            d.polygon(pts, fill=p.color)
            if p.outline:
                d.line(pts + [pts[0]], fill=p.outline, width=max(1, S // 4))
        out = img.resize((w * zoom, h * zoom), Image.LANCZOS)
        # Bordes nítidos: alfa binario (OpenTTD no mezcla bien alfa parcial en 8bpp de respaldo)
        a = out.getchannel("A").point(lambda v: 255 if v > 110 else 0)
        out.putalpha(a)
        return out
