# generar_texturas.py
"""Crea las imágenes .png de las texturas del cubo en la carpeta texturas/.

No hace falta ejecutarlo para usar el simulador: los .png ya van con el
proyecto. Sirve para volver a crearlos si se borran o si se quiere cambiar
el aspecto (tamaño, bisel, grano...). Se ejecuta con:

    python generar_texturas.py

Hay una imagen por color de pegatina (el color va dentro de la imagen) y otra
para el plástico negro del cubito. cubo_rubik.py las carga con pygame.
"""
import os
import numpy as np
import pygame

from cubo_rubik import (BLANCO, AMARILLO, VERDE, AZUL, ROJO, NARANJA, NEGRO,
                        ARCHIVOS_TEXTURA, CARPETA_TEXTURAS)

TAM = 128  # píxeles de lado de cada imagen (potencia de 2)


def _rejilla():
    """Coordenadas u, v de cada píxel, de -1 a 1.

    Se toma el centro del píxel (el + 0.5) para que la imagen sea simétrica.
    u cambia a lo largo de las columnas y v a lo largo de las filas.
    """
    c = (np.arange(TAM) + 0.5) / TAM * 2.0 - 1.0
    return np.meshgrid(c, c)


def _smoothstep(borde0, borde1, x):
    """Rampa suave de 0 a 1 entre borde0 y borde1 (la misma curva que la cámara)."""
    t = np.clip((x - borde0) / (borde1 - borde0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def imagen_pegatina(color, rng):
    """Imagen de una pegatina: el color, con esquinas redondeadas y relieve.

    Devuelve un array (TAM, TAM, 3) con valores de 0 a 1. Lleva tres detalles
    para que no parezca un color plano:
    - el borde se oscurece, como si la pegatina tuviera un poco de bisel;
    - un degradado en diagonal, como un brillo suave;
    - un ruido muy flojo, que da algo de grano a la pegatina.
    Fuera de las esquinas redondeadas se pinta el plástico negro.
    """
    u, v = _rejilla()
    # Distancia con signo a un cuadrado de esquinas redondeadas (radio 0.28):
    # negativa dentro, cero justo en el borde y positiva fuera. qx y qy miden
    # cuánto se pasa el píxel del cuadrado interior donde empieza el redondeo.
    radio = 0.28
    qx = np.abs(u) - (1.0 - radio)
    qy = np.abs(v) - (1.0 - radio)
    distancia = (np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
                 + np.minimum(np.maximum(qx, qy), 0.0) - radio)

    # Bisel: 0.72 en el borde y 1.0 a partir de 0.2 hacia dentro.
    bisel = 0.72 + 0.28 * _smoothstep(0.0, 0.2, -distancia)
    # Brillo en diagonal: un 4 % más claro en una esquina y más oscuro en la otra.
    brillo = 1.0 + 0.08 * (v - u) * 0.5
    # Grano: variación aleatoria de un ±2.5 % píxel a píxel.
    grano = 1.0 + rng.normal(0.0, 0.025, u.shape)

    factor = bisel * brillo * grano
    imagen = np.empty(u.shape + (3,), dtype=float)
    for canal in range(3):
        imagen[..., canal] = color[canal] * factor
    # Las esquinas que quedan fuera del redondeo son plástico, como el cuerpo.
    imagen[distancia > 0.0] = NEGRO
    return np.clip(imagen, 0.0, 1.0)


def imagen_plastico(rng):
    """Imagen del plástico: negro con grano y el borde un poco más claro.

    El borde claro marca las aristas del cubito, que si no se confunden con
    la ranura de al lado.
    """
    u, v = _rejilla()
    # 0 en el centro y 1 en el borde de la imagen.
    borde = _smoothstep(0.80, 1.0, np.maximum(np.abs(u), np.abs(v)))
    grano = rng.normal(0.0, 0.012, u.shape)
    imagen = np.empty(u.shape + (3,), dtype=float)
    for canal in range(3):
        imagen[..., canal] = NEGRO[canal] + 0.06 * borde + grano
    return np.clip(imagen, 0.0, 1.0)


def guardar_png(imagen, ruta):
    """Guarda un array (filas, columnas, 3) de 0 a 1 como .png con pygame."""
    datos = (imagen * 255.0).round().astype(np.uint8)
    # pygame.surfarray trabaja con (columnas, filas), por eso el swapaxes.
    superficie = pygame.surfarray.make_surface(datos.swapaxes(0, 1).copy())
    pygame.image.save(superficie, ruta)


def main():
    os.makedirs(CARPETA_TEXTURAS, exist_ok=True)
    # Semilla fija: el grano sale igual cada vez que se generan.
    rng = np.random.default_rng(7)
    for color, nombre in ARCHIVOS_TEXTURA.items():
        if color == NEGRO:
            imagen = imagen_plastico(rng)
        else:
            imagen = imagen_pegatina(color, rng)
        ruta = os.path.join(CARPETA_TEXTURAS, nombre)
        guardar_png(imagen, ruta)
        print(f"Creada {ruta}")


if __name__ == "__main__":
    main()
