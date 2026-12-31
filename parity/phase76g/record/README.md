# P06 · Buscar un atajo pulsando sus teclas

En [VS Code 1.151.1](../../reference.json) se abrió `alpha.txt` con Ctrl+P
y la tabla de atajos con Ctrl+K Ctrl+S. El botón de teclado activa la
captura. Una segunda pulsación del botón detiene la captura y selecciona
la consulta. Alt+K también permite iniciarla. Mientras se captura, Alt+K
forma parte de la secuencia. Escape devuelve el foco al editor.

La [sonda](../../record_shortcut.py) copia el filtro tras cada consulta y
el documento tras salir con Escape. Antes de copiar establece un valor
testigo, `pendiente`, para detectar una copia fallida. Comprueba además el
título, el foco de la ventana y las [huellas de los archivos](initial.json).
Los cuatro pasos son consecutivos. En la versión previa, el primer clic
cae sobre la zona vacía del campo.

| Pulsaciones | [Referencia](reference.json) | [f3b03b7](before.json) | [VRS Qt](qt.json) |
|---|---|---|---|
| Ctrl+K Ctrl+S | `"ctrl+k ctrl+s"` | pendiente | `"ctrl+k ctrl+s"` |
| Ctrl+W | `"ctrl+w"` | inicio | `"ctrl+w"` |
| Ctrl+K Ctrl+S Ctrl+Mayús+P | `"ctrl+shift+p"` | pendiente | `"ctrl+shift+p"` |
| Ctrl+S y Escape | inicio | inicio | inicio |

Las tres repeticiones de referencia por perfil dieron la misma traza.
Para cada versión de VRS, la traza de X11 coincidió con la de Wayland.
La prueba comprueba el contenido copiado, sin exigir el mismo sufijo
en el título de las aplicaciones.

| Captura de la primera consulta | VS Code | VRS |
|---|---|---|
| X11 en Xvfb | [Referencia](x11-reference.png) | [Qt](x11-qt.png) |
| Wayland en Sway anidado | [Referencia](wayland-reference.png) | [Qt](wayland-qt.png) |

El [control Qt](../../../qt/shortcut_recorder.cpp) consume los eventos
de teclado del filtro, incluidos los de apropiación de atajos.
Descarta repeticiones automáticas y modificadores aislados. La tercera
pulsación inicia otra consulta. Salir desactiva la captura. La
[búsqueda en Rust](../../../crates/qt-bridge/src/picker/keyboard.rs)
admite una secuencia entre comillas o su primera pulsación completa.
Así, `"ctrl+k"` incluye Ctrl+K Ctrl+S, pero `"f1"` no coincide con F12.
En macOS se acepta `cmd` para ⌘ y se distingue de Control.

El catálogo, los contextos, el resaltado de teclas, el botón de borrado
y el orden de los resultados difieren. Falta el botón de ordenación de
la referencia. A 1280 × 800 la sonda pulsa el centro de cada botón de
captura en su posición real, x=1064 en Code y x=1090 en VRS, ambos en
y=154. La tabla de VRS sigue siendo de consulta. Faltan la edición de
asignaciones y las pruebas con otros mapas de teclado y equipos físicos.

La [entrega siguiente](../priority/README.md) incorpora los controles
de orden y borrado. Desde entonces la sonda usa x=1064 para ambos
programas y espera la apertura de `alpha.txt` antes de consultar.

## Accesibilidad

Con Orca en Xvfb se activó y desactivó el botón mediante la acción
`Toggle` de AT-SPI. La [sonda](../../atspi_record.py) comprobó el estado
marcado y las [cuatro celdas accesibles](atspi.json) antes y después
de detener la captura. Se conservaron el foco, las posiciones 3 y 8,
la selección de `one` y el texto de las [dos vistas](views.json).
Se repitió con Qt como [cliente de Weston anidado](protocol.txt).
El lector y el teclado simulado permanecieron en X11. Persisten avisos
sobre la suscripción a Window:Destroy. En este ensayo se desactivó la voz.

## Reproducción

Usar el [entorno de paridad](../../README.md) y el ejecutable de f3b03b7
en `QT_ANTERIOR`. Añadir `--container` solo a Code en el contenedor aislado
cuando sea necesario. La ejecución anterior guarda la traza y luego falla
la comprobación. Repetir con `--wayland` y directorios nuevos para Sway.

```bash
probar_captura() {
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --record "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
    probar_captura code "$CODE" "$out/ref$n" || break
done
probar_captura qt "$QT_ANTERIOR" "$out/before"
probar_captura qt target/qt/vrs-qt "$out/after"
VRS_RECORD=1 sh parity/orca.sh target/qt/vrs-qt "$out/lector"
VRS_RECORD=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "$out/lector-wl"
```

Seguir la [preparación de Orca](../orca/README.md#reproducción) en una
cuenta de prueba. En Omarchy se puede [probar con teclado físico](../../../packaging/arch/README.md#buscar-un-atajo-pulsando-las-teclas).

## Regresión

Los 46 pasos pasaron los controles de estado de cada una de las tres
referencias del perfil. Comparando con la compilación de f3b03b7, las
otras 45 capturas permanecieron idénticas y en P06 chord cambiaron
102 píxeles del icono dentro de la región [1083, 1096) × [149, 158).
La diferencia de ventana frente al primer control de Code aumentó
de 22,39590 a 22,40117 % en X11 y de 22,45771 a 22,46299 % en Wayland.
La prueba no acredita la paridad visual completa de P06.

| Perfil | Metadatos | 46 pasos | Regiones | P06 | Tabla |
|---|---|---|---|---|---|
| X11 | [JSON](x11-meta.json) | [CSV](x11-flows.csv) | [CSV](x11-regions.csv) | [Traza](x11-P06.json) | [Captura](x11-chord.png) |
| Sway | [JSON](wayland-meta.json) | [CSV](wayland-flows.csv) | [CSV](wayland-regions.csv) | [Traza](wayland-P06.json) | [Captura](wayland-chord.png) |

Los metadatos indican la revisión de partida y la huella del binario
con cambios. En Linux x64 pasaron las comprobaciones de arquitectura,
formato, Clippy, 198 pruebas del workspace con rust-analyzer, una del
laboratorio, 223 de Python y 16 de Qt 6.8.2. Se verificó la instalación
cruzada de Windows con MinGW y se probaron ventana, entrada y navegación
bajo Wine, con avisos de menús y Bluetooth. Las comprobaciones cruzadas
de Rust para MSVC y macOS Intel y Apple Silicon excluyeron el puente.
Persiste el aviso sobre la compatibilidad futura de `block 0.1.6`.
La ejecución nativa en Windows 11 y macOS queda pendiente.
