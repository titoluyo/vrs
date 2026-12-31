# Palabras y oraciones en los extremos del documento

## Bloqueo en Qt 6.8.2

En el control `c405040`, el editor delegaba ambas consultas en
[`QAccessibleTextInterface`](https://code.qt.io/cgit/qt/qtbase.git/tree/src/gui/accessible/qaccessible.cpp?h=v6.8.2#n2357).
Se reprodujeron tres casos en Linux x64 Release.

- Pedir la palabra en la posición cero si el archivo empieza con 👩🏽‍💻.
- Pedir la palabra al final de un archivo que termina en una letra.
- Pedir la oración al final del archivo.

La posición `-1` también representa el final. En estos casos el buscador
puede salir del intervalo y seguir devolviendo `-1` al intentar avanzar.
Dos programas mínimos del SDK agotaron el límite de dos segundos. La
prueba de lectura ampliada contra el editor anterior agotó cuatro segundos
en el primer documento. Al aislar las llamadas se comprobó que el control
del SDK también se detenía al consultar la posición inicial del emoji.

El [adaptador de Qt](../../../qt/accessible.cpp) termina la búsqueda cuando
el buscador se queda sin posiciones válidas. Si el texto acaba justo en
un límite de palabra u oración, devuelve texto vacío y extremos `(-1, -1)`
al pedir el elemento actual allí. Si termina en separadores, mantiene la
respuesta de palabra de Qt para ese tramo. Al consultar el elemento
anterior al final, devuelve el último intervalo.

## Consulta local

Las oraciones y los grafemas se segmentan con `QTextBoundaryFinder` en la
línea solicitada. Al cruzar un LF se consulta la vecina. En cambio, Qt
puede agrupar en un mismo intervalo los espacios, la puntuación y varios
saltos entre dos palabras. VRS busca los inicios y finales de palabra en
la línea actual. Si falta un extremo, amplía el intervalo en esa dirección
por líneas completas, duplicando su alcance hasta encontrarlo o llegar al
extremo del documento. Los índices son unidades UTF-16 absolutas.

Una línea única de varios MiB o un documento entero de separadores aún
pueden exigir segmentar todo el texto. El modelo de Rust y el contrato de
CXX se mantienen. La segmentación accesible sigue las reglas de Qt y se
mantiene separada de los comandos de movimiento por palabra del editor.

## Medición local

Se compiló [el mismo ensayo](../../../qt/access_bench.cpp) en el control y
la candidata con Qt 6.8.2 Release y `offscreen`. En los seis perfiles Unicode
de [lectura por carácter](characters.md), se pidió `café` cerca del final
del archivo ya indexado. Se verificaron el contenido y ambos extremos en
las tres consultas. La consulta siguiente cruza el LF en el perfil corto.
En el largo se recorre una línea con 1024 repeticiones del texto.

Mediana y p95 en **microsegundos**. Hubo cuatro rondas alternando el orden
y 32 muestras por ronda, 128 por versión, operación y perfil. Las
[series originales](words.json) incluyen los tamaños efectivos, las
huellas de los dos ejecutables y una consulta de línea de control.
El laboratorio compartía CPU con otras pruebas durante parte de las rondas.
Las cifras describen la llamada directa al adaptador. El transporte del
sistema y la síntesis de voz se verificaron por separado.

| Palabra | Tamaño nominal | Línea | p50 antes | p50 ahora | p95 antes | p95 ahora |
|---|---:|---|---:|---:|---:|---:|
| Actual | 100 KiB | corta | 684,14 | 3,53 | 3240,12 | 4,48 |
| Actual | 100 KiB | larga | 419,12 | 213,61 | 2315,84 | 474,00 |
| Actual | 1 MiB | corta | 8023,12 | 3,21 | 18053,62 | 4,09 |
| Actual | 1 MiB | larga | 7664,97 | 218,14 | 17449,35 | 922,50 |
| Actual | 10 MiB | corta | 97556,16 | 3,64 | 206612,18 | 8,53 |
| Actual | 10 MiB | larga | 91942,42 | 223,71 | 214525,89 | 890,19 |
| Anterior | 100 KiB | corta | 613,98 | 3,59 | 3121,76 | 5,28 |
| Anterior | 100 KiB | larga | 416,98 | 213,07 | 3091,27 | 1248,48 |
| Anterior | 1 MiB | corta | 7918,10 | 3,23 | 17123,64 | 4,13 |
| Anterior | 1 MiB | larga | 7308,53 | 211,54 | 16848,84 | 433,58 |
| Anterior | 10 MiB | corta | 96492,21 | 3,64 | 202207,01 | 6,38 |
| Anterior | 10 MiB | larga | 91621,25 | 223,16 | 185496,64 | 991,28 |
| Siguiente | 100 KiB | corta | 629,54 | 10,49 | 2964,31 | 14,27 |
| Siguiente | 100 KiB | larga | 420,74 | 213,22 | 2268,31 | 645,85 |
| Siguiente | 1 MiB | corta | 8053,64 | 9,43 | 17351,21 | 11,90 |
| Siguiente | 1 MiB | larga | 7491,33 | 215,65 | 17068,65 | 1338,89 |
| Siguiente | 10 MiB | corta | 96325,49 | 10,55 | 204064,75 | 18,17 |
| Siguiente | 10 MiB | larga | 91775,47 | 221,88 | 175756,58 | 987,69 |

## Comprobación

El [ensayo de lectura](../../../qt/reader_test.cpp) compara intervalos y
contenido con el SDK en cada desplazamiento, salvo en los extremos
problemáticos donde se verifica directamente la respuesta esperada.
Incluye CRLF, acentos, emoji con ZWJ, texto bidireccional, números,
puntuación, oraciones y líneas vacías. Otro caso pide la palabra anterior,
el intervalo de separación y la siguiente entre dos palabras separadas
por 8192 saltos. La [prueba de ventana](../../../qt/tests.cpp) consulta
el final de 50 000 líneas sin avanzar la indexación progresiva.

En las [seis sesiones](phrase-runs.json) de Orca, tres en Xvfb y tres en
Weston anidado, las [25 respuestas de AT-SPI](atspi-phrases.json)
coincidieron en cada recorrido. Se conservaron los 111 intervalos de
caracteres, ambas selecciones, el aviso de cierre, los cinco anuncios con
señal de voz y los bytes de ambos archivos por sesión.

Pasaron las 19 pruebas de CTest, 267 del workspace Rust con rust-analyzer,
una del laboratorio Rust, 492 de Python, formato, Clippy, actionlint y
los cuatro grafos de arquitectura. rust-analyzer informó de una ruta
ausente en la vigilancia de archivos. Se repitieron `reader-test` y
`window-test` con accesibilidad en Xvfb y en Weston anidado.
Los 46 pasos de P01–P06 pasaron en Xvfb y Sway anidado con tres
referencias por perfil. Las 92 capturas coinciden píxel a píxel con
las de Qt en `c405040`. Se mantienen las diferencias frente a VS Code.

## Repetición

Desde la raíz en Linux, con [Qt instalado](../../../qt/README.md#construcción-nativa)
y espacio para dos compilaciones

```bash
set -e
out=$(mktemp -d)
mkdir "$out/control"
git archive c405040 | tar -x -C "$out/control"
cp qt/access_bench.cpp "$out/control/qt/"
cmake -S "$out/control/qt" -B "$out/before" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B "$out/after" -DCMAKE_BUILD_TYPE=Release
for side in before after; do
    cmake --build "$out/$side" --target access-bench --parallel 2
done
python3 parity/reader_cost.py "$out/before/access-bench" "$out/after/access-bench" "$out/words.json" --words
```

En una sesión física de Omarchy con Orca activo

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target reader-test vrs-qt --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland timeout 30s target/qt/reader-test
```

El control debe terminar con código cero. Seguir la
[prueba de lectura](../LECTORES.md#comprobación-humana) también al avanzar
y retroceder por palabras. Verificar que el editor sigue respondiendo al
llegar a ambos extremos y que el lector recupera la selección al volver de
otra pestaña. Quedan pendientes la escucha física y la validación de GPU,
IME, paquetes y recuperación en los cinco destinos.

## Lectura y recuperación desde el paquete

Se preparó dos veces el archivo interno de Qt con el mismo ejecutable
instalado de `3d13abb` y [el empaquetador de Linux](../../../scripts/linux_candidate.py).
Los archivos comprimidos de 3 013 218 bytes coincidieron byte por byte.
Se reutilizó sin modificar el archivo de recuperación de egui de
`9dcced9` y su entrada del índice. El [informe](word-packages.json)
conserva por separado la revisión, las huellas y los avisos de cada uno.
Esta comparación mide la repetición del empaquetado de un mismo binario.

En Debian 13 x64, [la prueba de recuperación](../../../scripts/check_recovery.py)
comprobó el manifiesto y el contenido de cada paquete al extraerlo en
dos directorios nuevos. En Xvfb se probó el arranque reubicado con
`--relocate`. En Weston anidado se indicó el directorio de complementos
con `--plugins` para cargar `libqwayland-generic.so` en el cliente sin
`DISPLAY`. Falta el arranque reubicado de esta revisión con Wayland del
sistema en una instalación limpia.

En ambos perfiles se editó el archivo de 400 líneas CRLF con Qt, se
reabrió y modificó con egui y se retiró el cambio en Qt. Los tres
guardados de cada recorrido dieron 6786, 6787 y 6786 bytes. Se verificó
todo el contenido después de cada guardado y al cerrar cada proceso.
Los seis cierres devolvieron cero. La prueba cubre archivos guardados.

Se repitió el ensayo de voz `VRS_FILES=unicode VRS_VOICE=1` con el
ejecutable extraído en cada perfil. Las selecciones, el cierre y los
intervalos de caracteres, palabras y oraciones coincidieron con las
pruebas del ejecutable de compilación. Los cinco anuncios por recorrido
produjeron muestras de audio. Los paquetes siguen siendo de uso interno.

## Matriz nativa

La [ejecución 52971681395](https://github.com/titoluyo/vrs/actions/runs/52971681395)
verificó `3d13abb7c037dd2d6213b5b3e6d096556ad05025` en el primer intento.
Los diez trabajos terminaron correctamente. CTest incluyó la prueba de
límites del adaptador en los cuatro sistemas de compilación. Las pruebas
de AppKit y UI Automation verifican el contenido y la selección del editor
en su API nativa. La lectura por palabra con tecnología de asistencia se
probó localmente en Linux mediante AT-SPI.

| Runner | Rust | Qt 6.8.2, CTest e inspección | Arranque reubicado | Minutos Rust + Qt |
|---|---|---|---|---|
| Ubuntu x64 | Pasó | Pasó | Omitido en CI | 2 + 2 |
| macOS 15 Intel | Pasó | Pasó | Pasó | 6 + 7 |
| macOS 15 Apple Silicon | Pasó | Pasó | Pasó | 2 + 3 |
| Windows x64 MSVC | Pasó | Pasó | Pasó | 3 + 4 |

El total de `python3 scripts/ci_usage.py 52971681395` fue de 31 minutos
redondeados por trabajo, incluidos uno de planificación y otro de resumen.
El cómputo en runners estándar del repositorio público fue de 0 USD.
Se omitió la tarea opcional de preparar y probar los dos paquetes juntos.
El runner Windows no acredita un escritorio físico de Windows 11. Esta
entrega de evidencia usa `[skip ci]` y conserva el código comprobado.

## Antes de la primera unidad de texto

Durante la [sustitución dinámica en 93fa2da](../runtime/PORTAPAPELES.md)
pasaron las 19 pruebas de Qt con las bibliotecas 6.8.2. Con el mismo
ejecutable y las bibliotecas 6.10.3 falló `reader`. Al consultar el
elemento anterior desde dentro del primero, las cadenas eran idénticas
y vacías. Cambiaba el extremo final del intervalo.

Se instrumentó el recorrido completo del [control](../../../qt/reader_test.cpp)
para registrar cada discrepancia con el algoritmo general de la biblioteca
cargada. Las 50 consultas distintas bajo 6.10.3 se concentraron en
`textBeforeOffset`. La muestra de 14 unidades UTF-16 se visita dos veces
porque se abre de nuevo al cerrar la segunda pestaña.

| Unidad solicitada | Consultas con diferencia | VRS anterior y Qt 6.8.2 | Qt 6.10.3 y VRS corregido |
|---|---:|---|---|
| Grafema | 6 | (-1, 0) | (-1, -1) |
| Palabra | 10 | (-1, 0) | (-1, -1) |
| Oración | 34 | (-1, 0) | (-1, -1) |

El [adaptador](../../../qt/accessible.cpp) conserva los dos extremos
inválidos cuando falta la unidad anterior. Es la misma respuesta que
al preguntar desde el inicio del documento. Se mantienen la búsqueda
por línea, la selección del modelo y los intervalos de texto válidos.
El test exige explícitamente texto vacío y dos extremos iguales a -1
en cada posición UTF-16 del primer emoji compuesto `👩🏽‍💻`, incluidos
los desplazamientos entre sustitutos. Para la comparación con el SDK
solo se normaliza la respuesta vacía con extremos (-1, 0).

### Repetir el control

Después de [compilar](../../../qt/README.md#construcción-nativa), ejecutar

```sh
ctest --test-dir target/qt -C Release -R '^reader$' --output-on-failure
```

En Linux, para [sustituir Qt en el proceso](../runtime/README.md) con una
copia de confianza, conservar el mismo ejecutable y repetir

```bash
qt="$PWD/target/prueba-qt/PySide6/Qt"
LD_LIBRARY_PATH="$qt/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
    QT_PLUGIN_PATH="$qt/plugins" target/qt/reader-test -platform offscreen
```

Tras la corrección pasaron las 19 pruebas CTest con cada versión de Qt.
Se completaron tres repeticiones de `reader` en cada combinación de
Qt 6.8.2 y 6.10.3 con Xvfb y Weston anidado. Los clientes Wayland
se ejecutaron sin DISPLAY. SHA-256 del ejecutable de prueba de Linux
`4d8d5a703ccc19a1eed788f5007299d86b895ca9fbd5dfebcdeedd010484eaaa`.
También se compiló para Windows x64 con MinGW. Para esta corrección
quedan pendientes la ejecución nativa en macOS y Windows y la lectura
con Orca, VoiceOver y Narrador en equipos físicos.
