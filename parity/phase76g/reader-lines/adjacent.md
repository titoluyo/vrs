# Líneas anterior y siguiente en el lector de pantalla

En `8b9377f` el [adaptador](../../../qt/accessible.cpp) ya consultaba la
[línea actual](README.md) por separado. Al pedir la anterior o la siguiente,
Qt 6.8.2 todavía obtenía todo el texto. La copia desde Rust y la conversión
a UTF-16 se repetían en cada consulta del lector.

Ahora el [puente](../../../crates/qt-bridge/src/text.rs) busca el LF en
la dirección solicitada, calcula la posición en unidades UTF-16 y entrega
solo la línea pedida. El LF pertenece a la línea que termina, también
con CRLF. En `a\n`, la línea posterior a la primera existe y tiene el
rango vacío `[2, 2)`. Consultar la siguiente desde la posición 2 devuelve
dos límites de −1. El lector puede así distinguir el último renglón
vacío del final del recorrido.

## Comparación en Linux

Debian 13 x64, Xeon Platinum 8573C, Qt 6.8.2, Release y complemento
`offscreen`. Se compiló el [mismo ensayo](../../../qt/access_bench.cpp)
contra ambas versiones. Se alternó el orden en cuatro rondas sobre
los seis documentos Unicode del [ensayo inicial](README.md). En cada
par de líneas se pide la anterior desde la segunda y la siguiente desde
la primera. En las líneas cortas cada paso retrocede una fila. En las
largas se retrocede una muestra de texto dentro de la misma fila.

Las [muestras](adjacent.json) incluyen las huellas de los ejecutables
y 128 duraciones por consulta, perfil y versión. Cada llamada verifica
el texto completo y ambos límites. El tiempo se mide con el índice
completo y excluye la verificación, el transporte y la síntesis de voz.
Se indican mediana y percentil 95 por rango superior, en microsegundos.

| Consulta | Tamaño nominal | Línea | p50 antes | p50 ahora | p95 antes | p95 ahora |
|---|---|---|---:|---:|---:|---:|
| Anterior | 100 KiB | corta | 82,28 | 2,68 | 157,89 | 4,18 |
| Anterior | 100 KiB | larga | 88,15 | 46,25 | 237,61 | 68,19 |
| Anterior | 1 MiB | corta | 1002,26 | 2,38 | 3805,84 | 2,96 |
| Anterior | 1 MiB | larga | 916,23 | 45,98 | 3764,98 | 69,66 |
| Anterior | 10 MiB | corta | 12965,41 | 2,39 | 17997,31 | 2,98 |
| Anterior | 10 MiB | larga | 12222,50 | 49,10 | 17190,10 | 71,79 |
| Siguiente | 100 KiB | corta | 82,26 | 2,64 | 165,79 | 3,27 |
| Siguiente | 100 KiB | larga | 75,20 | 39,42 | 294,69 | 96,76 |
| Siguiente | 1 MiB | corta | 967,30 | 2,31 | 3759,85 | 2,88 |
| Siguiente | 1 MiB | larga | 902,88 | 40,93 | 2750,11 | 62,11 |
| Siguiente | 10 MiB | corta | 12877,56 | 2,32 | 17674,57 | 2,99 |
| Siguiente | 10 MiB | larga | 12371,23 | 42,10 | 15890,64 | 68,24 |
| Actual | 100 KiB | corta | 2,68 | 2,71 | 3,39 | 3,49 |
| Actual | 100 KiB | larga | 80,18 | 41,96 | 261,10 | 88,63 |
| Actual | 1 MiB | corta | 2,31 | 2,40 | 3,01 | 3,13 |
| Actual | 1 MiB | larga | 79,61 | 41,77 | 200,00 | 113,14 |
| Actual | 10 MiB | corta | 2,40 | 2,47 | 3,48 | 3,57 |
| Actual | 10 MiB | larga | 82,20 | 44,63 | 113,99 | 67,39 |

La [primera versión](intermediate.json) contó los desplazamientos
mediante `encode_utf16().count()`. Pedir la línea anterior en el perfil
largo de 100 KiB pasó de 87,75 a 105,96 µs de mediana. En ese perfil
hay solo dos líneas y volver a contar la primera y parte de la segunda
costaba más que obtener el documento entero con Qt. Reutilizar el
[contador por bloques del núcleo](../../../crates/core/src/index.rs)
redujo la mediana a 46,25 µs. La [prueba del contador](../../../crates/core/tests/edit.rs)
lo compara con Rust en 129 alineaciones con caracteres multibyte.

Las dos consultas vecinas mejoraron en mediana y p95 en los seis
perfiles. Para la línea actual corta se midió un incremento de 29 a
86,5 ns de mediana. En 10 MiB apareció en las cuatro rondas. También se observó en la mediana global
con el contador anterior. Las medianas por ronda se solapan entre
versiones. No se atribuye esa diferencia a una causa concreta. En
líneas largas la consulta actual también mejoró.

## Repetir las mediciones

Desde la raíz de esta entrega, con las [dependencias de Qt](../../../qt/README.md#construcción-nativa)
y espacio para dos compilaciones independientes, ejecutar en Linux

```sh
out=$(mktemp -d)
mkdir "$out/control"
git archive 8b9377f | tar -x -C "$out/control"
cp qt/access_bench.cpp "$out/control/qt/"
cmake -S "$out/control/qt" -B "$out/before" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B "$out/after" -DCMAKE_BUILD_TYPE=Release
for side in before after
do
    cmake --build "$out/$side" --target access-bench --parallel 2
done
python3 parity/reader_cost.py "$out/before/access-bench" "$out/after/access-bench" "$out/results.json" --adjacent
```

## Comprobación funcional

El [lector de prueba](../../../qt/reader_test.cpp) compara el texto y
los extremos con los tres métodos generales de Qt para cada posición,
incluidas las interiores de un emoji. El [ciclo de ventana](../../../qt/tests.cpp)
consulta el documento vacío y el final de un archivo de 50 000 líneas
con el índice parcial. El número de bytes indexados se mantiene. Localizar
una posición aún sin indexar puede recorrer el sufijo pendiente. El coste
también depende de la distancia al salto y del tamaño de la línea solicitada.

En Linux pasaron las 258 pruebas del workspace con rust-analyzer, una
del laboratorio Rust, 412 de Python y las 17 de CTest. También pasaron formato, Clippy
con características opcionales, actionlint y el grafo de las cuatro
arquitecturas. En las pruebas con servidor real se observaron tres
avisos de `notify` por rutas no encontradas. Los ensayos de ventana y
lector pasaron con xcb en Xvfb y con Wayland en Weston anidado.

Se repitió la [síntesis con Orca](../LECTORES.md#síntesis-local-de-voz)
una vez por perfil. Los cinco mensajes se completaron sin interrupción
en cada uno. La traza de consultas y estados coincidió byte a byte con
el [control](../orca/unicode/unicode.json). En ambos hubo un aviso de
dbind sobre un evento `ChildrenChanged` sin origen accesible válido.
La prueba de voz cubre el recorrido de selección y cambio de pestaña.
El ensayo directo anterior es el que comprueba las consultas de líneas
vecinas. Queda pendiente la escucha en equipos físicos.

| Perfil | Muestras a 22 050 Hz en orden de anuncio |
|---|---|
| Xvfb | 112964, 16322, 80693, 38096, 112825 |
| Weston anidado | 112964, 16331, 80421, 38093, 112955 |

SHA-256 de VRS Qt en Linux · `75493b969b8a0cd9d45a0714dadbcbb961fb3b20ddccf59d6cb45ae347413c9e`

## Prueba de escritorio en Omarchy

Desde la raíz, con las [dependencias de Arch](../../../packaging/arch/README.md#preparar-el-equipo),
abrir una terminal de Hyprland y ejecutar

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target reader-test vrs-qt --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/reader-test
```

El control devuelve cero al pasar. Para probar con voz, activar Orca y
seguir la [comprobación humana](../LECTORES.md#comprobación-humana).
Recorrer también la línea anterior y la siguiente, incluido el salto
final de `otro.txt`. Registrar la versión del lector y de Qt, el tipo de
sesión, los anuncios omitidos o repetidos y el estado de la selección.

## Verificación de la revisión publicada

En [`2a688b6`](https://github.com/titoluyo/vrs/commit/2a688b6607f0c0645857b79567e170e2200c7e41)
se repitieron los 46 pasos en Xvfb y Sway anidado. En cada perfil
pasaron las comprobaciones de estado contra las tres referencias.
Comparadas con el [control de VRS](../scroll/track/README.md),
las 92 imágenes RGB fueron idénticas píxel a píxel. También coincidieron
los CSV de diferencias globales y de las 324 regiones de cada perfil.
La comparación con VS Code sigue superando el ruido de referencia en
cada paso. Los seis casos continúan parciales.

La [matriz nativa](https://github.com/titoluyo/vrs/actions/runs/52917646302)
pasó los diez trabajos al primer intento. Comprobó Rust y Qt 6.8.2
en Linux x64, Windows MSVC x64 y ambas arquitecturas de macOS. Incluyó
las pruebas de UI Automation en Windows y de AppKit en ambos Mac. Estos
controles en runners no acreditan Narrador ni VoiceOver en equipos
independientes. Tampoco acreditan la sustitución de las bibliotecas
en Linux que se probó en la [siguiente entrega](../runtime/README.md#metadatos-de-qt-en-linux).

Tras completar el trabajo de resumen, `python3 scripts/ci_usage.py 52917646302`
contabilizó 34 minutos redondeados de cómputo estándar público, 0 USD.
La consulta de caché registró 13 entradas y 3 157 503 083 bytes.
