# 7.6G · Coste de consultar texto desde accesibilidad e IME

La [prueba de Qt](../../../qt/access_bench.cpp) abre documentos UTF-8
con CRLF, acentos combinados, japonés, escritura de derecha a izquierda,
emoji y secuencias unidas por ZWJ. Usa directamente
`QAccessibleTextInterface` y `Qt::ImAbsolutePosition` en Qt 6.8.2
offscreen, Linux x64. Mide consultas dentro del proceso. El transporte
AT-SPI, la síntesis de voz y el tiempo de repintado quedan fuera.

## Consultas

Se comparó `e4eb6ba` con la modificación del índice de esta entrega,
en release sobre la misma CPU lógica. Se alternó el orden entre cuatro
rondas. La primera consulta de longitud y una lectura lejana se hacen
con unos 32 KiB indexados. Se comprueba que el progreso no cambia.
Después se selecciona el final del archivo, lo que completa el índice.
La prueba contrasta cada respuesta con el texto, la posición y la
selección esperados y verifica que la revisión no cambie.

Las [muestras](samples/) contienen tiempos en nanosegundos. El
[resumen](samples/queries.csv) usa microsegundos. Por perfil y versión se
agruparon 128 lecturas de cada operación, 32 por proceso. El p50 es la
mediana y el p95 se toma por rango superior. La primera longitud tiene
solo cuatro muestras. El tamaño nominal se redondea hacia abajo a un
número entero de líneas.


Medianas en µs, antes → después. El rango contiene una muestra de
texto próxima al final. IME pide la posición absoluta del cursor.

| Tamaño | Línea | Primera longitud | Longitud repetida | Rango | Selección | IME |
|---|---|---:|---:|---:|---:|---:|
| 100 KiB | Corta | 32,39 → 7,33 | 30,17 → 0,040 | 89,25 → 1,31 | 80,49 → 20,80 | 82,12 → 20,79 |
| 100 KiB | Larga | 28,88 → 5,52 | 26,65 → 0,040 | 76,81 → 0,62 | 64,50 → 10,04 | 63,25 → 10,02 |
| 1 MiB | Corta | 350,20 → 29,08 | 327,67 → 0,040 | 938,83 → 1,27 | 626,36 → 18,37 | 637,32 → 18,36 |
| 1 MiB | Larga | 311,55 → 361,34 | 316,84 → 0,040 | 871,49 → 0,61 | 625,01 → 9,35 | 617,65 → 9,34 |
| 10 MiB | Corta | 3233,74 → 302,46 | 3375,13 → 0,051 | 9490,48 → 1,28 | 6390,74 → 16,23 | 6378,33 → 16,20 |
| 10 MiB | Larga | 3553,70 → 464,04 | 3413,17 → 0,060 | 9119,73 → 2,01 | 6451,53 → 6,68 | 6464,87 → 6,66 |

p95 en µs una vez completado el índice.

| 10 MiB | Longitud repetida | Rango | Selección | IME |
|---|---:|---:|---:|---:|
| Corta | 5982,57 → 0,061 | 14135,37 → 1,88 | 7482,52 → 20,60 | 9058,26 → 16,74 |
| Larga | 5861,38 → 0,061 | 12248,39 → 2,77 | 9647,15 → 7,02 | 10116,66 → 7,00 |

La primera longitud recorre los bloques y lee el sufijo sin indexar.
Tras una edición se invalida su caché. En 1 MiB con líneas largas
el resultado empeoró en la serie inicial. Los cuatro tiempos nuevos
fueron 6037,19, 686,58, 36,11 y 32,34 µs. Para comprobar si el efecto
se reproduce se hicieron [veinte pares adicionales](samples/first.json)
con los mismos binarios y alternancia.

En estas veinte rondas la mediana en 1 MiB con líneas largas bajó de
315,67 a 39,35 µs, pero el p95 subió de 542,91 a 1588,40 µs y el máximo
de 543,39 a 2985,86 µs. La regresión mediana inicial no se reprodujo.
La variabilidad de la cola sigue abierta. En 10 MiB el p95 bajó de
3753,83 a 391,50 µs en líneas cortas y de 3837,57 a 766,68 µs en largas.
El ensayo mide tiempo transcurrido en una máquina virtual compartida.
Durante parte de la repetición hubo otras pruebas en CPU distintas.

## Efecto sobre la edición y la memoria

[Doce pares adicionales](samples/extra.json) con el ejemplo
`measure advance` del núcleo Rust y archivos Unicode de 10 MiB exactos.
Cada ejecución completa el índice, inserta 40 veces, deshace las
operaciones y comprueba el contenido. Se informa la mediana de cada
indicador entre procesos. El RSS es el máximo del ejecutable del núcleo.

| Bytes por línea | Completar índice (ms) | Inserción p50 (µs) | Inserción p95 (µs) | RSS máximo (KiB) |
|---:|---:|---:|---:|---:|
| 128 | 47,17 → 47,27 | 74 → 73 | 147 → 140,5 | 11516 → 11600 |
| 65536 | 48,76 → 49,83 | 75,5 → 77 | 162 → 165,5 | 11516 → 11602 |

Para líneas largas el tiempo mediano de indexación subió un 2,2 % y el
p95 de inserción subió 3,5 µs. Los intervalos de indexación se solapan
(47,30–76,64 y 47,77–72,07 ms). El RSS subió entre 84 y 86 KiB en las
medianas. Cada bloque agrega un `usize`, unos 20 KiB para 2560 bloques
en x64, más una longitud opcional por documento. La capacidad reservada
del vector, el asignador y las demás páginas del proceso también cuentan
para el RSS. Se conserva una sola copia del texto en el documento.

## Cómo repetir

Debian 13 x64, KVM sobre AMD EPYC 9V45, cinco CPU virtuales, Qt 6.8.2,
GCC 14.2 y Rust 1.101.0. Preparar dos directorios de código, uno con
`e4eb6ba` y otro con este cambio. Copiar solo `qt/access_bench.cpp` y
`qt/CMakeLists.txt` de esta entrega al primero. Ejecutar en ambos con el
SDK de Qt visible para CMake.

```sh
cargo build --release --locked -p vrs-core --example measure
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target access-bench
mkdir -p target/ensayo
cp target/qt/access-bench target/release/examples/measure target/ensayo/
```

Desde la copia nueva, suponiendo que la anterior se llama `../antes`.

```sh
taskset -c 2 python3 parity/access_cost.py ../antes/target/ensayo target/ensayo target/coste --extra
taskset -c 2 python3 parity/access_cost.py ../antes/target/ensayo target/ensayo target/recuento --first
```

## Validación y límites

Los metadatos indican la revisión de partida. El hash del ejecutable
incluye los cambios locales. Se repitieron las 46 acciones frente a los
tres controles de cada sesión en [X11 con Xvfb](x11/results.csv) y
[Wayland con Sway anidado](wayland/results.csv). Coincidieron las señales
y se conservaron los porcentajes de diferencias globales y por región
de la [prueba anterior](../prefix/README.md). Los seis casos siguen
parciales. Con [Orca y AT-SPI](orca.json) se reprodujeron en Xvfb y
Weston anidado el foco, las selecciones, la geometría y el desplazamiento
al rango solicitado. Qt advierte sobre la suscripción a destrucción de
ventanas y la elección del tipo de desplazamiento en AT-SPI. El complemento
offscreen avisa de que no propaga las sugerencias de tamaño.

Se ejecutaron las pruebas de Rust, CTest en Linux, los controles de
geometría a cuatro escalas y las suites de Python. La comprobación
cruzada de Rust para macOS Intel y Apple Silicon y Windows MSVC excluyó
el puente. Windows GNU x64 incluyó el puente y Qt 6.8.2. En
[Wine 10 con FreeType](wine.json) pasaron las 21 pruebas del puente,
14 de Qt y tres ciclos de recuperación con nueve cierres normales.
Siguen pendientes Windows 11 y ambos macOS nativos, así como las
pruebas de escritorio físico. Esta medición específica de consultas
complementa la [comparativa de aplicaciones](../RENDIMIENTO.md).
