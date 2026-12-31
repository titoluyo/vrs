# 7.6G · Insertar una línea sin sustituir la selección

En el editor de texto, Ctrl+Intro inserta una fila debajo del cursor y
Ctrl+Mayús+Intro la inserta encima. En macOS se usa ⌘ en ambas combinaciones.
El [resolvedor de Rust](../../../crates/commands/src/lib.rs) conserva
el comportamiento de Intro normal, la composición y los campos de búsqueda.

Cuando hay una selección, decide el extremo en el que está el cursor.
El [modelo](../../../crates/editor/src/indent.rs) conserva el texto y
continúa la sangría de la fila que precede a la nueva. Encima de la
primera fila coloca el cursor en la columna cero. En archivos con
terminadores mezclados evita fusionar un CR aislado con un LF. Para el
texto plano aplica la misma normalización de sangría que [Intro](../enter/README.md).

El [historial](../../../crates/core/src/batch.rs) conserva en el mismo
cambio la selección inicial y la posición final del cursor. Al deshacer
restaura la orientación. Al rehacer recupera la posición de escritura.
Las demás vistas trasladan sus anclas por el desplazamiento del texto.
El coste de los datos del cursor se incluye en el límite del historial.

## Prueba manual

En un archivo temporal de texto plano escribe dos líneas. Empieza la
primera con dos espacios y la segunda con cuatro. Desde la segunda pulsa
Ctrl+Mayús+Intro. Escribe una letra. Debe quedar entre ambas líneas con
dos espacios delante. Deshaz dos veces y pulsa Ctrl+Intro en mitad de la
segunda línea. La línea nueva debe quedar al final con cuatro espacios.
Prueba también con una selección que vaya en cada dirección.

## Repetición en Linux

Usa el [entorno de paridad](../../README.md) y el [ejecutable Qt en
release](../../../qt/README.md#construcción-nativa). Para VS Code 1.151.1
usa `code "$CODE"`. Para probar la recuperación con egui usa
`vrs target/release/vrs-desktop`. Cambia los dos argumentos de aplicación
y ejecutable en el ejemplo y utiliza un directorio nuevo en cada sesión.
La opción `--container` se reserva para la referencia en un contenedor aislado.

```bash
out=$(mktemp -d)
for profile in x11 wayland; do
    flags=()
    if [[ $profile == wayland ]]; then flags+=(--wayland); fi
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py qt target/qt/vrs-qt "$out/$profile" \
        --insert-lines "${flags[@]}" || break
    cmp "$out/$profile/states.json" parity/phase76g/insert-line/reference.json || break
done
```

## Evidencia local

Se probaron inicio y fin de archivo, tabulaciones, espacios, mezcla de
ambos, una línea en blanco y selecciones de varias líneas en ambos sentidos.
En cada caso se guardó el texto tras el atajo y después de escribir una
`x` para identificar el cursor. Se comprobó que el primer deshacer retiraba
la marca y que el segundo recuperaba el archivo CRLF byte a byte.

| Perfil Linux x64 | VS Code 1.151.1 | Qt 6.8.2 | egui |
|---|---|---|---|
| X11 en Xvfb | 3 recorridos completos | 11/11 | 11/11 |
| Wayland en Sway anidado sin XWayland | 3 recorridos completos | 11/11 | 11/11 |

El [registro de sumas](samples.json) identifica los ejecutables y la
[traza común](reference.json). La revisión de los metadatos es la base
`3e9bc35` sobre la que se compiló el cambio. El ejecutable Qt anterior
falló en ambos perfiles al intentar insertar encima de la primera línea.
Se descartaron dos intentos de referencia en Sway. En uno persistió el
indicador de cambios tras guardar la marca y en otro el primer guardado
no modificó el archivo. Se repitieron en sesiones nuevas con los mismos
límites de espera. En X11 se observaron avisos de ventana transitoria
`BadWindow`. Las sesiones contabilizadas completaron todos los guardados.

En ambos perfiles los 46 pasos de Qt pasaron el control de estado frente
a las tres referencias. Los 46 resultados por ventana y las 324 medidas
regionales de cada perfil coinciden con los de la [entrega de la
paleta](../palette-hover/README.md). Se mantienen sus diferencias
visuales. Estos atajos se resuelven en el editor. La [entrega
posterior](../line-commands/README.md) incorpora la tabla y la paleta.

Pasaron 240 pruebas Rust del workspace con rust-analyzer, una del
laboratorio, 323 de Python, formato, Clippy, arquitectura, actionlint
y 16 de CTest. Edición y navegación pasaron también en Xvfb y Weston
anidado. Se comprobó la compilación cruzada de Rust para ambos Mac y
Windows MSVC sin el puente. Persiste el aviso de compatibilidad futura
de `block 0.1.6` en macOS. La instalación cruzada MinGW con CXX pasó
la inspección. Edición y navegación pasaron bajo Wine con FreeType,
con avisos de winemenubuilder y winebth.

Esta entrega intermedia se valida en el workspace y se publica omitiendo
Actions para reservar la cuota. Falta la validación nativa del cambio en
Windows 11, macOS Intel y Apple Silicon y las pruebas gráficas físicas
en los cinco destinos.
