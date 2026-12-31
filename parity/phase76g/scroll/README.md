# 7.6G · Desplazamiento y grupos en P05

Al dividir el editor y saltar a la línea 150, Qt desplazaba el segundo
grupo tres píxeles de más hacia abajo. En la captura de 1280 × 800, los
píxeles claros de «texto» en esa línea ocupaban las filas 436 a 445.
En la [referencia](../../linux/ref1/P05/jump.png) y en el nuevo editor
ocupan las filas 433 a 442. Se midió el canal rojo mayor que 110 en
x = 765…820, y = 430…447. El borde izquierdo de esa muestra aún difiere
en un píxel. Esta comprobación local complementa la comparación de las
imágenes completas sin desplazar ni ocultar regiones.

[VerticalGrid](../../../qt/vertical_grid.h) convierte la posición de la
barra a fila y recorte superior. Se conserva esa posición por pestaña y
al cancelar Ctrl+G. La rueda avanza por líneas y la barra admite píxeles.
Si la altura supera el rango de enteros de Qt, la barra usa filas enteras.
En un archivo que no cabe en la vista se puede subir la última línea hasta
el borde superior. Un clic debajo del texto lleva al fin del documento.
En un primer ensayo la barra aparecía incluso en las dos líneas de
`b.txt`. Ahora permanece oculta cuando todo el texto cabe.

El divisor conserva el área de arrastre de Qt con un ancho visual cero.
Los márgenes exteriores y el ancho de la columna de números mantienen el
inicio del texto en el primer grupo y corrigen el segundo. Se ajustaron
también las medidas de las pestañas, sus etiquetas y el icono de texto.

## Comparación con VS Code 1.151.1

Porcentaje de píxeles distintos respecto a la primera referencia de cada
perfil. El [control](../status/README.md) se reprodujo en la base
`2a3743e`. Los metadatos de [X11](x11/meta.json) y [Wayland](wayland/meta.json)
indican esa base y el SHA-256 del ejecutable con los cambios del ensayo.

| Región y acción | Xvfb antes → ahora | Sway anidado antes → ahora |
|---|---:|---:|
| Editor al dividir | 11,524 → 9,719 | 12,724 → 10,960 |
| Editor al saltar | [13,690 → 10,215](x11/jump.png) | [14,856 → 11,456](wayland/jump.png) |
| Editor tras escribir desde el otro grupo | 13,481 → 10,142 | 13,481 → 10,142 |
| Editor tras deshacer | 11,395 → 9,571 | 11,395 → 9,571 |
| Mediana de pestañas | [7,080 → 6,770](x11/regions.csv) | [7,070 → 6,778](wayland/regions.csv) |
| Mediana de la ventana | [10,769 → 10,745](x11/results.csv) | [11,715 → 11,687](wayland/results.csv) |

La región de pestañas mejoró en los 46 pasos por perfil. En la ventana
completa mejoraron 42 en X11 y 41 en Wayland. El mayor aumento fue en
P01 al arrancar, 0,00263 y 0,01231 puntos porcentuales, respectivamente.
En P05 la variación máxima entre las tres referencias al saltar fue
0,334 % en [X11](x11/diff-jump.png) y 0,329 % en [Wayland](wayland/diff-jump.png).
Persisten diferencias en la rasterización de texto, la barra y el minimapa
previsto para la fase 9. Los seis casos siguen parciales.

La [medición con rueda sobre texto Unicode](RUEDA.md) compara los dos
ejecutables instalados y comprueba los destinos y el regreso al origen.
El [ensayo con la barra](track/README.md) contrasta el salto directo,
el arrastre hacia arriba y abajo y el regreso a la primera línea.

## Pruebas y reproducción

Las señales de los 46 pasos coincidieron con las tres referencias de cada
sesión. Se conservan las trazas de [X11](x11/trace.json) y
[Wayland](wayland/trace.json) para P05. En Xvfb también coincidieron las
[18 observaciones de Ctrl+G](states.json) con las [tres referencias](../jump/README.md).
El foco de ventana y los hashes de archivos se verifican en los recorridos.
Las pruebas Qt comprueban el cursor, la selección, el recorte al volver a
una pestaña y el límite entre filas que usa el lector de pantalla.

Pasaron 170 pruebas Rust incluidas las de integración, 138 Python y 15 de
CTest con Qt 6.8.2. Se repitieron diez pruebas Qt por sesión y la geometría
a cuatro escalas en [Xvfb](x11/scale.json) y [Weston anidado](wayland/scale.json).
La compilación cruzada MinGW incluyó Qt y CXX. En [Wine](wine.json) se
ejecutaron 29 pruebas del puente, 14 de Qt y tres recuperaciones. Rust se
comprobó para Windows MSVC y ambos macOS sin el puente. Continúa el aviso
de compatibilidad futura de `block 0.1.6` en macOS. Siguen pendientes
Windows 11 y macOS nativos, sesiones físicas y rendimiento del candidato final.

Desde la raíz, usar el [entorno de paridad](../../README.md) y directorios nuevos.

```bash
set -e
for profile in x11 wayland; do
  out=target/scroll/$profile
  script=x11
  refs=parity/linux
  if [ "$profile" = wayland ]; then
    script=sway_flow
    refs=parity/phase76g/sway
  fi
  python3 parity/$script.py qt target/qt/vrs-qt "$out"
  for n in 1 2 3; do
    python3 parity/check_state.py "$out" "$refs/ref$n" --qt-input
  done
  python3 parity/regions.py "$out/regions.csv" "$out" "$refs"/ref{1,2,3}
  python3 parity/compare.py "$out/diff" "$out" "$refs"/ref{1,2,3}
done
```

## Alineación de los números de línea

En el control `ad2017f` la cifra final de las líneas 2 y 12 se desplazaba
unos 0,75 píxeles entre filas. El ancho de cada número se redondeaba al
entero más cercano antes de restarlo del extremo derecho. Con DejaVu Sans
Mono de 14 píxeles cada cifra ocupa 8,421875 píxeles lógicos en Qt 6.8.2.

El [editor](../../../qt/editor.cpp) conserva el avance fraccionario al
dibujar los números. Mantiene el origen del texto, las posiciones del
cursor y el cálculo de columnas al hacer clic. La primera versión del
ajuste permitía que las etiquetas de tres cifras invadieran el margen
izquierdo. En P05, al saltar a la línea 150, la diferencia de la región
del editor subió de 10,207 a 10,271 % en Xvfb y de 11,448 a 11,513 %
en Sway. La versión final respeta los 19 píxeles de sangría. La columna
reserva además 26 píxeles entre el final de los números y el texto.

### Medición en Linux x64

La [comprobación de P01/A](../../check_line_numbers.py) usa la captura
de 1280 × 800 al 100 %. Compara las unidades de las filas 2 a 9 con las
de las filas 12 a 19. Cada muestra mide 9 × 19 píxeles desde x = 389
e y = 90 + 19 × (fila − 1). Se excluye la primera línea por el color
de línea activa. Las ocho cifras deben ser distinguibles. Se cuenta
cada píxel que cambia en cualquier canal, sin tolerancia.

| Perfil o versión | Píxeles diferentes por par de dígitos |
|---|---|
| VS Code 1.151.1, tres referencias por perfil | 0, 0, 0, 0, 0, 0, 0, 0 |
| Qt anterior en Xvfb y Sway anidado | 46, 57, 50, 50, 63, 35, 68, 66 |
| Qt actual en Xvfb y Sway anidado | 0, 0, 0, 0, 0, 0, 0, 0 |

En el rectángulo del margen de P01/A, x = 360…419 e y = 109…749,
la diferencia frente a la primera referencia de cada perfil bajó de
2866 a 2758 píxeles. La suma de las diferencias absolutas de los tres
canales pasó de 126128 a 73966. Esta última medida recoge también la
intensidad de las diferencias de suavizado. Se conserva la comparación
de la pantalla completa.

Para comprobar las capturas de ambas sesiones desde la raíz, con las
rutas de salida de los recorridos Qt en las variables de entorno

```sh
python3 parity/check_line_numbers.py "$CAPTURAS_X11"
python3 parity/check_line_numbers.py "$CAPTURAS_WAYLAND"
python3 -m unittest discover -s parity -p test_line_numbers.py
```

### Resultados de P01 a P06

[Comparación por paso](numbers.csv) con la primera de las tres referencias
del mismo perfil. El SHA-256 del ejecutable Linux final fue
`4113dd6700d464883553fd03720cb4c78d74c2f7b948ed33e83fff601e15797c`.
Las 46 acciones por perfil se verificaron frente a las tres referencias.
Las seis trazas por sesión coincidieron con el control Qt. En Xvfb y en
Sway anidado con XWayland desactivado mejoraron 43 capturas de ventana y
tres quedaron iguales. La reducción mediana fue de 0,01162 puntos
porcentuales. El margen del segundo grupo en el salto a la línea 150
volvió a coincidir con el control Qt.

| Región del editor | Xvfb antes → ahora (%) | Sway antes → ahora (%) |
|---|---:|---:|
| P01 al abrir A | 4,896 → 4,868 | 6,147 → 6,120 |
| P01 con 820 píxeles de ancho | 17,787 → 17,691 | 17,787 → 17,691 |
| P05 al dividir | 9,714 → 9,658 | 10,956 → 10,900 |
| P05 al saltar | 10,207 → 10,179 | 11,448 → 11,420 |

Pasaron formato, Clippy, arquitectura, actionlint, 265 pruebas Rust
del workspace con rust-analyzer, una de laboratorio y 469 de Python.
En Linux pasaron 19 pruebas CTest con Qt 6.8.2 y 19 con el runtime
6.10.3. Se comprobaron entrada, edición y geometría en Xvfb y Weston
anidado con Qt 6.8.2. Para geometría se forzaron escalas 1, 1,25,
1,5 y 2. Se verificó la instalación cruzada con MinGW x64 y pasaron
ventana, entrada, navegación y edición en Wine. Cargo comprobó el núcleo
y el modelo de edición para macOS Intel y arm64 y Windows MSVC.
Faltan las comprobaciones nativas de este cambio en macOS y Windows,
y las sesiones en equipos físicos.
