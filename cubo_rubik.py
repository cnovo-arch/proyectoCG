# cubo_rubik.py
"""Geometría, estado discreto, animación de capas e historial del Rubik 3x3x3.

Cada cubito guarda su posición (x, y, z valen -1, 0 o 1) y hacia dónde mira
cada pegatina; con eso se sabe si el cubo está resuelto. Para dibujarlo y
animar los giros se usan las articulaciones de articulaciones.py, y la
posición solo se actualiza cuando un giro termina.
"""
from collections import deque
import random
import ctypes
import numpy as np
from OpenGL.arrays import vbo
from pygame.locals import K_u, K_n, K_l, K_r, K_f, K_b
from OpenGL.GL import *
from articulaciones import Articulacion, actualizar_matrices


# RGB de las pegatinas. Se mantienen asociadas a las normales de cada cubito.
BLANCO = (0.92, 0.94, 0.96)
AMARILLO = (1.00, 0.78, 0.05)
VERDE = (0.02, 0.66, 0.28)
AZUL = (0.03, 0.25, 0.88)
ROJO = (0.88, 0.035, 0.055)
NARANJA = (1.00, 0.28, 0.025)
NEGRO = (0.035, 0.045, 0.055)  # el plástico del cubito (las caras sin pegatina)

# Color de cada cara del cubo resuelto, según su normal hacia fuera. Las letras
# son la notación del Rubik: U arriba, D abajo, F delante, B detrás, R derecha
# y L izquierda.
COLORES_RESUELTOS = {
    (0, 1, 0): BLANCO,   # U
    (0, -1, 0): AMARILLO, # D
    (0, 0, 1): VERDE,    # F
    (0, 0, -1): AZUL,    # B
    (1, 0, 0): ROJO,     # R
    (-1, 0, 0): NARANJA, # L
}

# Cubitos de 0.93 de lado y centros separados 1.0 unidad.
MEDIO = 0.465           # mitad del lado; entre cubito y cubito queda una ranura de 0.07
SEPARACION = 1.0
LADO_PEGATINA = 0.76    # menos que la cara (0.93), por eso se ve un borde negro
DURACION_GIRO = 0.20    # segundos que tarda cada giro de 90°


def rotar_vector(vector, eje, cuartos):
    """Rota un vector entero alrededor de X/Y/Z en múltiplos exactos de 90°.

    Cada vuelta del bucle gira +90° (antihorario visto desde la punta del eje);
    con el % 4, un -1 pasa a ser 3 vueltas, que es lo mismo que -90°. Como todo
    son enteros, no se acumulan errores de redondeo por muchos giros que se hagan.
    """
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
    # (normal, 4 esquinas) de cada cara del cuerpo. Las esquinas van en sentido
    # antihorario vistas desde fuera; si no, el glCullFace(GL_BACK) de main.py
    # quitaría justo las caras que se ven.
    CARAS_CUERPO = [
        ((0, 0, 1), [(-MEDIO,-MEDIO,MEDIO),(MEDIO,-MEDIO,MEDIO),(MEDIO,MEDIO,MEDIO),(-MEDIO,MEDIO,MEDIO)]),
        ((0, 0, -1), [(MEDIO,-MEDIO,-MEDIO),(-MEDIO,-MEDIO,-MEDIO),(-MEDIO,MEDIO,-MEDIO),(MEDIO,MEDIO,-MEDIO)]),
        ((1, 0, 0), [(MEDIO,-MEDIO,MEDIO),(MEDIO,-MEDIO,-MEDIO),(MEDIO,MEDIO,-MEDIO),(MEDIO,MEDIO,MEDIO)]),
        ((-1, 0, 0), [(-MEDIO,-MEDIO,-MEDIO),(-MEDIO,-MEDIO,MEDIO),(-MEDIO,MEDIO,MEDIO),(-MEDIO,MEDIO,-MEDIO)]),
        ((0, 1, 0), [(-MEDIO,MEDIO,MEDIO),(MEDIO,MEDIO,MEDIO),(MEDIO,MEDIO,-MEDIO),(-MEDIO,MEDIO,-MEDIO)]),
        ((0, -1, 0), [(-MEDIO,-MEDIO,-MEDIO),(MEDIO,-MEDIO,-MEDIO),(MEDIO,-MEDIO,MEDIO),(-MEDIO,-MEDIO,MEDIO)]),
    ]

    def __init__(self, x, y, z):
        self.posicion = (x, y, z)
    def __init__(self, x, y, z, raiz):
        self.posicion = (x, y, z)
        # Su articulación cuelga de la raíz y se coloca con r. El ángulo siempre
        # es 0 (da igual el eje): lo que gira es la articulación de la capa.
        self.articulacion = Articulacion(
            nombre=f"cubito_{x}_{y}_{z}", padre=raiz,
            r=(x * SEPARACION, y * SEPARACION, z * SEPARACION),
            eje="z", pieza=self
        )
        # Una pegatina por cada cara que da hacia fuera: la roja (1, 0, 0) solo
        # si x == 1, y así con las seis.
        self.pegatinas = {}
        for normal, color in COLORES_RESUELTOS.items():
            if (normal[0] and x == normal[0]) or (normal[1] and y == normal[1]) or (normal[2] and z == normal[2]):
                self.pegatinas[normal] = color
        self.vertex_data = None
        self.vbo = None
        self._crear_o_actualizar_vbo()

    def girar_estado(self, eje, cuartos):
        """Aplica al cubito un giro que ya ha terminado.

        Mueve su posición y gira las normales de las pegatinas (el color no
        cambia, solo hacia dónde mira). Luego hay que rehacer el VBO.
        """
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
        """Esquinas de una pegatina de lado 2 * a en la cara de esa normal.

        El parámetro medio es la distancia desde el centro del cubito. Van en
        sentido antihorario, como las del cuerpo, y el último return es la cara
        de abajo (0, -1, 0).
        """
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
        # Las pegatinas van 0.002 por fuera del cuerpo. En el mismo plano
        # parpadearían por el test de profundidad (z-fighting).
        mitad = LADO_PEGATINA / 2.0
        for normal, color in self.pegatinas.items():
            vertices = self._vertices_pegatina(normal, MEDIO + 0.002, mitad)
            self._agregar_cuad(datos, normal, color, vertices)

        # Una fila por vértice: posición, normal y color (9 float32).
        self.vertex_data = np.ascontiguousarray(datos, dtype=np.float32)
        # STATIC_DRAW porque solo cambia al acabar un giro, y solo en su capa.
        if self.vbo is None:
            self.vbo = vbo.VBO(self.vertex_data, usage=GL_STATIC_DRAW)
        else:

            # Actualizar el contenido del VBO después de confirmar un giro.
            self.vbo.set_array(self.vertex_data)
            self.vbo.bind()
            try:
                self.vbo.copy_data()
            finally:
                self.vbo.unbind()

    def dibujar(self):
        """Dibuja el cubito en coordenadas locales.

        No lleva glTranslate porque la matriz de su articulación ya viene
        aplicada desde CuboRubik._dibujar_articulacion.
        """
        self.vbo.bind()
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glEnableClientState(GL_COLOR_ARRAY)
        # Todo va intercalado: la normal empieza en el byte 12 y el color en el 24.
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
        self.cubitos = Cubito(x, y, z)
        # Raíz de la jerarquía (centro del cubo, sin pieza). De ella cuelga todo.
        self.raiz = Articulacion("raiz_cubo", r=(0.0, 0.0, 0.0), eje="z")
        # Articulación de la capa que se está girando, o None.
        self.articulacion_activa = None
        self.cubitos = [Cubito(x, y, z, self.raiz)
                        for x in (-1, 0, 1)
                        for y in (-1, 0, 1)
                        for z in (-1, 0, 1)]
        # cola: órdenes pendientes por orden de llegada (giros o "resolver").
        # activo: el giro que se está animando, o None.
        self.cola = deque()
        self.activo = None
        # El historial representa los giros confirmados desde el estado resuelto.
        self.historial = []

    def solicitar_giro(self, tecla, inverso=False):
        """Encola el giro de la cara de esa tecla; con inverso=True (Shift) va al revés.

        No mueve nada todavía: el giro empieza cuando le toque en actualizar().
        """
        # W/A/S/D quedan reservadas para cámara. N representa la cara inferior (D).
        # (eje, capa, cuartos del giro horario, nombre). El horario es visto de frente
        # a la cara; por eso R lleva -1 y L lleva 1, aunque las dos giran sobre X.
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
        """Encola tantos giros al azar como diga cantidad.

        Nunca repite eje dos veces seguidas, así no sale R y justo después R al
        revés. Van al historial como los del teclado, de modo que Retroceso
        también deshace la mezcla.
        """
        # (eje, capa, nombre, cuartos del giro horario)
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
            vueltas = vueltas_base * random.choice((1, -1))  # horario o antihorario
            movimientos.append((eje, capa, nombre, vueltas))
            ultimo = eje
        for eje, capa, nombre, vueltas in movimientos:
            self.cola.append({
                "tipo": "giro", "eje": eje, "capa": capa,
                "vueltas": vueltas, "nombre": nombre, "registrar": True
            })
        print(f"Mezcla encolada: {cantidad} giros.")

    def resolver_historial(self):
        """Encola un marcador "resolver" (lo que hace está en _procesar_comando)."""
        # El marcador se procesa cuando llega su turno: así también incluye los
        # movimientos que estaban previamente en la cola y aún no se habían aplicado.
        self.cola.append({"tipo": "resolver"})
        print("Resolución encolada: se ejecutará al terminar las órdenes anteriores.")

    def _iniciar_articulacion_giro(self, movimiento):
        """Crea el joint de la capa y cuelga de él sus cubitos temporalmente."""
        eje = movimiento["eje"]
        capa = movimiento["capa"]
        # Está en el centro (r = 0) y gira sobre el eje del movimiento, así que su
        # L es solo una rotación.
        self.articulacion_activa = Articulacion(
            nombre=f"giro_{movimiento['nombre']}",
            padre=self.raiz,
            angulo=0.0,
            angulo_min=-90.0,
            angulo_max=90.0,
            r=(0.0, 0.0, 0.0),
            eje=eje,
        )
        # Los de la capa son los que tienen esa coordenada igual a capa (para R, x == 1).
        indice = "xyz".index(eje)
        for cubito in self.cubitos:
            if cubito.posicion[indice] == capa:
                # La traslación local del cubito es relativa al pivote del joint.
                # Con el pivote en el origen, sale el mismo r que tenía en la raíz.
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
                # El joint está justo en ±90°, así que al aplicar el giro lógico y
                # volver a la raíz el cubito no da ningún salto.
                cubito.girar_estado(movimiento["eje"], movimiento["vueltas"])
                cubito.articulacion.reparentar(self.raiz)
                cubito.articulacion.r = np.array(
                    [cubito.posicion[0] * SEPARACION,
                     cubito.posicion[1] * SEPARACION,
                     cubito.posicion[2] * SEPARACION], dtype=float
                )
        # La articulación del giro ya no hace falta; el siguiente giro crea otra.
        if self.articulacion_activa in self.raiz.hijos:
            self.raiz.hijos.remove(self.articulacion_activa)
        self.articulacion_activa.padre = None
        self.articulacion_activa = None


    def _procesar_comando(self, comando):
        """Ejecuta una orden sacada de la cola.

        Si es un giro, lo pone como activo y devuelve True. Si es "resolver",
        mete al principio de la cola los giros que deshacen el historial y
        devuelve False, porque esa orden no se anima.
        """
        if comando["tipo"] == "resolver":
            # El historial se recorre al revés y cada giro cambia de sentido.
            # registrar=False para que estos no vuelvan a entrar en el historial.
            inversos = [
                {
                    "tipo": "giro", "eje": m["eje"], "capa": m["capa"],
                    "vueltas": -m["vueltas"], "nombre": m["nombre"],
                    "registrar": False
                }
                for m in reversed(self.historial)
            ]
            self.historial.clear()
            # extendleft() mete uno a uno por la izquierda y les da la vuelta; con
            # reversed() quedan en orden y por delante de lo que hubiera en la cola.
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

        self._iniciar_articulacion_giro(self.activo)
        return True

    def actualizar(self, dt):
        """Avanza la animación; main.py lo llama en cada fotograma (dt en segundos)."""
        # Es un while porque un "resolver" no se anima, solo encola giros, y hay
        # que seguir sacando órdenes hasta dar con un giro.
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

            actualizar_matrices(self.raiz)
            return

        self.activo["tiempo"] += dt
        progreso = min(1.0, self.activo["tiempo"] / self.activo["duracion"])
        # El joint se interpola de 0 a +/-90 grados durante la animación.
        self.articulacion_activa.angulo = (
            90.0 * self.activo["vueltas"] * progreso
        )
        # Los límites (±90°) se aplican aquí porque Articulacion no los comprueba.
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
            actualizar_matrices(self.raiz)
            # Detección automática del cubo resuelto: se mira al acabar cada giro
            # (el aviso sale por consola).
            if self.esta_resuelto():
                print("Cubo resuelto.")

    def _dibujar_articulacion(self, articulacion):
        """Dibuja la jerarquía usando las matrices locales y la pila de OpenGL."""
        # Lo que se dibuje entre el push y el pop (la pieza y las hijas) hereda la
        # L de esta articulación y la de todos sus padres. Va L.T porque numpy
        # guarda la matriz por filas y OpenGL la lee por columnas.
        glPushMatrix()
        glMultMatrixf(articulacion.L.T.astype(np.float32))
        if articulacion.pieza is not None:
            articulacion.pieza.dibujar()
        for hijo in articulacion.hijos:
            self._dibujar_articulacion(hijo)
        glPopMatrix()

    def dibujar(self):
        """Dibuja el cubo entero; lo llama renderizar() de main.py."""
        # FK actualiza W para todas las articulaciones; el recorrido gráfico
        # aplica L jerárquicamente, como en el ejemplo BRAZO_FK de S12.
        actualizar_matrices(self.raiz)
        self._dibujar_articulacion(self.raiz)

    def esta_resuelto(self):
        """Comprueba que las nueve pegatinas de cada cara tengan el mismo color.

        Se usa al acabar cada giro (en actualizar) y al pulsar F3 en main.py.
        """
        # (normal de la cara, función que dice si un cubito está en esa cara)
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
