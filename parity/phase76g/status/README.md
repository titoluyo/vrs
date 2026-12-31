# 7.6G · Posición, selección y salto desde la barra de estado

En `c64d8c4` la etiqueta de estado usaba la columna UTF-16, omitía el
tamaño de la selección y no respondía al clic. El nuevo botón abre el
mismo comando que Ctrl+G. Al cancelar, el foco vuelve al botón si este
abrió el selector. Enter lo vuelve a abrir. Al confirmar vuelve al editor.

## Medición en Xvfb

El [recorrido](../../status_position.py) escribe una entrada sintética con
dos líneas terminadas en CRLF. Las tres referencias de VS Code 1.151.1
y el candidato se ejecutaron en perfiles nuevos a 1280 × 800, 96 ppp.
Las capturas recogen los últimos 610 píxeles de la barra. Los valores
visibles se revisaron en las imágenes. La prueba automática comprueba el
foco de la ventana, los archivos, el portapapeles y los hashes. El
[test de Qt](../../../qt/navigation_test.cpp) comprueba el foco interno,
el nombre y la acción accesibles, la selección y la revisión.

| Paso | Posición y selección | Code | Qt |
|---|---|---|---|
| Avanzar sobre a y la tabulación | Línea 1, columna 5 | [Referencia](ref1/tab.png) | [VRS](qt/tab.png) |
| Seleccionar e y acento combinado | Columna 9, dos escalares | [Referencia](ref1/accent.png) | [VRS](qt/accent.png) |
| Seleccionar 🌍 | Columna 11, un escalar | [Referencia](ref1/emoji.png) | [VRS](qt/emoji.png) |
| Primera línea con ideograma y emoji unido por ZWJ | Columna 15, doce escalares | [Referencia](ref1/line.png) | [VRS](qt/line.png) |
| Extender sobre CRLF | Línea 2, columna 1, catorce escalares | [Referencia](ref1/multi.png) | [VRS](qt/multi.png) |
| Selección inversa, clic y Escape | Línea 1, columna 1, diecinueve escalares | [Referencia](ref1/cancel.png) | [VRS](qt/cancel.png) |
| Enter, 2, Enter, Mayús+Fin y copiar | Línea 2, columna 4, tres escalares | [Referencia](ref1/jump.png) | [VRS](qt/jump.png) |

En los cuatro ensayos Ctrl+C después de cancelar conservó BASE.
Al confirmar el salto y copiar la segunda línea se obtuvo abc.
Trazas de [Code 1](ref1/states.json), [Code 2](ref2/states.json),
[Code 3](ref3/states.json) y [Qt](qt/states.json).

## Índice progresivo

El [núcleo](../../../crates/core/src/columns.rs) resume por bloque los
escalares Unicode y la contribución a la última línea antes y después
de la primera tabulación. Así se puede reutilizar un bloque aunque una
edición cambie su columna de entrada. Cada extremo se localiza una vez,
sin copiar la selección. Los movimientos siguen respetando grafemas y
los puntos de Qt y LSP siguen en UTF-16. El índice añade tres enteros
por bloque, 24 bytes en x64. La distancia actual entre paradas es cuatro.

Se comparó el [ejemplo measure](../../../crates/core/examples/measure.rs)
en release con `advance` sobre Debian 13 x64, CPU lógica 2. Por archivo
se alternó el orden entre seis rondas de control y candidato. Se repitió
cada patrón UTF-8 hasta 10 MiB, completando el sobrante con puntos.
Las [muestras](times.csv) incluyen el pico de RSS del proceso. Se indica
la mediana de cada serie, incluido el p95 de las 40 inserciones por ronda.

| Patrón | Índice en ms | p95 de edición en µs | Pico RSS en KiB |
|---|---:|---:|---:|
| `a\tb e\u0301 🌍月🧑‍💻\r\n` | 47,42 → 48,57 | 156 → 159,5 | 11594 → 11710 |
| `東京🌍e\u0301 🧑‍💻 ` | 48,27 → 49,71 | 153 → 145 | 11600 → 11692 |
| `let x = 123;\n` | 6,26 → 5,89 | 127,5 → 128,5 | 11568 → 11674 |

Las series tienen dispersión. En la cuarta ronda con tabulaciones el
índice tardó 74,15 ms y el p95 alcanzó 242 µs. Estas mediciones cubren
el núcleo. La latencia hasta presentar la ventana requiere otro ensayo.

## Flujos y diferencias visuales

En cada perfil pasaron los 46 pasos frente a las tres referencias. Frente
al [control anterior](../units/README.md) solo cambió la región de estado
entre las 324 medidas. Las diferencias de píxeles siguen abiertas.

| Perfil | Mediana de la barra | P05 tras el salto | P06 al seleccionar | Mediana de la ventana |
|---|---:|---:|---:|---:|
| [Xvfb](x11/regions.csv) | 4,841 → 4,723 % | [5,208 → 4,949 %](x11/jump.png) | [5,596 → 6,531 %](x11/selection.png) | [10,775 → 10,769 %](x11/results.csv) |
| [Sway anidado](wayland/regions.csv) | 7,046 → 7,112 % | [13,052 → 12,793 %](wayland/jump.png) | [13,555 → 13,621 %](wayland/selection.png) | [11,712 → 11,715 %](wayland/results.csv) |

La selección de P06 ya indica tres caracteres. Persisten diferencias en
los iconos, el espaciado y la descripción de la sangría. VRS muestra
`Tab Size: 4` porque inserta un tabulador literal. Mostrar `Spaces: 4`
implicaría que Tab inserta espacios. La opción para configurarlo sigue
pendiente.

Pasaron 151 pruebas Rust incluidas las de integración, 131 de Python,
15 de CTest en Linux y diez ejecutables Qt por sesión en Xvfb y Weston
anidado con geometría a cuatro escalas. Rust se comprobó sin el puente
para Windows MSVC y ambos macOS. La compilación cruzada GNU de Windows
incluyó Qt y CXX. En [Wine 10](wine.json) pasaron 25 pruebas del puente,
14 de Qt y tres recorridos de recuperación. Siguen pendientes la ejecución
nativa en Windows 11 y ambos macOS y las sesiones gráficas físicas.

## Reproducción

Usar el entorno de [paridad de Linux](../../README.md) y rutas de salida
nuevas. Para Code solo se admite `--container` en un contenedor aislado
que requiera la opción.

```sh
for n in 1 2 3; do
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/status_position.py code "$CODE" "target/status/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/status_position.py qt target/qt/vrs-qt target/status/qt
```
