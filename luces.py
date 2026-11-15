# luces.py
"""Dos fuentes de iluminación fija OpenGL con componentes Phong.

Se basa en el patrón de configurar luces y materiales utilizado en S10.
La posición se especifica después de configurar la cámara para que las luces
actúen como iluminación de estudio alrededor del cubo.
"""
from OpenGL.GL import *


def configurar_luces():
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_LIGHT1)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.12, 0.12, 0.14, 1.0))
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.10, 0.10, 0.10, 1.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.92, 0.90, 0.86, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.90, 0.90, 0.90, 1.0))

    glLightfv(GL_LIGHT1, GL_AMBIENT, (0.035, 0.04, 0.06, 1.0))
    glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.36, 0.48, 0.72, 1.0))
    glLightfv(GL_LIGHT1, GL_SPECULAR, (0.45, 0.52, 0.72, 1.0))

    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.65, 0.65, 0.65, 1.0))
    glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 28.0)


def posicionar_luces(modo=1):
    """Actualiza las posiciones y el balance de las luces en cada fotograma."""
    glLightfv(GL_LIGHT0, GL_POSITION, (-4.5, 6.0, 6.0, 1.0))
    glLightfv(GL_LIGHT1, GL_POSITION, (5.0, 2.0, -4.0, 1.0))
    if modo == 1:
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.95, 0.92, 0.86, 1.0))
        glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.32, 0.42, 0.62, 1.0))
    else:
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.78, 0.82, 0.92, 1.0))
        glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.65, 0.30, 0.18, 1.0))
