# P04 y P06 · Consultar el atajo desde la paleta

En un [proyecto desechable](initial.json) abrir `alpha.txt` desde Ctrl+P.
Pulsar F1, buscar el título de la acción y hacer clic en el engranaje de
la primera fila. Copiar la asignación con Ctrl+C. Cerrar con Ctrl+W y
copiar todo el documento. Repetir con un comando sin atajo.

| Consulta | Identificador copiado | Tecla | Al volver |
|---|---|---|---|
| Toggle Primary Side Bar Visibility | `workbench.action.toggleSidebarVisibility` | `ctrl+b` | `inicio` |
| View: Toggle Maximized Panel | `workbench.action.toggleMaximizedPanel` | cadena vacía | `inicio` |

En [570092c](before.json) el clic en la posición del engranaje ejecutaba
la acción. Ctrl+W cerraba el archivo y la segunda consulta ya partía
de otro estado. [VRS Qt](qt.json) coincide con [VS Code 1.151.1](reference.json)
en los cuatro pasos al contrastar archivo activo, foco de ventana, ID,
tecla y texto recuperado. Se comprobaron los hashes de todos los archivos.
Las tres repeticiones de la referencia por perfil dieron idénticas trazas.
Cada versión de VRS produjo también la misma traza en Xvfb y Sway anidado.

| Recorte de X11 | Referencia | Antes | Ahora |
|---|---|---|---|
| Primera fila | [VS Code](ref2-row.png) | [Qt](old2-row.png) | [Qt](qt-row.png) |
| Tras el clic | [VS Code](ref2-keys.png) | [Qt](old2-keys.png) | [Qt](qt-keys.png) |

La tabla de VRS permite consultar y copiar la asignación. El filtro usa
`@command:` seguido del ID. Ctrl+F selecciona el filtro y Ctrl+W o Escape
recuperan el foco anterior. El JSON conserva el contexto real de VRS.
Para la barra lateral el campo `when` indica `editorTextFocus || filesExplorerFocus`
y la referencia usa `!layoutMode`. Para maximizar el panel, VRS omite
`when` y la referencia incluye condiciones de posición y alineación.
También difieren el formato JSON, el origen mostrado para la acción sin
atajo, la edición de combinaciones, el orden inicial, el catálogo y las
sugerencias similares. La paridad sigue siendo parcial.

## Presentación y accesibilidad

El puente comparte el inventario de comandos entre paleta y atajos.
Los delegados de Qt comparten la colocación de los dos botones por lista
y la invalidación de una pulsación anterior al cambio de fila. El acceso
a una asignación evita ejecutar el comando o incorporarlo al historial.

En Xvfb y Weston anidado, AT-SPI localizó un único [botón](button.json)
para File: Save y activó Press. Se leyeron las cuatro celdas y se
comprobó que Ctrl+F enfoca el [filtro](filter.json). Los bytes del
archivo se conservaron. Se repitió también la apertura lateral de Ctrl+P
con Orca. La consulta del nombre de la acción usa get_action_name,
marcada como obsoleta en PyGObject. Con get_localized_name el adaptador
de Qt 6.8.2 devolvió un error de D-Bus. Ejecutar las sondas de Orca
en serie para evitar que compitan por la misma sesión.

## Comparación visual

Los CSV de [X11](x11.csv) y [Wayland](wayland.csv) miden el porcentaje
de píxeles RGB diferentes respecto al primer control y la máxima
variación entre controles. Se comparan la primera fila con su filtro
(602 × 71), la cabecera y fila de atajos (1024 × 148) y el retorno al
editor (980 × 733). Tras el primer clic la diferencia bajó de 78,80 %
a 16,07 % en X11 y de 82,04 % a 21,01 % en Wayland. Los controles
de esta última región varían hasta 7,27 %.

Se comprobaron los 46 pasos de P01–P06 frente a cada uno de los tres
controles por perfil. Respecto al [ensayo anterior](../quick-side/README.md)
solo variaron las diferencias de ventana de P04 palette y filtered y de
P06 chord. En los tres pasos se redujeron en ambos perfiles.

| Perfil | 46 pasos | Regiones | Trazas |
|---|---|---|---|
| Xvfb | [CSV](x11-flows.csv) | [CSV](x11-regions.csv) | [P04](x11-P04.json) y [P06](x11-P06.json) |
| Sway anidado | [CSV](wayland-flows.csv) | [CSV](wayland-regions.csv) | [P04](wayland-P04.json) y [P06](wayland-P06.json) |

## Repetición

Usar el [entorno de paridad](../../README.md) con el ejecutable de
570092c en `QT_ANTERIOR`. Repetir con otro directorio de salida y
`--wayland` en quick_files.py. Añadir `--container` solo a las ejecuciones
de Code cuando lo requiera un contenedor aislado.

```bash
sonda_atajos() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --palette "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
  sonda_atajos code "$CODE" "$out/ref$n" || break
done
sonda_atajos qt "$QT_ANTERIOR" "$out/before"
sonda_atajos qt target/qt/vrs-qt "$out/after"
python3 parity/quick_regions.py --palette "$out/before" "$out/after" "$out"/ref{1,2,3}
VRS_PALETTE=1 sh parity/orca.sh target/qt/vrs-qt "$out/lector"
```

La versión anterior falla al validar la traza después de guardarla.
Para el lector en Wayland añadir `VRS_WESTON=/ruta/a/weston`. La
[guía para Omarchy](../../../packaging/arch/README.md#consultar-el-atajo-de-un-comando)
describe el ensayo manual.

En Linux x64 pasaron 191 pruebas Rust del workspace con integración,
una del laboratorio, 205 de Python, 16 de CTest, formato, Clippy y los
controles de arquitectura. Se probaron entrada y navegación con xcb,
Weston y Wine con FreeType. Se comprobó la instalación cruzada de
Windows x64 con MinGW. Wine conservó avisos de menús y Bluetooth.
Los controles cruzados de Rust para Windows MSVC y macOS Intel y
Apple Silicon excluyen el puente. Persiste el aviso de incompatibilidad
futura de `block 0.1.6`. Quedan pendientes la ejecución nativa en macOS
y Windows 11 y los escritorios físicos de los cinco destinos.
