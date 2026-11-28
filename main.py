# main.py
"""Simulador interactivo de cubo de Rubik 3x3x3 con Pygame y OpenGL.

Framework basado en S09 (Camara, usuario, configuracion, utilidades),
<<<<<<< HEAD
iluminación fija de OpenGL inspirada en S10 y giros articulados por capa
adaptados del concepto de pivote de S12.
=======
iluminación fija de OpenGL inspirada en S10, VBOs de S11 y jerarquía
explícita de articulaciones padre-hijo con cinemática directa de S12.
>>>>>>> features/creacionPropiaArticulaciones
"""
from collections import deque
import pygame
from pygame.locals import DOUBLEBUF, OPENGL, QUIT, KEYDOWN, K_ESCAPE, K_1, K_2, K_3
from pygame.locals import K_w, K_a, K_s, K_d, K_u, K_n, K_l, K_r, K_f, K_b
from pygame.locals import K_UP, K_DOWN, K_LEFT, K_RIGHT, K_q, K_e, K_BACKSPACE, K_SPACE, K_F1, K_F2, K_F3
from pygame.locals import KMOD_SHIFT
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective, gluLookAt

from camara import Camara
from configuracion import (
    SCREEN_WIDTH, SCREEN_HEIGHT, FOV, NEAR_PLANE, FAR_PLANE, FPS,
    RADIO_MIN, RADIO_MAX, INVERTIR_CONTROLES
)
from usuario import procesar_eventos_raton
from cubo_rubik import CuboRubik
from luces import configurar_luces, posicionar_luces


class AnimadorCamara:
    """Secuencia de transiciones suaves para la cámara orbital.

    Las órdenes de cámara son independientes de la cola de giros del Rubik.
    La transición de roll se encola antes que la transición de vista.
    """
    DURACION = 0.32  # segundos por segmento

    def __init__(self, camara):
        self.camara = camara
        self.segmentos = deque()
        self.activo = None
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

    def ordenar_vista(self, tecla, roll_objetivo):
        # Primero se aplica el roll seleccionado con 1, 2 o 3.
        self._encolar_objetivo(roll=roll_objetivo)

        if tecla == K_a:       # Vista de la cara derecha
            self._encolar_objetivo(pitch=0.0, yaw=90.0)
        elif tecla == K_d:     # Vista de la cara izquierda
            self._encolar_objetivo(pitch=0.0, yaw=-90.0)
        elif tecla == K_s:     # Vista superior; 85° evita singularidad en gluLookAt
            self._encolar_objetivo(pitch=85.0)
        elif tecla == K_w:     # Vista trasera pasando por arriba
            self._encolar_objetivo(pitch=85.0)
            self._encolar_objetivo(yaw=180.0)
            self._encolar_objetivo(pitch=0.0)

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
    posicionar_luces(modo_luces)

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
  Ratón izquierdo + arrastrar : orbitar cámara
  Rueda del ratón              : zoom
  1 + A/D/S/W                  : roll -90° y vista solicitada
  2 + A/D/S/W                  : roll 0° y vista solicitada
  3 + A/D/S/W                  : roll +90° y vista solicitada
  A                            : mostrar cara derecha
  D                            : mostrar cara izquierda
  S                            : mostrar cara superior
  W                            : mostrar cara trasera pasando por arriba
  U / N / L / R / F / B        : girar una capa del cubo (N es la cara inferior)
  Shift + U/N/L/R/F/B          : giro inverso de esa capa
  Espacio                      : mezclar (20 giros aleatorios)
  Retroceso                    : resolver invirtiendo el historial
  F1 / F2                      : cambiar configuración de luces
  F3                           : mostrar si el cubo está resuelto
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
    animador_camara = AnimadorCamara(camara)
    cubo = CuboRubik()
    modo_luces = 1
    # 1, 2 y 3 solo eligen el roll de la siguiente vista con A/D/S/W.
    teclas_numero = {K_1: -90.0, K_2: 0.0, K_3: 90.0}
    roll_seleccionado = 0.0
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
                procesar_eventos_raton(evento, camara)
            elif evento.type == KEYDOWN:
                if evento.key == K_ESCAPE:
                    ejecutando = False
                elif evento.key in teclas_numero:
                    roll_seleccionado = teclas_numero[evento.key]
                elif evento.key in (K_a, K_d, K_s, K_w):
                    animador_camara.ordenar_vista(evento.key, roll_seleccionado)
                elif evento.key == K_SPACE:
                    cubo.mezclar(20)
                elif evento.key == K_BACKSPACE:
                    cubo.resolver_historial()
                elif evento.key == K_F1:
                    modo_luces = 1
                    print("Iluminación 1: luz principal + relleno suave.")
                elif evento.key == K_F2:
                    modo_luces = 2
                    print("Iluminación 2: luz lateral más contrastada.")
                elif evento.key == K_F3:
                    print("Cubo resuelto." if cubo.esta_resuelto() else "El cubo todavía está mezclado.")
                # Con Shift pulsado, evento.mod & KMOD_SHIFT no es 0 y el giro va al revés.
                elif evento.key in (K_u, K_n, K_l, K_r, K_f, K_b):
                    cubo.solicitar_giro(evento.key, inverso=bool(evento.mod & KMOD_SHIFT))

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
