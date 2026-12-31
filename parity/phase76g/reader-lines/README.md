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
Los demás tipos de límite y las consultas de texto anterior y posterior
siguen delegándose en Qt.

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
