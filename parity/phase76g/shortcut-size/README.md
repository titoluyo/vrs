# P06 · Tamaño de la tabla de atajos

En Keyboard Shortcuts, el botón junto al de cierre y el doble clic
sobre la cabecera alternan el tamaño del diálogo. La ventana conserva
el tamaño elegido al cerrar y volver a abrir la tabla. Se mantiene
el filtro y la fila al redimensionar. El [control de cabecera](../../../qt/keybinding_tools.cpp)
expone el nombre de la acción y el estado marcado. El [selector](../../../qt/picker.cpp)
calcula la geometría y la [tabla](../../../qt/keybindings.cpp) reserva espacio
para el origen y las acciones. El ancho de las columnas ya no depende
de si el filtro deja suficientes filas para mostrar una barra vertical.

## Contraste con VS Code 1.151.1

La [prueba de siete estados](../../shortcut_size.py) abre un archivo temporal
y filtra por `@command:workbench.action.files.save`. Mide el borde del
filtro enfocado. Las coordenadas son lógicas en Linux x64 a escala 1.
Los extremos derecho e inferior se excluyen.

| Estado | Ventana | Borde del filtro |
|---|---|---|
| Abrir | 1280 × 800 | (156, 139) a (1141, 169) |
| Maximizar con el botón | 1280 × 800 | (36, 80) a (1261, 110) |
| Restaurar | 1280 × 800 | (156, 139) a (1141, 169) |
| Doble clic en la cabecera | 1280 × 800 | (36, 80) a (1261, 110) |
| Cerrar y volver a abrir | 1280 × 800 | (36, 80) a (1261, 110) |
| Estrechar la ventana | 820 × 600 | (36, 80) a (801, 110) |
| Escape y copiar el documento | 820 × 600 | Sin filtro. Texto copiado `inicio` |

La [referencia](reference.json) coincidió en las tres repeticiones con
Xvfb y tres con Sway 1.10.1 anidado sin XWayland. En el
[control f25d3b0](before.json), la tabla conservaba el tamaño inicial al
intentar maximizar y el segundo clic fuera la cerraba. En la
[candidata](qt.json) coincidieron los siete estados en ambos perfiles,
incluida la copia de la consulta tras el doble clic. El título de la
ventana identifica el mismo archivo con el nombre de cada producto.

### Comparación visual

Diferencia de píxeles en el paso `chord` de P06 frente a la primera
referencia, sin máscaras ni realineación. El ruido máximo de las tres
referencias en el área de la tabla es 0,030 % en Xvfb y 0,029 % en Sway.

| Región | Antes | Ahora |
|---|---:|---:|
| Tabla en ambos perfiles | 22,36 % | 17,52 % |
| Diálogo en ambos perfiles | 21,27 % | 17,23 % |
| Ventana en Xvfb | 21,86 % | 19,39 % |
| Ventana en Sway | 21,92 % | 19,45 % |

| Perfil | Control | Candidata | Referencia | Resultados |
|---|---|---|---|---|
| Xvfb | [Antes](x11/before/P06/chord.png) | [Después](x11/after/P06/chord.png) | [VS Code](../../linux/ref1/P06/chord.png) | [CSV](x11.csv) |
| Sway | [Antes](wayland/before/P06/chord.png) | [Después](wayland/after/P06/chord.png) | [VS Code](../sway/ref1/P06/chord.png) | [CSV](wayland.csv) |

En la [consulta filtrada](filtered.csv) la región de las cabeceras y la
primera fila pasa de 7,35 % a 5,77 %. Se comparan los rectángulos de
la referencia. En el control, tras el intento de restaurar, ese rectángulo
ya incluía el editor de texto. Las cifras de esa acción corresponden a
estados distintos. El catálogo sigue siendo el de VRS, con 46 comandos.
Persisten diferencias de contexto, fuente, botones, barra de desplazamiento
y mensajes emergentes. En Guardar se muestra `editorTextFocus` donde la
referencia muestra un guion. P06 sigue parcial.

## Comprobaciones

- [AT-SPI con Orca](atspi.json) activó maximizar y restaurar, ordenó tres
  filas por precedencia y borró el filtro en Xvfb y Weston anidado.
  El filtro conservó el foco y la consulta. Al cerrar coincidieron las
  dos vistas previas y los bytes. La síntesis estuvo desactivada.
- Una versión intermedia cambiaba la fuente al abrir Ctrl+P y la paleta.
  El estilo de Linux se limitó al filtro de atajos. Se repitieron los
  [46 pasos](runs.json) en ambos perfiles contra sus tres referencias.
  Solo cambió la imagen de `P06/chord` respecto al control de VRS.
- Pasaron 256 pruebas de Rust con rust-analyzer, una del laboratorio,
  401 de Python y 17 de CTest. Se verificaron formato, Clippy, arquitectura
  y actionlint. Entrada y navegación pasaron en Xvfb y Weston anidado.
  La compilación cruzada para Windows GNU x64 incluyó el puente y Qt.
  La prueba de entrada pasó bajo Wine con avisos de integración de menú
  y Bluetooth. Faltan la ejecución nativa en Windows 11 y macOS, y las
  sesiones de escritorio físicas. Esta entrega intermedia omite Actions.

## Repetición

Con la [preparación de Linux](../../README.md) y la versión compilada
en `target/qt`, usar una pantalla privada y una ruta nueva por prueba.

```sh
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --shortcut-size qt target/qt/vrs-qt target/tamano-x11
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --shortcut-size qt target/qt/vrs-qt target/tamano-sway --wayland
dir=parity/phase76g/shortcut-size
python3 parity/keyboard_regions.py "$dir/x11/before" "$dir/x11/after"
python3 parity/keyboard_regions.py "$dir/wayland/before" "$dir/wayland/after" --wayland
```

Para la referencia sustituir `qt target/qt/vrs-qt` por `code "$CODE"`
e indicar un destino nuevo. Para la comprobación con lector seguir la
[preparación de Orca](../../phase76e/README.md#lector-de-pantalla)
con `VRS_ORDER=1`.
