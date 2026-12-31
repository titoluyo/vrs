# 7.6G · Apertura lateral con AT-SPI

En [80075d9](README.md) Orca distinguía dos archivos homónimos, pero el
botón de división quedaba fuera del árbol que AT-SPI podía recorrer. La
[sonda](../../atspi_files.py) ahora puede localizarlo y ejecutar su acción
`Press` desde otro proceso. La activación usa la interfaz de accesibilidad.
El resto del recorrido utiliza el teclado.

## Qué cambió

Qt representa las filas de una lista como hijos accesibles. Los botones
sobre el área de desplazamiento no aparecían entre esos hijos. Los dos
botones reutilizables pertenecen ahora al selector y se colocan según
la posición visible de sus filas. Las pulsaciones de un lote anterior se
cancelan. CTest comprueba la relación entre el botón y su padre accesible,
la acción de pulsar y el cambio de destino después de filtrar.

Al escribir `notaz`, Qt enviaba una notificación de deselección para
`b/nota.txt` justo antes de eliminar la fila. Al recibirla, Orca intentaba
consultar un objeto que ya no existía. Al vaciar la lista se restablece
la selección antes de retirar las filas y se publica `SelectionWithin`
sobre la propia lista. Si quedan resultados y desaparece la selección,
Qt anuncia la nueva fila activa. Al reabrir Ctrl+P se reutilizan las filas
hasta aplicar los nuevos resultados.

## Resultados

Se repitió el [recorrido de cinco anuncios](README.md#prueba-de-selección-y-apertura-lateral)
tres veces por modalidad y perfil. Se comparó la [traza del teclado](qt.json)
con la de [activación del botón](button.json). Los botones visibles
corresponden a las carpetas a, b, ninguna, a y b. La acción abre el texto
`dos` en el grupo derecho. Después de Ctrl+P y Escape, AT-SPI sigue
identificando el mismo campo de edición enfocado con el mismo contenido.

| Observación por ejecución | [80075d9](runs.json) | [Teclado y botón](controls.json) |
|---|---:|---:|
| Anuncios de resultados en Orca | 5 | 5 |
| Avisos de rutas AT-SPI caducadas | 179 | 0 |
| Avisos de Qt al enumerar hijos de la lista | 10 | 0 |

En cada repetición se comprobó también que Orca recibió cambios de
selección de la lista y que no procesó deselecciones para objetos
caducados. Continúa el aviso de suscripción `Window:Destroy` que también
se reproduce en el [control de Qt independiente](../headers/README.md).
Las cifras corresponden a este recorrido y esta versión de Qt.

Se comprobó además el ratón en Xvfb y Sway anidado. Con `alpha.txt` en el
primer grupo, se escribió `scope.rs` en el [proyecto de abreviaturas](../path-rows/README.md)
y se pasó el puntero por la segunda fila sin pulsar ↓. Un clic en el botón
de esa fila abrió `aa-scope.rs` a la derecha. Ctrl+1 y Ctrl+2 volvieron a
`alpha.txt` y `aa-scope.rs` respectivamente.

## Reproducción

Usar la [cuenta de prueba aislada de Orca](../orca/README.md#reproducción)
con Qt 6.8.2, Orca 48.1, AT-SPI 2.56.2 y Weston 14. Crear directorios
nuevos en cada ejecución. El script dirige la salida de voz a un socket
privado sin servidor. Se conservan las frases que Orca prepara para su
lectura. El [ensayo opcional de voz](VOZ.md) incorpora el sintetizador.
Siguen pendientes la escucha en un equipo real, el braille, una sesión
completa de Wayland, VoiceOver y Narrador.

```sh
set -e
for mode in 1 button; do
  for n in 1 2 3; do
    VRS_FILES=$mode sh parity/orca.sh target/qt/vrs-qt "target/x11-$mode-$n"
    VRS_FILES=$mode VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/wayland-$mode-$n"
  done
done
python3 -m unittest discover -s parity -p test_atspi_files.py
```

Los casos `key` de [controls.json](controls.json) corresponden a
`VRS_FILES=1` y los casos `press` a `VRS_FILES=button`. Para cada
ejecución se registra la huella de `files.json`. En `qt.log` se cuentan
`Could not find accessible on path:`, `QAccessibleTable::indexOfChild`
y `Window:Destroy:`. En `orca.log` se cuentan los eventos procesados
`object:selection-changed` de Resultados y `object:state-changed:selected`
con origen `[DEAD]`. En Weston se registra una muestra del título y de
la entrada del teclado. Orca y la inyección de teclas se ejecutan en X11.

## Regresión

En Xvfb y Sway los 46 pasos frente a cada uno de los tres controles
conservan los [CSV de comparación y regiones](../quick-side/README.md).
También coincidieron las trazas de las 11 consultas y los siete pasos de
apertura lateral. Pasaron 185 pruebas Rust del workspace con las opcionales,
188 de Python y 15 de CTest, el arranque reubicado en Linux y la navegación
en xcb y Weston. Se validaron la instalación cruzada de MinGW y la navegación
en Wine con los avisos habituales de Bluetooth y del creador de menús.
Los controles cruzados Rust para macOS Intel y arm64 y Windows MSVC
excluyen el puente. Se mantiene el aviso de compatibilidad futura de
`block 0.1.6` y sigue pendiente ejecutar en Windows 11 y ambos macOS.
