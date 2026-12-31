# P06 · Selección por palabra y por línea con ratón

Qt anterior (`2a51736`) situaba el cursor al hacer doble clic. Al copiar
sin selección, VRS copiaba la línea con su salto. Al arrastrar se obtenían
partes de palabras. En VS Code 1.151.1 se seleccionan palabras enteras,
incluso al invertir el sentido del arrastre. El triple clic selecciona
una línea, incluido su terminador si existe.

## Comparación

La [sonda](../../mouse_words.py) abre un archivo de texto provisional con
CRLF, oculta la barra lateral para igualar el origen del texto y pulsa
Ctrl+C tras cada gesto. Se verifican el foco de ventana, el portapapeles
y los bytes del proyecto. El ensayo se ejecutó en Linux x64 a 1280 × 800,
96 ppp, con renderizado por software en Xvfb y en Sway anidado sin
XWayland. En cada sesión coinciden los 12 resultados del candidato Qt
6.8.2 con las tres repeticiones de la referencia.

| Gesto | Referencia y Qt actual |
|---|---|
| Doble clic sobre el primer término | `uno` |
| Entre dos espacios | Dos espacios |
| Vocal acentuada | `café` |
| Mitad derecha del punto de `café.foo_bar` | `foo_bar` |
| Dentro del identificador | `foo_bar` |
| Entre signos consecutivos | `++` |
| Acento combinante | `élan` |
| Emoji compuesto | `👩🏽‍💻` |
| A la derecha del texto de la tercera fila | `tres` |
| Triple clic dentro de la primera línea | Primera línea con CRLF |
| Doble clic y arrastre a la derecha | `café.foo_bar` |
| Doble clic y arrastre a la izquierda | `uno  café.foo_bar` |

El [control anterior](before.json) solo coincide en el texto copiado
al hacer triple clic. Para distinguir ese caso de una selección real se
contaron los píxeles de fondo de selección de la primera fila antes de
copiar. En los dos perfiles se obtuvieron 3647 en [VS Code](ref1.png),
0 en [Qt anterior](before.png) y 3224 en [Qt actual](after.png).
Persisten diferencias en la altura, la tipografía y el color del resaltado.
Las [huellas por ejecución](sessions.json) corresponden a las trazas
completas, que se guardan una vez por contenido distinto. Ver la
[referencia](reference.json) y las [pruebas de los informes](../../test_mouse_words.py).

El [adaptador Qt](../../../qt/mouse.cpp) usa el intervalo y la distancia
de doble clic del sistema, el centro del píxel y las coordenadas del
primer gesto. La pulsación de una tecla, la pérdida de foco y los cambios
de documento cancelan la secuencia. Rust [delimita las palabras](../../../crates/editor/src/words.rs)
por grafema con los separadores del teclado. En un límite prefiere palabra,
luego puntuación y luego espacio. La [selección de filas](../../../crates/editor/src/navigation.rs)
respeta el último salto, y el puente valida ambos extremos antes de
activar otra vista. La [prueba Qt](../../../qt/editing_test.cpp) consulta
la selección accesible, la orientación del cursor al invertir el sentido,
el arrastre por líneas y la cancelación mediante teclado.

El [arrastre fuera de la vista](ARRASTRE.md) amplía el ensayo a la
selección de más de una pantalla sin nuevos movimientos del ratón.

## Repetición

Preparar el [entorno de paridad](../../README.md) y la referencia en
`CODE`. Ejecutar en Bash con `perfil=()` para X11 y repetir con
`perfil=(--wayland)` para Sway. Usar `--container` en la referencia solo
si lo exige el contenedor aislado. El control antiguo falla la validación
tras registrar su traza porque carece de la selección por palabra.

```bash
perfil=()
out=$(mktemp -d)
probar_seleccion() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --mouse-words "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_seleccion code "$CODE" "$out/ref$n" || break
done
probar_seleccion qt target/qt/vrs-qt "$out/qt"
```

## Prueba en el escritorio

En una copia compilada de Qt, crear una carpeta temporal en Linux o macOS.
En Windows 11 abrir un archivo temporal equivalente con el ejecutable de
la instalación MSVC.

```bash
prueba=$(mktemp -d)
printf 'uno  café.foo_bar  ++  e\u0301lan\r\ndos  👩🏽‍💻  東京 fin\r\ntres\r\n' > "$prueba/alpha.txt"
target/qt/vrs-qt "$prueba/alpha.txt"
```

Seleccionar con el ratón y copiar en un documento vacío con Ctrl+C y
Ctrl+V (⌘C y ⌘V en Mac). Verificar además que un lector anuncia la
selección, que un clic posterior la cancela y que el arrastre sobre una
segunda línea conserva las dos filas. Registrar sistema, pantalla,
escalado, dispositivo y lector utilizado. Falta validar los escritorios
físicos, los ajustes personalizados de separadores y la segmentación por idioma.

## Comprobaciones de regresión

En Xvfb y Sway anidado, los 46 pasos de P01 a P06 pasaron las
comprobaciones de estado con los tres controles de cada perfil.
Los dos CSV de diferencias por ventana y región coinciden byte a byte
con los del [ensayo previo](../row-widths/README.md) en ambos perfiles.
Se mantienen las diferencias visuales anteriores.

Pasaron las 16 pruebas de CTest en Linux y las de ventana, entrada,
navegación, edición y composición en Xvfb con accesibilidad y en Weston
anidado. El ejecutable cruzado de Windows con MinGW superó la inspección
de instalación y esas cinco pruebas bajo Wine con FreeType. Wine avisó
de la falta de su gestor de menús y del controlador Bluetooth. Las
comprobaciones de Rust para MSVC y ambos Mac excluyeron el puente Qt.
Siguen pendientes las ejecuciones nativas en esos tres destinos.

## Guardado guiado

El [lanzador](../../../scripts/native_editing.py) recibe la ruta del paquete
de [Arch](../../../packaging/arch/README.md#probar-el-ratón-sin-instalar)
o del directorio de instalación de CMake de confianza. Para un prefijo
`target/install` usar el comando correspondiente desde la raíz. El último
directorio de cada prueba debe ser nuevo y quedar fuera del prefijo.

| Escritorio | Comando |
|---|---|
| Linux X11 | `python3 scripts/native_editing.py target/install ensayo-x11 --mouse --linux xcb` |
| Linux Wayland | `python3 scripts/native_editing.py target/install ensayo-wayland --mouse --linux wayland` |
| macOS Intel o Apple Silicon | `python3 scripts/native_editing.py target/install ensayo-mac --mouse` |
| Windows 11 x64 | `python scripts/native_editing.py target/install ensayo-win --mouse` |

Tras el diagnóstico se abre el mismo documento en cinco procesos. Seguir
la secuencia de la terminal sin corregir un gesto fallido. Guardar y cerrar
la ventana cada vez. El programa compara los bytes antes y después, con
los saltos CRLF y la secuencia de acento combinante. Solo crea
`report.json` cuando se completan los cinco pasos.

| Fila | Gesto | Resultado en la fila |
|---|---|---|
| 1 | Doble clic en el identificador, escribir x | `uno  café.x` |
| 2 | Doble clic en café, arrastrar a foo_bar, escribir y | `dos  y` |
| 3 | Doble clic en foo_bar, arrastrar a café, escribir z | `tres z` |
| 4 | Doble clic en el emoji, escribir w | `cuatro  élan  w  fin` |
| 2 | Triple clic en dos y borrar | Desaparece la fila con su terminador |

El [informe](guided.json) corresponde al binario Qt de la comparación
anterior reubicado en Debian 13 x64 sin SDK ni red. Un controlador externo
introdujo los gestos en Xvfb y en Weston anidado. Los tamaños fueron 92,
80, 68, 54 y 46 bytes en ambos recorridos. El lanzador por sí mismo no
inyecta entrada, no lee el portapapeles ni acredita el dispositivo usado.
Falta repetirlo en los cinco escritorios físicos y comprobar los anuncios
con los lectores de pantalla.
