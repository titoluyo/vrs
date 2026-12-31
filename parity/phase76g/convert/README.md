# 7.6G · Convertir la sangría de un documento en P06

En la [etapa anterior](../spaces/README.md) el usuario podía elegir un
ancho y un modo de inserción. Ahora también puede reescribir la sangría
existente desde F1 o el indicador de la barra de estado. Los comandos
`editor.action.indentationToSpaces` y `editor.action.indentationToTabs`
están registrados sin atajo predeterminado. La paleta admite el título
en inglés, el nombre en español y el identificador.

El [modelo de Rust](../../../crates/editor/src/indent.rs) usa el ancho
actual de 2, 4 u 8. Cada tabulador inicial se convierte en ese número de
espacios, aunque esté precedido por un espacio. Al convertir a tabuladores
solo se reemplazan grupos completos de espacios consecutivos. Se incluyen
líneas que solo contienen sangría. Se conservan los separadores, los
espacios y tabuladores interiores y los grafemas con marcas combinantes.

Se recorre el texto completo y se preparan únicamente los prefijos que
cambian. El [lote del núcleo](../../../crates/core/src/batch.rs) aplica
un paso de historial y traduce las selecciones de las vistas. Durante la
aplicación se construye temporalmente el tramo entre el primer y el último
cambio. La operación es síncrona. No se midió su latencia en documentos
grandes. El límite de historial sigue aplicándose a la operación completa.
El modo para las inserciones futuras cambia incluso sin sustituciones. En
ese caso se conservan la revisión y la posibilidad de rehacer.

## Repetición

Preparar el [entorno de paridad](../../README.md) y el [ejecutable de
Qt](../../../qt/README.md#construcción-nativa). Usar el perfil de Linux
en inglés. Para las referencias sustituir `qt target/qt/vrs-qt` por
`code "$CODE"` y añadir `--container` solo si lo requiere el entorno
aislado. Usar siempre directorios de salida nuevos.

```bash
out=$(mktemp -d)
export VRS_PRIVATE_XVFB=1
for mode in x11 wayland; do
    args=()
    if [[ $mode == wayland ]]; then args+=(--wayland); fi
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py qt target/qt/vrs-qt "$out/$mode" --convert "${args[@]}" &&
        cmp parity/phase76g/convert/code.json "$out/$mode/states.json" || exit 1
done
```

El [recorrido](../../indent.py) prepara una selección invertida alrededor
de `dos`, un tabulador interior y 🌍. Convierte a espacios, deshace,
rehace, convierte a tabuladores y deshace dos veces. En cada paso guarda
el archivo con CRLF y copia la selección. La [prueba de Omarchy](../../../packaging/arch/README.md#convertir-la-sangría-en-hyprland)
alterna la paleta y el menú del indicador.

Durante la preparación, una lectura en Sway recogió los bytes previos
a la conversión a tabuladores. En otra ejecución se copió la primera
línea completa desde el inicio. La sonda comprueba la selección antes
de convertir, espera el cambio del archivo en cada guardado y sustituye
el contenido previo del portapapeles antes de copiar. Si no consigue
preparar la selección se descarta la sesión sin medirla.

## Resultado del recorrido

Los seis guardados y las seis copias de la selección en Qt coincidieron
con las tres repeticiones de VS Code 1.151.1 en cada perfil. Los ocho
registros finales son idénticos al [JSON de referencia](code.json).
Tras convertir a espacios, la línea de `mixta` conservó cinco espacios.
La conversión a tabuladores dejó un tabulador y un espacio en esa línea.
Al deshacer dos veces se recuperaron los 58 bytes del archivo original.
El SHA-256 del ejecutable Qt de Linux es
`d970b2ee0fec537f3106f1a7acdf308b35ccac1c50152d50a623b352c008410a`.

## Paridad visual y límites

En Linux x64, Qt Widgets 6.8.2 y renderizado por software, los 46 pasos de
estado pasaron contra las tres referencias de cada perfil. Frente al
[control de 7.6G](../widths/README.md), 44 de las 46 capturas conservaron
los mismos píxeles en cada perfil. Cambiaron las dos listas que incorporan
los comandos. La tabla expresa el porcentaje de píxeles de toda la ventana
que difieren de VS Code, antes y después del cambio.

| Perfil | P04 · Paleta | P06 · Tabla de atajos |
|---|---:|---:|
| X11 · [ventanas](x11-flows.csv) · [regiones](x11-regions.csv) | 16,679 → [16,451](x11-palette.png) | 22,216 → [22,084](x11-chord.png) |
| Sway · [ventanas](wayland-flows.csv) · [regiones](wayland-regions.csv) | 16,741 → [16,513](wayland-palette.png) | 22,278 → [22,146](wayland-chord.png) |

En X11 la disminución es menor que la variación observada entre las
referencias. En la región de la barra lateral de P06 la diferencia
aumentó del 22,543 al 22,662 % en ambos perfiles. El catálogo de comandos,
la tabla de atajos y el menú de sangría aún difieren de la referencia.

Las [pruebas del modelo](../../../crates/editor/tests/indent.rs) cubren
los tres anchos, dos vistas, una selección invertida, cambios sin efecto,
CR, LF y CRLF y un cambio después de 40 000 caracteres Unicode con el índice
parcial. La [prueba del puente](../../../crates/qt-bridge/src/tests.rs)
busca en español y comprueba ambos grupos. La [prueba de navegación](../../../qt/navigation_test.cpp)
activa la conversión desde el menú, comprueba el indicador y el cursor,
repite la operación sin modificar el historial y deshace.

Pasaron CTest en Linux y las pruebas de edición y navegación en Xvfb con
xcb y Weston anidado con el complemento Wayland. MinGW compiló el editor
con CXX y pasó la inspección de instalación. Los dos casos también pasaron
en Wine con FreeType, con avisos de winemenubuilder y winebth. Las
comprobaciones cruzadas para Windows MSVC y macOS Intel y ARM cubrieron
Rust sin CXX. Persiste el aviso de compatibilidad futura de `block 0.1.6`.
Quedan pendientes las sesiones gráficas en hardware de los cinco destinos.
