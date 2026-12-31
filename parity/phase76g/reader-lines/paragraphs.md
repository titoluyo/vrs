# Lectura en el cursor y coste de las consultas de párrafo

## Qué cambiaba al pedir la posición activa

Qt reserva el desplazamiento `-2` para el cursor y `-1` para el final del
texto. El [contrato de QAccessibleTextInterface](https://doc.qt.io/qt-6/qaccessibletextinterface.html#textAtOffset)
asigna al adaptador la conversión de `-2` antes de usar el algoritmo
general. La comparación anterior pasaba `-2` literalmente a ambos lados.
Los dos devolvían texto vacío incluso con el cursor sobre una palabra.

El [ensayo de lectura](../../../qt/reader_test.cpp) compara cada resultado
y sus extremos UTF-16 con la posición explícita. Incluye inicio y fin del
archivo, selección hacia atrás tras varios emoji, selecciones hacia
adelante y recuperación de la selección al cerrar otra pestaña. Comprueba
grafema, palabra, oración, línea, párrafo y documento completo, además de
posiciones fuera de rango. Para los casos en los que puede bloquearse el
algoritmo de Qt 6.8.2 se mantienen los valores explícitos del ensayo.

Al acumular las diferencias con el adaptador de `446ab03` se observaron
74 respuestas incorrectas de las 108 consultas con `-2` en cada versión
de Qt. Fallaron 33 consultas actuales, 19 anteriores y 22 siguientes.
La primera, sobre la línea inicial, devolvió extremos (-1, -1) en lugar
de (0, 11). El [adaptador](../../../qt/accessible.cpp) resuelve el cursor
en Rust a través de la vista solicitada. Una vista retirada sigue sin
exponer el documento. La consulta conserva el sentido de la selección.

## Coste directo en Linux x64

Para texto plano, Qt calcula los límites de línea y párrafo con el mismo
algoritmo. VRS ahora usa el índice de Rust para ambos. La consulta sin
límites solo lee el texto completo cuando se pide el documento actual.
El [ensayo del índice progresivo](../../../qt/tests.cpp) comprueba que leer
párrafos al principio y al final no consuma otro lote de indexación.

Se alternaron cuatro rondas por versión con el mismo ensayo, en Release,
Qt 6.8.2 y plataforma offscreen. Cada perfil incluye 128 consultas por
operación y versión, con comprobación de los extremos y del texto completo
tras finalizar la indexación. Las [muestras](paragraphs.json) conservan
los tiempos en nanosegundos, las huellas de los dos ejecutables y las
consultas de línea como control. Los tiempos de la tabla están en µs.

| Párrafo | Tamaño nominal | Línea | p50 anterior | p50 nueva | p95 anterior | p95 nueva |
|---|---|---|---:|---:|---:|---:|
| Actual | 100 KiB | corta | 83,39 | 3,27 | 232,00 | 3,95 |
| Actual | 100 KiB | larga | 80,22 | 41,75 | 232,11 | 63,19 |
| Actual | 1 MiB | corta | 1009,66 | 2,92 | 3022,31 | 3,60 |
| Actual | 1 MiB | larga | 927,30 | 41,87 | 3767,96 | 62,61 |
| Actual | 10 MiB | corta | 12736,90 | 3,14 | 18888,81 | 4,00 |
| Actual | 10 MiB | larga | 12481,18 | 45,63 | 22387,08 | 65,80 |
| Anterior | 100 KiB | corta | 83,61 | 3,36 | 192,96 | 4,09 |
| Anterior | 100 KiB | larga | 87,71 | 46,12 | 148,47 | 73,13 |
| Anterior | 1 MiB | corta | 1023,80 | 3,01 | 3265,60 | 3,73 |
| Anterior | 1 MiB | larga | 915,93 | 46,42 | 2596,71 | 117,26 |
| Anterior | 10 MiB | corta | 12870,01 | 3,22 | 17463,49 | 5,26 |
| Anterior | 10 MiB | larga | 12230,43 | 50,00 | 16551,75 | 77,10 |
| Siguiente | 100 KiB | corta | 83,56 | 3,28 | 154,19 | 3,94 |
| Siguiente | 100 KiB | larga | 74,58 | 39,60 | 142,87 | 74,61 |
| Siguiente | 1 MiB | corta | 989,36 | 2,95 | 2355,64 | 3,70 |
| Siguiente | 1 MiB | larga | 964,44 | 41,94 | 3814,65 | 79,43 |
| Siguiente | 10 MiB | corta | 13070,04 | 3,12 | 16172,07 | 3,91 |
| Siguiente | 10 MiB | larga | 12219,80 | 42,93 | 18220,01 | 66,96 |

Mejoraron las medianas y los p95 de párrafo en los seis perfiles y en
las tres direcciones. En el control de línea las medianas aumentaron
entre 0,02 y 0,25 µs. Los intervalos de medianas por ronda se solapan
en cada perfil. El p95 de línea varió en ambos sentidos, por ejemplo
de 68,08 a 99,32 µs en la línea larga de 100 KiB y de 120,84 a 76,48 µs
en la de 10 MiB. La medición excluye AT-SPI, síntesis de voz y repintado.
El coste de entregar un párrafo sigue dependiendo de su longitud.

## Sesiones gráficas

Pasaron los 19 casos CTest con Qt 6.8.2 y de nuevo con Qt 6.10.3.
También pasó `reader-test` tres veces en cada combinación de biblioteca
y entorno Linux, Xvfb y Weston anidado. Se repitió la serie con pantallas
distintas tras un fallo de conexión de Xvfb en el primer intento.

El [cliente AT-SPI](../../atspi_unicode.py) pidió los grafemas anterior,
actual y siguiente y el párrafo en cada selección. Las [doce respuestas](atspi-cursor.json)
por sesión incluyen el CRLF completo en el cursor, el globo en la primera
selección y el último ideograma en la segunda. Al cerrar la segunda
pestaña se recuperaron los cuatro intervalos de la primera. En las
[seis sesiones](cursor-runs.json) con Qt 6.8.2 se conservaron las otras
111 respuestas de grafemas y 25 de palabras y oraciones, las selecciones
y los bytes. Se comprobó señal en los cinco anuncios de cada sesión.
El cliente hace las consultas de cursor mientras Orca está activo.
La señal sintetizada no acredita lo que oye una persona.

Se compiló para Windows x64 con MinGW. Para este cambio faltan
las ejecuciones nativas en macOS y Windows y la comprobación con
lectores en los equipos físicos.

## Repetición

Seguir los [requisitos de compilación](../../../qt/README.md#construcción-nativa)
y ejecutar desde la raíz de la revisión candidata en Linux.

```sh
out=$(mktemp -d)
mkdir "$out/control"
git archive 446ab03 | tar -x -C "$out/control"
cp qt/access_bench.cpp "$out/control/qt/"
cmake -S "$out/control/qt" -B "$out/before" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B "$out/after" -DCMAKE_BUILD_TYPE=Release
for side in before after
do
    cmake --build "$out/$side" --target access-bench --parallel 2
done
python3 parity/reader_cost.py "$out/before/access-bench" "$out/after/access-bench" \
    "$out/paragraphs.json" --paragraphs
cmake --build "$out/after" --target reader-test --parallel 2
ctest --test-dir "$out/after" -C Release -R '^reader$' --output-on-failure
```

Para repetir las consultas entre procesos, seguir la
[prueba de Orca con voz](../LECTORES.md#at-spi-y-orca-en-linux) en una
cuenta de prueba. El lanzador guarda las respuestas en `cursor.json`.
