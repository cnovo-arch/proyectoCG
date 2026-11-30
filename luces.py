# luces.py
"""Dos fuentes de iluminación fija OpenGL con componentes Phong.

Se basa en el patrón de configurar luces y materiales utilizado en S10.
La posición se especifica después de configurar la cámara para que las luces
actúen como iluminación de estudio alrededor del cubo.
"""
from OpenGL.GL import *


def configurar_luces():
    """Se llama una vez al arrancar, desde inicializar_escena() en main.py."""
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_LIGHT1)
    # Con GL_COLOR_MATERIAL el color de cada vértice (el del VBO del cubito) hace
    # de color ambiente y difuso del material, así no hay que llamar a glMaterial
    # para cada pegatina.
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    # Luz ambiente de toda la escena. Llega igual a todas las caras, mire donde
    # mire la normal; por eso es la que deja ver el color de una cara a la que
    # no le da ninguna de las dos luces (la roja vista de frente, la amarilla
    # desde abajo). Con 0.12 esas caras salían casi negras.
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.30, 0.30, 0.32, 1.0))
    # LIGHT0 es la luz principal, blanca y algo cálida. LIGHT1 es un relleno
    # azulado, más flojo, que ilumina desde el otro lado. Los difusos de aquí no
    # llegan a verse: posicionar_luces() los cambia en cada fotograma según el modo.
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.10, 0.10, 0.10, 1.0))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.92, 0.90, 0.86, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.90, 0.90, 0.90, 1.0))

    glLightfv(GL_LIGHT1, GL_AMBIENT, (0.035, 0.04, 0.06, 1.0))
    glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.36, 0.48, 0.72, 1.0))
    glLightfv(GL_LIGHT1, GL_SPECULAR, (0.45, 0.52, 0.72, 1.0))

    # Brillo del material (la parte especular de Phong). Cuanto más alto es
    # GL_SHININESS, más pequeño y concentrado sale el reflejo.
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.65, 0.65, 0.65, 1.0))
    glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 28.0)


def posicionar_luces(config):
    """Coloca las dos luces con la posición y el color difuso de `config`.

    config es uno de los modos de CONFIG_LUCES (main.py): un diccionario con
    "principal" y "relleno", cada uno con "posicion" y "difuso". Tiene que ir
    después de gluLookAt (está en renderizar(), main.py) para que las luces
    queden fijas en la escena, y así cambiarlas en cada fotograma no afecta
    a la cámara.
    """
    glLightfv(GL_LIGHT0, GL_POSITION, config["principal"]["posicion"])
    glLightfv(GL_LIGHT0, GL_DIFFUSE, config["principal"]["difuso"])
    glLightfv(GL_LIGHT1, GL_POSITION, config["relleno"]["posicion"])
    glLightfv(GL_LIGHT1, GL_DIFFUSE, config["relleno"]["difuso"])
