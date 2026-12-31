# Tabulaciones al inicio de líneas largas

En `ba8fb67` una sola tabulación inicial obligaba a Qt a componer de nuevo
la línea entera en cada inserción. El ancho de un tabulador depende de la
posición a la que llega el texto anterior y de la sangría del documento.

[LineLayout](../../../qt/line_layout.cpp) ya reservaba las primeras 256
unidades UTF-16 para el segmento que comienza en el origen de la fila.
Ahora admite tabulaciones en esa zona. Compone el primer segmento con la
distancia entre paradas de la vista. Lo deja fuera de la caché compartida
porque la clave solo contiene texto. Los demás segmentos mantienen la
medición progresiva y la [reutilización de anchos](README.md).

Una tabulación a partir del índice 256, un control bidireccional o un
formato de color conservan la composición completa. También se requiere
un límite de palabra apto para cortar la línea. La optimización se aplica
al texto plano y no resuelve el coste de las filas de una tabla con
tabulaciones repartidas por toda la línea.

## Verificación

La [prueba de geometría](../../../qt/layout_test.cpp) compara las
posiciones de los grafemas, la conversión de píxeles a columnas, el ancho
y los píxeles de selección y cursor con un único `QTextLayout`. Repite con
paradas a 16, 32 y 64 píxeles y la misma caché. Comprueba la decisión de
segmentar en las posiciones 255 y 256.

La [sonda de edición](../../../qt/width_bench.cpp) mide la entrega de la
tecla al editor, sin el repintado del compositor. En el [corpus de 10 MiB](../../varied.py)
se cambia el primer dígito de la primera fila por una tabulación. La
inserción de una x al inicio no desplaza la primera parada. La prueba
exige el mismo ancho al pulsar Fin y después de deshacer, además de
verificar la columna UTF-16, los bytes del modelo y el archivo en disco.
Cada par de procesos se ejecuta cuatro veces en orden alternado. Son 48
ciclos por versión y perfil. Se descarta el coste de la medición inicial.

## Resultados

Xeon Platinum 8573C, Qt 6.8.2 Release, Xvfb y Sway anidado sin XWayland.
Se usó afinidad a dos CPU lógicas con `taskset -c 1,3`. En la primera
serie coincidió parte del recorrido de paridad de Wayland con la medición.
Se repitió la serie sin otras pruebas para comprobar la variación de Fin.
Las cifras son mediana / percentil 95 en milisegundos.

| Perfil | Versión | Insertar | Fin | Insertar + Fin | Fin tras deshacer |
|---|---|---:|---:|---:|---:|
| [X11 concurrente](tab-x11.json) | Control | 327,184 / 458,214 | 5,180 / 10,389 | 331,616 / 466,395 | 0,956 / 2,332 |
| [X11 concurrente](tab-x11.json) | Cambio | 5,536 / 15,606 | 6,051 / 10,448 | 11,359 / 25,407 | 0,793 / 2,922 |
| [Wayland concurrente](tab-wayland.json) | Control | 328,654 / 441,448 | 5,023 / 10,466 | 336,194 / 448,455 | 1,062 / 3,876 |
| [Wayland concurrente](tab-wayland.json) | Cambio | 6,450 / 11,448 | 5,830 / 10,964 | 11,547 / 23,735 | 0,811 / 3,268 |
| [X11 aislado](isolated-x11.json) | Control | 319,516 / 398,698 | 4,831 / 8,197 | 323,941 / 403,744 | 0,936 / 3,926 |
| [X11 aislado](isolated-x11.json) | Cambio | 5,192 / 9,973 | 4,706 / 8,630 | 10,140 / 17,681 | 0,814 / 2,901 |
| [Wayland aislado](isolated-wayland.json) | Control | 307,750 / 380,637 | 4,970 / 8,543 | 311,724 / 388,507 | 0,940 / 3,847 |
| [Wayland aislado](isolated-wayland.json) | Cambio | 5,159 / 7,535 | 4,420 / 6,487 | 9,944 / 12,103 | 0,745 / 2,339 |

En la serie aislada, la mediana de insertar y saltar al final bajó
aproximadamente un 97 % en los dos perfiles. La mediana de Fin por sí
sola subió en la primera serie y bajó al repetir sin carga. En X11 su
p95 aislado subió 0,433 ms. Falta contrastarlo en una sesión física.
Los 384 ciclos conservaron el mismo rango de 410 483 píxeles. Las
[pruebas de muestras](../../test_width_edits.py) contrastan el documento,
los binarios, la secuencia, la geometría y la estabilidad sin fijar
umbrales temporales en CI.

En Linux se superaron las 16 pruebas de Qt y cinco pruebas de ventana
por perfil con Xvfb y Weston. Las cinco también pasaron con MinGW bajo
Wine. En Xvfb y Sway los 46 pasos coincidieron en estado con las tres
referencias de cada perfil y las tablas de diferencias frente a VS Code
quedaron idénticas a las de `ba8fb67`. Siguen abiertos los seis casos
visuales. Esta entrega intermedia omite Actions. Las pruebas nativas del
cambio en macOS y Windows MSVC quedan para la siguiente matriz.

## Reproducción en Linux x64

En una copia con el historial público, Qt 6.8.2 y las dependencias del
[ensayo de Linux](README.md), ejecutar desde la raíz con Bash. El
directorio temporal contiene la compilación del control y las muestras.

```bash
set -eu
tmp=$(mktemp -d)
git archive ba8fb67 Cargo.toml Cargo.lock crates qt | tar -x -C "$tmp"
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
      "$tmp/tab-$profile.json" --indented "${flags[@]}"
done
```
