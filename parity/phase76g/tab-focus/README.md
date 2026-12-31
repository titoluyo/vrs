# 7.6G · Foco de lectura al cambiar de pestaña

En [la revisión anterior](../tab-exit/README.md) se abría `nota.txt`,
se creaba `Untitled-1` con Ctrl+N y se cerraba con Ctrl+W. AT-SPI
indicaba que el editor tenía el foco. Después de cada cambio, Orca
procesaba la selección de la barra, trasladaba la lectura a la pestaña
y volvía a anunciar el archivo. Al regresar al primero también leía la ruta.

## Decisión

La [barra](../../../qt/tabs.cpp) genera el mismo nombre accesible para
la pestaña y su editor, por ejemplo «Editor de texto nota.txt, grupo 0».
Conserva la carpeta distintiva si hay dos nombres iguales. Los roles
PageTab y EditableText separan la activación del archivo de la edición.
No cambia el dibujo ni el texto del botón de cierre. Orca reconoce la
selección como redundante para la vista que ya está leyendo.

Se descartó exponer el editor como hijo de la pestaña. Evitó el traslado
del foco, pero añadió contexto de pestaña al anunciar el editor y cinco
anuncios adicionales en el recorrido de división. La [sonda de voz](../../orca_wayland.py)
cuenta las dos formas del anuncio, con y sin punto final. Las sondas
de texto comprueban el rol antes de consultar el contenido. Las de
pestañas verifican el nombre y el grupo antes de extraer la etiqueta
para compararla con los registros históricos.

## Resultados locales

En los [datos](runs.json), X11 usa xcb en Xvfb y Wayland usa Qt sin
DISPLAY en Weston anidado. Orca y el teclado funcionan en Xvfb. Se
registraron las solicitudes de voz sin emitir audio. Cada casilla de la
tabla indica el resultado por sesión en ambos perfiles.

| Variante | Avisos de selección | Traslados del foco a pestaña | Anuncios de pestaña | Avisos de retirada |
|---|---:|---:|---:|---:|
| `control`, a2c1f96 | 2 | 2 | 2 | 1 |
| `pilot`, editor hijo de la pestaña | 2 | 0 | 3 | 1 |
| `after1` a `after3`, mismo nombre accesible | 2 | 0 | 0 | 1 |

`transfers` cuenta cambios efectivos del foco de lectura. `focus` cuenta
todas las líneas que sitúan el foco en la pestaña, incluidas las repetidas.
La [sonda](../../atspi_start.py) exige los avisos, el orden de los tres
nombres de editor y las dos lecturas de «uno». Las seis trazas coinciden
con [la apertura directa](../blank-start/file.json) y el contenido en
disco se mantuvo intacto. Durante el segundo ensayo Wayland se modificó
el guion de captura mientras se ejecutaba. La última instrucción falló
al leer el guion. Se verificaron sus registros completos con la sonda
final y se repitió el recorrido en ambos perfiles con el guion definitivo
(`complete`).

En Sway virtual sin XWayland, con Orca y Qt en el mismo compositor,
se comprobó la salida PCM privada con el [procedimiento de dos grupos](../orca/sway/README.md).
La variante descartada figura como `split`. En `divide` el foco volvió
directamente desde Atajos y coincidieron las cinco huellas de vistas,
geometría y teclado. Se solicitaron los nueve anuncios sin nombrar la
pestaña. El séptimo se interrumpió al abrir Atajos. En
`repeat-split`, sin otras pruebas en paralelo, los nueve se completaron.
No se ha aislado la causa de esa interrupción.

- La [acción Press](../orca/tabs/action.json) recuperó la selección de
  «one», el otro cursor en 8 y los tres botones de cierre. La [cancelación
  con dos homónimos](../tab-labels/orca.json) conservó ambas ediciones
  en memoria y los originales con CRLF en disco.
- El [desplazamiento por AT-SPI](../scale/reveal/candidate.json) mantuvo
  el foco y la selección en ambos perfiles. Qt 6.8.2 sigue advirtiendo
  que no distingue el tipo de alineación. El [ciclo de Ctrl+Tab](../quick-pending/cycle.json)
  también conservó su traza.
- Al empezar con una carpeta y al cerrar desde la barra o desde Ctrl+Tab
  se conservó un aviso de dbind por recorrido, también presente en el
  control anterior. La señal sin origen válido era `ChildrenChanged`.
  Se corrigió la identificación de esa señal en el informe anterior.
- Los 46 pasos de estado pasaron frente a tres referencias de VS Code
  por perfil en Xvfb y Sway anidado. Los CSV de ventana y las 324 filas
  por región de cada perfil coinciden con los de a2c1f96. Persisten las
  diferencias visuales frente a VS Code.

Pasaron formato, Clippy, arquitectura, actionlint, 244 pruebas del
workspace con rust-analyzer, una del laboratorio, 345 de Python y 16 de CTest.
Se repitieron arrastre, ventana y navegación en Xvfb con accesibilidad,
Weston anidado y Wine con FreeType. Se comprobó la instalación cruzada
con MinGW y CXX y el código Rust sin el puente para MSVC y ambos Mac.
Persisten avisos de vigilancia de rutas de rust-analyzer, compatibilidad
futura de `block 0.1.6` en macOS y servicios winemenubuilder y winebth
en Wine. Quedan pendientes la ejecución nativa de este cambio en
Windows 11 y ambos Mac y la validación en los cinco escritorios físicos.
Se reserva Actions para las validaciones nativas agrupadas.

## Repetición

Preparar la [sesión aislada](../orca/README.md#reproducción) y las
[dependencias de Sway](../orca/sway/README.md). Usar una instancia
de Orca a la vez y el ejecutable en release.

```bash
set -e
out=$(mktemp -d)
app=target/qt/vrs-qt
for n in 1 2 3; do
    VRS_FILES=start-file sh parity/orca.sh "$app" "$out/x11-$n"
    VRS_FILES=start-file VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh "$app" "$out/wayland-$n"
done
VRS_SPLIT_DELAY=2300 sh parity/orca_wayland.sh "$app" "$out/divide"
VRS_SPLIT_DELAY=2300 VRS_TABS=1 sh parity/orca_wayland.sh "$app" "$out/press"
VRS_CONFIRM_PATHS=1 sh parity/orca_wayland.sh "$app" "$out/paths"
```
