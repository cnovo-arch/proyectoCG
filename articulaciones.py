# articulaciones.py
"""Jerarquía de articulaciones 3D siguiendo el framework de la sesión 12.

Cada articulación almacena:
- tipo y eje de giro (un grado de libertad para las articulaciones rotacionales);
- límites angulares;
- vector de desplazamiento r respecto a su padre;
- matriz local L y matriz global W;
- referencia al padre y lista de articulaciones hijas.

Las matrices usan vectores columna homogéneos. Al enviarlas a OpenGL se
transponen, como en el ejemplo BRAZO_FK de la sesión 12.
"""
import numpy as np


class Articulacion:
    """Nodo de un esqueleto jerárquico con una articulación rotacional."""

    def __init__(
        self,
        nombre,
        padre=None,
        angulo=0.0,
        angulo_min=-180.0,
        angulo_max=180.0,
        r=(0.0, 0.0, 0.0),
        eje="z",
        pieza=None,
    ):
        self.nombre = nombre
        self.padre = None
        self.hijos = []
        self.angulo = float(angulo)
        self.angulo_min = float(angulo_min)
        self.angulo_max = float(angulo_max)
        self.r = np.array([r[0], r[1], r[2]], dtype=float)
        self.eje = eje.lower()
        if self.eje not in ("x", "y", "z"):
            raise ValueError("El eje de una articulación debe ser x, y o z.")
        self.pieza = pieza
        self.L = np.identity(4, dtype=float)
        self.W = np.identity(4, dtype=float)
        if padre is not None:
            self.reparentar(padre)

    def reparentar(self, nuevo_padre):
        """Cambia la articulación padre manteniendo una única relación jerárquica."""
        if self.padre is nuevo_padre:
            return
        if self.padre is not None and self in self.padre.hijos:
            self.padre.hijos.remove(self)
        self.padre = nuevo_padre
        if nuevo_padre is not None and self not in nuevo_padre.hijos:
            nuevo_padre.hijos.append(self)

    def calcular_matriz_local(self):
        """Calcula L = T(r) · R(eje, ángulo), como en el framework S12."""
        a = np.radians(self.angulo)
        c, s = np.cos(a), np.sin(a)
        if self.eje == "x":
            rot = np.array([
                [1, 0, 0, 0],
                [0, c, -s, 0],
                [0, s, c, 0],
                [0, 0, 0, 1],
            ], dtype=float)
        elif self.eje == "y":
            rot = np.array([
                [c, 0, s, 0],
                [0, 1, 0, 0],
                [-s, 0, c, 0],
                [0, 0, 0, 1],
            ], dtype=float)
        else:
            rot = np.array([
                [c, -s, 0, 0],
                [s, c, 0, 0],
                [0, 0, 1, 0],
                [0, 0, 0, 1],
            ], dtype=float)

        tras = np.identity(4, dtype=float)
        tras[:3, 3] = self.r
        self.L = tras @ rot
        return self.L


def actualizar_matrices(articulacion, matriz_padre=None):
    """Actualiza recursivamente L y W desde la raíz (cinemática directa).

    W_hija = W_padre · L_hija. La raíz recibe la identidad como matriz padre.
    """
    articulacion.calcular_matriz_local()
    if matriz_padre is None:
        articulacion.W = articulacion.L.copy()
    else:
        articulacion.W = matriz_padre @ articulacion.L
    for hijo in articulacion.hijos:
        actualizar_matrices(hijo, articulacion.W)
