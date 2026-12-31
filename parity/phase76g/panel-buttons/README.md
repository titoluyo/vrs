# P01 · Visibilidad de las barras y del panel

Los tres botones de la [barra de título](../../../qt/title_bar.cpp)
representan la barra principal, el panel inferior y la barra secundaria.
El relleno indica qué zona está visible. Los iconos se dibujan con Qt.
Al maximizar el panel se vacían los dos iconos laterales. Un clic en
cualquiera de ellos restaura el editor y muestra la barra solicitada.
Antes, restaurar primero el diseño podía ocultar de nuevo esa barra.
El [contenedor](../../../qt/shell.cpp) decide la visibilidad antes de restaurar.

## Comparación visual

El control es `059cfb5`. Sus [mediciones](../convert/README.md#paridad-visual-y-límites)
se verificaron de nuevo antes del cambio. Se utilizó Qt 6.8.2, Linux x64
y la primera referencia de VS Code 1.151.1 de cada perfil, sin realinear
ni excluir píxeles. Los metadatos de [X11](x11/meta.json) y
[Wayland](wayland/meta.json) identifican la revisión base y el ejecutable
de prueba. En Linux, el menú y el buscador prefieren Noto Sans cuando está
instalada. Se ajustaron los márgenes y la línea base del menú horizontal.

| Porcentaje de píxeles diferentes | X11 antes | X11 después | Sway antes | Sway después |
|---|---:|---:|---:|---:|
| Título, mediana de 46 pasos | 10,801 | [9,824](x11/regions.csv) | 10,513 | [9,507](wayland/regions.csv) |
| Título al abrir el panel | 9,754 | 8,690 | 9,406 | 8,268 |
| Título a 820 × 600 | 12,892 | 12,882 | 11,523 | 11,502 |
| Ventana completa, mediana | 10,678 | [10,636](x11/results.csv) | 11,608 | [11,564](wayland/results.csv) |

| Paso | X11 | Sway |
|---|---|---|
| Abrir a.txt | [Referencia](../../linux/ref1/P01/A.png) · [Antes](x11/before-A.png) · [Después](x11/after-A.png) · [Diferencia](x11/diff-A.png) | [Referencia](../sway/ref1/P01/A.png) · [Antes](wayland/before-A.png) · [Después](wayland/after-A.png) · [Diferencia](wayland/diff-A.png) |
| Ctrl+J | [Antes](x11/before-panel.png) · [Después](x11/after-panel.png) · [Diferencia](x11/diff-panel.png) | [Antes](wayland/before-panel.png) · [Después](wayland/after-panel.png) · [Diferencia](wayland/diff-panel.png) |
| Menú compacto | [Antes](x11/before-820.png) · [Después](x11/after-820.png) · [Diferencia](x11/diff-820.png) | [Antes](wayland/before-820.png) · [Después](wayland/after-820.png) · [Diferencia](wayland/diff-820.png) |

Se repitieron los [46 pasos en Xvfb](../../README.md#captura-y-medida-en-linux-x11)
y en [Sway anidado](../sway/README.md) contra los tres controles de cada
perfil. Coincidieron las señales de estado y bajó la diferencia del título
en todos los pasos. Las demás regiones mantuvieron sus porcentajes.
P01 continúa parcial. Difieren los controles del marco, la colocación
de los iconos, los menús disponibles y la posición del buscador compacto
en X11. La variación entre referencias del título en los tres ejemplos
fue cero. Falta verificar la integración con el menú global de macOS.

## Teclado, clic y AT-SPI

En una versión intermedia los clics funcionaban pero la acción accesible
`Toggle` solo cambiaba la marca. Qt no emitía `clicked` por esa ruta.
La [prueba de navegación](../../../qt/navigation_test.cpp) reproduce el
fallo en los controles de Qt. El comando ahora responde a `toggled`.
Los cambios de visibilidad por otros medios sincronizan la marca con las
señales bloqueadas para evitar ejecutar dos veces el comando.

La [prueba externa](../../atspi_panels.py) alterna cada zona y recorre las
mismas acciones en orden inverso. En el [entorno privado de Orca y Sway](../orca/sway/README.md#repetición)
se abre un archivo suelto, con la barra principal oculta. Repetir con
un directorio nuevo cada vez.

```sh
VRS_PANELS=1 VRS_TABS=1 sh parity/orca_wayland.sh target/qt/vrs-qt target/barras-1
VRS_PANELS=1 VRS_SPLIT_DELAY=2300 sh parity/orca_wayland.sh target/qt/vrs-qt target/barras-2
```

Los [siete estados](panels.json) coincidieron en tres recorridos seguidos
de la prueba de pestañas y otro con la consulta de atajos. El editor
pasó de 926 × 679 a 626 × 679 al abrir la barra principal, a 626 × 417
al abrir el panel y a 922 × 417 al cerrar la barra secundaria. Conservó el
foco y el texto. El acceso a los nombres de las acciones usa la API de
AT-SPI disponible en este perfil, que emite un aviso de obsolescencia.

En Linux pasaron los 16 casos de CTest y se repitieron arrastre, entrada,
edición y navegación en Xvfb y Weston anidado. MinGW compiló el puente y
pasó la inspección de instalación. Los cuatro casos pasaron en Wine con
FreeType, con avisos de winebth y winemenubuilder. La comprobación cruzada
de Rust para Windows MSVC y ambos macOS excluyó CXX. Persiste el aviso
de compatibilidad futura de block 0.1.6. Quedan pendientes las sesiones
físicas, incluida la [prueba en Omarchy](../../../packaging/arch/README.md#comprobar-los-botones-de-distribución).
