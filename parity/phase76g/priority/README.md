# P06 · Orden y borrado de la búsqueda de atajos

Ctrl+K Ctrl+S abre la tabla. Con la captura desactivada, Alt+P o el
botón central alterna el orden alfabético y la precedencia. El
[puente de Rust](../../../crates/qt-bridge/src/picker/keyboard.rs)
conserva el orden en que el [resolvedor](../../../crates/commands/src/registry.rs)
consulta las asignaciones. Las acciones sin atajo quedan al final.
La preferencia pertenece a la ventana. No afecta a la paleta ni cambia
las combinaciones. El [grupo de controles](../../../qt/keybinding_tools.cpp)
también permite borrar la búsqueda. La captura conserva Alt+P como
consulta y la [tabla](../../../qt/keybindings.cpp) destaca las teclas
de la secuencia buscada.

## Comparación

La [sonda](../../order_shortcut.py) parte del [mismo proyecto](initial.json)
en Linux x64 a 1280 × 800. Abre `alpha.txt` con Ctrl+P y comprueba el
título antes de iniciar el recorrido. Se compara el texto copiado, el
foco de la ventana y las huellas de los archivos. El valor `pendiente`
es el testigo depositado antes de cada copia. Con el filtro enfocado,
cambiar el orden selecciona el texto. Si el foco está en la tabla,
vaciar la búsqueda permite copiar inmediatamente la primera fila.

| Gesto y copia con Ctrl+C | [VS Code 1.151.1](reference.json) | [de606d8](before.json) | [Qt actual](qt.json) |
|---|---|---|---|
| Buscar File: Save, pulsar el botón central | File: Save | pendiente | File: Save |
| Hacer clic en la primera fila | Save, Ctrl+S | pendiente | Save, Ctrl+S |
| Pulsar el botón de borrar | Exit Zen Mode, Escape Escape | pendiente | Toggle Panel, Ctrl+J |
| Ctrl+F, Fin, pegar el ID de Guardar como y pulsar Alt+P | `@command:workbench.action.files.saveAs` | pendiente | `@command:workbench.action.files.saveAs` |
| Escape, seleccionar el documento | inicio | inicio | inicio |

La fila que se copia tras borrar difiere porque VRS todavía no tiene
el modo Zen. La prueba exige el ID y la combinación de cada catálogo.
En Save, VRS incluye el contexto `editorTextFocus` en el JSON. La
referencia omite ese campo. También difieren la altura, los subtítulos
y el resaltado de las coincidencias por título. En el control anterior
el clic en (1090, 154) iniciaba la captura de teclas. En esta entrega,
el botón de captura ocupa la posición de la referencia, (1064, 154).
Las tres consultas de [captura](../record/README.md) y el retorno al
documento conservan las cuatro observaciones de la entrega anterior.

| Perfil | Referencia por precedencia | Qt por precedencia | Tras borrar en Qt | Captura en Qt |
|---|---|---|---|---|
| Xvfb | [Code](x11-reference.png) | [Qt](x11-qt.png) | [Tabla](x11-clear.png) | [Teclas](x11-keys.png) |
| Sway anidado | [Code](wayland-reference.png) | [Qt](wayland-qt.png) | [Tabla](wayland-clear.png) | [Teclas](wayland-keys.png) |

En ensayos preliminares bajo carga, una apertura de Code no llegó a
mostrar el archivo y una selección tras Escape copió un salto de línea.
Se añadió una espera condicionada al título y se separó Escape de Ctrl+A.
Las tres repeticiones finales en cada perfil dieron la misma traza de
referencia. Las trazas de cada versión de Qt coincidieron entre perfiles.

## Accesibilidad y foco

La [prueba de AT-SPI](../../atspi_order.py) filtra por `toggle panel`.
Se detectó que la acción Toggle marcaba el botón sin emitir la señal
de clic y el orden permanecía igual. Se conectó la actualización al cambio
del estado marcado. La [traza](atspi.json) comprueba el intercambio de
las dos filas, la vuelta al orden inicial y los 31 comandos tras borrar
mediante Press. Se conservaron el foco, texto, cursores y selección de
las [dos vistas](views.json). Se usó Orca sin voz tanto con xcb en Xvfb
como con [Qt nativo en Weston anidado](protocol.txt). El lector y el
teclado simulado permanecieron en X11. El lanzador espera que aparezca
la ventana y cierra el editor de prueba antes de esperar al lector en
este recorrido. Persisten avisos de Window:Destroy y de la API de nombres
de acciones de AT-SPI.

La prueba inicial bajo Wine falló al comprobar el foco y la primera
fila después de borrar. Se conserva el foco interno de la ventana
antes de sustituir las filas. Se separaron ambas comprobaciones y
pasaron con el ejecutable recompilado.

## Regresión

Los 46 pasos pasaron los controles de estado con cada una de las tres
referencias por perfil. Frente a de606d8 solo cambió la captura P06 chord
en el rectángulo [1057, 1123) × [146, 161) de los botones. En X11 la
diferencia de ventana frente al primer control de Code pasó de 22,40117
a 22,41035 %. En Sway pasó de 22,46299 a 22,47217 %. P06 sigue parcial.

| Perfil | Metadatos | 46 pasos | Regiones | P06 | Tabla inicial |
|---|---|---|---|---|---|
| X11 | [JSON](x11-meta.json) | [CSV](x11-flows.csv) | [CSV](x11-regions.csv) | [Traza](x11-P06.json) | [Captura](x11-chord.png) |
| Sway | [JSON](wayland-meta.json) | [CSV](wayland-flows.csv) | [CSV](wayland-regions.csv) | [Traza](wayland-P06.json) | [Captura](wayland-chord.png) |

En Linux x64 pasaron formato, Clippy, arquitectura, 199 pruebas Rust
del workspace con integración, una de laboratorio, 226 de Python y
16 de Qt 6.8.2. Se comprobó la instalación cruzada MinGW y se ejecutaron
ventana, entrada y navegación en Wine, con avisos de menús y Bluetooth.
La comprobación cruzada de Rust para Windows MSVC y ambas arquitecturas
de macOS excluye CXX. Persiste el aviso de compatibilidad futura de
`block 0.1.6`. Siguen pendientes la ejecución nativa en Windows 11
y macOS y las sesiones gráficas físicas.

## Reproducción

Usar el [entorno de paridad](../../README.md) y el ejecutable de de606d8
en `QT_ANTERIOR`. Añadir `--container` solo a Code si lo exige un contenedor
aislado. Repetir con directorios nuevos y `--wayland` para Sway. La versión
anterior guarda la traza y falla la comprobación. Preparar el [lector
en una cuenta de prueba](../orca/README.md#reproducción).

```bash
probar_orden() {
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
    probar_orden --order code "$CODE" "$out/ref$n" || break
done
probar_orden --order qt "$QT_ANTERIOR" "$out/before"
probar_orden --order qt target/qt/vrs-qt "$out/after"
probar_orden --record qt target/qt/vrs-qt "$out/keys"
VRS_ORDER=1 sh parity/orca.sh target/qt/vrs-qt "$out/lector"
VRS_ORDER=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "$out/lector-wl"
```

[Comprobación manual en Omarchy](../../../packaging/arch/README.md#ordenar-y-limpiar-los-atajos).
