# 7.6G · CPU del hilo de interfaz y fondo del editor

La [prueba anterior](../latency/README.md) detectó en X11 con filas de
128 bytes un aumento del p95 de tecla a pintura de 21,69 a 32,75 ms
durante la indexación. El reloj de pared por sí solo no permite atribuirlo
al trabajo de Qt o a una espera del hilo.

## Instrumentación

En Linux [index-bench](../../../../qt/index_latency.h) toma el tiempo de
CPU del hilo que entrega la tecla y pinta el texto. Usa el
[reloj del hilo](../../../../qt/index_thread.h) entre las dos marcas de
reloj de pared y guarda nanosegundos en `thread_ns`. La diferencia entre
los dos tiempos incluye esperas, desalojos y parte de la instrumentación.
Tampoco permite aislar la ocupación del anfitrión de la máquina virtual.
El intervalo llamado `wait_ns` incluye trabajo de otros controles en ese
mismo hilo entre la entrega de la tecla y el inicio de la pintura.

Un ensayo preliminar con la suma de tiempos de usuario y sistema de
`getrusage` arrojó tiempos de CPU superiores al intervalo de pared en
varias pulsaciones. Se descartó esa medición por su resolución. Ahora
`getrusage(RUSAGE_THREAD)` solo cuenta cambios de contexto voluntarios
e involuntarios. El [informe](../../../index_latency.py) muestra cuántas
teclas tuvieron al menos uno de cada tipo. Una tecla puede figurar en
ambas columnas. Si faltan los contadores o el tiempo de CPU supera al
de pared, el informe con `--thread` rechaza la entrada. La medición de
pared sigue funcionando en los cinco destinos.

## Dos comparaciones

Se midieron en Linux x64 con Qt 6.8.2 en release, Xvfb a 96 ppp y Sway
anidado con renderizado por software. Cada par usa el mismo documento
Unicode de 10 MiB. Cada proceso alterna insertar una x y deshacer
20 veces durante la indexación y 20 después. Se alternaron cuatro pares
y se repitieron invirtiendo el orden de cada par. Cada fila de latencia
agrupa 160 teclas por versión y fase. Se conservan los valores extremos.
Los percentiles de CPU y pared se calculan por separado.

1. **Repetición de la comparación anterior.** Control `b5fde1e` frente a
   `2fd7e11` con la misma instrumentación. Se publican las series de
   [X11](ticks.jsonl) y [orden inverso](ticks-reverse.jsonl).
2. **Fondo opaco.** Control `2fd7e11` frente al cambio en
   [Editor](../../../../qt/editor.cpp) con la misma sonda. Se publican
   [X11](x11.jsonl), [X11 inverso](x11-reverse.jsonl),
   [Wayland](wayland.jsonl) y [Wayland inverso](wayland-reverse.jsonl).
   El hash del control coincide con el de la segunda versión ensayada
   en el primer paso. Cada comparación usa sus propios pares.

Al repetir el primer ensayo, el p95 durante la indexación de filas
cortas pasó de 17,62 a 18,23 ms y el p95 de CPU del hilo de 15,58 a
17,12 ms. Cuatro pares mejoraron y cuatro empeoraron. En las ocho teclas
más lentas del segundo ejecutable, el hilo consumió entre el 76 % y el
99 % del tiempo transcurrido. La espera del hilo por sí sola no explica
los picos. La diferencia de 11,06 ms observada en la prueba anterior
no se reprodujo con esa magnitud.

## Fondo opaco

El editor rellena toda la superficie con un color RGB opaco antes de
dibujar las filas, incluso en la vista sin documento. Ahora declara
`Qt::WA_OpaquePaintEvent` solo en esa superficie para que Qt pueda
ahorrarse la preparación del fondo. El resto de la ventana conserva
su comportamiento. La [prueba de ciclo de vida](../../../../qt/tests.cpp)
renderiza sobre una imagen transparente tanto el inicio como un documento
abierto y comprueba que el canal alfa es 255 en todos los píxeles.

En una comprobación adicional sin pantalla en Linux se instaló un
filtro de eventos en `editor->viewport()` y en cada `parentWidget()`
hasta la ventana. Con un archivo abierto, después de procesar los eventos
iniciales, se repitieron 20 veces `viewport()->update()` y
`QApplication::sendPostedEvents(nullptr, QEvent::UpdateRequest)`.
Al alternar el atributo con la secuencia desactivado, activado, activado,
desactivado se contaron 20 eventos Paint en el área de texto en cada
serie. Los siete antecesores sumaron 140, 0, 0 y 140 eventos, tanto
con Qt 6.8.2 como con Qt 6.10.3. Este recuento controla las solicitudes
aisladas. Una pulsación también puede cambiar la pestaña o la barra de estado.

Mediciones de la segunda comparación, control → fondo opaco. La espera
corresponde al intervalo entre la entrega de la tecla y el inicio de la
pintura, incluido el trabajo de los widgets antecesores.

| Perfil | Bytes por fila | Fase | CPU p50 (ms) | Espera p50 (ms) | Total p50 (ms) | Total p95 (ms) |
|---|---:|---|---:|---:|---:|---:|
| X11 | 128 | durante | 6,97 → 4,95 | 2,34 → 0,56 | 7,51 → 5,29 | 11,18 → 9,83 |
| X11 | 128 | después | 6,34 → 4,53 | 2,23 → 0,22 | 6,80 → 4,98 | 14,00 → 20,83 |
| X11 | 65536 | durante | 7,77 → 4,84 | 2,81 → 0,70 | 8,33 → 5,41 | 14,06 → 13,28 |
| X11 | 65536 | después | 6,82 → 4,20 | 2,39 → 0,19 | 7,09 → 4,79 | 13,00 → 8,29 |
| Wayland | 128 | durante | 7,47 → 5,31 | 2,68 → 0,81 | 7,61 → 5,45 | 15,74 → 8,94 |
| Wayland | 128 | después | 7,14 → 5,02 | 2,51 → 0,46 | 7,18 → 5,15 | 10,92 → 8,50 |
| Wayland | 65536 | durante | 7,52 → 5,46 | 2,87 → 0,64 | 7,61 → 5,57 | 13,32 → 9,58 |
| Wayland | 65536 | después | 6,88 → 5,50 | 2,72 → 0,46 | 6,95 → 5,64 | 10,79 → 8,77 |

El p50 de tecla a pintura bajó entre un 19 % y un 35 %. La mediana
bajó en cada uno de los ocho pares de cada condición, tanto durante
el índice como después. El p95 conjunto bajó en siete de ocho condiciones.

En X11 con líneas cortas después del índice hubo 6 de 160 teclas por
encima de 20 ms en el control y 10 en la versión nueva. El p95 de las
primeras cuatro rondas pasó de 14,58 a 22,38 ms y el de las cuatro
inversas de 9,82 a 9,95 ms. En la segunda ronda inicial, la tecla del
p95 de la nueva versión tardó 63,43 ms, con 61,60 ms de CPU del hilo,
35 interrupciones involuntarias y solo 1,50 ms entre la entrega y
la pintura. Se mantiene abierta la revisión de estos picos. Las mejoras
de mediana en el laboratorio aún requieren validación física.

## Reproducción

En Linux, con los [requisitos del ensayo anterior](../latency/README.md#reproducir-la-comparación)
y desde esta entrega, preparar los dos controles. Los ejecutables del
laboratorio se excluyen de la instalación. Adaptar la afinidad a las CPU
disponibles. El ejemplo conserva las muestras de las seis series.

```bash
set -eu
base=$(mktemp -d)
for sha in b5fde1e 2fd7e11; do
  mkdir "$base/$sha"
  git archive "$sha" qt crates Cargo.toml Cargo.lock | tar -x -C "$base/$sha"
  cp qt/{CMakeLists.txt,index_bench.cpp,index_latency.h,index_thread.h} "$base/$sha/qt/"
  cmake -S "$base/$sha/qt" -B "$base/$sha/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
  cmake --build "$base/$sha/build" --target index-bench --parallel 2
done
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target index-bench --parallel 2
pair_series() {
  local name="$1" before="$2" after="$3" suffix
  shift 3
  for suffix in '' -reverse; do
    local flags=("$@")
    if [ -n "$suffix" ]; then flags+=(--reverse); fi
    taskset -c 1,3 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
      python3 parity/index_progress.py "$before" "$after" "$base/$name$suffix.jsonl" \
        --latency "${flags[@]}"
  done
  python3 parity/index_latency.py "$base/$name"*.jsonl
  python3 parity/index_latency.py --thread "$base/$name"*.jsonl
}
before="$base/b5fde1e/build/index-bench"
current="$base/2fd7e11/build/index-bench"
pair_series ticks "$before" "$current"
pair_series x11 "$current" target/qt/index-bench
pair_series wayland "$current" target/qt/index-bench --wayland
```

## Medición en Omarchy

En la raíz del repositorio, desde una terminal de Hyprland sin sudo,
dejar la ventana visible y esperar el cierre de cada proceso. Se usan
archivos sintéticos en un directorio temporal.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target index-bench --parallel 2
for width in 128 65536; do
  target/qt/index-bench -platform wayland "$width" latency
done | python3 parity/index_latency.py --thread
```

Compartir las cuatro filas de salida con el escritorio, CPU y escala.
En una sesión X11 usar `-platform xcb`. En Hyprland esa variante pasa
por XWayland. Para macOS y Windows seguir las [instrucciones de reloj
de pared](../latency/README.md#medición-en-escritorio).

## Validación del cambio de pintura

Pasaron formato, Clippy, arquitectura, actionlint, 265 pruebas Rust del
workspace con rust-analyzer, una del laboratorio y 467 de Python. En Linux
pasaron los 19 casos de CTest con Qt 6.8.2 y 6.10.3, el ciclo de vida a
escalas 1,25 y 2 y las pruebas de ventana y edición en Xvfb y Weston anidado.

Se comprobó el modelo con Cargo para macOS Intel y Apple Silicon y Windows
x64 MSVC. Se verificó la instalación cruzada con MinGW x64 y se ejecutaron
ventana, edición y `index-bench` con ambos anchos en Wine con FreeType.
Wine emitió avisos de integración del menú y de Bluetooth. El ejecutable de
Windows conserva el informe de tiempos de pared. Esta entrega intermedia
queda pendiente de la próxima matriz nativa agrupada y de las sesiones
físicas en los cinco destinos.

En P01–P06 se comprobaron los 46 pasos de cada perfil con
[check_state.py](../../../check_state.py) y `--qt-input` frente a las
tres referencias locales de VS Code 1.151.1. Las 92 capturas y las
12 trazas de Qt coinciden byte a byte con el [inventario anterior](../paint/captures.csv).
También coinciden los CSV de diferencias globales y por región en X11
y Wayland. Se mantienen las [diferencias con VS Code](../paint/README.md#capturas-y-trazas).
El nuevo binario de Qt para Linux x64 tiene SHA-256
`0741422932ce71fc23adf8f5825f855d963e9ac781a2226af6771cbf2042ad07`.
