# P03 · Destino del cierre en Ctrl+Tab

## Riesgo

En `5f79674` el botón × de la fila resaltada se desplazaba con la
selección. El de la fila bajo el puntero también cambiaba de destino.
La [prueba de Qt](../../../qt/navigation_test.cpp) conservó la referencia
accesible al cierre de `a.txt`, bajó a `src/c.txt` y ejecutó la acción
anterior. Falló la comprobación de las tres pestañas abiertas. La acción
había cerrado la nueva selección.

Ahora el [selector](../../../qt/recent.cpp) captura el identificador
de vista al crear el botón y lo desactiva y oculta al cambiar de destino.
Se aplica también al confirmar o cancelar. Rust sigue validando la vista,
el grupo y la protección de los cambios sin guardar. La prueba comprueba
también el puntero, Escape, el cierre válido, el foco y el desplazamiento.

## Lectores y vida de los botones

La [sonda AT-SPI](../../atspi_recent.py) abre dos archivos homónimos,
edita B y mantiene pulsado Control. Con Tab, abajo y arriba obtiene
los objetos que emiten el cambio de nombre del botón. Tras la acción
`Press` sobre el último, debe quedar B con el foco y su edición pendiente.
Se ejecutó con Qt 6.8.2 y Orca en Xvfb y con el cliente Wayland sin
DISPLAY en Weston anidado. El lector y el teclado permanecieron en Xvfb.

| Observación | [Control](before.json) | [Resultado](after.json) |
|---|---|---|
| Nombres y filas | A, B, A | A, B, A |
| A y B comparten objeto de cierre | Sí | No |
| Texto en B al cerrar A | `xdos` | `xdos` |
| Archivos en disco | `uno`, `dos` | `uno`, `dos` |

En paralelo al análisis del cierre se repitió en sesiones independientes
la [prueba de repetición de Tab](../cycle-reader/README.md). Los
[registros](runs.json) conservan huellas de los ejecutables y de las
trazas, consultas fallidas a rutas AT-SPI por tipo y avisos del cliente.

| Consultas a botones retirados al recorrer rápidamente la lista | X11 | Wayland |
|---|---|---|
| Primer intento, destrucción diferida al siguiente ciclo de Qt | 463 | 801 |
| Segundo intento, espera de 220 ms por botón | 0 | 344 |
| Espera de un segundo desde la última retirada | 0, 0, 0 | 0, 0, 0 |

El tiempo solo afecta a la destrucción. La acción se bloquea de inmediato.
Con accesibilidad activa, la cola conserva hasta 32 botones retirados y
solicita la destrucción diferida del más antiguo al llenarse. Se eligió
este margen para cubrir las ráfagas medidas de hasta nueve pulsaciones
y los cambios del puntero sin crecer con el número de archivos. La
prueba simula 48 cambios, procesa las eliminaciones diferidas y comprueba
un máximo de 32 botones inactivos y dos activos. Tras cerrar el selector
y dejar pasar el temporizador no queda ninguno. Una ráfaga mayor o un
lector más lento podría consultar una referencia ya eliminada.

Las seis repeticiones finales conservaron los tres anuncios de la
[traza de Ctrl+Tab](../quick-pending/cycle.json), sin selecciones
caducadas. Se registró el texto preparado por Orca sin sintetizador.

En las pruebas de cierre, los dos controles y cuatro repeticiones con
el cambio registraron cero consultas fallidas desde el alta del primer
botón de Ctrl+Tab (`missing_from_button`). El cliente de AT-SPI emitió
un aviso de dbind por una señal StateChanged sin origen válido al cerrar
en cada ejecución, también con el control. En la preparación de la
primera repetición de X11 hubo 102 consultas fallidas al cierre de
`Untitled-1`, 32 al editor inicial y 24 a una fila de `nota.txt` del
explorador. No se repitieron en el segundo intento. Estos avisos quedan
pendientes de investigación.

## Verificación local

En Xvfb, los [16 estados](recent.json) de teclado y ratón coincidieron
con las [tres referencias](../recent/README.md), incluidos los archivos.
Pasaron los 46 pasos de estado por perfil con tres referencias en Xvfb
y Sway anidado. Los CSV de ventana y las 324 observaciones por región
de cada perfil coinciden con los de la [entrega anterior](../quick-pending/README.md).
Se mantienen las diferencias visuales respecto de VS Code.

Pasaron formato, Clippy, arquitectura, actionlint, las 244 pruebas de
Rust con rust-analyzer, una del laboratorio, 335 de Python y 16 de CTest.
Se repitieron navegación y entrada en Xvfb con accesibilidad activa,
Weston anidado y Wine con FreeType. Pasó la inspección de la instalación
cruzada con MinGW y CXX. Se comprobó Rust sin el puente para MSVC y
macOS Intel y ARM. Se observaron los avisos de vigilancia de rutas de
rust-analyzer, de compatibilidad futura de `block 0.1.6` en macOS y de
winebth y winemenubuilder en Wine. Quedan pendientes la ejecución nativa
de este cambio en Windows 11 y ambos Mac y las sesiones físicas de los
cinco destinos. Se reserva Actions para hitos nativos.

## Repetición

Preparar la [sesión aislada de Orca](../orca/README.md#reproducción).
Ejecutar desde la raíz, con una sola instancia de Orca por vez.

```bash
set -e
ctest --test-dir target/qt -C Release -R '^navigation$' --output-on-failure
out=$(mktemp -d)
for test in recent cycle; do
    VRS_FILES="$test" sh parity/orca.sh target/qt/vrs-qt "$out/$test-x11"
    VRS_FILES="$test" VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/$test-wayland"
done
```

En un equipo físico, abrir A y B en ese orden. Editar B sin guardar,
mantener Control, pulsar Tab, abajo y arriba. El lector debe identificar
A, B y A. Cerrar A desde el selector y comprobar que B conserva el
foco y que deshacer revierte la edición.
