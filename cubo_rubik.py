# cubo_rubik.py
"""Geometría, estado discreto, animación de capas e historial del Rubik 3x3x3.

Cada cubito guarda su posición (x, y, z valen -1, 0 o 1) y hacia dónde mira
cada pegatina; con eso se sabe si el cubo está resuelto. Para dibujarlo y
animar los giros se usan las articulaciones de articulaciones.py, y la
posición solo se actualiza cuando un giro termina.

Las pegatinas y el plástico llevan textura. Cada color tiene su imagen .png
en la carpeta texturas/ y se carga con pygame al arrancar. Cada cara del
cubito se dibuja con la textura de su color, usando las coordenadas de
textura que van en el VBO.
"""
from collections import deque
import random
import ctypes
import os
import numpy as np
import pygame
from OpenGL.arrays import vbo
from pygame.locals import K_u, K_j, K_m, K_i, K_o, K_p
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

# Nombre de cada color para los mensajes de la consola (en femenino, porque
# se dice de la cara: "cara roja").
NOMBRES_COLOR = {
    BLANCO: "blanca", AMARILLO: "amarilla", VERDE: "verde",
    AZUL: "azul", ROJO: "roja", NARANJA: "naranja",
}

# Teclas de giro: (tipo, posición). Las filas giran alrededor del eje que en
# pantalla va hacia arriba y las columnas alrededor del que va a la derecha.
# La posición es 1 para la fila de arriba o la columna de la derecha, 0 para
# la del medio y -1 para la de abajo o la de la izquierda. Todo se cuenta
# desde la cara principal (ver solicitar_giro).
TECLAS_GIRO = {
    K_u: ("fila", 1),       # fila de arriba
    K_j: ("fila", 0),       # fila del medio
    K_m: ("fila", -1),      # fila de abajo
    K_i: ("columna", -1),   # columna de la izquierda
    K_o: ("columna", 0),    # columna del medio
    K_p: ("columna", 1),    # columna de la derecha
}

# Nombre de cada capa con la notación del Rubik, según (eje, capa). Las del
# medio son M (entre L y R), E (entre U y D) y S (entre F y B).
NOMBRES_CAPA = {
    ("x", 1): "R", ("x", 0): "M", ("x", -1): "L",
    ("y", 1): "U", ("y", 0): "E", ("y", -1): "D",
    ("z", 1): "F", ("z", 0): "S", ("z", -1): "B",
}

# Cubitos de 0.93 de lado y centros separados 1.0 unidad.
MEDIO = 0.465           # mitad del lado; entre cubito y cubito queda una ranura de 0.07
SEPARACION = 1.0
LADO_PEGATINA = 0.76    # menos que la cara (0.93), por eso se ve un borde negro
DURACION_GIRO = 0.20    # segundos que tarda cada giro de 90°

# --- Texturas ---------------------------------------------------------------
# Cada color tiene su imagen .png en la carpeta texturas/, junto a este fichero.
# El color va dentro de la imagen; generar_texturas.py las vuelve a crear.
CARPETA_TEXTURAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas")
ARCHIVOS_TEXTURA = {
    BLANCO: "blanco.png",
    AMARILLO: "amarillo.png",
    VERDE: "verde.png",
    AZUL: "azul.png",
    ROJO: "rojo.png",
    NARANJA: "naranja.png",
    NEGRO: "plastico.png",   # las caras sin pegatina
}
# El color ya va en la textura, así que el vértice va en blanco. Con
# GL_COLOR_MATERIAL (luces.py) ese blanco hace de material y GL_MODULATE
# multiplica la luz por el texel: se ve el color de la textura, más claro o
# más oscuro según le dé la luz, pero sin perder el tono.
COLOR_VERTICE = (1.0, 1.0, 1.0)
# Coordenadas de textura de las 4 esquinas de un cuadrado, en el mismo orden
# antihorario que los vértices de CARAS_CUERPO y de _vertices_pegatina. Cada
# cara usa la imagen entera, de (0, 0) a (1, 1).
UV_ESQUINAS = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def cargar_textura(ruta):
    """Carga un .png con pygame, lo sube a OpenGL y devuelve su identificador.

    Necesita el contexto OpenGL ya creado, igual que los VBO; por eso se llama
    desde CuboRubik.__init__, que main.py ejecuta después de inicializar_escena().
    """
    imagen = pygame.image.load(ruta)
    # pygame guarda la imagen de arriba abajo y OpenGL espera la primera fila
    # abajo; el True final le da la vuelta. "RGB" deja 3 bytes por píxel.
    datos = pygame.image.tostring(imagen, "RGB", True)
    ancho, alto = imagen.get_size()

    textura = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, textura)
    # Con 3 bytes por píxel las filas no tienen por qué medir múltiplos de 4;
    # con alineación 1 da igual el ancho de la imagen.
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    # Filtro lineal al acercar y al alejar: la textura se ve suave, sin píxeles.
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    # CLAMP_TO_EDGE: en el borde de la cara se repite el último píxel en vez
    # de mezclarse con el lado contrario de la imagen.
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
    # GL_MODULATE: color final = luz calculada * texel. Así la textura se
    # sigue iluminando con las luces de luces.py. Como el brillo especular
    # también se multiplica por el texel, el reflejo toma el color de la
    # pegatina en vez de dejarla blanca.
    glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, ancho, alto, 0,
                 GL_RGB, GL_UNSIGNED_BYTE, datos)
    glBindTexture(GL_TEXTURE_2D, 0)
    return textura


def cargar_texturas():
    """Carga los 7 .png y devuelve un diccionario {color: identificador de textura}."""
    return {
        color: cargar_textura(os.path.join(CARPETA_TEXTURAS, nombre))
        for color, nombre in ARCHIVOS_TEXTURA.items()
    }


def rotar_vector(vector, eje, cuartos):
    """Rota un vector entero alrededor de X/Y/Z en múltiplos exactos de 90°.

    Cada vuelta del bucle gira +90° (antihorario visto desde la punta del eje);
    con el % 4, un -1 pasa a ser 3 vueltas, que es lo mismo que -90°. Como todo
    son enteros, no se acumulan errores de redondeo por muchos giros que se hagan.
    """
    x, y, z = vector
    for _ in range(cuartos % 4):
        # Son las matrices de giro de 90° con cos = 0 y sen = 1, ya
        # multiplicadas: solo se cambian componentes de sitio y de signo.
        if eje == "x":
            x, y, z = x, -z, y
        elif eje == "y":
            x, y, z = z, y, -x
        else:  # z
            x, y, z = -y, x, z
    return (int(x), int(y), int(z))


class Cubito:
    """Cubito con geometría local almacenada en un VBO de OpenGL.

    El VBO contiene posiciones, normales, colores y coordenadas de textura
    intercalados. Solo se reconstruye cuando cambia la orientación de sus
    pegatinas tras completar un giro lógico; durante los fotogramas de
    animación se reutiliza tal cual.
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

    def __init__(self, x, y, z, raiz, texturas):
        self.posicion = (x, y, z)
        # Diccionario {color: textura} que carga CuboRubik; es el mismo para
        # los 27 cubitos, así cada .png se sube a OpenGL una sola vez.
        self.texturas = texturas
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
        # Las esquinas acaban con 3 pegatinas, las aristas con 2, los centros
        # con 1 y el cubito del medio (0, 0, 0) con ninguna.
        self.vertex_data = None
        self.vbo = None
        # Tramos del VBO que van con cada textura: (color, primer vértice,
        # número de vértices). Los rellena _crear_o_actualizar_vbo.
        self.tramos = []
        self._crear_o_actualizar_vbo()

    def girar_estado(self, eje, cuartos):
        """Aplica al cubito un giro que ya ha terminado.

        Mueve su posición y gira las normales de las pegatinas (el color no
        cambia, solo hacia dónde mira). Luego hay que rehacer el VBO.
        """
        self.posicion = rotar_vector(self.posicion, eje, cuartos)
        # Se crea un diccionario nuevo: la pegatina que miraba a +Y puede pasar
        # a mirar a +Z, y así se guarda con su nueva normal como clave.
        self.pegatinas = {
            rotar_vector(normal, eje, cuartos): color
            for normal, color in self.pegatinas.items()
        }
        self._crear_o_actualizar_vbo()

    @staticmethod
    def _agregar_cuad(vertices_datos, normal, vertices):
        """Añade los 4 vértices de un cuadrado con sus coordenadas de textura.

        El color del vértice es siempre COLOR_VERTICE (blanco); el color de
        verdad lo pone la textura con la que se dibuje ese cuadrado.
        """
        for vertice, uv in zip(vertices, UV_ESQUINAS):
            # Cada vértice: posición, normal, color y coordenadas de textura.
            vertices_datos.append((*vertice, *normal, *COLOR_VERTICE, *uv))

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
        """Rellena el VBO con el cuerpo negro y las pegatinas del cubito.

        La primera vez crea el VBO; las siguientes reutiliza el mismo buffer
        y solo le copia los datos nuevos.
        """
        datos = []
        self.tramos = []
        # Primero las 6 caras del cuerpo, todas con la textura del plástico:
        # forman un solo tramo de 6 * 4 = 24 vértices.
        for normal, vertices in self.CARAS_CUERPO:
            self._agregar_cuad(datos, normal, vertices)
        self.tramos.append((NEGRO, 0, len(datos)))
        # Las pegatinas van 0.002 por fuera del cuerpo. En el mismo plano
        # parpadearían por el test de profundidad (z-fighting).
        # Con un búfer de profundidad de 16 bits eso no basta; por eso el
        # cuerpo se dibuja además con glPolygonOffset (en dibujar()).
        mitad = LADO_PEGATINA / 2.0
        for normal, color in self.pegatinas.items():
            vertices = self._vertices_pegatina(normal, MEDIO + 0.002, mitad)
            # Cada pegatina es un tramo de 4 vértices con la textura de su color.
            self.tramos.append((color, len(datos), 4))
            self._agregar_cuad(datos, normal, vertices)

        # Una fila por vértice: posición, normal, color y textura (11 float32).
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
                # Se desenlaza aunque falle la copia, para no dejar el VBO
                # enlazado y estropear lo siguiente que se dibuje.
                self.vbo.unbind()

    def dibujar(self):
        """Dibuja el cubito en coordenadas locales.

        No lleva glTranslate porque la matriz de su articulación ya viene
        aplicada desde CuboRubik._dibujar_articulacion. Todo el cubito usa el
        mismo VBO, pero cada tramo se dibuja con su textura: primero el cuerpo
        con la del plástico y luego cada pegatina con la de su color.
        """
        self.vbo.bind()
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glEnableClientState(GL_COLOR_ARRAY)
        glEnableClientState(GL_TEXTURE_COORD_ARRAY)
        # Todo va intercalado: la normal empieza en el byte 12, el color en el
        # 24 y las coordenadas de textura en el 36.
        stride = 11 * 4  # posición (3), normal (3), color RGB (3), textura (2), float32
        glVertexPointer(3, GL_FLOAT, stride, ctypes.c_void_p(0))
        glNormalPointer(GL_FLOAT, stride, ctypes.c_void_p(12))
        glColorPointer(3, GL_FLOAT, stride, ctypes.c_void_p(24))
        glTexCoordPointer(2, GL_FLOAT, stride, ctypes.c_void_p(36))
        # Cada 4 vértices seguidos forman un cuadrado. glDrawArrays dibuja
        # solo el tramo indicado (desde primero, tantos vértices como cuantos).
        for color, primero, cuantos in self.tramos:
            glBindTexture(GL_TEXTURE_2D, self.texturas[color])
            # El cuerpo (el tramo del plástico) se dibuja con glPolygonOffset,
            # que lo empuja un poco hacia el fondo en el búfer de profundidad.
            # Así la pegatina siempre gana al plástico de debajo, aunque el
            # búfer tenga pocos bits (con 16 bits los 0.002 de separación no
            # bastan y el plástico la tapaba). Solo cambia la profundidad, no
            # dónde se pinta el cuadrado.
            es_cuerpo = color == NEGRO
            if es_cuerpo:
                glEnable(GL_POLYGON_OFFSET_FILL)
                # (factor, unidades): factor tiene en cuenta lo inclinada que
                # está la cara respecto a la cámara y unidades suma un margen
                # fijo, medido en el paso más pequeño del búfer.
                glPolygonOffset(1.0, 2.0)
            glDrawArrays(GL_QUADS, primero, cuantos)
            if es_cuerpo:
                glDisable(GL_POLYGON_OFFSET_FILL)
        # Se desactivan al acabar, y así los ejes de main.py (que no usan
        # arrays) no leen datos de este VBO.
        glDisableClientState(GL_TEXTURE_COORD_ARRAY)
        glDisableClientState(GL_COLOR_ARRAY)
        glDisableClientState(GL_NORMAL_ARRAY)
        glDisableClientState(GL_VERTEX_ARRAY)
        self.vbo.unbind()


class CuboRubik:
    """Estado de 27 cubitos y controlador de movimientos no interrumpibles."""

    def __init__(self):
        # Raíz de la jerarquía (centro del cubo, sin pieza). De ella cuelga todo.
        self.raiz = Articulacion("raiz_cubo", r=(0.0, 0.0, 0.0), eje="z")
        # Articulación de la capa que se está girando, o None.
        self.articulacion_activa = None
        # Las 7 texturas (.png de texturas/), compartidas por los 27 cubitos.
        self.texturas = cargar_texturas()
        # Tres bucles anidados: 3 * 3 * 3 = 27 cubitos, del (-1, -1, -1) al
        # (1, 1, 1). Cada uno ya se cuelga de la raíz en su constructor.
        self.cubitos = [Cubito(x, y, z, self.raiz, self.texturas)
                        for x in (-1, 0, 1)
                        for y in (-1, 0, 1)
                        for z in (-1, 0, 1)]
        # cola: órdenes pendientes por orden de llegada (giros o "resolver").
        # activo: el giro que se está animando, o None.
        self.cola = deque()
        self.activo = None
        # El historial representa los giros confirmados desde el estado resuelto.
        self.historial = []

    def solicitar_giro(self, tecla, derecha, arriba, inverso=False):
        """Encola el giro de la fila o columna de esa tecla; con inverso=True (Shift) va al revés.

        derecha y arriba son los vectores enteros que en pantalla van hacia la
        derecha y hacia arriba vistos desde la cara principal (los calcula
        AnimadorCamara.ejes_pantalla en main.py). Con ellos U/J/M/I/O/P giran
        siempre la fila o columna que se ve en pantalla, esté la cámara en la
        cara que esté.

        Sentido normal (sin Shift): las filas se mueven hacia la izquierda,
        como el giro U de la notación, y las columnas hacia arriba, como el R.
        No mueve nada todavía: el giro empieza cuando le toque en actualizar().
        """
        # W/A/S/D quedan reservadas para cámara.
        if tecla not in TECLAS_GIRO:
            return
        tipo, posicion = TECLAS_GIRO[tecla]
        # Las filas giran sobre el eje "arriba" y las columnas sobre "derecha".
        vector = arriba if tipo == "fila" else derecha
        # El vector tiene un solo componente distinto de 0, que dice el eje
        # (x, y o z) y hacia qué lado apunta (signo +1 o -1).
        indice = next(k for k in range(3) if vector[k] != 0)
        eje = "xyz"[indice]
        signo = vector[indice]
        # La fila de arriba es la capa que está en el lado de "arriba": si arriba
        # es -Z, es la capa z = -1. Por eso se multiplica por el signo.
        capa = posicion * signo
        # Girar -90° alrededor de "arriba" lleva lo de delante hacia la izquierda,
        # y -90° alrededor de "derecha" lo lleva hacia arriba (rotar_vector gira
        # +90° en sentido antihorario visto desde la punta del eje). Si el vector
        # apunta al lado negativo del eje, el giro en el mundo es el contrario.
        vueltas = -signo
        if inverso:
            vueltas = -vueltas
        nombre = NOMBRES_CAPA[(eje, capa)]
        # registrar=True: al terminar, el giro entra en el historial.
        self.cola.append({
            "tipo": "giro", "eje": eje, "capa": capa,
            "vueltas": vueltas, "nombre": nombre, "registrar": True
        })

    def nombre_color_centro(self, normal):
        """Nombre del color del centro que hay ahora en la cara de esa normal.

        Los centros solo se mueven con los giros de las capas del medio (J y O),
        pero entonces la cara de delante ya no tiene por qué ser la verde.
        """
        for cubito in self.cubitos:
            # El centro de una cara es el cubito cuya posición coincide con su
            # normal, por ejemplo (1, 0, 0) para la R, y su única pegatina mira hacia fuera.
            if cubito.posicion == tuple(normal):
                return NOMBRES_COLOR.get(cubito.pegatinas.get(tuple(normal)), "?")
        return "?"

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
        # Eje del giro anterior; al principio no hay ninguno.
        ultimo = None
        movimientos = []
        # max(1, ...) para que una cantidad de 0 o negativa encole al menos uno.
        for _ in range(max(1, cantidad)):
            # Se quitan las caras del mismo eje que el giro anterior.
            opciones = [m for m in caras if not (m[0] == ultimo)]
            eje, capa, nombre, vueltas_base = random.choice(opciones)
            vueltas = vueltas_base * random.choice((1, -1))  # horario o antihorario
            movimientos.append((eje, capa, nombre, vueltas))
            ultimo = eje
        # Primero se eligen todos y luego se encolan, uno detrás de otro.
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
                # Desde aquí el cubito hereda el giro del joint: W = L_joint * L_cubito.
                cubito.articulacion.reparentar(self.articulacion_activa)

    def _finalizar_articulacion_giro(self, movimiento):
        """Confirma el giro lógico y devuelve los cubitos a la articulación raíz."""
        for cubito in self.cubitos:
            if cubito.articulacion.padre is self.articulacion_activa:
                # El joint está justo en ±90°, así que al aplicar el giro lógico y
                # volver a la raíz el cubito no da ningún salto.
                cubito.girar_estado(movimiento["eje"], movimiento["vueltas"])
                cubito.articulacion.reparentar(self.raiz)
                # Nueva posición en la raíz, sacada de la posición entera ya girada.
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
            # Tras deshacerlo todo el cubo vuelve a estar resuelto, así que el
            # historial empieza otra vez vacío.
            self.historial.clear()
            # extendleft() mete uno a uno por la izquierda y les da la vuelta; con
            # reversed() quedan en orden y por delante de lo que hubiera en la cola.
            self.cola.extendleft(reversed(inversos))
            if inversos:
                print(f"Resolviendo: {len(inversos)} giros inversos.")
            else:
                print("No hay movimientos registrados; el cubo ya está resuelto (o no hay historial).")
            return False

        # Es un giro: se copia la orden y se le añade el reloj de la animación.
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

        # Cola vacía: no hay nada que animar, solo se recalculan las matrices.
        if self.activo is None:
            actualizar_matrices(self.raiz)
            return

        self.activo["tiempo"] += dt
        # progreso va de 0 (empieza el giro) a 1 (giro completo).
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
            # Los giros de "resolver" llevan registrar=False y no se apuntan.
            if movimiento["registrar"]:
                self.historial.append({
                    "eje": movimiento["eje"],
                    "capa": movimiento["capa"],
                    "vueltas": movimiento["vueltas"],
                    "nombre": movimiento["nombre"],
                })
            # Libre para el siguiente giro, que empezará en el próximo fotograma.
            self.activo = None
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
        # La raíz y el joint de giro no tienen pieza; los cubitos sí.
        if articulacion.pieza is not None:
            articulacion.pieza.dibujar()
        # Recursivo: las hijas se dibujan con la matriz de esta ya aplicada.
        for hijo in articulacion.hijos:
            self._dibujar_articulacion(hijo)
        glPopMatrix()

    def dibujar(self):
        """Dibuja el cubo entero; lo llama renderizar() de main.py."""
        # FK actualiza W para todas las articulaciones; el recorrido gráfico
        # aplica L jerárquicamente, como en el ejemplo BRAZO_FK de S12.
        actualizar_matrices(self.raiz)
        # La textura solo se activa mientras se dibuja el cubo. Si se quedara
        # activa, las líneas de los ejes de main.py también se teñirían con ella.
        # Cada cubito enlaza la textura que toca en cada tramo.
        glEnable(GL_TEXTURE_2D)
        self._dibujar_articulacion(self.raiz)
        glBindTexture(GL_TEXTURE_2D, 0)
        glDisable(GL_TEXTURE_2D)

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
            # Color de la pegatina que mira hacia fuera en esa cara (None si no
            # hay, que pasa cuando un giro la ha dejado mirando a otro lado).
            pegatinas = [
                cubito.pegatinas.get(normal)
                for cubito in self.cubitos if pertenece(cubito.posicion)
            ]
            if len(pegatinas) != 9 or any(color is None for color in pegatinas):
                return False
            # Basta con compararlas todas con la primera.
            if any(color != pegatinas[0] for color in pegatinas):
                return False
        return True
