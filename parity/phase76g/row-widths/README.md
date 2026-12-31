# Editar una línea larga y saltar al final

En el control `df037cc`, pulsar Fin y luego Inicio deja medida la primera
línea. Al insertar una letra, el rango horizontal cae de 410 458 a 3 365
píxeles. Volver a pulsar Fin obliga a medir el resto. También ocurre al
deshacer desde el principio de la línea.

La [vista](../../../qt/editor.cpp) aparta la composición de la
[fila modificada](../single-row/README.md) hasta leer su texto nuevo.
Se descarta al salir del área visible o cambiar de revisión, estilo o
métricas. [LineLayout](../../../qt/line_layout.cpp) compone de nuevo el
primer segmento. Los cortes se buscan desde el final de la línea, por lo
que añadir una letra al inicio suele conservar los segmentos siguientes.
Con la misma fuente, superficie y caché se aprovecha el ancho de cada
segmento ya medido si su texto coincide exactamente. La posición se
recalcula. En la primera discrepancia o al agotar las medidas disponibles
se retoma el cálculo progresivo. Se mantiene el límite de la caché.

Esta primera versión mantenía la composición completa con formatos,
tabuladores o texto bidireccional. El [ensayo posterior](TABULADORES.md)
amplía la reutilización a las filas con tabulaciones al principio. La [prueba de geometría](../../../qt/layout_test.cpp)
vacía la caché y contrasta el resultado con una medición desde cero,
incluidos los píxeles de selección y las coordenadas del cursor. También
cubre una fila parcialmente medida y una sustitución de igual longitud
UTF-16. La [prueba de edición](../../../qt/editing_test.cpp) comprueba
el rango de la barra inmediatamente después de insertar.

## Medición

Linux x64, Xeon Platinum 8573C, Qt 6.8.2 en Release. Se usa el mismo
[documento sintético](../../varied.py) de 10 MiB con 160 líneas Unicode
distintas de 65 536 bytes y finales CRLF. Se alternan las versiones
en cuatro rondas por sesión, con un proceso nuevo y 12 ciclos por ronda.
X11 usa Xvfb y Wayland usa Sway anidado sin XWayland.

La [sonda](../../../qt/width_bench.cpp) mide la entrega síncrona de teclas
al editor. Se inserta `x`, se pulsa Fin, se vuelve a Inicio, se deshace y
se pulsa Fin otra vez. La suma por ciclo incluye la inserción y el primer
Fin. El segundo Fin se mide por separado y excluye deshacer. Se comprueban
columna UTF-16, bytes del modelo, rango final y archivo intacto en disco.
Estas cifras excluyen el repintado y la latencia del monitor. Se refieren a
una fila ya medida y no estiman el tiempo de apertura o de la primera
medición.

Tiempos en ms, mediana / percentil 95 de 48 ciclos por versión y sesión.

| Sesión | Versión | Insertar | Fin | Insertar + Fin | Fin tras deshacer |
|---|---|---:|---:|---:|---:|
| X11 | Control | 5,07 / 7,52 | 17,99 / 23,77 | 23,21 / 31,13 | 13,51 / 24,64 |
| X11 | Con reutilización | 1,82 / 7,14 | 4,98 / 6,69 | 7,01 / 11,49 | 0,85 / 2,42 |
| Wayland | Control | 5,53 / 7,81 | 18,68 / 24,92 | 23,77 / 35,07 | 14,54 / 20,17 |
| Wayland | Con reutilización | 2,03 / 8,71 | 5,68 / 8,51 | 7,77 / 15,77 | 0,92 / 2,57 |

La mediana del par de teclas bajó un 70 % en X11 y un 67 % en Wayland.
El p95 de la inserción aislada subió 0,90 ms en Wayland. Conviene repetir
esa medición en escritorio físico. En los 96 ciclos del candidato la
barra alcanzó 410 466 tras insertar y recuperó 410 458 al deshacer,
antes de pulsar Fin. En el control ningún ciclo conservó ambos rangos.

Los 46 pasos por sesión conservaron el estado esperado en las tres
referencias. Los CSV globales y por región coincidieron byte a byte con
la medición anterior (`1dc17c0`). Siguen abiertas las diferencias previas
frente a VS Code. Pasaron las 16 pruebas de CTest en Linux. Las cinco
pruebas de ventana, entrada, navegación, edición y composición también
pasaron en Xvfb con accesibilidad, en Weston anidado y bajo Wine con
FreeType tras compilar con MinGW. Las comprobaciones cruzadas de Rust
para Windows MSVC y ambos Mac excluyen el puente Qt. Quedan pendientes las
pruebas nativas en Windows 11, ambos Mac y los escritorios físicos.

Cada muestra de [X11](x11.json) y [Wayland](wayland.json) registra tres
tiempos en ns (inserción, Fin, Fin tras deshacer) y cuatro máximos de
la barra en píxeles (inserción, Fin, deshacer, Fin). El
[verificador](../../width_edits.py) exige geometría final idéntica y
comprueba el rango inmediato en el candidato. Los tiempos quedan como
observaciones sin imponer umbrales al CI.

## Repetición en Linux

Desde la raíz con las [dependencias de Wayland](../sway/README.md),
Xvfb y Qt. Se conserva la misma sonda en ambas versiones. En el laboratorio
se enlazó con la biblioteca estática de la ventana guardada antes del
cambio y con el mismo puente Rust. Para recompilar el control se requiere una copia local del
historial privado que contenga la revisión previa. Desde esa copia se
pueden usar estos comandos.

```bash
set -eu
tmp=$(mktemp -d)
git archive df037cc | tar -x -C "$tmp"
cp qt/{CMakeLists.txt,width_bench.cpp} "$tmp/qt/"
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
      "$tmp/$profile.json" "${flags[@]}"
done
```
