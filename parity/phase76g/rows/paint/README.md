# 7.6G · Indexación, repintado y escritura

El [control b5fde1e](../keys/README.md) separó los turnos periódicos del
índice de las pulsaciones. Cada turno seguía solicitando un repintado
de la superficie de texto, incluso si las filas descubiertas quedaban
por debajo de la ventana. Con un archivo de 10 MiB y filas cortas esto
produjo unas 320 pinturas por apertura.

Ahora el [editor](../../../../qt/editor.cpp) actualiza las barras de
desplazamiento y las coordenadas en cada turno. Si solo aumenta el número
de filas conocidas, solicita pintar el texto cuando puede aparecer una
fila visible, incluidas las parciales, o cuando cambia el ancho del margen
de números de línea. Las ediciones, la selección, el foco de la vista,
la primera presentación y los cambios de estilo conservan sus actualizaciones.
La barra de estado sigue mostrando el avance y el temporizador sigue
pidiendo ocho bloques por documento.

## Prueba en un escritorio real

Con las [dependencias de compilación de Arch](../../../../packaging/arch/README.md)
y desde la raíz, en una terminal del escritorio Wayland, sin sudo

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target index-bench --parallel 2
target/qt/index-bench -platform wayland 128 edit
target/qt/index-bench -platform wayland 65536 edit
```

Usar `idle` en lugar de `edit` para repetir sin teclas. En una sesión X11
usar `-platform xcb`. En Hyprland este último modo utiliza XWayland.
En macOS usar `-platform cocoa` y en Windows 11 con Visual Studio añadir
`--config Release` a la compilación y ejecutar
`target\qt\Release\index-bench.exe -platform windows 128 edit`.

Dejar la ventana visible y sin interacción hasta que se cierre. La sonda
crea un documento temporal y devuelve una línea JSON en la terminal.
Compartir la línea junto al sistema, escritorio y escala. El destino
`index-bench` está excluido de la compilación por defecto y de la instalación.

## Método

La [sonda de Qt](../../../../qt/index_bench.cpp) genera el [mismo patrón
de texto](../../../transition.py) de 10 MiB con acentos, marcas combinantes,
japonés, emoji y saltos CRLF. La creación queda fuera del cronómetro
de apertura. La primera marca incluye la lectura y la llamada a mostrar
la ventana. Se observa el avance cada 10 ms hasta la primera comprobación
del índice completo, con límite de 30 s. Se comprueban 81 921 filas de
128 bytes o 161 filas de 65 536 bytes contando la última fila vacía.

A partir de la mitad del archivo se solicita bajar una fila antes de
completar el índice y después volver al inicio. Con entrada se alternan
una x y deshacer a intervalos de al menos 50 ms según el reloj de la sonda.
Se comprueban la posición del cursor y la longitud durante la operación.
La última x se deshace si falta una pulsación para completar el par.
Las teclas se envían directamente a Qt. Una duración menor puede implicar
menos pulsaciones. El recuento de eventos Paint corresponde al área de
texto y excluye el resto de la ventana y la presentación del monitor.

## Resultados de laboratorio

[Serie X11](x11.jsonl) y [serie Wayland](wayland.jsonl), con Linux x64,
Xeon Platinum 8573C, Qt 6.8.2 en release, Xvfb a 96 ppp y Sway anidado
sin XWayland. Se fijó la afinidad a las CPU lógicas 1 y 3. En cada
condición se alternaron cuatro pares de procesos, con un perfil temporal
nuevo por proceso y sin limpiar la caché del sistema. El control fue
`b5fde1e` con la misma sonda y su entrada de CMake.

Medianas por versión, control → cambio. El tiempo completo empieza justo
antes de abrir el archivo. El [lanzador](../../../index_progress.py) usa
`getrusage` alrededor del proceso hijo para sumar sus tiempos de usuario
y sistema. Esta CPU incluye el arranque, la creación del documento y el
cierre, y excluye el compositor. Puede superar el tiempo de reloj.

| Perfil | Bytes por fila | Teclas | Índice completo (ms) | CPU (ms) | Repintados |
|---|---:|---|---:|---:|---:|
| X11 | 128 | Sin teclas | 1767 → 1698,5 | 1554 → 608 | 321 → 6 |
| X11 | 128 | Edición | 1904,5 → 1750 | 1822 → 787 | 329 → 37,5 |
| X11 | 65 536 | Sin teclas | 1934,5 → 1721,5 | 1887 → 742 | 320,5 → 38 |
| X11 | 65 536 | Edición | 2118,5 → 1827 | 2097 → 1008 | 321,5 → 69,5 |
| Wayland | 128 | Sin teclas | 1775,5 → 1718 | 1858 → 702 | 320 → 7 |
| Wayland | 128 | Edición | 1943,5 → 1767,5 | 2027 → 918 | 324 → 37,5 |
| Wayland | 65 536 | Sin teclas | 2256 → 1820,5 | 2349 → 989 | 320 → 39 |
| Wayland | 65 536 | Edición | 2854 → 2139,5 | 2958 → 1406 | 320,5 → 74,5 |

Los 64 procesos completaron el índice y pudieron desplazarse antes de
terminar. La mediana de CPU bajó entre 52,0 % y 62,2 %. Las líneas largas
requieren más repintados al principio, mientras se llena la ventana.
En Wayland con líneas largas y edición se enviaron 49 teclas de mediana
en el control y 37,5 en la versión nueva. La diferencia de CPU refleja
también esa menor duración del ejercicio.
El [ensayo con carga fija](../latency/README.md) iguala el número de
pulsaciones y mide su latencia en ambas fases.

La mediana de apertura inicial aumentó entre 2,5 y 9,5 ms en siete
condiciones. En Wayland con filas cortas y escritura bajó de 70 a 63,5 ms.
El tiempo de apertura termina al volver de `show()`, antes de la primera
edición. Las cuatro repeticiones por condición y la variabilidad del
anfitrión limitan las conclusiones sobre el arranque y los equipos físicos.

## Reproducción de la comparación

Con los [requisitos de Linux](../../../README.md) y Qt, desde la raíz de
esta entrega, en una cuenta de prueba. Adaptar la lista de CPU si hace falta.

```bash
set -eu
out=$(mktemp -d)
git archive b5fde1e | tar -x -C "$out"
cp qt/{CMakeLists.txt,index_bench.cpp} "$out/qt/"
cmake -S "$out/qt" -B "$out/build" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
for build in "$out/build" target/qt; do
  cmake --build "$build" --target index-bench --parallel 2
done
for mode in x11 wayland; do
  flags=()
  if [ "$mode" = wayland ]; then flags+=(--wayland); fi
  taskset -c 1,3 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/index_progress.py "$out/build/index-bench" target/qt/index-bench \
      "$out/$mode.jsonl" "${flags[@]}"
done
```

## Pruebas locales

La [prueba de ventana](../../../../qt/tests.cpp) controla cuántas líneas
conoce la vista. Comprueba que el temporizador deja intacto el texto
visible cuando las filas nuevas quedan lejos y que lo actualiza al
ensanchar el margen o al descubrir líneas al final de la zona visible.
La [prueba de las series](../../../test_index_progress.py) comprueba
los dos ejecutables, el orden de los procesos, las modalidades de entrada,
la plataforma y la secuencia de tiempos de apertura, desplazamiento y fin.

Pasaron formato, Clippy, arquitectura, actionlint, 265 pruebas Rust del
workspace con rust-analyzer, una del laboratorio y 462 de Python.
En Linux pasaron las 19 pruebas de CTest con Qt 6.8.2 y con Qt 6.10.3.
También se ejecutaron ventana y edición en Xvfb y en Weston anidado.

Se comprobó el modelo con Cargo para macOS Intel, macOS Apple Silicon
y Windows x64 MSVC. La compilación cruzada de Qt con MinGW x64 incluyó
la sonda y la revisión de la instalación del producto. En Wine con
FreeType se ejecutaron ventana, edición y la prueba de indexación con
filas de 128 bytes y teclado. Wine registró avisos de integración del
menú y de Bluetooth. Las cifras de Wine quedan fuera de la comparación.
Se requiere una sesión gráfica real en cada destino para cerrar 7.6G.

## Regresión visual del repintado

Se repitieron P01–P06 en Linux x64 con Qt 6.8.2 en release, Xvfb y
Sway 1.10.1 anidado sin XWayland. En cada perfil coinciden byte a byte
las 46 capturas y las seis trazas de Qt antes y después de la optimización.
El [inventario de SHA-256](captures.csv) identifica cada par. Las capturas
se recogieron antes de confirmar los cambios en Git. El campo de revisión
local aún señalaba al control. Se distinguieron los ejecutables por su hash.

| Código | SHA-256 de vrs-qt |
|---|---|
| b5fde1e | `67c4b209801877e7a409e3a00e611b165dd2b369b6d4e11653c48dcc77c78773` |
| 813cc98 | `dbff907ecf8200f7b9fb0ada213e3cacf56ce55999f7ada9da15cb7c5fa7bddb` |

Para cada versión se ejecutó [check_state.py](../../../check_state.py)
con `--qt-input` frente a las tres repeticiones de VS Code 1.151.1
del mismo perfil. Coincidieron entradas, archivos, portapapeles, foco de
ventana, documento y marca de cambios. Quedan fuera de esta comprobación
el foco interno, la selección y los anuncios del lector de pantalla.

La tabla muestra la mediana del porcentaje de píxeles RGB distintos
frente a la primera referencia. [compare.py](../../../compare.py) calcula
además la mayor variación entre pares de referencias de cada paso.
Los 46 pasos de cada perfil la superaron. Los resultados de las dos
versiones de Qt coincidieron también en las 324 comparaciones regionales
por perfil. Persisten las diferencias visuales con VS Code en los seis casos.

| Caso | Pasos | [X11](x11-results.csv) | [Wayland](wayland-results.csv) |
|---|---:|---:|---:|
| P01 | 9 | 10,61 % | 12,01 % |
| P02 | 6 | 8,48 % | 10,82 % |
| P03 | 8 | 9,74 % | 11,04 % |
| P04 | 8 | 11,27 % | 12,35 % |
| P05 | 7 | 12,64 % | 12,70 % |
| P06 | 8 | 11,50 % | 11,58 % |
| Total | 46 | 10,63 % | 11,56 % |

Para repetir, generar un directorio por ejecutable con
[x11.py](../../../x11.py) o [sway_flow.py](../../../sway_flow.py) en modo
`qt`. Usar las referencias `ref1`, `ref2` y `ref3` de `parity/linux` o
`parity/phase76g/sway` respectivamente. Ejecutar [regions.py](../../../regions.py)
con esas tres referencias para obtener las tablas de
[X11](x11-regions.csv) y [Wayland](wayland-regions.csv).

## Portabilidad de la prueba

La [primera ejecución](https://github.com/titoluyo/vrs/actions/runs/52948149344)
falló en `lifecycle` en macOS Intel y Apple Silicon. Al pasar de 1000 a 2000
filas se registró un repintado. La prueba suponía que el margen permanecía
igual y que la barra vertical podía cambiar sin invalidar el área de texto.
El registro de ese intento carece de medidas para distinguir ambas causas.

Ahora la prueba oculta la barra vertical y comprueba que su rango crece.
Usa los mismos dígitos en distinto orden al verificar un margen constante,
y contrasta el repintado con el espacio horizontal efectivo al cambiar
a 2000 y 10111 filas. Al fondo exige un repintado con el mismo margen
y la misma posición de desplazamiento. El cambio se limita a la prueba.
Pasó tres veces seguidas en Linux y también a escalas de 125 % y 200 %.

En Linux se comprobó la sensibilidad de la prueba con cuatro variantes
temporales de `editor.cpp` compiladas por separado contra el resto de
`a9f3657`. Ninguna variante se instaló ni se incorporó al producto.

| Cambio aislado | Resultado de lifecycle |
|---|---|
| Solicitar siempre el repintado | Detectó el repintado al repetir 1011 filas |
| Omitir el cambio de margen en la decisión | Detectó la falta de repintado al cambiar el ancho disponible |
| Omitir la comprobación de filas visibles | Detectó la falta de repintado al ampliar el índice al fondo |
| Añadir un píxel al margen solo con 2000 filas | Pasó, incluido el repintado al ganar y perder ese píxel |

## Capturas y trazas

Se conserva el paso con mayor porcentaje de píxeles distintos de cada
caso y perfil junto con su diferencia RGB y la traza completa del caso.
La imagen Qt corresponde a ambas revisiones, comprobadas por SHA-256.
El [inventario](captures.csv) cubre también los demás pasos.

| Perfil | Caso | Paso de mayor diferencia | Referencia | Qt antes y después | Diferencia | Trazas |
|---|---|---|---|---|---|---|
| x11 | P01 | 820 | [VS Code](../../../linux/ref1/P01/820.png) | [Qt](x11/P01.png) | [20,77 %](x11/P01-diff.png) | [JSON](x11/P01.json) |
| x11 | P02 | edited | [VS Code](../../../linux/ref1/P02/edited.png) | [Qt](x11/P02.png) | [10,65 %](x11/P02-diff.png) | [JSON](x11/P02.json) |
| x11 | P03 | released | [VS Code](../../../linux/ref1/P03/released.png) | [Qt](x11/P03.png) | [11,45 %](x11/P03-diff.png) | [JSON](x11/P03.json) |
| x11 | P04 | palette | [VS Code](../../../linux/ref1/P04/palette.png) | [Qt](x11/P04.png) | [15,28 %](x11/P04-diff.png) | [JSON](x11/P04.json) |
| x11 | P05 | jump | [VS Code](../../../linux/ref1/P05/jump.png) | [Qt](x11/P05.png) | [12,92 %](x11/P05-diff.png) | [JSON](x11/P05.json) |
| x11 | P06 | chord | [VS Code](../../../linux/ref1/P06/chord.png) | [Qt](x11/P06.png) | [19,39 %](x11/P06-diff.png) | [JSON](x11/P06.json) |
| wayland | P01 | 820 | [VS Code](../../sway/ref1/P01/820.png) | [Qt](wayland/P01.png) | [20,84 %](wayland/P01-diff.png) | [JSON](wayland/P01.json) |
| wayland | P02 | A | [VS Code](../../sway/ref1/P02/A.png) | [Qt](wayland/P02.png) | [12,61 %](wayland/P02-diff.png) | [JSON](wayland/P02.json) |
| wayland | P03 | A | [VS Code](../../sway/ref1/P03/A.png) | [Qt](wayland/P03.png) | [12,64 %](wayland/P03-diff.png) | [JSON](wayland/P03.json) |
| wayland | P04 | palette | [VS Code](../../sway/ref1/P04/palette.png) | [Qt](wayland/P04.png) | [15,34 %](wayland/P04-diff.png) | [JSON](wayland/P04.json) |
| wayland | P05 | jump | [VS Code](../../sway/ref1/P05/jump.png) | [Qt](wayland/P05.png) | [14,78 %](wayland/P05-diff.png) | [JSON](wayland/P05.json) |
| wayland | P06 | chord | [VS Code](../../sway/ref1/P06/chord.png) | [Qt](wayland/P06.png) | [19,45 %](wayland/P06-diff.png) | [JSON](wayland/P06.json) |

La zona secundaria produjo la mayor cantidad de píxeles distintos en
45 de 46 pasos de cada perfil. En la referencia contiene controles de
chat y de acceso a modelos. VRS indica que el chat está indisponible.
En el editor también se ve la ausencia del minimapa. El [plan](../../../../PLAN.md)
sitúa el chat en la fase 14 y el minimapa en la 9. Las cifras siguientes
abarcan las regiones enteras y suman todos los pasos, incluidos los que
repiten controles estáticos. Miden el área de las diferencias y no su
impacto sobre el uso del editor.

| Perfil | Píxeles distintos acumulados | Zona secundaria | Editor | Otras regiones |
|---|---:|---:|---:|---:|
| X11 | 5 084 396 | 60,68 % | 19,85 % | 19,47 % |
| Wayland | 5 590 951 | 61,11 % | 19,76 % | 19,12 % |

Para reproducir el recuento, multiplicar el área de cada rectángulo por
`different_pct / 100` y redondear al píxel más cercano antes de sumar.
Excluir de la suma la fila `switcher` de P03 porque se superpone a otros
rectángulos. Todos sus píxeles siguen contados en las regiones originales.
La suma coincide en los 92 pasos con el recuento de la imagen completa.

## Instalación y recuperación en Debian

Se empaquetaron dos veces los mismos binarios de `a9f3657` con
[linux_candidate.py](../../../../scripts/linux_candidate.py). Los dos
tar.gz de cada producto y los índices coincidieron byte por byte.
El [índice de paquetes internos](packages.json) registra los tamaños,
las bibliotecas y los SHA-256. El binario de Qt instalado tiene la misma
huella que el del recorrido visual. Esta prueba mide la repetibilidad
del empaquetado a partir de una compilación.

En Debian 13.8 x64 sin SDK, con Qt 6.8.2, se comprobó el arranque
reubicado sin pantalla, en Xvfb y en Weston anidado. Se usó la imagen
local de [check.sh](../../../../packaging/debian13/check.sh), sin red,
con raíz de solo lectura y usuario sin privilegios. Se ejecutaron los
perfiles X11 y Wayland con [egui de la misma revisión](current.json)
y con [egui de 17f3617](rollback.json). Para repetir, seguir la
[preparación de candidatos](../../README.md#repetición-en-debian-13-x64)
para las dos revisiones y conservar cada par por separado.

```bash
bash packaging/debian13/check.sh target/candidatos
bash packaging/debian13/check.sh target/candidatos --fallback target/anteriores
```

Los cuatro recorridos conservaron el contenido esperado en los doce
guardados y terminaron con código cero. Qt sustituyó un emoji compuesto
por `x` (6786 bytes), egui antepuso `r` (6787 bytes) y Qt borró esa
letra (6786 bytes). En cada recorrido el primer y tercer guardado
coincidieron por SHA-256. Se preservaron los finales CRLF, las marcas
combinantes y el resto del texto Unicode. Queda pendiente la recuperación
en sesiones físicas de los cinco destinos.

## Matriz nativa

La [repetición con a9f3657](https://github.com/titoluyo/vrs/actions/runs/52948999453)
pasó los diez trabajos. Se ejecutaron Rust y Qt 6.8.2 en Linux x64,
Windows MSVC x64, macOS Intel y Apple Silicon. Pasaron CTest sin pantalla
y la instalación en los cuatro runners, además del arranque reubicado
en Windows y ambos Mac. La compilación del laboratorio de indexación se
hizo por separado en Linux y con MinGW. Siguen pendientes las pruebas
gráficas en equipos físicos, incluido Windows 11.

El [cálculo por trabajo](../../../../scripts/ci_usage.py) tras el cierre
de ambas ejecuciones dio 30 minutos redondeados en el primer intento y
31 en el segundo. Los 61 minutos de cómputo corresponden a runners
estándar de un repositorio público (0 USD). El cálculo excluye el
almacenamiento de cachés y artefactos.
