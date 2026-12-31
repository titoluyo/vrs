# Lectura de caracteres con el documento abierto

En `3e097cc`, pedir un carácter mediante `QAccessibleTextInterface` obtenía
primero todo el documento desde Rust. Esto ocurría incluso al pedir el
carácter anterior a un cursor cerca del final. Cada consulta convertía el
texto completo a UTF-16 y buscaba los límites de grafema.

El [adaptador](../../../qt/accessible.cpp) solicita ahora la línea del
desplazamiento al puente existente. Un LF marca el final de un grafema,
incluido el par CRLF. Qt puede usar `QTextBoundaryFinder::Grapheme` sobre
esa línea. Al cruzar el salto se lee también la línea vecina. Se conservan
los desplazamientos absolutos en UTF-16 y la respuesta de Qt cuando falta
el carácter solicitado. No cambia el modelo de edición ni el contrato CXX.
La [entrega posterior](words.md) cubre las consultas de palabras y oraciones.

## Coste directo

Se compiló el [mismo ensayo](../../../qt/access_bench.cpp) en la revisión
anterior y la candidata con Qt 6.8.2, Release, Linux x64 y `offscreen`.
Se alternó el orden en cuatro rondas, con 32 consultas por operación en
cada proceso y perfil. El ensayo pide 👩🏽‍💻 desde el interior del primer
par de sustitutos, desde el espacio que lo precede y desde el que lo sigue.
Comprueba texto y extremos en cada consulta al final de un archivo ya
indexado. Los perfiles corto y largo usan una y 1024 repeticiones por línea
de la misma muestra multilingüe terminada en CRLF.

Los tiempos se expresan en **microsegundos**. El p95 corresponde a la
muestra 122 de las 128 ordenadas. Las [mediciones en ns](characters.json)
incluyen el tamaño efectivo de cada archivo, los hashes de ambos
ejecutables y la consulta de línea como control.

| Consulta | Archivo nominal | Línea | p50 antes | p50 ahora | p95 antes | p95 ahora |
|---|---:|---|---:|---:|---:|---:|
| Actual | 100 KiB | corta | 500,03 | 6,51 | 2408,26 | 8,05 |
| Actual | 100 KiB | larga | 373,80 | 192,70 | 2307,48 | 1115,96 |
| Actual | 1 MiB | corta | 6344,00 | 5,87 | 13659,73 | 7,46 |
| Actual | 1 MiB | larga | 6202,11 | 203,12 | 10764,51 | 697,96 |
| Actual | 10 MiB | corta | 84208,11 | 6,25 | 164916,54 | 7,98 |
| Actual | 10 MiB | larga | 82709,33 | 199,87 | 174031,29 | 1683,90 |
| Anterior | 100 KiB | corta | 498,49 | 3,53 | 1281,64 | 4,20 |
| Anterior | 100 KiB | larga | 377,72 | 200,27 | 1380,10 | 1649,49 |
| Anterior | 1 MiB | corta | 6269,69 | 3,21 | 13422,90 | 4,26 |
| Anterior | 1 MiB | larga | 6087,97 | 190,07 | 9349,29 | 549,80 |
| Anterior | 10 MiB | corta | 82263,45 | 3,46 | 148174,48 | 4,39 |
| Anterior | 10 MiB | larga | 82293,79 | 193,14 | 120148,65 | 746,55 |
| Siguiente | 100 KiB | corta | 497,52 | 3,50 | 1451,08 | 4,19 |
| Siguiente | 100 KiB | larga | 373,82 | 190,96 | 1155,56 | 570,27 |
| Siguiente | 1 MiB | corta | 6184,84 | 3,20 | 11909,75 | 4,01 |
| Siguiente | 1 MiB | larga | 6055,49 | 190,03 | 10073,19 | 1075,83 |
| Siguiente | 10 MiB | corta | 83847,20 | 3,44 | 205570,61 | 4,26 |
| Siguiente | 10 MiB | larga | 82663,11 | 193,90 | 127363,99 | 248,38 |

La mediana bajó en las 18 combinaciones. El p95 de la consulta anterior
en el perfil largo de 100 KiB aumentó de 1,38 a 1,65 ms. Los tiempos
incluyen la variación del workspace compartido, con sesiones de lector
de pantalla durante parte del ensayo. Las cifras excluyen el transporte
AT-SPI, la síntesis y el repintado. El coste aún crece con la longitud
de la línea. Un archivo sin saltos puede requerir todo el texto. Con el
índice parcial, localizar una posición lejana puede recorrer el sufijo.

### Repetición del caso de 100 KiB

Para investigar la subida de p95 repetimos solo el perfil largo de 92 164
bytes tras cerrar los lectores del ensayo. En dos copias del programa
de medición de la revisión candidata, limitar el bucle de `main` a
`measure(100 * 1024, true)`. En una de ellas, para la consulta anterior,
sustituir `text->textBeforeOffset(finish, …)` por
`text->QAccessibleTextInterface::textBeforeOffset(finish, …)`. Así se
compara la implementación general del SDK con la nueva en la misma
versión del editor. Ejecutar ambas con `-platform offscreen --characters`
y recoger `beforeCharNs` en doce rondas alternando el orden.

En las [384 consultas por variante](characters-repeat.json) la mediana
pasó de 434,14 a 190,51 µs y el p95 de 1689,92 a 800,29 µs. La subida
global de p95 no se repitió. Hay variación entre rondas y en una de
ellas el p95 de la candidata alcanzó 3,07 ms.

## Reproducir

Desde la raíz, con las [dependencias nativas](../../../qt/README.md#construcción-nativa)
y espacio para dos compilaciones de Linux

```bash
out=$(mktemp -d)
mkdir "$out/control"
git archive 3e097cc | tar -x -C "$out/control"
cp qt/access_bench.cpp "$out/control/qt/"
cmake -S "$out/control/qt" -B "$out/before" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B "$out/after" -DCMAKE_BUILD_TYPE=Release
for side in before after; do
  cmake --build "$out/$side" --target access-bench --parallel 2
done
python3 parity/reader_cost.py "$out/before/access-bench" "$out/after/access-bench" "$out/characters.json" --characters
```

## Corrección y accesibilidad

El [lector de prueba](../../../qt/reader_test.cpp) compara las tres
consultas y ambos extremos con la implementación general del SDK en
cada posición de tres documentos. Incluye la posición final, índices
inválidos, líneas vacías, banderas, emoji con modificador y ZWJ, escritura
bidireccional, caracteres combinados y saltos LF y CRLF. Detectó que
solicitar el carácter anterior al final de un archivo terminado en CRLF
podía devolver una cadena vacía. Ahora se localiza el grafema que contiene
la última unidad UTF-16. La [prueba de ventana](../../../qt/tests.cpp)
también comprueba el archivo vacío y los tres métodos al final de 50 000
líneas sin avanzar el índice.

## Lector en Linux

El [cliente de AT-SPI](../../atspi_unicode.py) pregunta por el carácter
anterior, actual y siguiente en cada unidad UTF-16 de dos documentos y
de nuevo en el primero al cerrar la otra pestaña. Las [respuestas](atspi-characters.json)
se guardan en orden de lectura. Cada posición contiene tres tuplas con
inicio, fin exclusivo y texto. La prueba usa `get_string_at_offset` para
el carácter actual y las dos operaciones específicas para los vecinos.

Las [tres rondas por perfil](character-runs.json) en Xvfb y Weston
anidado dieron los mismos 111 resultados por recorrido. Coinciden
los hashes de la traza con el [control de selección](../orca/unicode/unicode.json)
y las 30 comprobaciones de voz verificaron la secuencia y la señal
sintetizada. La identidad del ejecutable corresponde a Linux x64.

Para repetir, seguir el [ensayo de voz](../LECTORES.md) con
`VRS_FILES=unicode` y `VRS_VOICE=1`. Usar una cuenta de pruebas y una
carpeta nueva por intento. Las sesiones de Orca se ejecutan de una en una.
La sonda crea `characters.json` en el directorio de cada sesión, separado
del informe de medición de tiempos.

En las pruebas iniciales el primer Ctrl interrumpió el título y, en otra
sesión, Orca agrupó el acento y el globo en un anuncio. Se aumentó la
espera inicial y se separó la última selección con Mayús+Derecha. Se
sigue exigiendo que los cinco anuncios lleguen completos a eSpeak NG.
Apareció el aviso de D-Bus `ChildrenChanged` sin origen accesible válido.
La [corrección posterior del cierre](../tab-exit/REMOVAL.md) repite
las seis sesiones con un observador de AT-SPI.
Queda por comprobar la escucha con navegación rápida en equipos reales.

## Alcance y prueba física

En Linux se probaron el lector y la ventana en Xvfb con accesibilidad
habilitada y en Weston anidado. Las 92 capturas RGB de P01–P06 coinciden
con la revisión anterior de Qt, 46 en Xvfb y 46 en Sway anidado. Pasó la
comparación de estado con las tres referencias en cada perfil. Las
diferencias visuales anteriores con VS Code siguen presentes.

Pasaron 19 pruebas de CTest, 267 del workspace de Rust con las
integraciones de rust-analyzer, una del laboratorio Rust y 489 de
Python. Pasaron formato, Clippy, actionlint y el verificador de arquitectura
en sus cuatro grafos. El servicio de lenguaje emitió avisos de `notify`
sobre una ruta ausente durante las pruebas.

Esta entrega intermedia usa `[skip ci]`. La validación nativa de la
revisión para Windows y macOS queda pendiente. En Omarchy se puede
probar en el escritorio desde la raíz con Qt instalado

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target reader-test vrs-qt --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/reader-test
```

El control debe devolver cero. Seguir también la
[prueba humana](../LECTORES.md#comprobación-humana) con Orca.
Al leer por carácter en ambos sentidos, comprobar la pronunciación del
globo y del acento combinado, los cambios de línea y el retorno de la
selección al cerrar la pestaña. Registrar la versión del lector y las
interrupciones. En macOS Intel y Apple Silicon y en Windows 11, repetir
el recorrido con VoiceOver o Narrador y los controles nativos indicados
en esa misma guía.
