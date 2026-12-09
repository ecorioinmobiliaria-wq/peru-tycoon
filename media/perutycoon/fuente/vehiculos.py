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
VIDRIO, VIDRIO_CLARO = (52, 72, 94), (96, 128, 156)
BLANCO, GRIS = (238, 238, 234), (120, 122, 128)
VERDE, VERDE_OSC = (24, 132, 72), (16, 92, 52)
AZUL_PR, AMARILLO = (22, 52, 120), (236, 186, 40)
ROJO = (196, 36, 32)


from forma import Modelo, rrect, proa, encoger

LUZ_DEL, LUZ_TRAS, PARRILLA = (250, 244, 200), (200, 30, 30), (40, 42, 46)


def carroceria(m, L, Wd, r, z0, zc, zv, zt, color, vidrio=VIDRIO, parab=1.2, tras=0.25, lado=0.18, curva=0.45,
               techo=None, a0=0.0, falda=0.55):
    """Carrocería redondeada típica: falda, cuerpo, banda de vidrios con parabrisas inclinado y techo curvo."""
    base = rrect(L, Wd, r, 4, a0)
    m.loft(encoger(base, 0.15, 0.15, 0.2), z0, base, z0 + falda, shade(color, 0.92), tapa=False)
    m.loft(base, z0 + falda, base, zc, color, tapa=True)
    vb = encoger(base, 0.04, 0.04, 0.05)
    vt = encoger(base, parab, tras, lado)
    m.loft(vb, zc, vt, zv, vidrio, tapa=False)
    m.loft(vt, zv, encoger(base, parab + curva, tras + curva, lado + curva), zt, techo or color,
           techo=shade(techo or color, 1.04))
    return base


def pilares(m, desde, hasta, paso, half, z0, z1, color):
    a = desde
    while a <= hasta + 1e-6:
        m.costado(a - 0.18, a + 0.18, half, z0, z1, color)
        a += paso


def luces(m, L, half, z0, z1, a0=0.0, atras=True):
    m.frente(a0 + L / 2 + 0.02, half - 0.75, half - 0.2, z0, z1, LUZ_DEL)
    m.frente(a0 + L / 2 + 0.02, -half + 0.2, -half + 0.75, z0, z1, LUZ_DEL)
    if atras:
        m.frente(a0 - L / 2 - 0.02, half - 0.6, half - 0.2, z0, z1, LUZ_TRAS)
        m.frente(a0 - L / 2 - 0.02, -half + 0.2, -half + 0.6, z0, z1, LUZ_TRAS)


def ruedas(m, ejes, half, r=0.82, ancho=0.5):
    for a in ejes:
        for s in (-half, half):
            m.rueda(a, s, r, ancho)


def cara_inclinada(m, a_base, retro, z_ini, z_fin, za, zb, half, color, sentido=1):
    """Parabrisas pintado sobre una cara inclinada que retrocede 'retro' entre z_ini y z_fin."""
    def a_en(z):
        return sentido * (a_base - retro * (z - z_ini) / (z_fin - z_ini) + 0.04)
    pts = [m.w(a_en(za), -half, za), m.w(a_en(za), half, za), m.w(a_en(zb), half * 0.92, zb), m.w(a_en(zb), -half * 0.92, zb)]
    m.cara(pts, color, borde=False, bias=0.7, centro=m.w(0, 0, (za + zb) / 2))


# ----------------------------------------------------------------------------- carretera
def combi(ang):
    m = Modelo(ang)
    ruedas(m, (-2.6, 2.6), 1.45)
    base = carroceria(m, 8.4, 3.4, 0.9, 0.55, 2.6, 4.2, 4.75, BLANCO, parab=1.3, curva=0.5)
    m.franja(base, 1.55, 2.05, VERDE)
    pilares(m, -2.2, 1.6, 1.9, 1.64, 2.7, 4.0, BLANCO)
    luces(m, 8.4, 1.7, 1.9, 2.3)
    m.frente(4.22, -0.6, 0.6, 1.3, 1.8, PARRILLA)
    return m


def bus_urbano(ang):
    m = Modelo(ang)
    ruedas(m, (-4.0, 3.6), 1.6, 0.9, 0.55)
    base = carroceria(m, 12.6, 3.7, 0.8, 0.6, 2.7, 4.9, 5.5, BLANCO, parab=0.55, tras=0.2, lado=0.12, curva=0.35)
    m.franja(base, 1.2, 2.0, VERDE)
    pilares(m, -5.2, 4.0, 1.85, 1.8, 2.8, 4.8, BLANCO)
    m.loft(rrect(3.2, 2.2, 0.8, 4, -2.5), 5.5, rrect(2.8, 1.8, 0.7, 4, -2.5), 6.1, GRIS, techo=(150, 152, 158))
    luces(m, 12.6, 1.85, 1.3, 1.8)
    return m


def bus_2pisos(ang):
    m = Modelo(ang)
    ruedas(m, (-4.4, -2.8, 3.8), 1.65, 0.92, 0.55)
    base = rrect(13.6, 3.8, 0.8)
    m.loft(encoger(base, 0.15, 0.15, 0.2), 0.6, base, 1.2, shade(AZUL_PR, 0.9), tapa=False)
    m.loft(base, 1.2, base, 2.8, AZUL_PR)
    m.franja(base, 2.4, 2.75, AMARILLO)
    v1 = encoger(base, 0.04, 0.04, 0.04)
    m.loft(v1, 2.8, encoger(base, 0.2, 0.05, 0.06), 4.4, VIDRIO_CLARO, tapa=False)
    b2 = encoger(base, 0.2, 0.05, 0.06)
    m.loft(b2, 4.4, b2, 5.2, BLANCO, tapa=False)
    m.loft(b2, 5.2, encoger(base, 0.75, 0.2, 0.18), 6.9, VIDRIO_CLARO, tapa=False)
    t = encoger(base, 0.75, 0.2, 0.18)
    m.loft(t, 6.9, encoger(base, 1.3, 0.6, 0.6), 7.5, BLANCO, techo=(246, 246, 242))
    pilares(m, -5.6, 5.0, 2.1, 1.88, 2.9, 4.3, AZUL_PR)
    pilares(m, -5.6, 5.0, 2.1, 1.82, 5.3, 6.7, AZUL_PR)
    luces(m, 13.6, 1.9, 1.4, 1.9)
    return m


def camion(ang):
    m = Modelo(ang)
    ruedas(m, (-4.6, -3.0, 1.2, 4.6), 1.6, 0.9, 0.6)
    m.loft(rrect(12.6, 2.6, 0.2, 2, -0.2), 0.9, rrect(12.6, 2.6, 0.2, 2, -0.2), 1.4, (50, 50, 54))   # chasis
    cab = carroceria(m, 3.4, 3.6, 0.7, 0.7, 3.0, 4.4, 4.9, ROJO, parab=0.75, tras=0.05, lado=0.15, curva=0.35, a0=4.4)
    m.loft(encoger(rrect(3.4, 3.6, 0.7, 4, 4.4), 1.1, 0.4, 0.5), 4.9, encoger(rrect(3.4, 3.6, 0.7, 4, 4.4), 2.4, 0.4, 0.55), 5.8,
           shade(ROJO, 0.9))                                                                              # deflector
    m.frente(6.12, -0.8, 0.8, 1.6, 2.6, PARRILLA)
    luces(m, 3.4, 1.8, 1.4, 1.9, a0=4.4, atras=False)
    caja = rrect(8.8, 3.8, 0.35, 3, -1.6)
    m.loft(caja, 1.4, caja, 5.8, (228, 228, 224), techo=(238, 238, 234))
    m.franja(caja, 3.1, 3.7, VERDE)
    m.frente(-6.02, -1.6, 1.6, 1.6, 5.6, (200, 200, 196))
    return m


def furgoneta_correo(ang):
    m = Modelo(ang)
    naranja = (236, 140, 30)
    ruedas(m, (-2.4, 2.4), 1.4)
    base = rrect(7.6, 3.2, 0.8)
    m.loft(encoger(base, 0.15, 0.15, 0.2), 0.55, base, 1.1, shade(naranja, 0.9), tapa=False)
    m.loft(base, 1.1, base, 2.5, naranja)
    m.loft(encoger(base, 0.04, 0.04, 0.05), 2.5, encoger(base, 1.5, 0.1, 0.15), 4.2, naranja, tapa=False)
    m.loft(encoger(base, 1.5, 0.1, 0.15), 4.2, encoger(base, 1.9, 0.4, 0.5), 4.6, naranja, techo=(246, 164, 62))
    cara_inclinada(m, 3.76, 1.46, 2.5, 4.2, 2.6, 3.9, 1.3, VIDRIO_CLARO)
    m.costado(1.0, 2.6, 1.52, 2.7, 3.8, VIDRIO)
    m.franja(base, 1.5, 2.0, AZUL_PR)
    luces(m, 7.6, 1.6, 1.6, 2.0)
    return m


# ----------------------------------------------------------------------------- tren
def bogie(m, a):
    m.loft(rrect(3.0, 2.6, 0.5, 3, a), 0.3, rrect(3.0, 2.6, 0.5, 3, a), 1.3, (46, 46, 50), bias=-6)
    for d in (-0.8, 0.8):
        for s in (-1.4, 1.4):
            m.rueda(a + d, s, 0.65, 0.3, bias=-6)


def locomotora(ang):
    m = Modelo(ang)
    for a in (-4.2, 4.2):
        bogie(m, a)
    marco = rrect(14.6, 3.6, 0.3, 2)
    m.loft(marco, 1.3, marco, 2.1, (44, 44, 48))
    m.franja(marco, 1.4, 1.9, AMARILLO)
    base = rrect(14.0, 3.3, 0.9)
    m.loft(base, 2.1, base, 4.4, AZUL_PR, tapa=False)
    m.loft(base, 4.4, encoger(base, 1.0, 1.0, 0.25), 5.8, AZUL_PR, tapa=False)
    m.loft(encoger(base, 1.0, 1.0, 0.25), 5.8, encoger(base, 1.6, 1.6, 0.7), 6.3, AZUL_PR, techo=(60, 84, 150))
    for sg in (1, -1):
        cara_inclinada(m, 7.0, 1.0, 4.4, 5.8, 4.55, 5.6, 1.2, VIDRIO_CLARO, sentido=sg)
    m.franja(base, 3.0, 3.5, AMARILLO)
    m.loft(rrect(2.6, 1.6, 0.6, 4, -2.5), 6.3, rrect(2.3, 1.3, 0.5, 4, -2.5), 6.8, GRIS)
    m.frente(7.02, -1.2, -0.6, 2.6, 3.0, LUZ_DEL)
    m.frente(7.02, 0.6, 1.2, 2.6, 3.0, LUZ_DEL)
    return m


def coche_pasajeros(ang):
    m = Modelo(ang)
    for a in (-5.0, 5.0):
        bogie(m, a)
    base = rrect(14.8, 3.8, 0.6)
    m.loft(base, 1.3, base, 3.2, AZUL_PR, tapa=False)
    m.franja(base, 2.8, 3.15, AMARILLO)
    m.loft(encoger(base, 0.02, 0.02, 0.03), 3.2, encoger(base, 0.1, 0.1, 0.1), 4.8, VIDRIO, tapa=False)
    t = encoger(base, 0.1, 0.1, 0.1)
    m.loft(t, 4.8, encoger(base, 0.6, 0.6, 0.9), 5.7, (210, 212, 216), techo=(226, 228, 232))
    pilares(m, -6.4, 6.4, 1.6, 1.88, 3.3, 4.7, AZUL_PR)
    return m


def vagon_carga(ang):
    m = Modelo(ang)
    for a in (-5.0, 5.0):
        bogie(m, a)
    color = (150, 64, 40)
    base = rrect(14.6, 3.8, 0.3, 2)
    m.loft(base, 1.3, base, 5.0, color, tapa=False)
    m.loft(base, 5.0, encoger(base, 0.15, 0.15, 1.0), 5.7, (128, 120, 112), techo=(140, 132, 124))
    for a in (-6.0, -4.0, -2.0, 2.0, 4.0, 6.0):
        m.costado(a - 0.12, a + 0.12, 1.92, 1.4, 4.9, shade(color, 0.72))
    m.costado(-1.3, 1.3, 1.93, 1.6, 4.6, shade(color, 0.86))
    return m


# ----------------------------------------------------------------------------- barcos
def peque_peque(ang):
    m = Modelo(ang)
    madera = (128, 82, 44)
    casco = proa(11.0, 3.0, 0.32, 6, 0.3)
    m.loft(encoger(casco, 0.5, 0.2, 0.3), 0.0, casco, 1.7, madera, techo=shade(madera, 1.25))
    m.franja(casco, 1.2, 1.55, (40, 110, 70), salida=0.02)
    for a in (-3.0, 2.0):
        for s in (-1.25, 1.25):
            p = rrect(0.25, 0.25, 0.1, 2, a, s)
            m.loft(p, 1.7, p, 3.3, GRIS, tapa=False)
    t = rrect(6.2, 3.2, 0.6, 3, -0.5)
    m.loft(t, 3.3, encoger(t, 0.3, 0.3, 0.4), 3.65, (40, 96, 160), techo=(56, 120, 190))
    m.loft(rrect(1.0, 0.9, 0.35, 3, -5.0), 1.7, rrect(0.8, 0.7, 0.3, 3, -5.0), 2.5, NEGRO)
    m.tubo(-8.0, -5.2, 0.1, 1.5, color=GRIS, lados=6)
    return m


def lancha_fluvial(ang):
    m = Modelo(ang)
    casco = proa(22.0, 6.0, 0.28, 8, 0.5)
    m.loft(encoger(casco, 0.8, 0.2, 0.45), 0.0, casco, 2.2, (232, 232, 228), techo=(196, 188, 170))
    m.franja(casco, 1.5, 2.0, (40, 120, 180), salida=0.02)
    c1 = rrect(16.0, 5.2, 1.4, 4, -1.0)
    m.loft(c1, 2.2, c1, 3.8, BLANCO, techo=(240, 240, 236))
    m.franja(c1, 2.4, 3.3, VIDRIO, salida=0.02)
    c2 = rrect(12.5, 4.8, 1.4, 4, -2.0)
    m.loft(c2, 3.8, c2, 5.5, BLANCO, tapa=False)
    m.franja(c2, 4.2, 5.0, VIDRIO, salida=0.02)
    tt = rrect(13.6, 5.4, 1.6, 4, -2.0)
    m.loft(tt, 5.5, encoger(tt, 0.3, 0.3, 0.3), 5.85, (40, 120, 180), techo=(56, 140, 200))
    pu = rrect(3.0, 2.6, 0.9, 4, 3.2)
    m.loft(pu, 5.85, encoger(pu, 0.5, 0.1, 0.1), 7.0, BLANCO, techo=(246, 246, 242))
    m.franja(encoger(pu, 0.1, 0, 0.02), 6.2, 6.7, VIDRIO, salida=0.02)
    return m


def chata(ang):
    m = Modelo(ang)
    casco = rrect(22.0, 7.0, 1.4, 4)
    m.loft(encoger(casco, 0.5, 0.5, 0.25), 0.0, casco, 1.6, (90, 96, 100), techo=(112, 116, 120))
    m.franja(casco, 1.1, 1.45, AMARILLO, salida=0.02)
    cs = rrect(3.2, 5.0, 0.9, 4, -9.0)
    m.loft(cs, 1.6, cs, 4.6, BLANCO, tapa=False)
    m.franja(cs, 3.4, 4.1, VIDRIO, salida=0.02)
    m.loft(cs, 4.6, encoger(cs, 0.3, 0.3, 0.3), 4.95, (60, 140, 70))
    for a, c in ((-3.0, (200, 120, 40)), (1.5, (40, 110, 170)), (6.0, (60, 140, 70))):
        k = rrect(4.0, 5.6, 0.25, 2, a)
        m.loft(k, 1.6, k, 4.0, c, techo=shade(c, 1.1))
        for d in (-1.2, 0.0, 1.2):
            m.costado(a + d - 0.1, a + d + 0.1, 2.83, 1.7, 3.9, shade(c, 0.75))
    return m


# ----------------------------------------------------------------------------- aviones
def _perfil(t):
    if t < 0.28:
        k = t / 0.28
        return 0.28 + 0.72 * (1 - (1 - k) ** 2)
    if t > 0.86:
        k = (t - 0.86) / 0.14
        return max(0.12, math.sqrt(max(0.0, 1 - k * k)))
    return 1.0


def avion(ang, largo=24, ala=22, flecha=2.0, motores=2, cola=VERDE, helice=False):
    m = Modelo(ang)
    r = 1.5
    zc = 6.0 + r
    ala_col = (214, 218, 224)
    a0 = 1.0
    # alas (debajo del fuselaje)
    for sg in (1, -1):
        m.plano([(a0 + 2.2, sg * 0.5), (a0 - flecha, sg * ala / 2), (a0 - flecha - 1.6, sg * ala / 2), (a0 - 2.6, sg * 0.5)],
                zc - 0.7, ala_col, bias=-0.2)
        m.plano([(a0 - flecha - 0.2, sg * (ala / 2 - 0.1)), (a0 - flecha - 1.4, sg * (ala / 2 - 0.1)),
                 (a0 - flecha - 1.4, sg * (ala / 2 - 1.0)), (a0 - flecha - 0.2, sg * (ala / 2 - 1.0))], zc - 0.66, cola, borde=False, bias=-0.1)
    pos = [ala * 0.2] if motores == 2 else [ala * 0.18, ala * 0.34]
    for p in pos:
        for sd in (-p, p):
            am = a0 - flecha * (abs(sd) / (ala / 2)) + 1.2
            m.tubo(am - 1.6, am + 1.4, 0.62, zc - 1.25, s0=sd, color=(190, 194, 200), lados=10,
                   perfil=lambda t: 0.75 + 0.25 * math.sin(math.pi * min(1, t * 1.3)))
            if helice:
                pts = [m.w(am + 1.45, sd + 1.0 * math.cos(2 * math.pi * i / 12), zc - 1.25 + 1.0 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
                m.cara(pts, (150, 154, 160), borde=False, plana=True, bias=0.8)
    # fuselaje
    m.tubo(-largo / 2, largo / 2, r, zc, color=BLANCO, lados=16, perfil=_perfil)
    # estabilizadores y deriva
    t = -largo / 2
    for sg in (1, -1):
        m.plano([(t + 3.4, sg * 0.4), (t + 1.0, sg * 4.6), (t + 0.0, sg * 4.6), (t + 0.8, sg * 0.4)], zc + 0.3, ala_col, bias=0.4)
    aleta = [(t + 4.4, zc + 0.8), (t + 1.0, zc + 4.8), (t - 0.2, zc + 4.8), (t + 0.6, zc + 0.6)]
    m.cara([m.w(a, 0, z) for a, z in aleta], cola, borde=False, plana=True, bias=0.9)
    # ventanillas, cabina y franja
    m.costado(-largo / 2 + 4.5, largo / 2 - 3.6, r * 0.97, zc + 0.15, zc + 0.5, (60, 70, 84), bias=0.7)
    m.costado(-largo / 2 + 4.0, largo / 2 - 2.6, r * 0.99, zc - 0.55, zc - 0.2, cola, bias=0.7)
    m.costado(largo / 2 - 2.4, largo / 2 - 1.3, r * 0.8, zc + 0.35, zc + 0.85, VIDRIO, bias=0.75)
    return m


def avion_regional(ang):
    return avion(ang, largo=20, ala=24, flecha=0.4, motores=2, cola=VERDE, helice=True)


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
