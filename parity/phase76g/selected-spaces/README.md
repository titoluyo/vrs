# P06 · Espacios y tabuladores seleccionados

La [sonda](../../selected_spaces.py) abre un archivo temporal con CRLF,
espacios finales, tabulaciones, un acento combinado y un emoji. Comprueba
el foco, la selección copiada y el contenido en disco. Las marcas aparecen
al seleccionar y desaparecen con Ctrl+Inicio. La prueba también busca
interrupciones del fondo entre filas en seis píxeles de control.

| Paso | Puntos observados | Flechas observadas | Ctrl+C |
|---|---:|---:|---|
| [Inicio](start.png) | 0 | 0 | Primera fila con CRLF |
| [Derecha y cuatro veces Mayús+Derecha](partial.png) | 3 | 0 | Un espacio, la letra b y dos espacios |
| [Ctrl+A](all.png) | 11 | 3 | Documento completo |
| [Ctrl+Inicio](clear.png) | 0 | 0 | Primera fila con CRLF |

Hay cuatro tabuladores. La bombilla de acciones de VS Code puede cubrir el
primero. Se excluye solo del conteo de flechas. La comparación RGB incluye
esa zona. Las coordenadas y el contraste del detector corresponden al perfil
Linux de referencia con tema oscuro y escala 100 %.

## Comparación

Se ejecutaron tres controles de VS Code 1.151.1, el binario de Qt de
`669d383` y el nuevo en cada perfil Linux x64. Los diez recorridos produjeron
la [misma traza](states.json). Los [resultados](sessions.json) incluyen los
SHA-256 de los binarios, el archivo y la traza, y los recuentos por paso.
El control anterior copiaba bien el texto pero dejaba huecos entre filas
y no mostraba las marcas.

Píxeles distintos al seleccionar todo, respecto del primer control de cada
perfil, en el rectángulo de 118 × 76 desde (123, 90). Se contó una vez cada
píxel con algún canal RGB distinto, sin máscaras.

| Perfil | Otros dos controles | [Qt anterior](before.png) | [Qt actual](all.png) |
|---|---:|---:|---:|
| Xvfb | 0 %, 0 % | 23,87 % | 17,77 % |
| Sway anidado sin XWayland | 0 %, 0 % | 23,87 % | 17,77 % |

Se conservan la [referencia](ref1.png) y la [diferencia de Xvfb](diff.png).
La paridad visual es parcial. Cambian los glifos, el redondeo de los
bordes, el icono de acciones rápidas y la posición vertical del fondo.

El [adaptador](../../../qt/selection_marks.h) consulta posiciones en la línea
ya compuesta por Qt y dibuja sobre la selección. El texto de Rust, la
navegación y la composición del IME siguen usando los grafemas originales.
En texto bidireccional se conserva el fondo nativo de Qt porque los extremos
lógicos pueden delimitar varias zonas visuales. Los tramos indivisibles de
más de 8192 unidades UTF-16 conservan el dibujo nativo sin marcas para
evitar repetir búsquedas de cursor sobre varios MiB. La [segmentación](../../../qt/line_layout.cpp)
permite ahora separar espacios consecutivos en filas simples largas.
La [prueba nativa](../../../qt/layout_test.cpp) comprueba las posiciones
antes y después de un corte, el avance parcial del índice, una selección
bidireccional y un espacio que forma parte de un grafema.

## Repetir la comparación gráfica

Seguir la [preparación de paridad](../../README.md). Ejecutar en Bash con
`perfil=()` y luego con `perfil=(--wayland)`. Añadir `--container` a la
invocación de Code solo si lo requiere un contenedor aislado.

```bash
perfil=()
out=$(mktemp -d)
probar_espacios() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --selected-spaces "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_espacios code "$CODE" "$out/ref$n" || break
done
probar_espacios qt target/qt/vrs-qt "$out/qt"
```

Para Hyprland hay una [prueba manual en Omarchy](../../../packaging/arch/README.md#comprobar-espacios-y-tabuladores).

## Tiempo de dibujo

El [microbenchmark](bench.cpp) usa una fila de hasta un millón de unidades
UTF-16, seleccionada de principio a fin. Dibuja el área central visible en
una imagen de 960 × 19 píxeles. Mide el dibujo con composición ya disponible,
sin incluir apertura, cálculo inicial de columnas, entrada ni presentación
en pantalla. Se ejecutó primero el control, luego Qt con marcas, en el mismo
workspace Linux x64 con Qt 6.8.2, g++ y optimización O3. Tras tres dibujos
de calentamiento se guardaron [21 mediciones por patrón](draw.csv) en ns.

| Patrón | Mediana anterior (ms) | Mediana actual (ms) | p95 anterior (ms) | p95 actual (ms) |
|---|---:|---:|---:|---:|
| Espacios | 96,383 | 1,591 | 104,464 | 4,656 |
| Palabras ASCII | 0,104 | 0,198 | 0,184 | 1,419 |
| Tabulaciones | 0,216 | 0,638 | 1,375 | 2,675 |
| Acentos, combinación y emoji | 0,090 | 0,163 | 0,146 | 0,370 |

El p95 es la muestra 20 de 21 ordenadas. El nuevo corte evita componer
una fila de un millón de espacios de una sola vez. En los otros tres
patrones ya segmentados se añade trabajo por cada marca. La mediana sube
hasta 0,422 ms adicionales en el caso de tabulaciones. Los percentiles se
ven afectados por la carga del workspace. Esta medición de una sola fila
no permite concluir que se cumple el presupuesto interactivo de G.

Desde la raíz con las cabeceras y bibliotecas de Qt visibles para pkg-config,
se pueden repetir ambos dibujos sin cambiar la copia de trabajo.

```bash
out=$(mktemp -d)
for f in line_layout.h line_layout.cpp; do
  git show "669d383:qt/$f" >"$out/$f"
done
medir_fila() {
  c++ -std=c++17 -O3 -DNDEBUG -fPIC -I"$1" -Iqt "${@:3}" \
    parity/phase76g/selected-spaces/bench.cpp "$1/line_layout.cpp" \
    $(pkg-config --cflags --libs Qt6Widgets) -o "$out/$2" &&
    "$out/$2" -platform offscreen >"$out/$2.csv"
}
medir_fila "$out" before -DBEFORE
medir_fila qt after
```

## Regresión y alcance

Los 46 pasos de P01–P06 en Qt pasaron la comparación de estado con los
tres controles de cada perfil. Frente al binario anterior, en cuatro
capturas de P06 aumentó hasta 0,00245 puntos porcentuales la diferencia
RGB de ventana completa, dentro de la variación observada entre controles.
En Sway también cambió la captura de carpeta P02, de 12,03 % a 10,82 %
de diferencia. No se atribuye ese cambio a las marcas.

Pasaron las 19 pruebas de CTest en Linux, la edición con accesibilidad
habilitada en Xvfb y la edición en Weston anidado. Se ejecutaron las
pruebas de Rust, Clippy, formato, arquitectura y las suites de Python.
Es una entrega intermedia local con `[skip ci]`. Quedan pendientes la
matriz nativa de esta revisión y la validación física de entrada, lector
de pantalla, escalado y GPU en X11, Wayland, macOS Intel y Apple Silicon
y Windows 11. Se conserva egui para recuperación.
