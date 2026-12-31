# 7.6G · Editar líneas largas con campos tabulados

En `d8ea634`, una tabulación después de las primeras 256 unidades UTF-16
obligaba a componer toda la línea. En una tabla con miles de columnas el
editor podía bloquearse cientos de milisegundos incluso al insertar en la
primera celda de una fila que ya había medido.

## Composición

[LineLayout](../../../qt/line_layout.cpp) busca puntos de corte desde
el final para poder reutilizar las medidas del sufijo al editar el inicio.
En texto plano de izquierda a derecha con más de 2048 unidades UTF-16
separa los tramos justo después de un tabulador. La parada deja el tramo
siguiente en un múltiplo de la distancia entre paradas. Qt puede calcular
sus avances desde cero, sin que se desplace la cuadrícula. Después del
último tabulador también se admiten los cortes anteriores entre palabras.

Los fragmentos tabulados se miden enteros y se guardan con su distancia
entre paradas en la misma caché acotada de la vista. Al cambiar esa
distancia se descartan los anchos anteriores. Los fragmentos que carecen
de tabuladores mantienen una clave independiente de la sangría.

El primer tramo conserva al menos 256 unidades y los siguientes al menos
512. Una celda con mucho texto antes de un tabulador aislado puede
requerir una composición larga. No se han cambiado las rutas de texto
bidireccional ni de líneas con formatos.

La [prueba de geometría](../../../qt/layout_test.cpp) contrasta con un
único `QTextLayout` las posiciones de inserción, grafemas, clics en ambos
modos, ancho y píxeles de selección y cursor. Incluye tabuladores seguidos
y al final, paradas de 16, 32, 35 y 64 píxeles con la misma caché y una
edición que desplaza el primer campo varias paradas tras vaciar la caché.

## Medición

Linux x64, Xeon Platinum 8573C, Qt 6.8.2 Release, Xvfb y Sway anidado.
Afinidad a dos CPU lógicas (`taskset -c 1,3`). La [sonda](../../width_edits.py)
sustituye los espacios del [corpus Unicode](../../varied.py) y el primer
dígito de la primera fila por tabuladores. El documento ocupa 10 MiB,
con 160 filas de 65 536 bytes. La primera tiene 48 622 unidades UTF-16
y 10 571 tabuladores.

Se alternan cuatro pares de procesos por perfil con 12 ciclos cada uno.
Tras medir la fila, se inserta una x al principio, se pulsa Fin, se vuelve
al inicio, se deshace y se vuelve a pulsar Fin. Los tiempos de la
[entrega síncrona de teclas](../../../qt/width_bench.cpp) excluyen
el repintado del compositor y la medición inicial. La tabla indica
mediana y p95 en milisegundos. Para la suma se usa cada par de tiempos
del mismo ciclo.

| Perfil | Versión | Insertar | Fin | Insertar + Fin | Fin tras deshacer |
|---|---|---:|---:|---:|---:|
| [X11](table-x11.json) | Control | 332,587 / 434,330 | 318,130 / 402,673 | 654,876 / 819,722 | 1,918 / 6,061 |
| [X11](table-x11.json) | Cambio | 1,557 / 5,031 | 3,301 / 5,744 | 5,296 / 9,274 | 0,806 / 2,162 |
| [Wayland](table-wayland.json) | Control | 337,255 / 395,563 | 328,585 / 413,521 | 668,733 / 791,899 | 2,609 / 5,324 |
| [Wayland](table-wayland.json) | Cambio | 1,832 / 5,438 | 3,648 / 5,850 | 5,747 / 9,162 | 0,778 / 1,455 |

La mediana de insertar y saltar al final disminuyó un 99,2 % en X11 y
un 99,1 % en Wayland. La primera parada absorbe la inserción. En los 192 ciclos el máximo de
la barra fue de 430 442 píxeles, tanto al insertar como al deshacer y
antes y después de Fin. La sonda también comprueba la columna UTF-16, el
número de bytes del modelo y la integridad del archivo. Las [pruebas de
muestras](../../test_width_edits.py) comprueban el documento, los binarios,
el orden, la estabilidad y la coincidencia de los rangos entre versiones.
Estas cifras describen una tabla ya medida. Falta verificar el tiempo
hasta el primer repintado en equipos físicos.

## Comprobaciones

En el límite que sigue a un tabulador, Qt atribuye el borde derecho al
carácter anterior al consultar el carácter bajo el puntero. La posición
de inserción en el mismo punto ya corresponde al tramo siguiente. El
dibujo del cursor usa la altura del carácter anterior. La prueba detectó
una columna de diferencia y seis píxeles de más en Linux antes de corregir
ambos casos. Las muestras publicadas corresponden a la versión corregida.

Se superaron 19 pruebas de CTest en Linux con Qt 6.8.2 y 6.10.3, además de
ventana, geometría y edición con xcb en Xvfb y Wayland en Weston anidado.
Se repitió la geometría con `QT_SCALE_FACTOR` 1,25 y 2 en offscreen.
La compilación cruzada Windows x64 con MinGW pasó la comprobación de
instalación y las tres pruebas bajo Wine con FreeType. Wine registró avisos
de sus componentes de escritorio y Bluetooth. Quedan pendientes Windows
11 con MSVC y macOS Intel y Apple Silicon en la próxima matriz nativa.
Esta entrega intermedia omite Actions según la [política de G](../../../FASE76.md#integración-continua).

Los 46 pasos se compararon con tres referencias de cada perfil en Xvfb y
Sway sin XWayland, con ambas versiones de Qt. Se conservaron los estados,
las tablas por región y los píxeles de las 184 capturas respecto al control
de VRS. P01 a P06 siguen parciales frente a VS Code. El SHA-256 de la
aplicación Linux pasó de
`9293ee4ab95cf6981948849560bb035d3b52fb04d6f46534a81fe7adcb8f4dbb`
a `5d6aebc9182cd4ef2f7e7204a2f5c677a65c1edee92df662d37f541b4ca88f0f`.
Cada JSON identifica por separado las dos sondas y el documento.

## Repetición

Usar Bash desde la raíz en Linux x64, con Qt 6.8.2, Xvfb, las
[dependencias de Sway](../sway/README.md) y el historial público.
Para repetir la afinidad del laboratorio se puede anteponer
`taskset -c 1,3` a `xvfb-run` si esas CPU están disponibles.

```bash
set -eu
tmp=$(mktemp -d)
git archive d8ea634 Cargo.toml Cargo.lock crates qt | tar -x -C "$tmp"
cmake -S "$tmp/qt" -B "$tmp/build" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
for build in "$tmp/build" target/qt; do
  cmake --build "$build" --target width-bench --parallel 2
done
for profile in x11 wayland; do
  flags=()
  if [ "$profile" = wayland ]; then flags+=(--wayland); fi
  xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/width_edits.py "$tmp/build/width-bench" target/qt/width-bench \
      "$tmp/table-$profile.json" --table "${flags[@]}"
done
```
