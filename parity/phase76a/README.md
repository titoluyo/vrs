# 7.6A.7 · Validación antes de conectar Qt

## Auditoría

Se compararon los extremos de la extracción con egui y Glow en ambos.
El control corresponde a `72fd2c6` y el resultado a `81691b4`.
En orden, los SHA-256 de los ejecutables fueron

```text
68646592583e0159d5583549004530092dd5212a16aaf69c6614a12fd1f2a40d
d3236b218a38d371d09805d4f97c9ee961486653ed32d456254c7d0f44acfa76
```

El primero coincide con [fase 7](../phase7/glow/meta.json). La comparación
cubre cambios acumulados de A.1 a A.6, incluidas correcciones de gestos.
Revisión del [grafo de nueve miembros](../../docs/adr/0001-responsabilidades.md#reglas-ejecutables)
y de las rutas de ejecución

- `vrs-core` mantiene el texto, el índice y el historial. `vrs-editor`
  presta el documento para lectura y aplica las ediciones. `vrs-workspace`
  administra las vistas, comparte el historial y mantiene la selección
  por vista. El renderizador puede consultar filas visibles por rango.
- En producción `vrs-app` solo depende de `vrs-workspace` entre los
  miembros. El [verificador](../../scripts/check_architecture.py) ahora
  restringe la dependencia directa de `vrs-editor` a pruebas, incluso
  cuando Cargo enumera varias clases de dependencia bajo el mismo alias.
- Se revisaron las entradas de menú, paleta y teclado en
  [commands.rs](../../crates/desktop/src/commands.rs), el cierre del
  sistema y la apertura de rutas en [input.rs](../../crates/desktop/src/input.rs).
  `vrs-commands` resuelve los gestos y `vrs-app` decide los efectos de
  abrir, guardar y cerrar. La ejecución de esos efectos, el foco y el
  repintado siguen en el adaptador. La presentación de resultados de
  búsqueda, LSP y extensiones consume `vrs-services`.
- Ninguna biblioteca del modelo depende de la interfaz. El grafo cubre
  dependencias de Cargo. Habrá que revisar por separado el contrato de
  CXX y los enlaces nativos de CMake al incorporar Qt.

## Reproducción en Linux X11

Con los [requisitos de Xvfb](../README.md) y dos revisiones del mismo
repositorio, desde la raíz del checkout que contiene este informe

```sh
set -eu
out=$(mktemp -d)
for sha in 72fd2c6 81691b4; do
    mkdir "$out/$sha"
    git archive "$sha" Cargo.toml Cargo.lock crates | tar -x -C "$out/$sha"
    CARGO_TARGET_DIR="$out/build" cargo build --locked --release \
        --manifest-path "$out/$sha/Cargo.toml" -p vrs-desktop --features native-probe
    cp "$out/build/release/vrs-desktop" "$out/$sha/editor"
done
python3 parity/extraction.py "$out/results.json" --run \
    "$out/72fd2c6/editor" "$out/81691b4/editor" "$out/runs"
python3 parity/x11.py vrs "$out/81691b4/editor" "$out/glow"
python3 parity/check_state.py "$out/glow" parity/linux/ref1
python3 parity/compare.py "$out/diff" "$out/glow" parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
```

Las rutas del compilador y las versiones del entorno pueden cambiar los
hashes al recompilar. Para regenerar solo la tabla de las
[muestras publicadas](samples.json), usar
`python3 parity/extraction.py parity/phase76a/samples.json`.

## Mediciones

Linux x86_64, AMD EPYC 9V45 con cuota de 4 CPU y 32 GiB de memoria.
Xvfb a 96 dpi, ventana de 1280 × 800 y renderizado por software con dos
hilos de Mesa. [Sonda de fase 6](../perf.py) con cuatro rondas por
combinación, orden alternado y directorios nuevos. Sin extensiones
importadas. En cada apertura se inserta `z` al comienzo del documento
Unicode con CRLF, se alternan diez pares de inserción y borrado y se
comprueba el archivo guardado byte por byte. Las filas de 65 536 bytes
son una prueba de carga para la disposición de texto.

Cada celda presenta **antes / después**. Se toma la mediana de los cuatro
tiempos desde el doble clic hasta el título modificado y de los cuatro
picos RSS del árbol de procesos, con muestreo cada 50 ms. La latencia se
calcula sobre las 80 teclas de cada combinación desde el envío hasta
detectar cambios de píxeles en la primera línea. p50 es la mediana y p95
la observación de rango 76 en orden ascendente. Se incluye el coste de
la sonda y de X11. El ensayo empieza con la ventana abierta y no mide
la presentación en monitor físico.

| KiB | Bytes por línea | Primera edición (ms) | p50 (ms) | p95 (ms) | Pico RSS (KiB) |
|---:|---:|---:|---:|---:|---:|
| 100 | 128 | 223,8 / 227,2 | 33,3 / 35,8 | 66,8 / 76,3 | 98900,0 / 99222,0 |
| 1024 | 128 | 229,2 / 227,2 | 32,5 / 33,9 | 61,7 / 70,8 | 100516,0 / 100928,0 |
| 10240 | 128 | 232,8 / 239,7 | 31,5 / 32,4 | 64,4 / 48,8 | 108986,0 / 109284,0 |
| 100 | 65536 | 235,8 / 246,2 | 45,5 / 42,0 | 83,7 / 82,3 | 126788,0 / 127240,0 |
| 1024 | 65536 | 282,7 / 251,6 | 122,1 / 118,7 | 162,1 / 148,3 | 215050,0 / 232100,0 |
| 10240 | 65536 | 260,4 / 260,9 | 152,0 / 154,2 | 266,3 / 399,3 | 339348,0 / 336232,0 |

En líneas de 128 bytes, la mediana del pico RSS subió entre 298 y 412 KiB.
En las cuatro rondas de 10 MiB la primera edición se demoró algo más tras
la extracción, con una diferencia de 6,9 ms entre medianas. En el documento
de 1 MiB con líneas largas la primera edición bajó 31,1 ms. Su RSS mostró
dos grupos de valores cerca de 206 y 232 mil KiB en ambas versiones, con
más ejecuciones del segundo grupo tras la extracción. La mediana aumentó
17 050 KiB. Conviene perfilar las cachés de disposición con documentos
largos al comparar las interfaces.

El p95 de 10 MiB con líneas largas aumentó en dos de los cuatro pares.
Los p95 de cada apertura se situaron entre 240,3 y 270,4 ms en el control
y entre 188,2 y 492,6 ms tras la extracción.

### Segunda serie de 10 MiB con líneas largas

Se repitieron cuatro pares adicionales con `VRS_TIMINGS=1`. Se conservan
por separado los [datos de diagnóstico](diagnostic.json) para evitar
mezclar los dos procedimientos. Para reproducirlos, tras compilar como
se indicó arriba, ejecutar

```sh
for i in 1 2 3 4; do
    pair="72fd2c6 81691b4"
    if [ $((i % 2)) = 0 ]; then pair="81691b4 72fd2c6"; fi
    for sha in $pair; do
        VRS_TIMINGS=1 python3 parity/perf.py vrs "$out/$sha/editor" \
            "$out/diag-$i-$sha" --only 10240 65536
    done
done
```

Cada lista `text_us` recoge los once valores de `entrada_us` de
`65536-10240/app.log`. Se excluye la inserción inicial de `z` al calcular
el p95 interno de las 40 inserciones de `x` por versión. Se mide desde
la recepción del evento de texto en eframe hasta el callback de pintura de
Glow. Retroceso no emite texto. La sonda externa mide las 80 pulsaciones
y abarca también la espera previa al evento y la captura de píxeles.

La segunda serie dio un p95 externo de 249,8 / 266,7 ms y un p50 de
148,0 / 145,3 ms. Para las inserciones, el p95 interno pasó de 126,4 a
170,5 ms y la mediana bajó de 93,2 a 82,8 ms. La diferencia de 133 ms de
la primera serie no se repitió con esa magnitud. El aumento de la cola
de latencia también se observa dentro de la aplicación. Queda por
perfilar cuánto corresponde a la disposición de líneas, al renderizado
y a la presión de memoria. No se fija una tolerancia a partir de estas
muestras. Los ocho archivos de diagnóstico se guardaron sin diferencias.

## Paridad y plataformas

| Destino | Evidencia de esta extracción | Pendiente |
|---|---|---|
| Linux x64 X11 | Xvfb, 46 pasos de P01 a P06, imágenes, trazas y mediciones anteriores | GPU física, escalado y lector de pantalla |
| Linux x64 Wayland | Cliente sin DISPLAY en Weston anidado sobre Xvfb, comprobaciones de archivos | Escritorio Wayland real, accesibilidad y mediciones |
| macOS Intel | Cargo check cruzado y pruebas nativas en macos-15-intel | Sesión gráfica, accesibilidad y mediciones |
| macOS Apple Silicon | Cargo check cruzado y pruebas nativas en macos-15 | Sesión gráfica, accesibilidad y mediciones |
| Windows 11 x64 | Cargo check cruzado MSVC y pruebas nativas en el runner windows-latest | Windows 11 de escritorio, accesibilidad y mediciones |

En Linux pasaron formato, Clippy con todas las características, actionlint,
93 pruebas del workspace con rust-analyzer, la prueba Rust del laboratorio
y 32 pruebas Python. Se comprobó el grafo y se ejecutó `cargo check` con
todos los objetivos y características para los cuatro triples.

La CI de 81691b4
ejecutó Clippy, compilación y pruebas con rust-analyzer en los cuatro
runners. Las pruebas cruzadas de macOS aún informan de incompatibilidad
futura de `block 0.1.6` en la ruta opcional de wgpu.

**X11.** Las seis trazas coincidieron byte por byte con el control de A.1.
Coincidieron 43 de 46 imágenes. Variaron P01/panel (0,00400 %),
P04/palette (0,00410 %) y P06/chord (0,00176 %). Frente a VS Code
persisten, entre otras, las diferencias de P04/query-open (34,65381 %)
y P06/extensions (33,15557 %). Se usaron las tres referencias de Linux y
los ajustes de [fase 7](../../FASE7.md). El recorrido acredita la continuidad
del flujo medido. La fidelidad visual sigue pendiente.

**Wayland.** Se repitió el recorrido de [A.6](../../FASE76.md#coordinación-de-documentos),
incluidos edición en la línea 150, historial compartido, cierre de una
vista, cancelación de acceso rápido y de cierre, corte, deshacer, atajos,
búsqueda y fragmento de Aurora. Se verificaron en disco Unicode y CRLF.

**Decisión.** Se puede conectar el primer ejecutable de Qt. No se observaron
pérdidas de datos ni regresiones de los flujos ensayados. egui continúa
como control. Antes de cambiar la interfaz predeterminada se requieren las
[pruebas de G](../../FASE76.md#matriz-de-validación), incluido el contraste
con VS Code en el mismo equipo, el arranque frío y caliente, el desplazamiento,
la CPU en reposo y los perfiles con extensiones en cada plataforma.
