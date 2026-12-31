# 7.6G · Latencia con un número fijo de teclas

En la [prueba de repintados](../paint/README.md) se escribía hasta
completar el índice. La versión que acababa antes recibía menos teclas.
Este ensayo fija la carga para comprobar el ahorro de CPU y separar la
respuesta al escribir durante y después de la indexación.

## Medición en escritorio

En la raíz del repositorio y con los [requisitos de Qt](../../../../qt/README.md),
ejecutar como usuario normal. En Omarchy con Hyprland usar Wayland.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target index-bench --parallel 2
target/qt/index-bench -platform wayland 128 latency
target/qt/index-bench -platform wayland 65536 latency
```

Con X11 usar `-platform xcb`. En Hyprland esa opción usa XWayland.
En los Mac Intel y Apple Silicon usar `-platform cocoa`. En Windows 11
con Visual Studio, añadir `--config Release` a la compilación y ejecutar
`target\qt\Release\index-bench.exe -platform windows 128 latency`
y después la misma orden con 65536.

Dejar la ventana visible y sin intervención hasta el cierre. Enviar las
dos líneas JSON con el sistema, procesador, escritorio y escala. Cada
prueba usa un archivo temporal propio. Para consultar los tiempos localmente,
dirigir la salida a `python3 parity/index_latency.py` o pasarle los archivos
JSON guardados. En Windows se puede usar `python`.

## Qué mide

El [ejecutable de laboratorio](../../../../qt/index_bench.cpp) abre
10 MiB de texto Unicode con CRLF y filas de 128 o 65 536 bytes. Tras la
primera pintura envía 20 teclas alternando insertar una x y deshacer,
espera a completar el índice y repite las 20 teclas. Comprueba el cursor y
el tamaño del documento. El intervalo mínimo programado es de 40 ms y la
siguiente tecla espera a que termine la pintura de la anterior. El proceso
falla si termina el índice antes de enviar las primeras 20 teclas, si una
pintura se solapa con la entrega de la tecla o si pasan 30 segundos.

La [sonda](../../../../qt/index_latency.h) registra por pulsación los
bytes indexados antes del envío y tres intervalos del mismo reloj
monotónico. Se mide la entrega síncrona del evento al editor, la espera
hasta la siguiente pintura de la superficie de texto y el manejo de esa
pintura. El [informe](../../../index_latency.py) calcula la mediana y el
p95 por rango más próximo sobre la suma de los tres tiempos de cada tecla.
El envío sintético empieza dentro de Qt. El teclado físico, la presentación
por el compositor y el refresco del monitor quedan fuera de esta medición.

## Comparación con la versión anterior

En Linux x64 con Qt 6.8.2 en release, Xvfb a 96 ppp y Sway anidado sin
XWayland se alternaron `b5fde1e` y `8c0e0c8` con la misma sonda. El segundo
incluye la optimización de `813cc98`. Se fijó la afinidad a las CPU 1 y 3.
El [lanzador](../../../index_progress.py) usa perfiles temporales nuevos,
sin vaciar las cachés del sistema. Por cada tamaño de fila se hicieron
cuatro pares por perfil y una segunda serie de cuatro pares invirtiendo
el orden de cada par. Se incluyen los 64 procesos y las 2560 pulsaciones.

- [X11](x11.jsonl) y [X11 en orden inverso](x11-reverse.jsonl)
- [Wayland](wayland.jsonl) y [Wayland en orden inverso](wayland-reverse.jsonl)

Cada celda compara control → optimización. La primera tabla muestra
medianas de ocho procesos por versión. La CPU de usuario y sistema del
proceso incluye la generación del archivo, las dos fases de edición y el
cierre. Excluye al compositor. La apertura y el tiempo hasta detectar el
índice completo empiezan al abrir el archivo ya creado. La apertura acaba
al volver de `show()`. La segunda tabla agrupa 160 teclas por versión y fase.

| Perfil | Bytes por fila | CPU (ms) | Apertura (ms) | Índice completo (ms) |
|---|---:|---:|---:|---:|
| X11 | 128 | 2324,84 → 1193,22 | 92,00 → 100,00 | 2329,00 → 1957,00 |
| X11 | 65536 | 2488,57 → 1213,74 | 58,50 → 68,00 | 2486,00 → 1950,50 |
| Wayland | 128 | 2389,01 → 1156,77 | 98,50 → 101,00 | 2115,00 → 1868,50 |
| Wayland | 65536 | 2719,43 → 1306,05 | 59,00 → 54,50 | 2390,00 → 1930,00 |

| Perfil | Bytes por fila | Fase | p50 (ms) | p95 (ms) |
|---|---:|---|---:|---:|
| X11 | 128 | durante | 8,76 → 7,96 | 21,69 → 32,75 |
| X11 | 128 | después | 7,17 → 7,61 | 31,86 → 18,06 |
| X11 | 65536 | durante | 8,93 → 8,04 | 22,70 → 16,93 |
| X11 | 65536 | después | 6,89 → 7,33 | 11,17 → 13,46 |
| Wayland | 128 | durante | 8,72 → 7,35 | 17,57 → 11,39 |
| Wayland | 128 | después | 6,55 → 6,95 | 10,15 → 9,94 |
| Wayland | 65536 | durante | 8,45 → 8,00 | 15,56 → 14,23 |
| Wayland | 65536 | después | 6,89 → 7,19 | 10,55 → 11,25 |

La versión optimizada usó menos CPU en los 32 pares y completó el
índice antes en 31. El descenso de la mediana de CPU fue del 48,7 %
al 52,0 %. La apertura inicial subió entre 2,5 y 9,5 ms en tres
condiciones y bajó 4,5 ms en Wayland con líneas largas.

El p50 durante la indexación bajó en los cuatro escenarios en las dos
series. Con el índice completo, el p50 conjunto subió entre 0,30 y 0,44 ms.
En X11 con líneas largas subieron el p50 y el p95 tras el índice en siete
de los ocho pares. El p95 durante el índice para esas mismas líneas
pasó de 22,70 a 13,18 ms en la primera serie y de 18,47 a 28,52 ms al
invertir el orden. La mejora del p95 conjunto depende de la serie.

Con filas cortas en X11, el p95 durante el índice superó el máximo
del control de 42,30 ms en tres procesos. En la tercera ronda inicial
de la versión optimizada, la tecla del p95 tardó 25,5 ms en entregarse,
35,9 ms en espera y 17,0 ms en pintura. En la tercera ronda inversa
tardó 52,9 ms en entrega, 6,0 ms en espera y 3,6 ms en pintura.
Los picos aparecen en distintos tramos. Se conservan todas las muestras.
Queda abierta la investigación de la variación en X11 y del coste
después de completar el índice antes de dar por cumplido el criterio
de rendimiento de 7.6G.
La [repetición en X11](../thread/README.md) distingue la CPU del hilo de la
latencia total y evalúa el efecto de declarar el área de texto opaca.

## Reproducir la comparación

Desde esta entrega, preparar las [dependencias de Linux](../../../README.md)
y [Sway anidado](../../sway/README.md). Usar una cuenta de prueba y adaptar
la afinidad a dos CPU disponibles. Las dos copias de Qt se construyen con
el mismo código de la sonda. En el producto solo cambiaron `editor.cpp`,
`editor.h` y `group.cpp` entre los dos extremos.

```bash
set -eu
base=$(mktemp -d)
git archive b5fde1e qt crates Cargo.toml Cargo.lock | tar -x -C "$base"
cp qt/{CMakeLists.txt,index_bench.cpp,index_latency.h} "$base/qt/"
cmake -S "$base/qt" -B "$base/build" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
for build in "$base/build" target/qt; do
  cmake --build "$build" --target index-bench --parallel 2
done
for suffix in '' -reverse; do
  for mode in x11 wayland; do
    flags=()
    if [ "$mode" = wayland ]; then flags+=(--wayland); fi
    if [ -n "$suffix" ]; then flags+=(--reverse); fi
    taskset -c 1,3 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
      python3 parity/index_progress.py "$base/build/index-bench" target/qt/index-bench \
        "$base/$mode$suffix.jsonl" --latency "${flags[@]}"
  done
done
python3 parity/index_latency.py "$base"/*.jsonl
```

## Comprobaciones

La [prueba de las series](../../../test_index_latency.py) comprueba los
dos binarios, el orden de cada par, las fases, los tiempos individuales
y el cálculo de percentiles. Pasaron los modos anteriores `idle` y `edit`
y se rechazó un modo desconocido. Se completaron ambas longitudes de
fila sin pantalla con Qt 6.8.2 y 6.10.3, y con el ejecutable de MinGW x64
en Wine con FreeType. Wine emitió avisos de integración del menú y de
Bluetooth. Esas mediciones quedan fuera de las tablas.

El modelo se comprobó con Cargo para macOS Intel y Apple Silicon y Windows
x64 MSVC. La sonda queda fuera de la compilación ordinaria y de la instalación.
Faltan sus mediciones nativas en Windows y macOS y la comprobación física
en los cinco destinos.
