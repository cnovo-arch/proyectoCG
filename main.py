# main.py
"""Simulador interactivo de cubo de Rubik 3x3x3 con Pygame y OpenGL.

Framework basado en S09 (Camara, usuario, configuracion, utilidades),
iluminación fija de OpenGL inspirada en S10 y giros articulados por capa
adaptados del concepto de pivote de S12.
"""
from collections import deque
import math
import pygame
from pygame.locals import DOUBLEBUF, OPENGL, QUIT, KEYDOWN, K_ESCAPE, K_1, K_2, K_3
from pygame.locals import K_w, K_a, K_s, K_d, K_u, K_j, K_m, K_i, K_o, K_p
from pygame.locals import K_UP, K_DOWN, K_LEFT, K_RIGHT, K_q, K_e, K_BACKSPACE, K_SPACE, K_F1, K_F2, K_F3
from pygame.locals import KMOD_SHIFT
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective, gluLookAt

from camara import Camara
from configuracion import (
    SCREEN_WIDTH, SCREEN_HEIGHT, FOV, NEAR_PLANE, FAR_PLANE, FPS,
    RADIO_MIN, RADIO_MAX, INVERTIR_CONTROLES, BOTON_IZQUIERDO_RATON
)
from usuario import procesar_eventos_raton
from cubo_rubik import CuboRubik, TECLAS_GIRO
from luces import configurar_luces, posicionar_luces


# Configuración de luces de cada modo (teclas 1 y 2). Cada luz tiene su posición
# y su color difuso. La posición va como (x, y, z, w): w = 1.0 la hace puntual,
# en ese punto; con w = 0.0 sería direccional. Los ejes son los del mundo: x hacia
# la cara roja (R), y hacia la blanca (U), z hacia la verde (F).
CONFIG_LUCES = {
    1: {  # tecla 1: luz principal arriba a la izquierda y relleno atrás a la derecha
        "principal": {"posicion": (-4.5, 6.0, 6.0, 1.0), "difuso": (0.95, 0.92, 0.86, 1.0)},
        "relleno": {"posicion": (5.0, 2.0, -4.0, 1.0), "difuso": (0.32, 0.42, 0.62, 1.0)},
    },
    2: {  # tecla 2: luz principal a la derecha y relleno abajo y detrás, más frío y naranja
        "principal": {"posicion": (6.0, 3.0, 2.0, 1.0), "difuso": (0.78, 0.82, 0.92, 1.0)},
        "relleno": {"posicion": (-5.0, -3.0, -4.0, 1.0), "difuso": (0.65, 0.30, 0.18, 1.0)},
    },
}


class AnimadorCamara:
    """Secuencia de transiciones suaves para la cámara orbital.

    Las órdenes de cámara son independientes de la cola de giros del Rubik.
    Además guarda la cara principal, de la que dependen A/D/S/W y también
    U/J/M/I/O/P (las filas y columnas se cuentan como se ven desde ella).
    """
    DURACION = 0.32  # segundos por segmento
    # Pitch con el que se ve cada nivel de cara de frente: abajo, lateral y
    # arriba. 85° y no 90° para evitar la singularidad de gluLookAt.
    PITCH_NIVEL = {-1: -85.0, 0: 0.0, 1: 85.0}

    def __init__(self, camara, cubo=None):
        self.camara = camara
        # El cubo solo se usa para decir de qué color es el centro de la cara
        # principal: con los giros de las capas del medio (J y O) los centros
        # cambian de sitio y el color ya no va siempre con la misma cara.
        self.cubo = cubo
        self.segmentos = deque()
        self.activo = None
        # Cara que la cámara tiene delante, como (nivel, yaw). De ella parten
        # A/D/S/W. Al arrancar se toma la más cercana a la vista inicial (la F),
        # pero sin mover la cámara, para que se sigan viendo tres caras.
        self.cara_principal = self._cara_mas_cercana(camara.pitch, camara.yaw)
        # Dónde va a quedar la cámara cuando acaben los segmentos de la cola. Los
        # nuevos parten de aquí, y así la W puede encolar tres seguidos (subir,
        # girar y bajar) sin que uno pise al otro.
        self.plan_pitch = float(camara.pitch)
        self.plan_yaw = float(camara.yaw)
        self.plan_roll = float(camara.roll)

    @staticmethod
    def _delta_angular(inicio, final):
        """Diferencia entre dos ángulos por el camino corto (de 350 a 10 sale 20)."""
        return (final - inicio + 180.0) % 360.0 - 180.0

    def _encolar_objetivo(self, pitch=None, yaw=None, roll=None, duracion=None):
        """Añade un segmento; lo que llega como None se queda como está en el plan."""
        actual = (self.plan_pitch, self.plan_yaw, self.plan_roll)
        objetivo = (
            actual[0] if pitch is None else float(pitch),
            actual[1] if yaw is None else float(yaw),
            actual[2] if roll is None else float(roll),
        )
        self.segmentos.append({
            "objetivo": objetivo,
            "duracion": self.DURACION if duracion is None else duracion
        })
        self.plan_pitch, self.plan_yaw, self.plan_roll = objetivo

    @staticmethod
    def _cara_mas_cercana(pitch, yaw):
        """Devuelve (nivel, yaw) de la cara del cubo que la cámara tiene más de frente.

        nivel es 1 para la cara de arriba, -1 para la de abajo y 0 para las
        cuatro laterales. yaw se redondea al múltiplo de 90 más cercano: en un
        lateral dice qué cara es y arriba o abajo dice hacia qué lado se
        inclina la cámara, que es lo que fija hacia dónde queda cada cara en
        pantalla.
        """
        # Pasado 45° de inclinación la cara de arriba (o la de abajo) se ve más
        # de frente que cualquier lateral.
        if pitch > 45.0:
            nivel = 1
        elif pitch < -45.0:
            nivel = -1
        else:
            nivel = 0
        # float() porque camara.yaw puede venir como número de numpy.
        yaw_base = round(float(yaw) / 90.0) * 90.0
        return nivel, yaw_base

    @staticmethod
    def ejes_pantalla(cara):
        """Vectores enteros (derecha, arriba, normal) de la pantalla vistos desde una cara.

        derecha y arriba son las direcciones del mundo que salen hacia la
        derecha y hacia arriba en la pantalla cuando la cámara mira de frente a
        esa cara; normal es la de la cara, que apunta hacia la cámara. Con ellos
        CuboRubik sabe qué capa es la fila de arriba o la columna de la derecha.
        """
        nivel, yaw = cara
        # Dirección horizontal hacia la que mira el lado de yaw: 0 es +Z, 90 es
        # +X, 180 es -Z y 270 es -X. round() deja los senos y cosenos en -1, 0 o 1.
        a = math.radians(yaw)
        lado = (int(round(math.sin(a))), 0, int(round(math.cos(a))))
        if nivel == 0:
            normal = lado
            arriba = (0, 1, 0)
        elif nivel == 1:
            # Desde arriba la cámara está inclinada hacia el lado de yaw, así
            # que en pantalla lo de arriba es el lado contrario.
            normal = (0, 1, 0)
            arriba = (-lado[0], 0, -lado[2])
        else:
            # Desde abajo lo de arriba en pantalla es el propio lado de yaw.
            normal = (0, -1, 0)
            arriba = lado
        # derecha = arriba x normal (producto vectorial). Desde F sale +X.
        derecha = (arriba[1] * normal[2] - arriba[2] * normal[1],
                   arriba[2] * normal[0] - arriba[0] * normal[2],
                   arriba[0] * normal[1] - arriba[1] * normal[0])
        return derecha, arriba, normal

    def nombre_cara(self, cara):
        """Texto con la letra y el color de una cara (nivel, yaw), para la consola."""
        _, _, normal = self.ejes_pantalla(cara)
        # La letra depende solo de dónde está la cara (U arriba, F delante...).
        letras = {(0, 1, 0): "U", (0, -1, 0): "D", (0, 0, 1): "F",
                  (0, 0, -1): "B", (1, 0, 0): "R", (-1, 0, 0): "L"}
        letra = letras[normal]
        if self.cubo is None:
            return letra
        # El color se mira en el centro que haya ahora en esa cara.
        return f"{letra} ({self.cubo.nombre_color_centro(normal)})"

    def cancelar(self):
        """Borra los segmentos pendientes y deja la cámara donde está.

        main.py lo llama al pulsar el botón del ratón: si no, el animador
        seguiría moviendo la cámara mientras se arrastra y los dos se pelearían.
        """
        self.segmentos.clear()
        self.activo = None
        # El plan vuelve a ser la posición real de la cámara.
        self.plan_pitch = float(self.camara.pitch)
        self.plan_yaw = float(self.camara.yaw)
        self.plan_roll = float(self.camara.roll)

    def encajar_en_cara_cercana(self):
        """Lleva la cámara de frente a la cara más cercana y la hace cara principal.

        main.py lo llama al soltar el botón izquierdo del ratón.
        """
        self.cancelar()
        self.cara_principal = self._cara_mas_cercana(self.camara.pitch, self.camara.yaw)
        nivel, yaw = self.cara_principal
        self._encolar_objetivo(pitch=self.PITCH_NIVEL[nivel], yaw=yaw)
        print(f"Cara principal: {self.nombre_cara(self.cara_principal)}")

    def ordenar_vista(self, tecla):
        """Encola la vista de A/D/S/W tomando como referencia la cara principal.

        Las direcciones son las de la pantalla vistas desde la cara principal:
        A lleva a la cara que queda a su derecha, D a la de su izquierda, S a la
        de encima y W a la de detrás, pasando por encima. Al acabar, la cara a
        la que se llega pasa a ser la nueva cara principal.
        """
        # El roll ya no se toca (se quitaron las teclas 1, 2 y 3); se queda en 0.
        nivel, yaw = self.cara_principal
        # Lista de paradas (nivel, yaw) por las que pasa la cámara. Se encola un
        # segmento por parada, como hacía antes la W con sus tres.
        #
        # Vistas desde cualquier cara (lateral, de arriba o de abajo) la cara de
        # la derecha en pantalla es el lateral de yaw + 90 y la de la izquierda
        # el de yaw - 90. Lo que cambia es la de encima: desde un lateral es la
        # de arriba; desde arriba es el lateral opuesto (yaw + 180), porque la
        # cámara está inclinada hacia el lado de yaw; y desde abajo es el
        # lateral de yaw.
        if tecla == K_a:       # Cara de la derecha
            paradas = [(0, yaw + 90.0)]
        elif tecla == K_d:     # Cara de la izquierda
            paradas = [(0, yaw - 90.0)]
        elif tecla == K_s:     # Cara de encima
            if nivel == 0:
                paradas = [(1, yaw)]
            elif nivel == 1:
                # Se gira arriba del todo y se baja por el otro lado, igual
                # que la W de antes (con pitch y yaw no se puede pasar por el polo).
                paradas = [(1, yaw + 180.0), (0, yaw + 180.0)]
            else:
                paradas = [(0, yaw)]
        elif tecla == K_w:     # Cara de detrás, pasando por la de encima
            if nivel == 0:
                paradas = [(1, yaw), (1, yaw + 180.0), (0, yaw + 180.0)]
            elif nivel == 1:
                paradas = [(1, yaw + 180.0), (0, yaw + 180.0), (-1, yaw + 180.0)]
            else:
                paradas = [(0, yaw), (1, yaw)]
        else:
            return

        for parada_nivel, parada_yaw in paradas:
            self._encolar_objetivo(pitch=self.PITCH_NIVEL[parada_nivel], yaw=parada_yaw)
        # La última parada es la cara que queda delante.
        self.cara_principal = paradas[-1]
        print(f"Cara principal: {self.nombre_cara(self.cara_principal)}")

    def actualizar(self, dt):
        """Acerca la cámara al objetivo del segmento activo (se llama en cada fotograma)."""
        # Cada segmento arranca desde donde esté la cámara en ese momento, que puede
        # haberse movido con el ratón o con las flechas.
        if self.activo is None and self.segmentos:
            seg = self.segmentos.popleft()
            self.activo = {
                "inicio": (float(self.camara.pitch), float(self.camara.yaw), float(self.camara.roll)),
                "objetivo": seg["objetivo"],
                "duracion": max(0.001, seg["duracion"]),  # para no dividir entre 0
                "tiempo": 0.0,
            }

        if self.activo is None:
            return

        a = self.activo
        a["tiempo"] += dt
        t = min(1.0, a["tiempo"] / a["duracion"])
        # Suavizado smoothstep para evitar cambios bruscos de velocidad.
        # Con t² (3 - 2t) la cámara arranca y frena despacio.
        t = t * t * (3.0 - 2.0 * t)
        inicio, objetivo = a["inicio"], a["objetivo"]

        # yaw y roll van por el camino corto; el pitch no lo necesita (nunca pasa de ±90).
        pitch = inicio[0] + (objetivo[0] - inicio[0]) * t
        yaw = inicio[1] + self._delta_angular(inicio[1], objetivo[1]) * t
        roll = inicio[2] + self._delta_angular(inicio[2], objetivo[2]) * t

        # ±89 porque a 90 la vista es paralela al vector "arriba" (0, 1, 0) de
        # gluLookAt y la imagen se queda sin orientación.
        self.camara.pitch = max(-89.0, min(89.0, pitch))
        self.camara.yaw = yaw
        self.camara.roll = roll

        # Al acabar se copia el objetivo exacto. El yaw puede cambiar 360°, pero la
        # cámara sigue en el mismo sitio.
        if a["tiempo"] >= a["duracion"]:
            self.camara.pitch = max(-89.0, min(89.0, objetivo[0]))
            self.camara.yaw = objetivo[1]
            self.camara.roll = objetivo[2]
            self.activo = None


def inicializar_escena():
    """Crea la ventana con OpenGL y deja puesto lo que no cambia entre fotogramas."""
    pygame.init()
    # Se pide un búfer de profundidad de 24 bits. Si no se pide, en Windows
    # suele salir de 16 y no distingue la pegatina del plástico que tiene
    # debajo (están a 0.002 de distancia), así que el plástico la tapa.
    # Tiene que ir antes de set_mode, que es cuando se crea el contexto.
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
    pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("Simulador Rubik 3x3x3 — Computación Gráfica")
    glViewport(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
    glClearColor(0.055, 0.065, 0.085, 1.0)
    glEnable(GL_DEPTH_TEST)
    glShadeModel(GL_SMOOTH)
    # La luz necesita normales de longitud 1; GL_NORMALIZE las normaliza otra vez
    # después de transformarlas.
    glEnable(GL_NORMALIZE)
    # No se pintan las caras de espaldas a la cámara. Funciona porque en
    # cubo_rubik.py todas van en sentido antihorario vistas desde fuera.
    glEnable(GL_CULL_FACE)
    glCullFace(GL_BACK)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(FOV, SCREEN_WIDTH / SCREEN_HEIGHT, NEAR_PLANE, FAR_PLANE)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    configurar_luces()
    return pygame.display.get_surface()


def renderizar(camara, cubo, modo_luces):
    """Pinta un fotograma: cámara, luces, ejes y cubo, en ese orden."""
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    # Se mantiene el orden del framework S09: roll y después gluLookAt.
    # Al ir antes, el roll gira la imagen entera alrededor del eje de la vista.
    glRotatef(camara.roll, 0.0, 0.0, 1.0)
    cam_x, cam_y, cam_z = camara.obtener_posicion()
    gluLookAt(cam_x, cam_y, cam_z, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)

    # Las luces van después de la cámara: OpenGL transforma su posición con la
    # matriz actual, así que se quedan quietas en la escena aunque movamos la cámara.
    # Se usan las posiciones y colores de CONFIG_LUCES para el modo elegido.
    posicionar_luces(CONFIG_LUCES[modo_luces])

    # Ejes sin iluminación; no alteran el sombreado de los cubitos.
    # X en rojo, Y en verde y Z en azul, de -4 a 4.
    glDisable(GL_LIGHTING)
    glDisable(GL_CULL_FACE)
    glLineWidth(1.0)
    glBegin(GL_LINES)
    glColor3f(0.85, 0.2, 0.2)
    glVertex3f(-4, 0, 0); glVertex3f(4, 0, 0)
    glColor3f(0.2, 0.85, 0.2)
    glVertex3f(0, -4, 0); glVertex3f(0, 4, 0)
    glColor3f(0.2, 0.45, 0.95)
    glVertex3f(0, 0, -4); glVertex3f(0, 0, 4)
    glEnd()
    glEnable(GL_CULL_FACE)
    glEnable(GL_LIGHTING)

    cubo.dibujar()
    glDisable(GL_LIGHTING)


def mostrar_ayuda():
    print("""
CONTROLES DEL SIMULADOR
  Ratón izquierdo + arrastrar : orbitar cámara; al soltar se pone de frente
                                a la cara más cercana (cara principal)
  Rueda del ratón              : zoom
  A                            : cara a la derecha de la cara principal
  D                            : cara a la izquierda de la cara principal
  S                            : cara encima de la cara principal
  W                            : cara detrás de la principal, pasando por encima
  U / J / M                    : girar la fila de arriba / del medio / de abajo
                                 (vistas desde la cara principal, hacia la izquierda)
  I / O / P                    : girar la columna izquierda / del medio / derecha
                                 (vistas desde la cara principal, hacia arriba)
  Shift + U/J/M/I/O/P          : el mismo giro en sentido contrario
  Espacio                      : mezclar (20 giros aleatorios)
  Retroceso                    : resolver invirtiendo el historial
  1 / 2                      : cambiar configuración de luces
  3                           : mostrar si el cubo está resuelto
  Q / E                        : zoom alejar / acercar
  Flechas                      : orbitar la cámara manualmente
  Esc                          : salir

Los giros del cubo se ejecutan en una cola y nunca se interrumpen a mitad.
""")


def main():
    """Bucle principal del simulador.

    Cada vuelta es un fotograma: primero los eventos (ratón y teclas), luego el
    movimiento continuo de flechas y Q/E, después las animaciones de cámara y
    cubo y, al final, el dibujo.
    """
    inicializar_escena()
    reloj = pygame.time.Clock()
    # Algo por encima y hacia la derecha, para que se vean F, R y U a la vez.
    camara = Camara(pitch=22.0, yaw=28.0, radio=9.5)
    camara.actualizar_camara()
    # El cubo se crea antes que el animador, que lo usa para saber el color
    # del centro de la cara principal.
    cubo = CuboRubik()
    animador_camara = AnimadorCamara(camara, cubo)
    modo_luces = 1
    ejecutando = True
    mostrar_ayuda()

    while ejecutando:
        # dt en segundos, con tope de 0.05 para que un fotograma lento no haga que
        # un giro se salte la animación.
        dt = min(reloj.tick(FPS) / 1000.0, 0.05)

        for evento in pygame.event.get():
            if evento.type == QUIT:
                ejecutando = False
            # El ratón lo lleva usuario.py del framework (órbita y zoom).
            elif evento.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                  pygame.MOUSEMOTION, pygame.MOUSEWHEEL):
                # Solo el botón izquierdo: la rueda también llega como botones
                # 4 y 5 y no debe encajar la cámara.
                izquierdo = getattr(evento, "button", None) == BOTON_IZQUIERDO_RATON
                # Al pulsar se paran las vistas pendientes, para que el arrastre
                # mueva la cámara sin que el animador la devuelva a su sitio.
                if evento.type == pygame.MOUSEBUTTONDOWN and izquierdo:
                    animador_camara.cancelar()
                procesar_eventos_raton(evento, camara)
                # Al soltar, la cámara se coloca de frente a la cara más cercana,
                # que pasa a ser la cara principal para A/D/S/W.
                if evento.type == pygame.MOUSEBUTTONUP and izquierdo:
                    animador_camara.encajar_en_cara_cercana()
            elif evento.type == KEYDOWN:
                if evento.key == K_ESCAPE:
                    ejecutando = False
                elif evento.key in (K_a, K_d, K_s, K_w):
                    animador_camara.ordenar_vista(evento.key)
                elif evento.key == K_SPACE:
                    cubo.mezclar(20)
                elif evento.key == K_BACKSPACE:
                    cubo.resolver_historial()
                elif evento.key == K_1:
                    modo_luces = 1
                    print("Iluminación 1: luz principal + relleno suave.")
                elif evento.key == K_2:
                    modo_luces = 2
                    print("Iluminación 2: luz lateral más contrastada.")
                elif evento.key == K_3:
                    print("Cubo resuelto." if cubo.esta_resuelto() else "El cubo todavía está mezclado.")
                # Con Shift pulsado, evento.mod & KMOD_SHIFT no es 0 y el giro va al revés.
                # U/J/M/I/O/P se pasan con los ejes de la cara principal, para que
                # "la fila de arriba" sea la de arriba tal como se ve en pantalla.
                elif evento.key in TECLAS_GIRO:
                    derecha, arriba, _ = animador_camara.ejes_pantalla(
                        animador_camara.cara_principal)
                    cubo.solicitar_giro(evento.key, derecha, arriba,
                                        inverso=bool(evento.mod & KMOD_SHIFT))

        # Movimiento manual continuo de cámara; independiente de las capas del cubo.
        # Va con key.get_pressed() porque estas teclas actúan mientras se mantienen
        # pulsadas. consultar_estado_teclado() de usuario.py no se usa: allí A, D, E
        # y R hacen otras cosas.
        keys = pygame.key.get_pressed()
        vel = 95.0 * dt * INVERTIR_CONTROLES  # 95 grados por segundo
        if keys[K_LEFT]:
            camara.ajustar_yaw(-vel)
        if keys[K_RIGHT]:
            camara.ajustar_yaw(vel)
        if keys[K_UP]:
            camara.ajustar_pitch(vel)
        if keys[K_DOWN]:
            camara.ajustar_pitch(-vel)
        # Q aleja y E acerca, a 5 unidades por segundo.
        if keys[K_q]:
            camara.ajustar_radio(5.0 * dt, RADIO_MIN, RADIO_MAX)
        if keys[K_e]:
            camara.ajustar_radio(-5.0 * dt, RADIO_MIN, RADIO_MAX)

        animador_camara.actualizar(dt)
        # El ratón, las teclas y el animador solo cambian los ángulos y el radio; la
        # posición de la cámara se recalcula aquí a partir de ellos.
        camara.actualizar_camara()
        cubo.actualizar(dt)
        renderizar(camara, cubo, modo_luces)
        pygame.display.flip()  # doble buffer: enseña lo que se acaba de pintar

    pygame.quit()


if __name__ == "__main__":
    main()
