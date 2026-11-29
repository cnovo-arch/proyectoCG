# Simulador interactivo de Rubik 3×3×3

<<<<<<< HEAD
Proyecto en Python con Pygame y OpenGL, adaptado al framework de las sesiones S09, S10, S11 (VBOs) y S12.
=======
Proyecto en Python con Pygame y OpenGL, adaptado al framework de las sesiones S09, S10, S11 (VBOs) y S12 (esqueleto jerárquico y cinemática directa).
>>>>>>> features/creacionPropiaArticulaciones

## Requisitos

- Python 3.10 o posterior
- Pygame
- PyOpenGL
- NumPy
- Un entorno con soporte OpenGL (Windows, Linux o macOS compatible)

## Instalación

Abre una terminal en la carpeta del proyecto y ejecuta:

```bash
python -m venv .venv
```

En Windows:

```powershell
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

En Linux/macOS:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Si el ordenador tiene varias versiones de Python en Windows, también puedes usar `py -m pip install -r requirements.txt` y `py main.py`.

## Controles

### Cámara

- Ratón izquierdo + arrastrar: orbitar la cámara. Al soltar el botón, la cámara se coloca de frente a la cara más cercana, que pasa a ser la **cara principal** (sale por consola).
- Rueda del ratón: zoom.
- Flechas: orbitar manualmente.
- `Q` / `E`: zoom.
- `A`: mostrar la cara que queda a la derecha de la cara principal.
- `D`: mostrar la cara que queda a la izquierda de la cara principal.
- `S`: mostrar la cara que queda encima de la cara principal.
- `W`: mostrar la cara de detrás de la principal, pasando por encima.

`A`, `D`, `S` y `W` se toman siempre desde la cara principal, y la cara a la que se llega pasa a ser la nueva cara principal. Las direcciones son las que se ven en pantalla.

Los cambios de cámara se interpolan; no se cambia la vista de golpe. La cámara puede moverse mientras se anima una capa del Rubik.

### Cubo

Las teclas de giro se toman desde la **cara principal**: la fila de arriba es la que se ve arriba en pantalla, la columna de la derecha la que se ve a la derecha, etc.

- `U`: girar la fila horizontal de arriba.
- `J`: girar la fila horizontal del medio.
- `M`: girar la fila horizontal de abajo.
- `I`: girar la columna vertical de la izquierda.
- `O`: girar la columna vertical del medio.
- `P`: girar la columna vertical de la derecha.
- `Shift` + una de esas teclas: el mismo giro en sentido contrario.

Sin `Shift`, las filas se mueven hacia la izquierda y las columnas hacia arriba. Con `J` y `O` también se mueven los centros, así que el color de cada cara puede cambiar; la consola indica el color del centro de la cara principal.
- `Espacio`: encolar una mezcla de 20 movimientos.
- `Retroceso`: resolver invirtiendo el historial de movimientos.
- `F1` / `F2` (o `1` / `2`): alternar dos configuraciones de iluminación.
- `F3` (o `3`): comprobar si las seis caras están uniformes.
- `Esc`: salir.

Los movimientos de las capas se procesan mediante una cola FIFO. Cada giro termina exactamente a 90°, actualiza la posición entera de los cubitos y la orientación de sus pegatinas, y solo entonces comienza el siguiente movimiento.

## Archivos

- `main.py`: ventana, bucle principal, eventos y animación de cámara.
<<<<<<< HEAD
- `cubo_rubik.py`: 27 cubitos, VBOs de geometría/color/normal, giros, cola, mezcla, comprobación de estado y resolución por historial.
=======
- `cubo_rubik.py`: 27 cubitos, VBOs de geometría/color/normal, giros articulados, cola, mezcla, comprobación de estado y resolución por historial.\n- `articulaciones.py`: clase `Articulacion` y cálculo recursivo de matrices locales `L` y globales `W` siguiendo el framework S12.
>>>>>>> features/creacionPropiaArticulaciones
- `luces.py`: dos fuentes de luz y materiales especulares estilo Phong.
- `generar_texturas.py` y `texturas/`: imágenes `.png` de las pegatinas y del plástico, y el script que las crea.
- `camara.py`, `configuracion.py`, `usuario.py`, `utilidades.py`: módulos del framework de S09 adaptados/copias de trabajo.

## Renderizado optimizado con VBOs (sesión 11)

- El proyecto usa **VBOs de OpenGL sin shaders GLSL**. La geometría de cada cubito se prepara una vez y se envía a la GPU como un bloque de datos intercalados: posición, normal y color.
- Cada cubito se dibuja con `glDrawArrays` y arrays de vértices, normales y colores, en lugar de ejecutar muchos `glBegin/glEnd` para cada cara en cada fotograma.
- Los VBOs se crean al iniciar el cubo, cuando el contexto OpenGL ya está activo. Durante la animación de un giro se reutilizan; al confirmar un movimiento, solo se actualiza el VBO de los cubitos afectados porque cambian la orientación de sus pegatinas.
- No se utilizan los modelos `.obj`, texturas ni los archivos GLSL del ejemplo de la sesión 11: se mantiene la geometría propia del Rubik y el pipeline fijo de OpenGL que ya empleaba el proyecto.
- La optimización reduce el trabajo de envío de geometría desde Python, pero el rendimiento final depende también del controlador y del equipo.

## Notas técnicas

- Las piezas se modelan con quads OpenGL y normales por cara; no se importa un modelo externo.
<<<<<<< HEAD
- Las capas se animan con una rotación temporal alrededor del origen del cubo (pivote común de la capa), equivalente al principio de articulación/pivote de S12.
=======
- Las capas se animan mediante una articulación temporal explícita en la jerarquía padre-hijo de S12; su origen es el pivote común de la capa.
>>>>>>> features/creacionPropiaArticulaciones
- Al confirmar el giro, las posiciones y las normales de las pegatinas se rotan con permutaciones exactas de coordenadas enteras; así no se acumulan errores de coma flotante en el estado lógico.
- La iluminación usa el pipeline fijo de OpenGL, con componentes ambientales, difusas y especulares, inspirado en los ejemplos S10. No es un shader GLSL personalizado.
- La resolución por historial funciona cuando el estado se ha alcanzado desde el estado resuelto mediante los movimientos registrados por el programa. No pretende resolver estados arbitrarios introducidos externamente.
- El programa aún debe probarse en el ordenador de entrega con el contexto OpenGL del sistema y las dependencias instaladas.

## Texturas

Cada cubito se dibuja con texturas cargadas desde ficheros `.png` de la carpeta `texturas/`: una por color de pegatina (`blanco.png`, `amarillo.png`, `verde.png`, `azul.png`, `rojo.png`, `naranja.png`) y `plastico.png` para el cuerpo negro. Se cargan con `pygame.image.load` y se combinan con la iluminación (`GL_MODULATE`).

Las imágenes ya van con el proyecto. Si se borran o se quiere cambiar su aspecto, se vuelven a crear con:

```bash
python generar_texturas.py
```
