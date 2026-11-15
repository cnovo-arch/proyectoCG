# cubo_rubik.py
"""Geometría, estado discreto, animación de capas e historial del Rubik 3x3x3."""
from collections import deque
import random
import ctypes
import numpy as np
import pygame
from OpenGL.arrays import vbo
from pygame.locals import K_u, K_n, K_l, K_r, K_f, K_b
from OpenGL.GL import *
<<<<<<< HEAD
=======
from articulaciones import Articulacion, actualizar_matrices
>>>>>>> features/creacionPropiaArticulaciones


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
    """Cubito con geometría local almacenada en un VBO de OpenGL.

    El VBO contiene posiciones, normales y colores intercalados. Solo se
    reconstruye cuando cambia la orientación de sus pegatinas tras completar
    un giro lógico; durante los fotogramas de animación se reutiliza tal cual.
    """
    CARAS_CUERPO = [
        ((0, 0, 1), [(-MEDIO,-MEDIO,MEDIO),(MEDIO,-MEDIO,MEDIO),(MEDIO,MEDIO,MEDIO),(-MEDIO,MEDIO,MEDIO)]),
        ((0, 0, -1), [(MEDIO,-MEDIO,-MEDIO),(-MEDIO,-MEDIO,-MEDIO),(-MEDIO,MEDIO,-MEDIO),(MEDIO,MEDIO,-MEDIO)]),
        ((1, 0, 0), [(MEDIO,-MEDIO,MEDIO),(MEDIO,-MEDIO,-MEDIO),(MEDIO,MEDIO,-MEDIO),(MEDIO,MEDIO,MEDIO)]),
        ((-1, 0, 0), [(-MEDIO,-MEDIO,-MEDIO),(-MEDIO,-MEDIO,MEDIO),(-MEDIO,MEDIO,MEDIO),(-MEDIO,MEDIO,-MEDIO)]),
        ((0, 1, 0), [(-MEDIO,MEDIO,MEDIO),(MEDIO,MEDIO,MEDIO),(MEDIO,MEDIO,-MEDIO),(-MEDIO,MEDIO,-MEDIO)]),
        ((0, -1, 0), [(-MEDIO,-MEDIO,-MEDIO),(MEDIO,-MEDIO,-MEDIO),(MEDIO,-MEDIO,MEDIO),(-MEDIO,-MEDIO,MEDIO)]),
    ]

<<<<<<< HEAD
    def __init__(self, x, y, z):
        self.posicion = (x, y, z)
=======
    def __init__(self, x, y, z, raiz):
        self.posicion = (x, y, z)
        self.articulacion = Articulacion(
            nombre=f"cubito_{x}_{y}_{z}", padre=raiz,
            r=(x * SEPARACION, y * SEPARACION, z * SEPARACION),
            eje="z", pieza=self
        )
>>>>>>> features/creacionPropiaArticulaciones
        self.pegatinas = {}
        for normal, color in COLORES_RESUELTOS.items():
            if (normal[0] and x == normal[0]) or (normal[1] and y == normal[1]) or (normal[2] and z == normal[2]):
                self.pegatinas[normal] = color
        self.vertex_data = None
        self.vbo = None
        self._crear_o_actualizar_vbo()

    def girar_estado(self, eje, cuartos):
        self.posicion = rotar_vector(self.posicion, eje, cuartos)
        self.pegatinas = {
            rotar_vector(normal, eje, cuartos): color
            for normal, color in self.pegatinas.items()
        }
        self._crear_o_actualizar_vbo()

    @staticmethod
    def _agregar_cuad(vertices_datos, normal, color, vertices):
        for vertice in vertices:
            vertices_datos.append((*vertice, *normal, *color))

    @staticmethod
    def _vertices_pegatina(normal, medio, a):
        if normal == (0, 0, 1):
            return [(-a,-a,medio),(a,-a,medio),(a,a,medio),(-a,a,medio)]
        if normal == (0, 0, -1):
            return [(a,-a,-medio),(-a,-a,-medio),(-a,a,-medio),(a,a,-medio)]
        if normal == (1, 0, 0):
            return [(medio,-a,a),(medio,-a,-a),(medio,a,-a),(medio,a,a)]
        if normal == (-1, 0, 0):
            return [(-medio,-a,-a),(-medio,-a,a),(-medio,a,a),(-medio,a,-a)]
        if normal == (0, 1, 0):
            return [(-a,medio,a),(a,medio,a),(a,medio,-a),(-a,medio,-a)]
        return [(-a,-medio,-a),(a,-medio,-a),(a,-medio,a),(-a,-medio,a)]

    def _crear_o_actualizar_vbo(self):
        datos = []
        for normal, vertices in self.CARAS_CUERPO:
            self._agregar_cuad(datos, normal, NEGRO, vertices)
        mitad = LADO_PEGATINA / 2.0
        for normal, color in self.pegatinas.items():
            vertices = self._vertices_pegatina(normal, MEDIO + 0.002, mitad)
            self._agregar_cuad(datos, normal, color, vertices)

        self.vertex_data = np.ascontiguousarray(datos, dtype=np.float32)
        if self.vbo is None:
            self.vbo = vbo.VBO(self.vertex_data, usage=GL_STATIC_DRAW)
        else:
<<<<<<< HEAD
            # El contenido solo cambia al finalizar un giro; no se recalcula
            # ni se vuelve a enviar a la GPU en cada fotograma.
=======
            # Actualizar el contenido del VBO después de confirmar un giro.
>>>>>>> features/creacionPropiaArticulaciones
            self.vbo.set_array(self.vertex_data)
            self.vbo.bind()
            try:
                self.vbo.copy_data()
            finally:
                self.vbo.unbind()

    def dibujar(self):
        self.vbo.bind()
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glEnableClientState(GL_COLOR_ARRAY)
        stride = 9 * 4  # posición (3), normal (3), color RGB (3), float32
        glVertexPointer(3, GL_FLOAT, stride, ctypes.c_void_p(0))
        glNormalPointer(GL_FLOAT, stride, ctypes.c_void_p(12))
        glColorPointer(3, GL_FLOAT, stride, ctypes.c_void_p(24))
        glDrawArrays(GL_QUADS, 0, len(self.vertex_data))
        glDisableClientState(GL_COLOR_ARRAY)
        glDisableClientState(GL_NORMAL_ARRAY)
        glDisableClientState(GL_VERTEX_ARRAY)
        self.vbo.unbind()


class CuboRubik:
    """Estado de 27 cubitos y controlador de movimientos no interrumpibles."""

    def __init__(self):
<<<<<<< HEAD
        self.cubitos = [Cubito(x, y, z)
=======
        self.raiz = Articulacion("raiz_cubo", r=(0.0, 0.0, 0.0), eje="z")
        self.articulacion_activa = None
        self.cubitos = [Cubito(x, y, z, self.raiz)
>>>>>>> features/creacionPropiaArticulaciones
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

<<<<<<< HEAD
=======
    def _iniciar_articulacion_giro(self, movimiento):
        """Crea el joint de la capa y cuelga de él sus cubitos temporalmente."""
        eje = movimiento["eje"]
        capa = movimiento["capa"]
        self.articulacion_activa = Articulacion(
            nombre=f"giro_{movimiento['nombre']}",
            padre=self.raiz,
            angulo=0.0,
            angulo_min=-90.0,
            angulo_max=90.0,
            r=(0.0, 0.0, 0.0),
            eje=eje,
        )
        indice = "xyz".index(eje)
        for cubito in self.cubitos:
            if cubito.posicion[indice] == capa:
                # La traslación local del cubito es relativa al pivote del joint.
                cubito.articulacion.r = np.array(
                    [cubito.posicion[0] * SEPARACION,
                     cubito.posicion[1] * SEPARACION,
                     cubito.posicion[2] * SEPARACION], dtype=float
                )
                cubito.articulacion.reparentar(self.articulacion_activa)

    def _finalizar_articulacion_giro(self, movimiento):
        """Confirma el giro lógico y devuelve los cubitos a la articulación raíz."""
        for cubito in self.cubitos:
            if cubito.articulacion.padre is self.articulacion_activa:
                cubito.girar_estado(movimiento["eje"], movimiento["vueltas"])
                cubito.articulacion.reparentar(self.raiz)
                cubito.articulacion.r = np.array(
                    [cubito.posicion[0] * SEPARACION,
                     cubito.posicion[1] * SEPARACION,
                     cubito.posicion[2] * SEPARACION], dtype=float
                )
        if self.articulacion_activa in self.raiz.hijos:
            self.raiz.hijos.remove(self.articulacion_activa)
        self.articulacion_activa.padre = None
        self.articulacion_activa = None

>>>>>>> features/creacionPropiaArticulaciones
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
<<<<<<< HEAD
=======

>>>>>>> features/creacionPropiaArticulaciones
        self.activo = {
            **comando,
            "tiempo": 0.0,
            "duracion": DURACION_GIRO,
        }
<<<<<<< HEAD
=======
        self._iniciar_articulacion_giro(self.activo)
>>>>>>> features/creacionPropiaArticulaciones
        return True

    def actualizar(self, dt):
        if self.activo is None:
            while self.cola and self.activo is None:
                self._procesar_comando(self.cola.popleft())

        if self.activo is None:
<<<<<<< HEAD
            return

        self.activo["tiempo"] += dt
        if self.activo["tiempo"] >= self.activo["duracion"]:
            movimiento = self.activo
            for cubito in self.cubitos:
                if cubito.posicion["xyz".index(movimiento["eje"])] == movimiento["capa"]:
                    cubito.girar_estado(movimiento["eje"], movimiento["vueltas"])
=======
            actualizar_matrices(self.raiz)
            return

        self.activo["tiempo"] += dt
        progreso = min(1.0, self.activo["tiempo"] / self.activo["duracion"])
        # El joint se interpola de 0 a +/-90 grados durante la animación.
        self.articulacion_activa.angulo = (
            90.0 * self.activo["vueltas"] * progreso
        )
        self.articulacion_activa.angulo = max(
            self.articulacion_activa.angulo_min,
            min(self.articulacion_activa.angulo_max,
                self.articulacion_activa.angulo)
        )
        actualizar_matrices(self.raiz)

        if self.activo["tiempo"] >= self.activo["duracion"]:
            movimiento = self.activo
            # Se confirma el estado discreto solo al llegar exactamente a 90°.
            self._finalizar_articulacion_giro(movimiento)
>>>>>>> features/creacionPropiaArticulaciones
            if movimiento["registrar"]:
                self.historial.append({
                    "eje": movimiento["eje"],
                    "capa": movimiento["capa"],
                    "vueltas": movimiento["vueltas"],
                    "nombre": movimiento["nombre"],
                })
            self.activo = None
<<<<<<< HEAD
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
=======
            actualizar_matrices(self.raiz)
            if self.esta_resuelto():
                print("Cubo resuelto.")

    def _dibujar_articulacion(self, articulacion):
        """Dibuja la jerarquía usando las matrices locales y la pila de OpenGL."""
        glPushMatrix()
        glMultMatrixf(articulacion.L.T.astype(np.float32))
        if articulacion.pieza is not None:
            articulacion.pieza.dibujar()
        for hijo in articulacion.hijos:
            self._dibujar_articulacion(hijo)
        glPopMatrix()

    def dibujar(self):
        # FK actualiza W para todas las articulaciones; el recorrido gráfico
        # aplica L jerárquicamente, como en el ejemplo BRAZO_FK de S12.
        actualizar_matrices(self.raiz)
        self._dibujar_articulacion(self.raiz)
>>>>>>> features/creacionPropiaArticulaciones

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
