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
