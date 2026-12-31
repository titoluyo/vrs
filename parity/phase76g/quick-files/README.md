# 7.6G · Archivos por abreviatura en P04

La [entrega siguiente](../path-rows/README.md) amplía el filtro de
carpetas y modifica la presentación de las filas. Aquí se conserva
la medición original.

En Ctrl+P, la [versión 2a935a9](before.json) solo encontraba subcadenas.
Las primeras cinco consultas dejaban el proyecto sin documento activo.
La última abría `aa-scope.rs` en lugar de `scope.rs`. Ahora las seis
abren el mismo archivo que [VS Code 1.151.1](code.json).
La [traza de Qt](qt.json) incluye el título de la ventana, su foco
y el contenido copiado mediante Ctrl+Inicio, Mayús+Fin y Ctrl+C.

| Consulta | Archivo abierto | Texto copiado |
|---|---|---|
| `qbp` | `tools/QueryBitmapParser.rs` | parser |
| `qoprs` | `src/quick_open.rs` | quick |
| `lvt` | `docs/log-view.ts` | log |
| `src/qo` | `src/quick_open.rs` | quick |
| `cldr` | `src/café-loader.rs` con acento combinado | loader |
| `scope.rs` | `tools/scope.rs` | scope |

## Orden y límites

Rust compara en minúsculas y prioriza nombre o ruta exactos, prefijo
del nombre, subcadena del nombre, caracteres del nombre en orden y
finalmente ruta. Para abreviar una ruta se incluye el separador.
Windows admite también la barra de `src/qo`. Se abre la ruta original.
El filtro conserva hasta cien índices, deshace empates por ruta nativa y
compara cada lote de hasta 512 rutas con los mejores resultados anteriores.
Al cambiar de consulta vuelve a evaluar todo el inventario. Sin consulta, Qt sigue dando
prioridad a los archivos recientes del grupo entre los resultados.

Al llegar otro lote, Qt sigue el mejor resultado hasta que se usan las
flechas. Desde entonces intenta conservar la fila elegida por etiqueta
mientras siga disponible. Editar la consulta restablece la selección.
La prueba de Rust incluye una coincidencia exacta posterior a 150
resultados parciales. CTest comprueba flecha abajo, cambio de consulta,
aceptación y foco del editor.

P04 sigue parcial. Al buscar `scope.rs`, el [selector anterior](before.png)
elegía el archivo prefijado. [Qt](qt.png) ya coloca el nombre exacto en
primera posición. [Code](code.png) ofrece además `src/quick_open.rs`
como tercera opción. La secuencia se puede formar combinando la carpeta
con el nombre. Qt requiere aquí un separador explícito. También difieren
la presentación de la ruta, los iconos y el resaltado de coincidencias.
El filtro conserva las diferencias entre formas Unicode compuestas
y descompuestas.

## Reproducción

Con el [entorno de paridad](../../README.md), ejecutar la
[sonda](../../quick_files.py) en carpetas de salida nuevas. Para la
referencia sustituir `qt target/qt/vrs-qt` por `code "$CODE"` con el
ejecutable real. Usar `--container` solo para Code en un contenedor
aislado que lo requiera.

```sh
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/quick_files.py qt target/qt/vrs-qt target/quick-x11
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/quick_files.py qt target/qt/vrs-qt target/quick-wayland --wayland
cmp parity/phase76g/quick-files/qt.json target/quick-x11/states.json
cmp parity/phase76g/quick-files/qt.json target/quick-wayland/states.json
```

Las consultas alternan archivos para que una apertura fallida no pueda
pasar por conservar el documento anterior. Durante la preparación, una
espera fija de 800 ms llegó a registrar el título anterior en Electron.
La sonda ahora espera hasta cuatro segundos por el título esperado y
comprueba al final los [hashes del proyecto](initial.json).

## Último lote de 512 rutas

El [ensayo](bench.rs) en Linux x64 con rustc 1.101.0 y Xeon Platinum
8573C compara el mismo algoritmo al llegar las últimas 512 de 50 000
rutas. Un filtro arranca vacío y otro ya evaluó 49 488. La última
ruta es la coincidencia exacta de `qo`. Se exige igualdad de todas
las filas. Se alterna el orden de ejecución y se descarta la ronda
cero de las [muestras](batches.csv). Mediana y p95 por rango más
próximo en microsegundos sobre las veinte rondas restantes.

| Consulta | Filtro nuevo p50 | p95 | Incremental p50 | p95 |
|---|---:|---:|---:|---:|
| `qo` | 12 393 | 14 632 | 136 | 204 |
| `open` | 10 670,5 | 15 122 | 134 | 223 |
| `zzzz` | 11 498 | 16 182 | 84 | 110 |

```sh
rustc -O --edition 2024 parity/phase76g/quick-files/bench.rs -o target/quick-bench
target/quick-bench > target/quick-batches.csv
```

La medición excluye disco, puente y repintado. Al cambiar la consulta
se paga el recorrido completo, incluso cuando ya había cien resultados
parciales. La versión anterior podía detenerse antes a costa de perder
un nombre exacto. La latencia de escritura en proyectos mayores queda
pendiente de medición en escritorio.

## Cobertura

- Las tres ejecuciones de referencia por perfil produjeron el mismo
  JSON en Xvfb y en Sway anidado sin XWayland. Ambos perfiles coincidieron
  entre sí también para el Qt anterior y para el nuevo. Se conservan
  una traza por versión y las capturas del último filtro en Xvfb.
- Los 46 pasos habituales de Qt pasaron contra cada uno de los tres
  controles por perfil. Los CSV de regiones y diferencias fueron idénticos
  a los de [Xvfb](../spaces/x11/regions.csv) y [Sway](../spaces/wayland/regions.csv)
  de la entrega de sangría. Las seis consultas nuevas son adicionales.
- En Linux pasaron 180 pruebas del workspace con las opcionales,
  176 de Python, las 15 de CTest y el arranque de la instalación temporal.
  Se repitió navegación con xcb en Xvfb y Wayland en Weston anidado.
- Se comprobó Rust sin el puente para macOS Intel y arm64 y Windows x64
  MSVC. Cargo advierte de incompatibilidad futura en `block 0.1.6`.
  Se verificó también el paquete cruzado MinGW x64. Navegación pasó en
  Wine con FreeType. Wine avisó de fallos de su creador de menús y del
  controlador Bluetooth.
- Como diagnóstico independiente, en una copia temporal de Linux se
  activaron las ramas de macOS de las teclas de Rust y los condicionales
  de Qt para entrada, ventana y sus pruebas. Pasaron 77 pruebas de Rust
  de comandos, escritorio y puente, y 14 de CTest. Esta simulación no
  reproduce AppKit ni el sistema de archivos de un Mac. Quedan pendientes
  las ejecuciones nativas de macOS y Windows 11 y las pruebas de escritorio
  real de G. Se mantiene egui para recuperación.
