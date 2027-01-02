# Edición y desplazamiento en Qt después de indexar

Esta prueba de 7.6G se puede ejecutar en los cinco perfiles de escritorio.
La [sonda de Qt](../../../qt/steady_bench.cpp) enlaza la misma ventana,
el puente y el modelo de edición del producto. Se compila por separado y
queda fuera de la instalación. El [lanzador](../../steady.py) crea los
archivos en directorios temporales y recoge las mediciones en otro proceso.

La [comparación de páginas ya visitadas](pages/README.md) mide el efecto
de reutilizar la composición de líneas breves y separa la primera visita
de los desplazamientos posteriores.
Para recorrer solo páginas nuevas usar [`--forward`](forward/README.md).
Se puede probar una única compilación con doce aperturas.
La [comparación posterior a los cambios de grupos](after-groups/README.md)
repite el recorrido con el mismo ejecutable de referencia y separa el
primer avance de los siguientes.

El [primer tramo de una línea larga](first-span/README.md) se evalúa
con el mismo protocolo de avance consecutivo.

## Repetición en un equipo de prueba

Usar Python 3.12 con `psutil`, Git y las
[dependencias de Qt y Rust](../../../qt/README.md#construcción-nativa).
En Arch, `python-psutil` está disponible mediante pacman. Para
comprobar la dependencia ejecutar `python3 -c "import psutil"`.
En otros sistemas usar el intérprete que tenga instalada la biblioteca.
Configurar `CMAKE_PREFIX_PATH` si CMake no localiza Qt.

Para medir solo la CPU y el máximo residente del proceso de Qt, usar
[`--isolated`](isolated/README.md). Esta variante funciona sin psutil.
Conservar ambas series por separado.

Ejecutar desde la raíz en una sesión gráfica con espacio para una
ventana de 1280 × 800 píxeles lógicos. Mantener la ventana visible
y en la misma pantalla. Evitar escribir, cambiar el foco, mover la
ventana o compilar durante la serie. Cada proceso se cierra solo.
El informe se escribe en una ruta nueva cuando termina la tercera ronda.
Para repetir elegir otro nombre de salida.

En Omarchy con Wayland

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target steady-bench --parallel 2
python3 parity/steady.py target/qt/steady-bench wayland target/omarchy.json
```

En una sesión X11 nativa, compilar como en Linux y usar

```bash
python3 parity/steady.py target/qt/steady-bench xcb target/x11.json
```

En macOS, repetir en el Mac Intel y el Mac Apple Silicon con el SDK
de la arquitectura del equipo. Comprobar que la terminal y Python se
ejecutan en modo nativo y usar un directorio distinto en cada equipo.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target steady-bench --parallel 2
python3 parity/steady.py target/qt/steady-bench cocoa target/cocoa.json
```

En Windows 11 x64, abrir la terminal de desarrollo de Visual Studio
con el directorio `bin` de Qt MSVC en PATH y ejecutar en PowerShell

```powershell
cmake -S qt -B target/qt -A x64 -DBUILD_TESTING=ON
cmake --build target/qt --config Release --target steady-bench --parallel 2
python -X utf8 parity/steady.py target/qt/Release/steady-bench.exe windows target/windows.json
```

Para volver a calcular el resumen sin abrir Qt ni instalar psutil,
ejecutar `python3 parity/steady_report.py target/omarchy.json` con el
nombre correspondiente. Al compartir el JSON, indicar la revisión de
`git rev-parse HEAD`, el procesador, la GPU, el compositor y si se trata
de un equipo físico o una sesión remota. El informe incluye versiones
del sistema y bibliotecas, arquitectura, plataforma Qt, escala,
geometría, huellas y tiempos. Los archivos de trabajo son sintéticos.
La plataforma xcb puede corresponder a XWayland. El nombre del
complemento de Qt por sí solo no acredita una sesión física.

## Qué se mide

Los [documentos](../../process_metrics.py) son los del
[ensayo comparativo](../RENDIMIENTO.md), con tamaños exactos de
100 KiB, 1 MiB y 10 MiB. Las líneas ocupan 128 o 65 536 bytes con
acentos, japonés, emoji y CRLF. Se conserva el resto de la última
línea de 100 KiB. Cada ronda desplaza el orden de los seis documentos
y alterna el tema base y la importación de [Aurora](../../../examples/aurora).
Se ensayan 36 arranques con procesos y ventanas nuevos. El sistema puede
conservar sus cachés. La sonda abre el documento sin preferencias guardadas.

- **Primera edición.** El reloj del lanzador empieza justo antes de crear
  el proceso. Con la ventana expuesta se envía una X minúscula. Al terminar
  la primera pintura posterior, el siguiente turno del temporizador de 5 ms
  avisa al lanzador. Se incluye la espera del temporizador y del canal de
  comunicación. Se deshace el cambio antes de iniciar la serie estable.
- **Edición.** Con el índice completo se alterna insertar una X y deshacer
  diez veces. Cada tecla espera el repintado de la anterior y se programa
  con una separación mínima de 40 ms entre inicios. La [sonda de
  latencia](../../../qt/index_latency.h) suma la entrega del evento,
  la espera y la pintura de la superficie de texto. Se verifican el
  cursor, los bytes y el avance del índice durante el recorrido.
- **Desplazamiento.** Con más de 40 filas se alternan AvPág y RePág
  diez veces. Se exige que avancen el cursor y la primera fila visible
  y que ambos vuelvan al inicio. Se omite este paso en las dos muestras
  de líneas largas que caben en la ventana.
- **Memoria y CPU.** Se suma el RSS del árbol de procesos con una pausa
  de 50 ms entre lecturas. La enumeración lleva tiempo adicional.
  Se registra el máximo observado, el número de muestras y el mayor
  intervalo de muestreo. El RSS puede sumar páginas compartidas varias
  veces y omitir picos más breves que el intervalo. Al detener las
  pulsaciones se espera unos 400 ms, se termina la lectura de memoria
  y se mide CPU con dos lecturas separadas por un segundo. Un núcleo
  ocupado equivale al 100 %. Se pueden perder procesos de vida corta.
- **Integridad.** Al terminar el muestreo, el lanzador crea una señal
  dentro del directorio temporal. Solo entonces la sonda lee todo el
  texto por la interfaz de accesibilidad para calcular su SHA-256.
  El lanzador verifica ese valor y compara los bytes en disco con la
  entrada original. Se rechazan las series con cambios de binario,
  geometría, escala, plataforma o versión de Qt.

La primera edición, la CPU y el RSS se resumen mediante la mediana de
las tres rondas. Cada p50 y p95 se calcula sobre 60 eventos por perfil,
usando la mediana y el rango superior más próximo respectivamente.
Se llega hasta el final del evento Paint de Qt. El compositor, la GPU
y el monitor pueden añadir tiempo. El ensayo comparativo con egui y
VS Code usa otro punto de observación y el atajo Retroceso. No se deben
comparar directamente esos percentiles.

## Resultados de Linux x64

Con Qt 6.8.2, ventana de 1280 × 800 a escala 1 y la misma compilación
Release, se completaron 36 procesos en [Xvfb](xcb.json) y 36 en
[Weston anidado](wayland.json), sin DISPLAY en el cliente Wayland.
Los 72 procesos conservaron los bytes originales en memoria y en disco.
Cada perfil registró 1272 repintados, incluidos los cambios iniciales
y sus correspondientes deshacer. Se muestran los archivos de 10 MiB.
Los JSON conservan también los de 100 KiB y 1 MiB.

| Perfil | Línea en bytes | Tema | Primera edición ms | Edición p50 ms | Edición p95 ms | Páginas p50 ms | Páginas p95 ms | CPU % | Pico RSS MiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| xcb | 128 | base | 286,115 | 5,793 | 15,861 | 17,985 | 31,841 | 0,0 | 47,21 |
| xcb | 128 | Aurora | 319,384 | 5,83 | 16,382 | 18,854 | 48,64 | 0,0 | 47,4 |
| xcb | 65536 | base | 353,601 | 5,689 | 9,784 | 10,615 | 19,91 | 0,0 | 52,11 |
| xcb | 65536 | Aurora | 308,324 | 6,074 | 12,013 | 10,461 | 20,114 | 0,0 | 52,29 |
| wayland | 128 | base | 351,651 | 6,18 | 7,761 | 19,499 | 35,015 | 0,0 | 63,08 |
| wayland | 128 | Aurora | 423,548 | 5,662 | 9,006 | 18,566 | 35,017 | 0,0 | 63,28 |
| wayland | 65536 | base | 237,453 | 5,748 | 8,538 | 10,486 | 15,361 | 0,0 | 68,02 |
| wayland | 65536 | Aurora | 268,945 | 5,932 | 15,743 | 11,183 | 28,396 | 0,0 | 64,45 |

Se obtuvieron entre 8 y 24 muestras de RSS por proceso. Durante el
ensayo había más de 8000 procesos en la enumeración de Linux. El mayor
intervalo entre muestras llegó a 567,54 ms en Xvfb y a 438,00 ms en
Weston. La CPU de 0,0 % indica que el contador no registró un incremento
en ese intervalo. El muestreo no permite descartar actividad breve.
En una primera serie descartada, medir CPU llevó más de lo previsto.
Por ello se incorporó la confirmación de fin de muestreo antes de
comprobar el texto.

En la serie con Aurora de 10 MiB y líneas de 128 bytes, los p95 de
paginación por ronda en Xvfb fueron 64,64, 21,55 y 35,69 ms. En Weston
fueron 20,85, 20,05 y 37,87 ms. La página más lenta del primer perfil
sumó 60,81 ms en la entrega, 6,53 ms de espera y 28,14 ms de pintura.
El hilo de Qt consumió 95,26 ms de CPU, sin desalojo involuntario.
La tercera ronda de Xvfb también incluyó tres operaciones de deshacer de
más de 95 ms. La agregación por sí sola oculta estos extremos.

### Efecto del muestreo

Se repitió el archivo de 10 MiB de líneas cortas y Aurora en Xvfb, con
[cuatro procesos por variante](control.json). Se alternaron las
ejecuciones con y sin medición externa en dos bloques de orden ABBA.
El reloj del hilo de Qt se mantuvo en todas ellas. Cada par de
percentiles reúne 80 eventos.

| Muestreo del árbol | Edición p50 ms | Edición p95 ms | Páginas p50 ms | Páginas p95 ms |
|---|---:|---:|---:|---:|
| Con muestreo | 5,854 | 8,325 | 17,712 | 33,562 |
| Sin muestreo | 4,236 | 17,204 | 15,225 | 19,045 |

El máximo de edición fue 34,76 ms con el muestreo y 27,03 ms sin él.
No se reprodujeron los tres eventos de más de 95 ms. Las medianas
fueron mayores con el muestreo, pero los p95 variaron en sentidos
opuestos. Estos datos no permiten atribuir los picos al monitor ni
establecer un presupuesto para otro equipo.

Para repetir en Linux con Xvfb y un bus temporal después de compilar

```sh
xvfb-run -a -s "-screen 0 1440x960x24 -dpi 96 -noreset" dbus-run-session -- \
    python3 parity/steady_control.py target/qt/steady-bench target/control.json
```

La [contraprueba](../../steady_control.py) conserva los parámetros de
ventana y el mismo documento en cada proceso. Las pruebas de paridad
cotejan también la huella del ejecutable con la de la serie completa.

### Alcance de la verificación

Pasaron 19 casos CTest en Linux con Qt 6.8.2 y de nuevo con 6.10.3,
267 pruebas del workspace incluido rust-analyzer, una del laboratorio
Rust y 513 de Python. Se ejecutaron formato, Clippy, actionlint y la
verificación de arquitectura. Se observaron avisos de vigilancia de
rutas ausentes en rust-analyzer.

También se compiló la sonda para Windows x64 con MinGW. En Wine con
FreeType se verificaron 42 eventos en 100 KiB con líneas cortas y otros
42 en 10 MiB con líneas largas y Aurora, incluidas las huellas de los
documentos. Wine informó de incidencias con el menú de inicio y Bluetooth.
Esos tiempos se descartaron. Siguen pendientes las pruebas nativas de
esta sonda en ambos Mac y Windows 11, la validación en equipos físicos
y la comparación de los tres productos en condiciones equivalentes.

## Medición opcional en Actions

La opción manual `timing` agrega esta serie al [flujo Rust](../../../.github/workflows/ci.yml)
para macOS Intel, Apple Silicon y Windows Server x64. También está disponible
en el [flujo de Windows 11](../../../.github/workflows/windows11.yml) para el
cliente ARM64 con el binario MSVC x64 emulado. Los pushes, PR, etiquetas y
ensayos exclusivos de empaquetado conservan su coste habitual. Linux se
mide localmente para distinguir X11 y Wayland.

Después de verificar la revisión y el presupuesto según [FASE76.md](../../../FASE76.md#integración-continua),
se puede solicitar cada flujo por separado. No combinar con `retry_package`.

```sh
gh workflow run ci.yml --ref main -f packages=false -f timing=true
gh workflow run windows11.yml --ref main -f timing=true
```

La [acción compartida](../../../.github/actions/steady/action.yml) usa
psutil 7.2.2 para el árbol de procesos y la sonda Release de Qt 6.8.2.
Se prueban tres rondas de seis archivos, con y sin Aurora. La [verificación](../../steady_ci.py)
exige la arquitectura del ejecutable, el complemento gráfico, los
36 arranques, cada repintado y la integridad del texto. El trabajo anota
las doce filas del resumen y las huellas del JSON y del ejecutable.
Solo se sube `target/steady.json`, con un día de retención. Para
descargar y validar cada muestra desde la raíz, sustituir los valores
de las dos variables por el número del flujo y el nombre del artefacto.

```sh
gh run download "$RUN" -n "$ARTEFACTO" -D "target/$ARTEFACTO"
python3 -S parity/steady_report.py "target/$ARTEFACTO/steady.json"
```

Se mide hasta la entrega de Paint. La sonda genera las teclas dentro de Qt.
La máquina virtual puede variar entre ejecuciones y la geometría depende
del escritorio. Estas cifras permiten detectar casos para investigar.
Siguen pendientes las comparaciones de los tres editores en el mismo
equipo y con el mismo punto de observación. La entrada del sistema se
comprueba por separado según la [ADR 0002](../../../docs/adr/0002-acreditacion-automatizada.md).

Consultar los [resultados por plataforma](native/README.md) y el alcance
de las mediciones disponibles.

### Reintento en un escritorio de CI

En la [primera matriz](https://github.com/titoluyo/vrs/actions/runs/53271284284)
el trabajo de Apple Silicon rechazó la serie por una diferencia de
plataforma, escala o geometría. La anotación no precisaba el campo.
Windows Server comunicó 1028 × 749 puntos pese a los 1280 × 800
solicitados. No se puede asumir que el escritorio acepte ese tamaño.

En macOS el lanzador de CI activa `VRS_STEADY_COMPACT` para fijar la ventana
de laboratorio en 960 × 640 puntos. El tamaño del producto no cambia. La
prueba interrumpe el recorrido si la ventana cambia de tamaño. El lanzador
comprueba la estabilidad de plataforma, Qt, arquitectura, escala y geometría
después de cada apertura e identifica el primer campo que cambia. Con Xvfb
de 1024 × 768 se verificaron cuatro aperturas compactas de 10 MiB, con
ambos anchos y temas, y 42 repintados por apertura.

Para repetir únicamente las pruebas de Qt y la medición de los dos Mac,
sin reconstruir egui ni repetir Windows, se puede ejecutar

```sh
gh workflow run ci.yml --ref main -f retry_timing=both-macs
```

También se acepta un único destino entre `macos-15`, `macos-15-intel` y
`windows-latest`. Las repeticiones de paquetes y de rendimiento deben
solicitarse por separado. La matriz habitual de pushes y PR no cambia.
