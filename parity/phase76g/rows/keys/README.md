# 7.6G · Insertar texto y pulsar Fin durante la indexación

El [ensayo de separación de filas](../scan/README.md) dejó abierta
una subida del p95 en Wayland anidado. La mediana de la copia de texto
había mejorado en Rust, pero la pulsación seguía pagando por descubrir
filas y preparar su geometría. Se compararon tres ejecutables.

- **A** es `8769c9a`. Cada actualización de ventana, incluidas las de
  teclado, pedía ocho bloques adicionales por documento visible.
- **B** cambia [la ventana](../../../../qt/window.cpp) y el
  [puente](../../../../crates/qt-bridge/src/panes.rs). El puente prepara
  un primer tramo al mostrar un documento sin indexar. En adelante,
  el temporizador pide ocho bloques por documento y turno, incluso si
  varias vistas comparten el texto. Sigue activo durante la entrada.
- **C** añade el cambio de [navegación](../../../../crates/editor/src/navigation.rs).
  Inicio consulta el comienzo de la fila actual. Fin usa el comienzo
  de la siguiente menos el grafema de separación, incluido CRLF. En la
  última fila usa el final del documento. Pedir una posición todavía
  desconocida puede extender el índice de forma síncrona. Se mantienen
  las reglas de selección y los cálculos UTF-16 del puente.

## Entrega de teclas

Linux x64, Xeon Platinum 8573C, Qt 6.8.2 en release, afinidad a las CPU
lógicas 1 y 3, Xvfb a 96 ppp y Sway anidado sin XWayland. Se usó la
[misma sonda](../../../width_edits.py) con 160 filas de 65 536 bytes
de Unicode y CRLF, 10 MiB en total. Cada serie alterna cuatro pares
de procesos con 12 ciclos por proceso. Tras medir la primera línea,
la [prueba](../../../../qt/width_bench.cpp) inserta una x al principio,
pulsa Fin, vuelve al inicio, deshace y comprueba Fin de nuevo.

La tabla muestra mediana y p95 en ms de la suma de insertar y pulsar
Fin en los 48 ciclos por versión. Se presenta A a la izquierda incluso
en el ensayo inverso, donde A ocupa el campo `after` de la muestra.

| Serie | Versiones | Mediana inicial | Mediana final | p95 inicial | p95 final |
|---|---|---:|---:|---:|---:|
| [Turnos en Wayland](timer.json) | A → B | 6,760 | 1,489 | 10,740 | 6,260 |
| [Navegación en Wayland](end.json) | B → C | 1,388 | 1,030 | 7,282 | 5,454 |
| [Wayland](wayland.json) | A → C | 6,855 | 1,014 | 10,584 | 5,740 |
| [Wayland inverso](reverse.json) | A → C | 6,745 | 0,920 | 9,638 | 4,194 |
| [X11](x11.json) | A → C | 6,476 | 0,997 | 10,584 | 4,734 |
| [Wayland con tabuladores](table.json) | A → C | 5,113 | 0,919 | 9,291 | 4,109 |

El mayor cambio de la mediana ocurrió al separar los turnos de indexación.
Aislando la segunda modificación, la mediana de Fin por sí solo pasó de
0,438 a 0,094 ms. Los 576 ciclos conservaron el ancho previsto al editar
y deshacer, la columna UTF-16, la longitud del modelo y el archivo en disco.
El ensayo entrega teclas sin procesar los temporizadores entre ellas.
El coste de indexar el resto del documento sigue existiendo. Estas cifras
excluyen la espera del bucle de eventos y el repintado.

## Cambio visible y guardado

Se repitió la [medición de la aplicación](../README.md#primera-edición-en-wayland)
en Sway anidado sin limitar la afinidad. Se abrieron ocho pares alternados
con Aurora y perfiles nuevos. Los [resultados completos](recheck.jsonl)
incluyen 320 pulsaciones, 16 desplazamientos y 16 guardados. Se verificó
en cada ocasión una z seguida por los bytes originales del archivo variado.
Se mide desde la tecla hasta el primer cambio visible de la fila en la
pantalla virtual. Las teclas son insertar y borrar, sin el salto con Fin.

| Versión | Primera edición (ms) | p50 (ms) | p95 (ms) | AvPág (ms) | CPU (%) | Pico RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| A | 401,52 | 56,30 | 82,55 | 139,91 | 8,41 | 60,91 |
| C | 343,03 | 54,91 | 70,12 | 122,75 | 8,77 | 60,72 |

La tercera ronda de A coincidió con una búsqueda local de archivos y
presentó dos valores altos de tecla, 170,37 y 260,09 ms. Se conserva
la serie completa. Excluyendo el par entero de esa ronda, el p95
de las otras 140 teclas por versión fue 73,79 y 73,11 ms, y la CPU
mediana de un núcleo pasó de 6,22 a 9,22 %. No se puede atribuir a
este cambio una mejora general del repintado o del consumo de CPU.
Faltan la prueba en monitores físicos y una medición específica del
tiempo hasta completar todo el índice bajo carga de entrada.
La [prueba posterior](../paint/README.md) cubre este último punto
en Linux con teclas periódicas y desplazamiento durante el indexado.

## Reproducción

Preparar el [entorno de paridad de Linux](../../../README.md) con Qt 6
y las [herramientas de compilación](../../../../qt/README.md). Desde la
raíz de esta entrega se pueden crear dos copias temporales para A y B.
La compilación de C se hace en la propia copia de trabajo.

```bash
set -eu
out=$(mktemp -d)
for variant in A B; do
  mkdir "$out/$variant"
  git archive 8769c9a | tar -x -C "$out/$variant"
done
cp qt/window.cpp "$out/B/qt/"
cp crates/qt-bridge/src/panes.rs "$out/B/crates/qt-bridge/src/"
for variant in A B C; do
  src="$out/$variant"
  if [ "$variant" = C ]; then src=.; fi
  cmake -S "$src/qt" -B "$out/build-$variant" -DCMAKE_BUILD_TYPE=Release
  cmake --build "$out/build-$variant" --target width-bench vrs-qt --parallel 2
done
measure_keys() {
  local first="$1" second="$2" name="$3"
  shift 3
  taskset -c 1,3 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/width_edits.py "$out/build-$first/width-bench" \
    "$out/build-$second/width-bench" "$out/$name.json" "$@"
}
measure_keys A B timer --wayland
measure_keys B C end --wayland
measure_keys A C wayland --wayland
measure_keys C A reverse --wayland
measure_keys A C x11
measure_keys A C table --wayland --table
PYTHONPATH="parity:${PYTHONPATH:-}" xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/phase76g/rows/recheck.py "$out/build-A/vrs-qt" "$out/build-C/vrs-qt"
```

Para usar otras CPU lógicas, adaptar la lista de `taskset` y registrarla.

## Comprobación de la indexación en un equipo real

En Omarchy con las [dependencias de Arch](../../../../packaging/arch/README.md)
y una sesión Wayland, desde la raíz y sin sudo, ejecutar cada comando y
comprobar su salida antes de pasar al siguiente. Cerrar antes las tareas
de edición que usen el portapapeles. La prueba de edición lo modifica.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target window-test editing-test --parallel 2
target/qt/window-test -platform wayland
target/qt/editing-test -platform wayland
```

En una sesión X11 usar `-platform xcb`. Sobre Hyprland, xcb prueba XWayland.
Las ventanas se abren y cierran solas. En caso de error, registrar el nombre
del programa, el mensaje, la versión de Qt y el compositor.

La [prueba de ventana](../../../../qt/tests.cpp) verifica que las teclas
Derecha, Fin e Inicio en una fila ya conocida mantienen el progreso.
También comprueba que el temporizador llega a 50 001 filas al seguir
enviando teclas en el bucle de eventos. La [prueba del puente](../../../../crates/qt-bridge/src/tests.rs)
cubre dos grupos con un documento compartido y la apertura de un segundo
documento mientras el primero sigue incompleto. Las [pruebas de navegación](../../../../crates/editor/tests/editing.rs)
cubren selección en ambos sentidos, fila vacía, último renglón sin salto,
emoji compuesto, texto combinado, CR, LF y CRLF.

## Verificación de la entrega

Pasaron las 265 pruebas del workspace de Rust con rust-analyzer, una de
Rust del laboratorio y 461 de Python. Se verificaron formato, Clippy,
arquitectura y actionlint. El modelo pasó `cargo check --all-targets`
cruzado para macOS Intel, macOS Apple Silicon y Windows x64 MSVC.
El producto y las dos pruebas de ventana y edición se compilaron también
con MinGW x64. Se verificó la instalación cruzada y ambos programas
terminaron con código cero en Wine con FreeType. Wine informó de errores
de su integrador del menú y del controlador Bluetooth. Siguen pendientes
las pruebas nativas de esta revisión en Windows 11 y macOS.

En Linux pasaron los 19 casos de CTest con Qt 6.8.2 y los 19 con
6.10.3. Se ejecutaron además `window-test` y `editing-test` con 6.8.2
en Xvfb y en Weston anidado sin DISPLAY en el cliente Wayland. Falta
validación con escritorio y pantallas físicas. Esta entrega intermedia
se comprueba localmente con `[skip ci]` según el plan de 7.6G.
