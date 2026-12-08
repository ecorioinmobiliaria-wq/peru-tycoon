"""Modelos del paquete 'Selva Central' de Peru Tycoon y generación de hojas de sprites."""
import math, json, os
from PIL import Image
from iso import Scene, shade

OUT = os.path.join(os.path.dirname(__file__), "gfx")
os.makedirs(OUT, exist_ok=True)

# Direcciones de OpenTTD en orden N, NE, E, SE, S, SW, W, NW -> vector de avance en el mundo (x, y)
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]


def place(scene, cx, cy, ang, along, side, z0, length, width, height, color, top=None, outline=True, bias=0.0):
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    scene.obox(cx + ux * along + vx * side, cy + uy * along + vy * side, z0, length, width, height, ang, color, top, outline, bias)


# ----------------------------------------------------------------------------- vehículos
def mototaxi(ang, color=(206, 34, 30)):
    """Bajaj RE de cabina cerrada, como los de Tingo María: frente rojo, carrocería blanca, techo blanco."""
    s = Scene()
    negro, llanta, aro = (24, 24, 26), (38, 38, 40), (170, 170, 176)
    blanco, vidrio = (238, 238, 234), (48, 62, 80)
    gris, faro = (95, 95, 100), (255, 236, 150)
    rojo_osc = shade(color, 0.78)
    W = 3.0     # ancho de la carrocería
    # ruedas: dos atrás, una adelante (con guardabarros rojo)
    for side in (-1.45, 1.45):
        place(s, 0, 0, ang, -1.9, side, 0, 1.8, 0.5, 1.8, llanta)
    place(s, 0, 0, ang, 2.7, 0, 0, 1.7, 0.5, 1.7, llanta)
    place(s, 0, 0, ang, 2.7, 0, 1.6, 2.0, 0.9, 0.4, color)
    # piso y zócalo rojo
    place(s, 0, 0, ang, -0.3, 0, 0.9, 5.2, W - 0.4, 0.6, gris)
    place(s, 0, 0, ang, -0.6, 0, 1.5, 4.4, W, 1.4, color)
    # carrocería blanca
    place(s, 0, 0, ang, -0.6, 0, 2.9, 4.4, W, 1.8, blanco)
    # frente rojo (trompa) con faros y parrilla
    place(s, 0, 0, ang, 1.95, 0, 1.4, 0.9, 2.2, 3.4, color)
    place(s, 0, 0, ang, 2.42, -0.65, 3.4, 0.15, 0.45, 0.6, faro, outline=False)
    place(s, 0, 0, ang, 2.42, 0.65, 3.4, 0.15, 0.45, 0.6, faro, outline=False)
    place(s, 0, 0, ang, 2.42, 0, 2.2, 0.15, 1.2, 0.7, negro, outline=False)
    # ventanas, parabrisas y parante
    place(s, 0, 0, ang, -0.9, 0, 4.7, 3.6, W + 0.02, 2.1, vidrio)
    place(s, 0, 0, ang, 1.35, 0, 4.4, 0.45, W - 0.3, 2.4, vidrio)
    place(s, 0, 0, ang, 1.0, 0, 4.7, 0.3, W + 0.04, 2.1, color, outline=False)
    place(s, 0, 0, ang, -2.7, 0, 2.9, 0.3, W + 0.06, 3.9, rojo_osc, outline=False)
    # techo blanco con borde negro
    place(s, 0, 0, ang, -0.5, 0, 6.8, 4.6, W + 0.2, 0.4, negro, outline=False)
    place(s, 0, 0, ang, -0.5, 0, 7.2, 4.3, W - 0.1, 0.4, blanco, top=(246, 246, 242))
    return s


def combi(ang, base=(235, 235, 228), franja=(20, 120, 70)):
    s = Scene()
    negro, vidrio = (28, 28, 30), (45, 70, 95)
    for along in (-3.4, 3.4):
        for side in (-2.3, 2.3):
            place(s, 0, 0, ang, along, side, 0, 1.7, 0.6, 1.7, negro)
    place(s, 0, 0, ang, 0, 0, 1.0, 10.5, 4.8, 2.0, franja)                   # zócalo con franja
    place(s, 0, 0, ang, 0, 0, 3.0, 10.5, 4.8, 1.0, base)
    place(s, 0, 0, ang, -0.4, 0, 4.0, 9.7, 4.6, 1.6, vidrio)                  # ventanas
    place(s, 0, 0, ang, 4.9, 0, 4.0, 0.7, 4.6, 1.6, vidrio)                   # parabrisas
    place(s, 0, 0, ang, 0, 0, 5.6, 10.5, 4.8, 0.7, base, top=(245, 245, 240))
    place(s, 0, 0, ang, -1.0, 0, 6.3, 5.0, 3.6, 0.6, (60, 60, 64))           # parrilla de techo
    return s


def hoja_vehiculo(nombre, fabrica, zoom):
    """8 vistas en una fila. Devuelve (archivo, ancho, alto, ox, oy)."""
    W, H, OX, OY = 40, 32, 20, 22
    vistas = []
    for dx, dy in DIRS:
        ang = math.atan2(dy, dx)
        vistas.append(fabrica(ang).render(W, H, OX, OY, zoom=zoom))
    sheet = Image.new("RGBA", (W * zoom * 8 + 8 * zoom, H * zoom), (0, 0, 0, 0))
    for i, v in enumerate(vistas):
        sheet.paste(v, (i * (W + 1) * zoom, 0))
    path = os.path.join(OUT, f"{nombre}_{'4x' if zoom == 4 else '1x'}.png")
    sheet.save(path)
    return path, W, H, OX, OY


# ----------------------------------------------------------------------------- casa de selva
def casa_selva(pared=(196, 150, 96), techo=(170, 175, 180), z_pilotes=4):
    s = Scene()
    madera = (120, 80, 45)
    # pilotes
    for x in (3, 13):
        for y in (3, 13):
            s.box(x - 0.6, y - 0.6, 0, x + 0.6, y + 0.6, z_pilotes, madera)
    # piso y escalera
    s.box(2, 2, z_pilotes, 14, 14, z_pilotes + 1, shade(madera, 1.1))
    s.box(14, 6, 0, 16, 9, z_pilotes, shade(madera, 0.9))
    # paredes de tablas
    s.box(3, 3, z_pilotes + 1, 13, 13, z_pilotes + 9, pared, draw_top=False)
    # puerta y ventana (caras SE y SW)
    s.quad([(13.02, 6.5, z_pilotes + 1), (13.02, 9, z_pilotes + 1), (13.02, 9, z_pilotes + 6), (13.02, 6.5, z_pilotes + 6)], (70, 45, 25), None, 1)
    s.quad([(6, 13.02, z_pilotes + 4), (9.5, 13.02, z_pilotes + 4), (9.5, 13.02, z_pilotes + 7), (6, 13.02, z_pilotes + 7)], (40, 55, 70), None, 1)
    # techo de calamina a dos aguas
    s.gable_roof(3, 3, 13, 13, z_pilotes + 9, 5, techo, axis="x", over=1.5)
    return s


def casa_material(pared=(225, 205, 160), techo=(190, 85, 55)):
    """Casa de material noble de pueblo de selva: dos pisos, techo de teja."""
    s = Scene()
    s.box(2, 2, 0, 14, 14, 9, pared)
    s.box(2, 2, 9, 14, 14, 17, shade(pared, 0.95), draw_top=False)
    for z in (2, 11):
        s.quad([(14.02, 4, z), (14.02, 7, z), (14.02, 7, z + 4), (14.02, 4, z + 4)], (45, 60, 80), None, 1)
        s.quad([(14.02, 9, z), (14.02, 12, z), (14.02, 12, z + 4), (14.02, 9, z + 4)], (45, 60, 80), None, 1)
        s.quad([(5, 14.02, z), (8, 14.02, z), (8, 14.02, z + 4), (5, 14.02, z + 4)], (45, 60, 80), None, 1)
    s.gable_roof(2, 2, 14, 14, 17, 5, techo, axis="y", over=1)
    return s


# ----------------------------------------------------------------------------- granja avícola
def galpon(pared=(240, 240, 236), techo=(150, 155, 160), malla=(90, 110, 95), con_silo=False):
    s = Scene()
    s.box(1, 3, 0, 15, 13, 2, (200, 200, 195))                    # zócalo
    s.box(1, 3, 2, 15, 13, 6, malla)                               # malla / cortinas
    s.box(1, 3, 6, 15, 13, 7, pared, draw_top=False)
    s.gable_roof(1, 3, 15, 13, 7, 4, techo, axis="x", over=1)
    if con_silo:
        s.box(12, 13.5, 0, 15, 16, 14, (200, 205, 210), bias=100)
        s.box(12.5, 14, 14, 14.5, 15.5, 16, (170, 175, 180), bias=101)
    return s


def oficina_planta(pared=(230, 225, 210)):
    s = Scene()
    s.box(2, 2, 0, 14, 14, 8, pared, draw_top=False)
    s.quad([(14.02, 5, 2), (14.02, 11, 2), (14.02, 11, 6), (14.02, 5, 6)], (45, 60, 80), None, 1)
    s.gable_roof(2, 2, 14, 14, 8, 3, (30, 120, 70), axis="y", over=1)
    for x, h in ((4, 18), (8.5, 20)):                              # silos de alimento
        s.box(x, 14.2, 0, x + 3, 15.9, h, (205, 210, 215), bias=100)
    return s


def sprite_casilla(nombre, escena, zoom, alto=64):
    """Sprite de una casilla: ancho 64, alto 'alto' (a 1x); origen = esquina norte de la casilla."""
    W, H = 64, alto
    OX, OY = 32, H - 32 - 1      # la esquina N (0,0,0) queda arriba del rombo
    img = escena.render(W, H, OX, OY, zoom=zoom)
    path = os.path.join(OUT, f"{nombre}_{'4x' if zoom == 4 else '1x'}.png")
    img.save(path)
    return path, W, H, OX, OY


if __name__ == "__main__":
    meta = {}
    for z in (1, 4):
        meta[f"mototaxi_{z}"] = hoja_vehiculo("mototaxi", mototaxi, z)
        meta[f"combi_{z}"] = hoja_vehiculo("combi", combi, z)
        meta[f"casa_selva_{z}"] = sprite_casilla("casa_selva", casa_selva(), z)
        meta[f"casa_selva_azul_{z}"] = sprite_casilla("casa_selva_azul", casa_selva(pared=(95, 150, 185), techo=(150, 155, 160)), z)
        meta[f"casa_selva_verde_{z}"] = sprite_casilla("casa_selva_verde", casa_selva(pared=(120, 170, 110), techo=(175, 120, 80)), z)
        meta[f"casa_material_{z}"] = sprite_casilla("casa_material", casa_material(), z)
        meta[f"galpon_{z}"] = sprite_casilla("galpon", galpon(), z)
        meta[f"galpon_silo_{z}"] = sprite_casilla("galpon_silo", galpon(con_silo=True), z)
        meta[f"oficina_{z}"] = sprite_casilla("oficina", oficina_planta(), z)
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
    print("ok", len(meta))
