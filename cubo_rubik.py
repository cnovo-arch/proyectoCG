# cubo_rubik.py
"""Geometría, estado discreto, animación de capas e historial del Rubik 3x3x3."""
from collections import deque
import random
import pygame
from pygame.locals import K_u, K_n, K_l, K_r, K_f, K_b
from OpenGL.GL import *


# RGB de las pegatinas. Se mantienen asociadas a las normales de cada cubito.
BLANCO = (0.92, 0.94, 0.96)
AMARILLO = (1.00, 0.78, 0.05)
VERDE = (0.02, 0.66, 0.28)
AZUL = (0.03, 0.25, 0.88)
ROJO = (0.88, 0.035, 0.055)
NARANJA = (1.00, 0.28, 0.025)
NEGRO = (0.035, 0.045, 0.055)

COLORES_RESUELTOS = {
    (0, 1, 0): BLANCO,   # U
    (0, -1, 0): AMARILLO, # D
    (0, 0, 1): VERDE,    # F
    (0, 0, -1): AZUL,    # B
    (1, 0, 0): ROJO,     # R
    (-1, 0, 0): NARANJA, # L
}

# Cubitos de 0.94 de lado y centros separados 1.0 unidad.
MEDIO = 0.465
SEPARACION = 1.0
LADO_PEGATINA = 0.76
DURACION_GIRO = 0.20


def rotar_vector(vector, eje, cuartos):
    """Rota un vector entero alrededor de X/Y/Z en múltiplos exactos de 90°."""
    x, y, z = vector
    for _ in range(cuartos % 4):
        if eje == "x":
            x, y, z = x, -z, y
        elif eje == "y":
            x, y, z = z, y, -x
        else:  # z
            x, y, z = -y, x, z
    return (int(x), int(y), int(z))


class Cubito:
    def __init__(self, x, y, z):
        self.posicion = (x, y, z)
        self.pegatinas = {}
        for normal, color in COLORES_RESUELTOS.items():
            if (normal[0] and x == normal[0]) or (normal[1] and y == normal[1]) or (normal[2] and z == normal[2]):
                self.pegatinas[normal] = color

    def girar_estado(self, eje, cuartos):
        self.posicion = rotar_vector(self.posicion, eje, cuartos)
        self.pegatinas = {
            rotar_vector(normal, eje, cuartos): color
            for normal, color in self.pegatinas.items()
        }

    @staticmethod
    def _cara(normal, color, medio, mitad):
        """Dibuja una cara plana con normal y color dados."""
        nx, ny, nz = normal
        glColor3f(*color)
        glNormal3f(nx, ny, nz)
        a = mitad
        # Las esquinas están ordenadas para que la normal apunte hacia fuera.
        if normal == (0, 0, 1):
            vertices = [(-a,-a,medio),(a,-a,medio),(a,a,medio),(-a,a,medio)]
        elif normal == (0, 0, -1):
            vertices = [(a,-a,-medio),(-a,-a,-medio),(-a,a,-medio),(a,a,-medio)]
        elif normal == (1, 0, 0):
            vertices = [(medio,-a,a),(medio,-a,-a),(medio,a,-a),(medio,a,a)]
        elif normal == (-1, 0, 0):
            vertices = [(-medio,-a,-a),(-medio,-a,a),(-medio,a,a),(-medio,a,-a)]
        elif normal == (0, 1, 0):
            vertices = [(-a,medio,a),(a,medio,a),(a,medio,-a),(-a,medio,-a)]
        else:  # (0, -1, 0)
            vertices = [(-a,-medio,-a),(a,-medio,-a),(a,-medio,a),(-a,-medio,a)]
        glBegin(GL_QUADS)
        for vertex in vertices:
            glVertex3f(*vertex)
        glEnd()

    def dibujar(self):
        # Cuerpo negro del cubito.
        h = MEDIO
        caras = [
            ((0,0,1), [(-h,-h,h),(h,-h,h),(h,h,h),(-h,h,h)]),
            ((0,0,-1), [(h,-h,-h),(-h,-h,-h),(-h,h,-h),(h,h,-h)]),
            ((1,0,0), [(h,-h,h),(h,-h,-h),(h,h,-h),(h,h,h)]),
            ((-1,0,0), [(-h,-h,-h),(-h,-h,h),(-h,h,h),(-h,h,-h)]),
            ((0,1,0), [(-h,h,h),(h,h,h),(h,h,-h),(-h,h,-h)]),
            ((0,-1,0), [(-h,-h,-h),(h,-h,-h),(h,-h,h),(-h,-h,h)]),
        ]
        glColor3f(*NEGRO)
        glBegin(GL_QUADS)
        for normal, vertices in caras:
            glNormal3f(*normal)
            for vertex in vertices:
                glVertex3f(*vertex)
        glEnd()

        # Pegatinas ligeramente separadas del cuerpo para evitar z-fighting.
        sticker_half = LADO_PEGATINA / 2.0
        for normal, color in self.pegatinas.items():
            self._cara(normal, color, MEDIO + 0.002, sticker_half)


class CuboRubik:
    """Estado de 27 cubitos y controlador de movimientos no interrumpibles."""

    def __init__(self):
        self.cubitos = [Cubito(x, y, z)
                        for x in (-1, 0, 1)
                        for y in (-1, 0, 1)
                        for z in (-1, 0, 1)]
        self.cola = deque()
        self.activo = None
        # El historial representa los giros confirmados desde el estado resuelto.
        self.historial = []

    def solicitar_giro(self, tecla, inverso=False):
        # W/A/S/D quedan reservadas para cámara. N representa la cara inferior (D).
        mapa = {
            K_r: ("x", 1, -1, "R"),
            K_l: ("x", -1, 1, "L"),
            K_u: ("y", 1, -1, "U"),
            K_n: ("y", -1, 1, "D"),
            K_f: ("z", 1, -1, "F"),
            K_b: ("z", -1, 1, "B"),
        }
        if tecla not in mapa:
            return
        eje, capa, giro_horario, nombre = mapa[tecla]
        vueltas = -giro_horario if inverso else giro_horario
        self.cola.append({
            "tipo": "giro", "eje": eje, "capa": capa,
            "vueltas": vueltas, "nombre": nombre, "registrar": True
        })

    def mezclar(self, cantidad=20):
        caras = [
            ("x", -1, "L", 1), ("x", 1, "R", -1),
            ("y", -1, "D", 1), ("y", 1, "U", -1),
            ("z", -1, "B", 1), ("z", 1, "F", -1),
        ]
        ultimo = None
        movimientos = []
        for _ in range(max(1, cantidad)):
            opciones = [m for m in caras if not (m[0] == ultimo)]
            eje, capa, nombre, vueltas_base = random.choice(opciones)
            vueltas = vueltas_base * random.choice((1, -1))
            movimientos.append((eje, capa, nombre, vueltas))
            ultimo = eje
        for eje, capa, nombre, vueltas in movimientos:
            self.cola.append({
                "tipo": "giro", "eje": eje, "capa": capa,
                "vueltas": vueltas, "nombre": nombre, "registrar": True
            })
        print(f"Mezcla encolada: {cantidad} giros.")

    def resolver_historial(self):
        # El marcador se procesa cuando llega su turno: así también incluye los
        # movimientos que estaban previamente en la cola y aún no se habían aplicado.
        self.cola.append({"tipo": "resolver"})
        print("Resolución encolada: se ejecutará al terminar las órdenes anteriores.")

    def _procesar_comando(self, comando):
        if comando["tipo"] == "resolver":
            inversos = [
                {
                    "tipo": "giro", "eje": m["eje"], "capa": m["capa"],
                    "vueltas": -m["vueltas"], "nombre": m["nombre"],
                    "registrar": False
                }
                for m in reversed(self.historial)
            ]
            self.historial.clear()
            self.cola.extendleft(reversed(inversos))
            if inversos:
                print(f"Resolviendo: {len(inversos)} giros inversos.")
            else:
                print("No hay movimientos registrados; el cubo ya está resuelto (o no hay historial).")
            return False
        self.activo = {
            **comando,
            "tiempo": 0.0,
            "duracion": DURACION_GIRO,
        }
        return True

    def actualizar(self, dt):
        if self.activo is None:
            while self.cola and self.activo is None:
                self._procesar_comando(self.cola.popleft())

        if self.activo is None:
            return

        self.activo["tiempo"] += dt
        if self.activo["tiempo"] >= self.activo["duracion"]:
            movimiento = self.activo
            for cubito in self.cubitos:
                if cubito.posicion["xyz".index(movimiento["eje"])] == movimiento["capa"]:
                    cubito.girar_estado(movimiento["eje"], movimiento["vueltas"])
            if movimiento["registrar"]:
                self.historial.append({
                    "eje": movimiento["eje"],
                    "capa": movimiento["capa"],
                    "vueltas": movimiento["vueltas"],
                    "nombre": movimiento["nombre"],
                })
            self.activo = None
            if self.esta_resuelto():
                print("Cubo resuelto.")

    def dibujar(self):
        for cubito in self.cubitos:
            glPushMatrix()
            if self.activo is not None:
                eje = self.activo["eje"]
                indice = "xyz".index(eje)
                if cubito.posicion[indice] == self.activo["capa"]:
                    angulo = 90.0 * self.activo["vueltas"] * min(
                        1.0, self.activo["tiempo"] / self.activo["duracion"]
                    )
                    vector = {"x": (1,0,0), "y": (0,1,0), "z": (0,0,1)}[eje]
                    glRotatef(angulo, *vector)
            x, y, z = cubito.posicion
            glTranslatef(x * SEPARACION, y * SEPARACION, z * SEPARACION)
            cubito.dibujar()
            glPopMatrix()

    def esta_resuelto(self):
        """Comprueba que las nueve pegatinas de cada cara tengan el mismo color."""
        caras = [
            ((1,0,0), lambda p: p[0] == 1),
            ((-1,0,0), lambda p: p[0] == -1),
            ((0,1,0), lambda p: p[1] == 1),
            ((0,-1,0), lambda p: p[1] == -1),
            ((0,0,1), lambda p: p[2] == 1),
            ((0,0,-1), lambda p: p[2] == -1),
        ]
        for normal, pertenece in caras:
            pegatinas = [
                cubito.pegatinas.get(normal)
                for cubito in self.cubitos if pertenece(cubito.posicion)
            ]
            if len(pegatinas) != 9 or any(color is None for color in pegatinas):
                return False
            if any(color != pegatinas[0] for color in pegatinas):
                return False
        return True
