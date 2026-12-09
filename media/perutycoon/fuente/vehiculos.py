"""
Vehículos modernos de Peru Tycoon (paquete "Transporte del Perú").

Genera, para cada vehículo, una hoja de 8 vistas (N, NE, E, SE, S, SW, W, NW) a 1x y 4x en gfx/,
y el archivo vehiculos_plantillas.nml con las plantillas de NML.
"""
import math
import os
from PIL import Image
from iso import Scene, shade

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gfx")
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]

NEGRO, LLANTA = (24, 24, 26), (36, 36, 38)
VIDRIO, VIDRIO_CLARO = (44, 60, 78), (70, 92, 116)
BLANCO, GRIS = (238, 238, 234), (120, 122, 128)
VERDE, VERDE_OSC = (24, 132, 72), (16, 92, 52)
AZUL_PR, AMARILLO = (22, 52, 120), (236, 186, 40)
ROJO = (196, 36, 32)


class V:
    """Ayuda para colocar piezas en coordenadas del vehículo (a lo largo, al costado, altura)."""

    def __init__(self, ang):
        self.s = Scene()
        self.ux, self.uy = math.cos(ang), math.sin(ang)
        self.vx, self.vy = -self.uy, self.ux
        self.ang = ang

    def box(self, along, side, z0, length, width, height, color, top=None, outline=True):
        cx = self.ux * along + self.vx * side
        cy = self.uy * along + self.vy * side
        self.s.obox(cx, cy, z0, length, width, height, self.ang, color, top, outline)

    def flat(self, pts, z, color, outline=True):
        """Polígono horizontal (alas, cubiertas) dado en coordenadas (a lo largo, al costado)."""
        w = [(self.ux * a + self.vx * b, self.uy * a + self.vy * b, z) for a, b in pts]
        self.s.quad(w, color, shade(color, 0.5) if outline else None, 0.3)

    def ruedas(self, ejes, mitad_ancho, r=1.6):
        for a in ejes:
            for sd in (-mitad_ancho, mitad_ancho):
                self.box(a, sd, 0, r, 0.6, r, LLANTA, outline=False)


# ----------------------------------------------------------------------------- carretera
def combi(ang):
    v = V(ang)
    v.ruedas((-2.6, 2.6), 1.55)
    v.box(0, 0, 1.0, 8.4, 3.4, 1.8, BLANCO)                        # parte baja
    v.box(0, 0, 1.6, 8.42, 3.42, 0.5, VERDE, outline=False)        # franja
    v.box(-0.4, 0, 2.8, 7.6, 3.4, 1.8, VIDRIO)                     # ventanas
    v.box(3.8, 0, 2.8, 0.6, 3.2, 1.8, VIDRIO_CLARO)                # parabrisas
    v.box(-0.4, 0, 4.6, 7.6, 3.3, 0.9, BLANCO, top=(246, 246, 242))  # techo alto
    v.box(4.25, 0, 1.0, 0.3, 3.0, 1.0, NEGRO, outline=False)       # parachoque
    return v.s


def bus_urbano(ang):
    v = V(ang)
    v.ruedas((-4.0, 3.6), 1.75)
    v.box(0, 0, 1.1, 12.6, 3.7, 2.0, BLANCO)
    v.box(0, 0, 1.2, 12.62, 3.72, 0.8, VERDE, outline=False)
    v.box(-0.2, 0, 3.1, 12.0, 3.7, 2.2, VIDRIO)
    v.box(6.05, 0, 2.6, 0.5, 3.5, 2.7, VIDRIO_CLARO)
    v.box(0, 0, 5.3, 12.6, 3.6, 0.6, BLANCO, top=(244, 244, 240))
    v.box(-2.5, 0, 5.9, 3.0, 2.2, 0.6, GRIS)                       # aire acondicionado
    return v.s


def bus_2pisos(ang):
    v = V(ang)
    v.ruedas((-4.4, -2.8, 3.8), 1.8)
    v.box(0, 0, 1.0, 13.6, 3.8, 1.6, AZUL_PR)
    v.box(0, 0, 2.6, 13.6, 3.8, 1.2, BLANCO)
    v.box(-0.3, 0, 3.8, 12.8, 3.82, 1.6, VIDRIO)                   # primer piso
    v.box(0, 0, 5.4, 13.6, 3.8, 0.8, AZUL_PR)
    v.box(-0.3, 0, 6.2, 12.8, 3.82, 1.6, VIDRIO)                   # segundo piso
    v.box(6.55, 0, 3.8, 0.5, 3.6, 4.0, VIDRIO_CLARO)
    v.box(0, 0, 7.8, 13.6, 3.7, 0.5, BLANCO, top=(244, 244, 240))
    v.box(0, 0, 2.7, 13.62, 3.82, 0.35, AMARILLO, outline=False)
    return v.s


def camion(ang):
    v = V(ang)
    v.ruedas((-4.6, -3.0, 1.2, 4.6), 1.75)
    v.box(4.4, 0, 1.1, 3.4, 3.6, 3.4, ROJO)                        # cabina
    v.box(5.9, 0, 3.0, 0.45, 3.2, 1.4, VIDRIO_CLARO)               # parabrisas
    v.box(4.4, 0, 4.5, 3.0, 3.4, 0.9, shade(ROJO, 0.85))           # deflector
    v.box(-1.6, 0, 1.4, 8.8, 3.8, 4.6, (226, 226, 222), top=(236, 236, 232))  # furgón
    v.box(-1.6, 0, 1.2, 8.8, 3.0, 0.3, GRIS, outline=False)
    v.box(-1.6, 0, 3.2, 8.82, 3.82, 0.6, VERDE, outline=False)     # franja de la empresa
    return v.s


def furgoneta_correo(ang):
    v = V(ang)
    v.ruedas((-2.4, 2.4), 1.5)
    color = (236, 140, 30)
    v.box(0, 0, 1.0, 7.6, 3.2, 3.6, color, top=(244, 160, 60))
    v.box(3.1, 0, 2.6, 1.4, 3.22, 1.5, VIDRIO)
    v.box(3.85, 0, 2.6, 0.2, 3.0, 1.5, VIDRIO_CLARO, outline=False)
    v.box(-1.0, 0, 2.2, 4.0, 3.22, 0.6, AZUL_PR, outline=False)
    return v.s


# ----------------------------------------------------------------------------- tren
def locomotora(ang):
    v = V(ang)
    for a in (-4.8, -3.2, 3.2, 4.8):
        v.box(a, 0, 0, 1.4, 3.0, 1.4, NEGRO, outline=False)        # bogies
    v.box(0, 0, 1.3, 14.6, 3.6, 1.0, (40, 40, 44))                  # bastidor
    v.box(-0.8, 0, 2.3, 11.6, 2.8, 3.6, AZUL_PR)                    # capó largo
    v.box(5.6, 0, 2.3, 2.6, 3.6, 4.8, AZUL_PR)                      # cabina
    v.box(6.92, 0, 4.4, 0.1, 3.0, 1.6, VIDRIO_CLARO, outline=False)
    v.box(5.6, 0, 4.4, 2.62, 3.62, 1.2, VIDRIO, outline=False)
    v.box(0, 0, 2.6, 14.62, 3.62, 0.5, AMARILLO, outline=False)    # franja amarilla
    v.box(-0.8, 0, 5.9, 11.0, 2.4, 0.4, shade(AZUL_PR, 1.2))
    v.box(-3.5, 0, 6.3, 2.2, 1.6, 0.5, GRIS)                        # radiador
    return v.s


def coche_pasajeros(ang):
    v = V(ang)
    for a in (-5.0, 5.0):
        v.box(a, 0, 0, 2.4, 3.0, 1.4, NEGRO, outline=False)
    v.box(0, 0, 1.4, 14.8, 3.8, 1.8, AZUL_PR)
    v.box(0, 0, 3.2, 14.8, 3.8, 1.8, VIDRIO)
    v.box(0, 0, 2.9, 14.82, 3.82, 0.35, AMARILLO, outline=False)
    v.box(0, 0, 5.0, 14.8, 3.6, 0.8, AZUL_PR, top=(60, 84, 150))
    return v.s


def vagon_carga(ang):
    v = V(ang)
    for a in (-5.0, 5.0):
        v.box(a, 0, 0, 2.4, 3.0, 1.4, NEGRO, outline=False)
    color = (150, 64, 40)
    v.box(0, 0, 1.4, 14.6, 3.8, 4.2, color, top=(120, 110, 104))
    for a in (-5.5, -2.0, 2.0, 5.5):
        v.box(a, 0, 1.4, 0.3, 3.84, 4.2, shade(color, 0.7), outline=False)
    v.box(0, 0, 2.2, 2.6, 3.86, 2.8, shade(color, 0.85), outline=False)  # puerta
    return v.s


# ----------------------------------------------------------------------------- barcos
def peque_peque(ang):
    v = V(ang)
    madera = (128, 82, 44)
    v.flat([(6, 0), (3, 1.6), (-5, 1.5), (-5.5, 0), (-5, -1.5), (3, -1.6)], 0.8, shade(madera, 0.75))
    v.box(0, 0, 0, 10.0, 3.0, 1.0, madera)
    v.box(6.0, 0, 0.2, 2.0, 1.4, 0.8, madera)                        # proa
    v.box(-0.5, 0, 2.6, 6.0, 3.2, 0.25, (40, 96, 160), top=(56, 120, 190))  # toldo
    for a in (-3.0, 2.0):
        for sd in (-1.3, 1.3):
            v.box(a, sd, 1.0, 0.2, 0.2, 1.6, GRIS, outline=False)
    v.box(-5.6, 0, 1.0, 0.8, 0.8, 0.8, NEGRO)                        # motor peque-peque
    v.box(-7.2, 0, 0.8, 2.4, 0.2, 0.2, GRIS, outline=False)          # cola larga
    return v.s


def lancha_fluvial(ang):
    v = V(ang)
    v.box(0, 0, 0, 20.0, 6.0, 1.6, (230, 230, 226))
    v.box(10.5, 0, 0.2, 2.0, 3.4, 1.4, (230, 230, 226))
    v.box(0, 0, 1.6, 20.02, 6.02, 0.4, (40, 120, 180), outline=False)
    v.box(-0.6, 0, 2.0, 17.0, 5.4, 2.0, BLANCO)
    v.box(-0.6, 0, 2.5, 17.02, 5.42, 1.0, VIDRIO, outline=False)
    v.box(-1.6, 0, 4.0, 14.0, 5.0, 1.8, BLANCO)
    v.box(-1.6, 0, 4.4, 14.02, 5.02, 0.9, VIDRIO, outline=False)
    v.box(-1.6, 0, 5.8, 14.6, 5.6, 0.3, (40, 120, 180), top=(56, 140, 200))
    v.box(5.2, 0, 6.1, 2.6, 2.4, 1.4, BLANCO)                        # puente de mando
    return v.s


def chata(ang):
    v = V(ang)
    v.box(0, 0, 0, 22.0, 7.0, 1.6, (90, 96, 100), top=(110, 114, 118))
    v.box(-9.0, 0, 1.6, 3.0, 5.0, 3.0, BLANCO)                       # caseta
    v.box(-9.0, 0, 3.0, 3.02, 5.02, 0.8, VIDRIO, outline=False)
    for a, c in ((-3.0, (200, 120, 40)), (1.5, (40, 110, 170)), (6.0, (60, 140, 70))):
        v.box(a, 0, 1.6, 4.0, 5.6, 2.4, c)                           # contenedores
    return v.s


# ----------------------------------------------------------------------------- aviones
def avion(ang, largo=24, ala=22, flecha=2.0, motores=2, cola=VERDE):
    v = V(ang)
    z = 6.0
    r = 1.5
    v.box(0, 0, z, largo, 2 * r, 2 * r, BLANCO, top=(248, 248, 246))          # fuselaje
    v.box(largo / 2 + 0.6, 0, z + 0.3, 1.4, 2 * r - 0.6, 2 * r - 0.8, BLANCO)  # nariz
    v.box(largo / 2 - 0.2, 0, z + 1.8, 0.9, 2 * r - 0.4, 0.6, VIDRIO, outline=False)
    v.box(0, 0, z + 1.6, largo - 3, 2 * r + 0.02, 0.35, cola, outline=False)  # franja
    # alas en flecha
    a0 = 1.0
    v.flat([(a0 + 2.0, r), (a0 - flecha, ala / 2), (a0 - flecha - 2.2, ala / 2), (a0 - 2.4, r)], z + 0.9, (220, 222, 226))
    v.flat([(a0 + 2.0, -r), (a0 - flecha, -ala / 2), (a0 - flecha - 2.2, -ala / 2), (a0 - 2.4, -r)], z + 0.9, (220, 222, 226))
    # estabilizadores
    t = -largo / 2
    v.flat([(t + 2.6, r), (t + 0.4, 4.6), (t - 0.6, 4.6), (t, r)], z + 2.0, (220, 222, 226))
    v.flat([(t + 2.6, -r), (t + 0.4, -4.6), (t - 0.6, -4.6), (t, -r)], z + 2.0, (220, 222, 226))
    v.box(t + 1.0, 0, z + 2 * r, 3.0, 0.5, 4.2, cola)                         # deriva
    # motores
    pos = [ala * 0.22] if motores == 2 else [ala * 0.2, ala * 0.36]
    for p in pos:
        for sd in (-p, p):
            v.box(a0 + 0.6, sd, z - 0.6, 2.6, 1.2, 1.2, GRIS)
    return v.s


def avion_regional(ang):
    return avion(ang, largo=20, ala=24, flecha=0.4, motores=2, cola=VERDE)


def avion_jet(ang):
    return avion(ang, largo=30, ala=28, flecha=4.5, motores=2, cola=(200, 30, 40))


# ----------------------------------------------------------------------------- hojas
VEHICULOS = {
    # nombre: (fábrica, ancho, alto, origen x, origen y) a zoom 1x
    "combi_moderna": (combi, 48, 36, 24, 26),
    "bus_urbano": (bus_urbano, 56, 40, 28, 28),
    "bus_2pisos": (bus_2pisos, 56, 44, 28, 32),
    "camion": (camion, 56, 40, 28, 28),
    "furgoneta": (furgoneta_correo, 48, 36, 24, 26),
    "locomotora": (locomotora, 56, 40, 28, 28),
    "coche_pr": (coche_pasajeros, 56, 40, 28, 28),
    "vagon": (vagon_carga, 56, 40, 28, 28),
    "peque_peque": (peque_peque, 56, 36, 28, 24),
    "lancha": (lancha_fluvial, 80, 56, 40, 36),
    "chata": (chata, 80, 56, 40, 36),
    "avion_regional": (avion_regional, 80, 64, 40, 40),
    "avion_jet": (avion_jet, 96, 72, 48, 46),
}


def hoja(nombre, fabrica, W, H, OX, OY, zoom):
    sheet = Image.new("RGBA", ((W + 1) * 8 * zoom, H * zoom), (0, 0, 0, 0))
    for i, (dx, dy) in enumerate(DIRS):
        img = fabrica(math.atan2(dy, dx)).render(W, H, OX, OY, zoom=zoom)
        sheet.paste(img, (i * (W + 1) * zoom, 0))
    sheet.save(os.path.join(OUT, f"{nombre}_{'4x' if zoom == 4 else '1x'}.png"))


def generar():
    os.makedirs(OUT, exist_ok=True)
    lineas = ["/* Generado por vehiculos.py */"]
    for nombre, (fab, W, H, OX, OY) in VEHICULOS.items():
        for z in (1, 4):
            hoja(nombre, fab, W, H, OX, OY, z)
        for z, suf in ((1, "1x"), (4, "4x")):
            items = " ".join("[%d, 0, %d, %d, %d, %d]" % (i * (W + 1) * z, W * z, H * z, -OX * z, -OY * z) for i in range(8))
            lineas.append("template tmpl_%s_%s() { %s }" % (nombre, suf, items))
        lineas.append('spriteset(set_%s, "gfx/%s_8bpp.png") { tmpl_%s_1x() }' % (nombre, nombre, nombre))
        lineas.append('alternative_sprites(set_%s, ZOOM_LEVEL_NORMAL, BIT_DEPTH_32BPP, "gfx/%s_1x.png") { tmpl_%s_1x() }' % (nombre, nombre, nombre))
        lineas.append('alternative_sprites(set_%s, ZOOM_LEVEL_IN_4X, BIT_DEPTH_32BPP, "gfx/%s_4x.png") { tmpl_%s_4x() }' % (nombre, nombre, nombre))
    open("vehiculos_plantillas.nml", "w", encoding="utf-8").write("\n".join(lineas) + "\n")
    print("ok", len(VEHICULOS))


if __name__ == "__main__":
    generar()
