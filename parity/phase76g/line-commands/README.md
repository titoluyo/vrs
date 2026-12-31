# 7.6G · Insertar líneas desde la paleta y consultar las teclas

Los dos comandos de [inserción de líneas](../insert-line/README.md)
se resuelven en el [registro de Rust](../../../crates/commands/src/registry.rs).
Desde la paleta de Qt se pueden buscar por nombre en español o inglés
y por identificador. En egui se pueden localizar por nombre en español
o por identificador. Ambos adaptadores despachan la misma edición.
En el selector de pestañas se conserva Ctrl+Intro para confirmar la elección.

| Comando en la paleta de Qt | Identificador | Linux y Windows | macOS |
|---|---|---|---|
| Insert Line Above | `editor.action.insertLineBefore` | Ctrl+Mayús+Intro | ⌘+Mayús+Intro |
| Insert Line Below | `editor.action.insertLineAfter` | Ctrl+Intro | ⌘+Intro |

## Comprobación manual con Qt

1. En un archivo temporal, selecciona parte de una línea. Pulsa F1 y
   busca `Insert Line Below`. Haz clic en el engranaje de la fila.
2. Comprueba que se muestra la asignación en la tabla y que el documento
   sigue intacto. Con el foco en el filtro, pulsa Alt+K y después Ctrl+Intro.
   Debe quedar visible una única fila. Borra la consulta con el botón de
   limpieza y repite con Intro del teclado numérico si está disponible. En macOS usa Opción+K y ⌘+Intro.
3. Pulsa Escape y comprueba la selección. Pulsa F1, escribe `Insertar línea
   encima` y confirma con Intro. Debe aparecer una línea encima del cursor.
   Deshaz la edición y comprueba que se recupera la selección.

## Repetición en Linux

Usa el [entorno de pruebas](../../README.md) y un [ejecutable de Qt
en release](../../../qt/README.md#construcción-nativa). Repite con la
referencia de VS Code 1.151.1 usando `code "$CODE"` y un directorio nuevo.
Añade `--container` solo para Code en un contenedor aislado que lo requiera.
Para comprobar la paleta y los atajos de egui usa `vrs target/release/vrs-desktop`
con `indent.py`.

```bash
set -e
out=$(mktemp -d)
sesion_vrs() {
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' python3 "$@"
}
for profile in x11 wayland; do
    flags=()
    if [[ $profile == wayland ]]; then flags+=(--wayland); fi
    sesion_vrs parity/quick_files.py qt target/qt/vrs-qt "$out/$profile-tabla" \
        --line-bindings "${flags[@]}"
    for mode in line-palette insert-lines; do
        sesion_vrs parity/indent.py qt target/qt/vrs-qt "$out/$profile-$mode" \
            "--$mode" "${flags[@]}"
        cmp "$out/$profile-$mode/states.json" parity/phase76g/insert-line/reference.json
    done
done
```

## Resultados locales

En Linux x64 con Xvfb y Sway anidado se ejecutaron tres referencias de
VS Code 1.151.1 por perfil desde F1. En ambos perfiles Qt 6.8.2 y egui
reprodujeron los 11 casos desde F1 y desde el teclado. En cada caso se
compararon cuatro guardados con los [bytes de referencia](../insert-line/reference.json).
Se comprobó la posición del cursor con una marca y la recuperación del
original con dos operaciones de deshacer. Se registraron las [huellas
de los ejecutables y de cada recorrido](samples.json).

En [b22fe42](before.json) la consulta desde el engranaje no devolvía la
asignación. En las dos repeticiones de [Qt](qt.json) por perfil coinciden
la tecla y el identificador con las tres de [VS Code](reference.json).
Se conserva el contenido de los archivos y al volver a `alpha.txt` se
puede copiar `inicio`. Difieren la presentación del JSON y la condición
de activación. Qt devuelve `editorTextFocus`. VS Code añade
`&& !editorReadonly`. Falta modelar la edición de solo lectura en VRS.

### Diferencias visuales

Capturas de X11 para el comando de inserción encima en la
[paleta de Qt](palette.png), la [tabla de Qt](table.png) y la
[tabla de VS Code](code.png). En las [medidas por región](regions.csv),
0 corresponde a encima y 1 a debajo. Se compara con la primera referencia
de cada perfil y se toma la mayor diferencia entre pares de referencias
como control.

| Región | b22fe42 | Qt actual | Control máximo |
|---|---|---|---|
| Tabla filtrada | 49,16–49,70 % | 4,24–5,47 % | 1,19 % |
| Fila de la paleta | 43,06–43,09 % | 19,56–20,20 % | 0,86 % |

En ambos perfiles Qt superó el control de estado de los 46 pasos. De
46 medidas de ventana y 324 regionales por perfil, solo cambiaron la
ventana y tres regiones de [P06 chord](flow.csv). La diferencia global
de ese paso bajó del 22,02 al 21,88 % en X11 y del 22,08 al 21,94 % en
Wayland. Sigue pendiente la paridad visual.

### Incidencias de medición

En el [piloto](pilot.csv), a los 1,4 segundos de abrir la tabla aún podía
aparecer la lista completa de VS Code en Wayland. La variación entre
referencias llegó al 50,18 %. Ahora se espera la asignación copiada antes
de capturar, con un máximo de cinco intentos. Se descartó otra referencia
de X11 que devolvió `insertSnippet` antes de activar el archivo. El ensayo
comprueba foco y título antes de abrir F1. Se observaron avisos transitorios
`BadWindow` en X11.

Dos intentos en egui encontraron el indicador de cambios mientras se
actualizaba el título. El ensayo espera hasta tres segundos para comprobar
el título tras guardar. En otro intento en X11 el guardado de
`above_spaces` dejó el archivo sin cambios. Se desconoce la causa.
Las repeticiones completas recuperaron los bytes esperados.
El [ensayo posterior con Ctrl+S inmediato](../save-burst/README.md)
reprodujo el síntoma al agrupar Intro y Ctrl+S en un mismo fotograma.

### Alcance de las pruebas

Pasaron 242 pruebas Rust del workspace con rust-analyzer, una del
laboratorio, 327 de Python, formato, Clippy, arquitectura, actionlint y
16 de CTest. Edición y entrada pasaron en Xvfb y Weston anidado. Rust se
comprobó en cruzado para ambos Mac y Windows MSVC sin el puente.
Persiste el aviso de compatibilidad futura de `block 0.1.6` en macOS.
Se inspeccionó la instalación cruzada MinGW con CXX y pasaron edición
y entrada bajo Wine con FreeType, con avisos de winebth y winemenubuilder.

Esta entrega reserva Actions para hitos críticos. Siguen pendientes la
ejecución nativa del cambio en Windows 11 y ambos Mac, las combinaciones
con ⌘ y las sesiones gráficas físicas de los cinco destinos.
