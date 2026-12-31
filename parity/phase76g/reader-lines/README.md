# Consultar una línea con un lector de pantalla

En Qt 6.8.2, la implementación general de
`QAccessibleTextInterface::textAtOffset` con `LineBoundary` obtenía el
texto de todo el documento antes de buscar una línea. En VRS esto
implicaba copiar los bytes desde Rust y convertirlos a UTF-16 en cada
consulta. El [adaptador](../../../qt/accessible.cpp) ahora solicita al
[puente](../../../crates/qt-bridge/src/text.rs) la línea y su posición
inicial. No conserva una segunda copia del documento.

Se usa el índice de unidades UTF-16. Si la posición cae entre dos
sustitutos se busca la línea del mismo carácter a partir del primer
sustituto. La línea incluye el LF final y conserva CRLF. La última
línea puede estar vacía. La regla de edición sigue rechazando los
cortes en mitad de un grafema.

## Medición local

Debian 13 x64, Xeon Platinum 8573C, Release, Qt 6.8.2 con `offscreen`.
El [ensayo](../../../qt/access_bench.cpp) usa los mismos documentos
Unicode que la [prueba de rangos](../units/README.md). Cada proceso
consulta 32 posiciones por perfil al final del documento, una vez
completado el índice. En líneas cortas retrocede una línea por paso.
En las largas retrocede una muestra dentro de la misma línea. Cada
consulta verifica los dos extremos y el contenido completo.

Se comparó `a9f44d7` con esta entrega, usando el mismo ensayo para
ambas versiones. Se alternó el orden en cuatro rondas. El
[registro](results.json) conserva las huellas de ambos ejecutables y los
128 tiempos por perfil y versión en nanosegundos. Se indican mediana y
percentil 95 por rango superior en microsegundos.

| Tamaño nominal | Línea | p50 control | p50 nueva | p95 control | p95 nueva |
|---|---|---:|---:|---:|---:|
| 100 KiB | corta | 82,25 | 2,74 | 181,86 | 3,50 |
| 100 KiB | larga | 81,13 | 79,69 | 196,94 | 189,79 |
| 1 MiB | corta | 978,04 | 2,35 | 3041,97 | 3,06 |
| 1 MiB | larga | 1035,32 | 79,61 | 3745,97 | 167,72 |
| 10 MiB | corta | 13248,20 | 2,37 | 30346,12 | 3,04 |
| 10 MiB | larga | 13041,43 | 82,19 | 21208,34 | 168,39 |

El tiempo medido corresponde a la llamada directa y excluye el transporte
entre procesos, el sintetizador y el repintado. Una consulta que abarca
una línea de varios MiB aún debe entregar todos esos caracteres. Con el
índice incompleto la localización puede recorrer el sufijo pendiente.
Esta medición precede a la optimización de las [líneas anterior y
siguiente](adjacent.md). La [lectura por carácter](characters.md) se optimizó
posteriormente. Los demás tipos de límite siguen delegándose en Qt.

## Repetición

Desde la raíz de la versión candidata, con las
[dependencias nativas](../../../qt/README.md#construcción-nativa)
y un directorio de salida nuevo en Linux

```sh
out=$(mktemp -d)
mkdir "$out/control"
git archive a9f44d7 | tar -x -C "$out/control"
cp qt/access_bench.cpp "$out/control/qt/"
cmake -S "$out/control/qt" -B "$out/before" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B "$out/after" -DCMAKE_BUILD_TYPE=Release
for side in before after
do
    cmake --build "$out/$side" --target access-bench --parallel 2
done
python3 parity/reader_cost.py "$out/before/access-bench" "$out/after/access-bench" "$out/results.json"
```

El [comparador](../../reader_cost.py) comprueba los tamaños y la
cantidad de lecturas. Imprime los bytes reales, el tipo de línea,
p50 y p95 del control y p50 y p95 de la candidata.

## Controles de regresión

- El [lector de prueba](../../../qt/reader_test.cpp) compara la línea y sus
  dos extremos con la implementación general de Qt en cada posición de
  ambos documentos, incluido el final. El [ciclo de ventana](../../../qt/tests.cpp)
  cubre el archivo vacío y consulta el último LF con 50 000 líneas y
  el índice parcial. Se mantiene el número de bytes indexados.
- En Linux pasaron 256 pruebas del workspace con rust-analyzer, una del
  laboratorio Rust, 397 de Python y 17 de CTest. Pasaron formato, Clippy,
  grafo, compilaciones, actionlint y las comprobaciones cruzadas de Rust
  sin el puente para macOS Intel, Apple Silicon y Windows MSVC. Persiste
  la advertencia de compatibilidad futura de `block 0.1.6` en macOS.
- Pasaron seis pruebas de ventana con xcb en Xvfb y otras seis con
  Wayland en Weston anidado. Se repitió el [ensayo de síntesis](../LECTORES.md#síntesis-local-de-voz)
  en ambos perfiles. Las trazas de estados y consultas coincidieron byte
  a byte con el [control](../orca/unicode/unicode.json). Se completaron
  los cinco mensajes en cada perfil. No hubo escucha humana.

## Recorridos de la revisión 5045952

Se ejecutaron los 46 pasos con el [mismo binario](packages.json) en
Xvfb y Sway 1.10.1 anidado con XWayland deshabilitado. En cada perfil,
`check_state.py --qt-input` coincidió con las tres referencias de
VS Code 1.151.1 en gestos, nombre de documento, indicador de cambios,
foco de ventana, portapapeles y huellas de archivos. La prueba de Sway
se repitió completa tras agotar el espacio temporal al iniciar P05.

Porcentaje mediano de píxeles distintos frente a la primera referencia
en las capturas de cada caso, sin máscaras.

| Caso | Pasos | Xvfb | Sway |
|---|---:|---:|---:|
| P01 | 9 | 10,62 % | 12,01 % |
| P02 | 6 | 8,48 % | 10,82 % |
| P03 | 8 | 9,74 % | 11,04 % |
| P04 | 8 | 11,27 % | 12,35 % |
| P05 | 7 | 12,65 % | 12,71 % |
| P06 | 8 | 11,50 % | 11,58 % |

Las 46 capturas en cada perfil superan la variación entre referencias.
La mayor diferencia está en la tabla de atajos de P06, con 21,86 % y
21,92 %. Siguen parciales los seis casos. Las señales de la ventana
no acreditan el foco de cada control ni el estado interno de cada vista.
Ver los resultados de [Xvfb](x11-results.csv) y [Sway](wayland-results.csv)
y las 324 medidas por región en [Xvfb](x11-regions.csv) y
[Sway](wayland-regions.csv).

### Recuperación en Debian 13.8 x64

Se empaquetaron dos veces los mismos ejecutables. Coincidieron los
dos pares de archivos comprimidos y el índice. Esto verifica el
empaquetado en este equipo. Falta repetir la compilación en otro equipo.

La reubicación sin SDK pasó en Xvfb. En el anfitrión la prueba limpia
de Wayland no encontró el complemento fuera de las rutas del sistema.
La recuperación pasó al indicar su directorio con `--plugins` sin
probar la reubicación. Para comprobar ambas operaciones se usó la
[imagen de ejecución](../../../packaging/debian13/check.sh) que incluye
`qt6-wayland` de Debian. El primer intento agotó el espacio al crear
el contenedor. Se liberaron artefactos de compilación y se repitió el
procedimiento completo sin cambiar el editor ni el aislamiento.

La imagen sin SDK, con la raíz de solo lectura y sin red externa, pasó
el arranque reubicado en Xvfb y Weston anidado. En cada perfil se probó
Qt → egui → Qt tanto con el [par actual](packages.json) como con el
[egui anterior](../command-reader/README.md#recuperación-después-de-la-corrección-de-foco)
del índice `56b5fff6`. Las cuatro secuencias de
[guardados y aperturas](recovery.json) coincidieron en los bytes
(6786 → 6787 → 6786) y en las huellas del documento tras cada guardado.
Los doce procesos se cerraron con código cero. Solo se comprueban
archivos guardados. La recuperación de cambios en memoria y las
pruebas en equipos físicos quedan fuera de este ensayo.

### Integración del puente

La [matriz nativa de 5045952](https://github.com/titoluyo/vrs/actions/runs/52905588909)
terminó con diez trabajos aprobados. Se comprobaron el enlace CXX,
las pruebas de Rust y Qt y la instalación en Linux, Windows MSVC,
macOS Apple Silicon e Intel. Los clientes de AppKit y UI Automation
pasaron con el nuevo puente. Estos resultados corresponden a máquinas
de CI. Faltan las sesiones de escritorio físicas, incluido Windows 11.

`python3 scripts/ci_usage.py 52905588909` contabilizó 28 minutos
redondeados con todos los trabajos terminados. Sumados a las dos
[matrices de lectores](../LECTORES.md#pruebas-nativas-y-nombre-de-archivo)
son 80 minutos de runners públicos estándar y 0 USD de cómputo.
La consulta de caché siguió mostrando 13 entradas y 3 157 503 083 bytes.
La entrega posterior de estos resultados omite la CI con `[skip ci]`.
