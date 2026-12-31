# 7.6G · Sangría de un bloque en P06

En `558d02e`, Tab y Mayús+Tab podían sustituir varias líneas seleccionadas
por un único tabulador. Ahora cada acción produce una revisión. Deshacer
y rehacer conservan la orientación de la selección. Las demás vistas
trasladan cada extremo según los cambios de su línea. Se mantiene el
perfil de tabuladores de VRS. La prueba posterior de
[sangría por documento](../spaces/README.md) incorpora detección y
configuración por espacios.

## Comparación en Xvfb

El [recorrido](../../indent.py) usa tabuladores, CRLF, acentos, un emoji
y una línea vacía. Incluye la selección hasta el comienzo de la línea
siguiente, una línea completa, una selección parcial y un cursor sin
selección. En cada paso guarda y copia.

En Xvfb a 1280 × 800 y 96 ppp, tres perfiles nuevos de
[VS Code 1.151.1](code.json) produjeron el mismo JSON. En [Qt antes de corregir Copiar](qt.json)
coincidieron los bytes en los doce guardados y las nueve copias con
selección. En `part`, `caret` y `undo_caret` no había selección.
Al pulsar Ctrl+C, Code copió la línea con su terminador y VRS conservó
el portapapeles anterior. P06 sigue parcial. No se compararon píxeles.

Usar el [entorno de paridad](../../README.md) con directorios nuevos.
Añadir `--container` a Code solo en un contenedor aislado que lo requiera.

```sh
for n in 1 2 3; do
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/indent.py code "$CODE" "target/indent/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/indent.py qt target/qt/vrs-qt target/indent/qt
```

## Copia sin selección

En la revisión posterior a `26f76cc`, Ctrl+C y ⌘C sin selección obtienen
del modelo la línea actual y el terminador del documento. La selección
primaria y la consulta de selección del método de entrada mantienen su
semántica. El [ensayo posterior](../paste/README.md) incluye el corte y
el pegado de líneas completas.

Al repetir en Qt los doce pasos anteriores se obtuvo un `states.json`
idéntico a [code.json](code.json), incluidas las tres diferencias anteriores.
Añadiendo `--copy-lines` y usando directorios nuevos se comprobó también
la primera línea con emoji, una línea vacía y una última sin salto.
Los tres controles de VS Code 1.151.1 y Qt coincidieron en el [resultado](lines.json).
El texto copiado de la última línea fue `fin\r\n`. El archivo conservó
`fin` sin salto. Para verificar las dos salidas desde la raíz se puede usar
`cmp target/indent/qt/states.json parity/phase76g/indent/code.json` y
`cmp target/lines/qt/states.json parity/phase76g/indent/lines.json`.

Pasaron 163 pruebas de Rust, 138 de Python, 15 de CTest en Linux,
las diez pruebas Qt por sesión en Xvfb y Weston anidado y la geometría
en cuatro escalas. Se repitieron los 46 pasos con las tres referencias
en Xvfb y Sway anidado. Las tablas de diferencias de ventana y regiones
de [X11](../status/x11/results.csv) y [Wayland](../status/wayland/results.csv)
coincidieron byte por byte con las de la entrega de la barra de estado.
Persisten las diferencias visuales frente a Code. En el [ensayo con
Wine](copy-wine.json) pasaron 27 pruebas del puente, 14 de Qt y los
tres recorridos de recuperación. Siguen pendientes las sesiones físicas.

## Historial y coste de la operación

El [lote](../../../crates/core/src/batch.rs) guarda las posiciones y los
fragmentos modificados. El historial comparte este mapa inmutable con la
operación que traslada los cursores. Para reparar el índice se reconstruye
una vez el tramo entre la primera y la última modificación. El historial
no retiene ese tramo. Un lote que supere por sí solo el límite de 8 MiB
vacía el historial igual que un reemplazo individual. Para varios rangos
la interfaz accesible recibe el aviso general y puede consultar el texto.

Ejecutar `cargo run --locked --release -p vrs-editor --example indent`.
En Linux x64 con Rust 1.101.0 se seleccionaron 10 MiB de UTF-8 con CRLF
antes de cada medición. Las [seis muestras](release.csv) verifican la
sangría y la restauración exacta del archivo y de la selección. Se
excluyen apertura, repintado y memoria transitoria.

| Bytes por línea | Líneas | Mediana de Tab | Mediana de deshacer | Bytes del historial |
|---:|---:|---:|---:|---:|
| 128 | 81 920 | 81,64 ms | 51,87 ms | 4 014 192 |
| 1 048 576 | 10 | 47,25 ms | 42,80 ms | 602 |

La muestra de 197 ms con líneas cortas se obtuvo con otras pruebas en
curso. Son medidas exploratorias del modelo. Queda por validar el
presupuesto de latencia en sesiones gráficas.

Pasaron 160 pruebas de Rust con integración, 138 de Python y 15 de CTest
en Linux. Se ejecutaron diez pruebas Qt por sesión en Xvfb y Weston
anidado y se comprobó la geometría a cuatro escalas. En [Wine](wine.json)
pasaron 26 pruebas del puente, 14 de Qt y tres recorridos de recuperación
con MinGW. Se comprobó Rust para MSVC y ambos macOS sin el puente.
Faltan compilación y ejecución nativas en esos destinos.
