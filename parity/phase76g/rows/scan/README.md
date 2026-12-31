# 7.6G · Separar filas de texto Unicode

El control `09e3f88` vuelve a recorrer los grafemas del último bloque
para encontrar el inicio de una fila, incluso cuando el bloque termina
justo en ese salto. Después busca el siguiente CR o LF carácter por
carácter. Ambas operaciones se repiten al pedir las filas de la ventana.

El [índice](../../../../crates/core/src/index.rs) puede sumar el bloque
completo si llega a la fila solicitada con columna UTF-16 cero. Si el
bloque contiene más texto de esa fila o saltos posteriores, recorre
sus grafemas hasta el inicio buscado. Los límites de bloque respetan
el grafema completo de CRLF.

El [modelo de edición](../../../../crates/editor/src/navigation.rs)
localiza CR o LF con `memchr2` y comprueba el corte con
`split_at_checked`. Los dos valores ASCII solo pueden aparecer en
fronteras de caracteres UTF-8. La detección del primer salto al abrir
también utiliza esta función. Se declara en el editor la dependencia
`memchr` 2.8.4 ya presente en los dos productos. Se mantienen los
límites de las crates, la API del puente y los contadores en grafemas.

El [ensayo posterior de Fin](../keys/README.md) investiga la diferencia
de latencia observada aquí con la indexación en curso.

## Coste del modelo

Linux x64, Xeon Platinum 8573C, Rust 1.101.0 en release. El
[ejemplo viewport](../../../../crates/editor/examples/viewport.rs)
copia 32 filas del centro de 10 MiB ya indexados. Comprueba cada copia.
Se ejecutaron tres vueltas rotando el orden de las versiones A, B y C.
A es el control, B cambia solo `crates/core/src/index.rs` y C incorpora
ambos cambios. Cada proceso descarta el calentamiento y alterna seis
rondas con posiciones y sin ellas. Medianas de las 18 observaciones por
celda, en microsegundos por ventana, a partir de [model.csv](model.csv).

| Consulta | Bytes por fila | A | B | C | Reducción de A a C |
|---|---:|---:|---:|---:|---:|
| Solo texto | 128 | 62,44 | 22,71 | 17,51 | 71,96 % |
| Solo texto | 4096 | 206,93 | 143,47 | 15,51 | 92,50 % |
| Solo texto | 65 536 | 2251,00 | 3016,16 | 220,76 | 90,19 % |
| Con posiciones | 128 | 95,78 | 56,48 | 50,20 | 47,59 % |
| Con posiciones | 4096 | 1352,17 | 1348,64 | 1128,37 | 16,55 % |
| Con posiciones | 65 536 | 21 448,30 | 21 680,45 | 18 969,09 | 11,56 % |

Los tamaños regulares favorecen la coincidencia con límites de bloque.
El índice por sí solo dio tiempos mayores en las filas de 65 536 bytes.
En esas filas domina el efecto de buscar los separadores. Con posiciones
hay que contar los grafemas de cada fila. La prueba excluye CXX, la
composición visual y el repintado.

## Insertar y pulsar Fin en Qt

La [sonda de entrega síncrona](../../../../qt/width_bench.cpp) mide
la inserción al principio de una fila ya medida y el salto al final.
Comprueba la columna UTF-16, el tamaño del documento, el rango de la
barra y la recuperación tras deshacer. El [lanzador](../../../width_edits.py)
comprueba los bytes originales en disco. Usa Qt 6.8.2 en release,
Xvfb y Sway anidado sin XWayland, con el [documento variado](../../../varied.py)
de 160 filas de 65 536 bytes. Son cuatro pares de procesos en orden alterno
y 12 ciclos por proceso. Tiempos de la suma en ms. El p95 es el valor 46
de los 48 tiempos ordenados. Esta sonda excluye el repintado.

| Serie | Mediana A | Mediana C | p95 A | p95 C |
|---|---:|---:|---:|---:|
| [X11](x11.json) | 6,568 | 6,367 | 12,059 | 10,752 |
| [Wayland](wayland.json) | 7,017 | 7,137 | 10,379 | 12,588 |
| [Wayland con carga](wayland-2.json) | 7,175 | 6,956 | 23,539 | 19,693 |
| [Wayland repetido](wayland-3.json) | 6,676 | 6,464 | 10,493 | 12,461 |
| [Wayland con afinidad](wayland-4.json) | 6,658 | 6,577 | 9,231 | 12,752 |
| [Wayland con afinidad repetido](wayland-5.json) | 6,969 | 6,836 | 10,891 | 12,625 |

La segunda serie de Wayland coincidió al inicio con el final de una
compilación cruzada. Se conserva por separado. La cuarta y quinta usaron
las CPU lógicas 1 y 3. En las cuatro series sin carga de compilación
se repitió el aumento del p95. Agrupando esos 192 ciclos por versión,
la mediana pasó de 6,684 a 6,736 ms y el p95 de 10,604 a 12,625 ms.
El primer ciclo de cada proceso tuvo una mediana de 10,436 y 11,811 ms.
En los otros 176 el p95 aún pasó de 8,870 a 10,311 ms.

En las series [6](wayland-6.json), [7](wayland-7.json), [8](wayland-8.json)
y [9](wayland-9.json) se invirtieron los dos argumentos de la sonda,
manteniendo la afinidad. En esos cuatro informes `before` identifica C y
`after` identifica A, según las huellas de los ejecutables. Al agrupar
estos 192 ciclos por versión, la mediana pasó de 6,693 a 7,037 ms y
el p95 de 12,473 a 11,365 ms. El incremento del p95 se repitió en dos
de esas cuatro series. En las ocho series sin compilación concurrente
el p95 agrupado subió de 11,199 a 12,401 ms. La dispersión y el cambio
de signo al invertir el orden impiden dar por resuelto el coste de esta
secuencia en Wayland. Las dos versiones conservaron el rango horizontal
en los 960 ciclos de las diez series, incluyendo X11.

## Respuesta visible en Wayland

Se repitió el [ensayo completo de edición](../README.md#primera-edición-en-wayland)
con los dos productos release. En los [ocho pares de procesos](recheck.jsonl)
se alternó el orden. Se usaron perfiles nuevos con Aurora, el mismo
archivo variado y Sway anidado. El control usa el ejecutable del
[ensayo de recuperación](../../guided/conflict.json), idéntico al de
`09e3f88`. El p50 y el p95 usan 160 teclas por versión. Las demás columnas
son medianas de ocho procesos. Los tiempos están en ms.

| Versión | Primera edición | Tecla p50 | Tecla p95 | AvPág | CPU % | Pico RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| A | 346,56 | 55,18 | 74,65 | 132,82 | 10,28 | 60,84 |
| C | 359,92 | 55,38 | 73,61 | 106,63 | 9,67 | 60,59 |

Los 16 guardados conservaron todos los bytes originales después de la
`z` inicial. La primera edición incluye el arranque y la detección de la
ventana. Subió 13,36 ms en la mediana. Ninguna métrica superó el máximo
del control en las ocho rondas. La sonda observa los píxeles del servidor
X bajo el compositor anidado. Mide la respuesta de escribir y borrar.
El salto con Fin se midió por separado y su p95 requiere seguimiento.

## Corrección y portabilidad

Las pruebas del [índice](../../../../crates/core/tests/progressive.rs)
sitúan el segundo salto en los límites de 4095, 4096 y 4097 bytes.
Comprueban posiciones en bytes y en grafemas antes y después de insertar
un emoji compuesto y deshacer. Las del [modelo](../../../../crates/editor/tests/editing.rs)
verifican CR, LF y CRLF después de una línea Unicode larga y comprueban
que leer la ventana desde la primera fila conserva el progreso del índice.

Pasaron formato, Clippy, 263 pruebas Rust del workspace con rust-analyzer,
una de Rust del laboratorio, 460 de Python, arquitectura y actionlint. En Linux pasaron
las 19 pruebas de CTest tanto con Qt 6.8.2 como con 6.10.3. Se comprobó
la compilación cruzada de los objetivos de `vrs-core` y `vrs-editor`
con `cargo check --locked --all-targets` para macOS Intel, macOS ARM64
y Windows x64 MSVC. Esta revisión intermedia se valida localmente con
`[skip ci]`. Faltan mediciones en equipos físicos y validación nativa de
esta revisión en macOS y Windows 11.

## Repetición

Desde la raíz de esta entrega con el [entorno de Linux](../../../README.md)
y las dependencias de [Qt](../../../../qt/README.md), usar copias separadas
para el control, el índice aislado y el candidato. El siguiente ejemplo
compila las tres versiones del modelo y las dos de escritorio.

```bash
set -eu
out=$(mktemp -d)
for variant in before index after; do
  rev=09e3f88
  if [ "$variant" = after ]; then rev=HEAD; fi
  src="$out/$variant"
  mkdir "$src"
  git archive "$rev" | tar -x -C "$src"
  if [ "$variant" = index ]; then
    cp crates/core/src/index.rs "$src/crates/core/src/index.rs"
  fi
  (cd "$src" && cargo build --locked --release -p vrs-editor --example viewport)
  if [ "$variant" != index ]; then
    cmake -S "$src/qt" -B "$src/build" -DCMAKE_BUILD_TYPE=Release
    cmake --build "$src/build" --target vrs-qt width-bench --parallel 2
  fi
done
for order in "before index after" "index after before" "after before index"; do
  for variant in $order; do
    echo "$variant"
    "$out/$variant/target/release/examples/viewport"
  done
done
for profile in x11 wayland; do
  flags=()
  if [ "$profile" = wayland ]; then flags+=(--wayland); fi
  xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/width_edits.py "$out/before/build/width-bench" \
      "$out/after/build/width-bench" "$out/$profile.json" "${flags[@]}"
done
PYTHONPATH="parity:${PYTHONPATH:-}" xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/phase76g/rows/recheck.py "$out/before/build/vrs-qt" "$out/after/build/vrs-qt"
```

Para repetir la serie de entrega con afinidad, anteponer `taskset -c 1,3`
a `xvfb-run` en un equipo que permita esas dos CPU lógicas y elegir
un nombre de salida nuevo para cada serie.
