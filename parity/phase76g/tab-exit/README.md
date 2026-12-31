# Ctrl+W y las consultas pendientes del lector

En la [prueba de arranque](../blank-start/README.md), se abre `nota.txt`,
se crea `Untitled-1` con Ctrl+N y se cierra con Ctrl+W. Qt destruía
la interfaz PageTab mientras Orca aún consultaba el objeto anterior.
La pestaña ya no se podía activar, pero el bus recibía consultas a
una ruta inexistente.

## Cambio

La [barra](../../../qt/accessible_tabs.cpp) retira la asociación con la
vista y deshabilita el botón antes de comunicar la retirada. Con accesibilidad
activa mantiene la última referencia de Qt por barra hasta el siguiente
cierre o la destrucción del grupo. El objeto retirado responde como
invisible y deshabilitado. No conserva el documento, el nombre o la ruta.
No ocupa un índice de la barra ni acepta selección, incluso si se vuelve
a abrir el mismo archivo.

La [regresión de Qt](../../../qt/drop_test.cpp) fallaba al consultar la
referencia ya inválida. Comprueba que no tenga texto, acciones ni
geometría, fuerza la entrega de las eliminaciones diferidas y vuelve a
abrir la misma ruta. Invoca una acción antigua mientras otra vista está
seleccionada y comprueba que la selección no cambia y que
ambos archivos permanecen intactos. Después del siguiente cierre la
referencia anterior desaparece.

## Mediciones

Se ejecutó Qt 6.8.2 con xcb en Xvfb y Wayland sin DISPLAY en Weston
anidado. Orca y el teclado permanecieron en Xvfb. La [sonda](../../atspi_start.py)
verifica también las consultas tras Ctrl+N y Ctrl+W. Se registró el texto
preparado por el lector sin sintetizar audio.

| Versión en los [datos](runs.json) | Consultas fallidas X11 | Wayland | Avisos de retirada procesados por sesión |
|---|---|---|---|
| Control de `802e060` | 2 | 2 | 0 |
| `pilot`, comunicar la retirada y destruir en el ciclo siguiente | 8 | 8 | 1 |
| `hold`, conservar la última referencia | 0 | 0 | 1 |
| `after1` a `after3`, desactivar antes de avisar y conservar | 0, 0, 0 | 0, 0, 0 | 1 |

Los SHA-256 de las trazas coinciden con la [apertura directa](../blank-start/file.json).
En las seis repeticiones finales AT-SPI confirmó el foco en el editor,
el texto `uno` y el archivo original intacto. El resultado se limita al
último cierre de cada barra. Una ráfaga podría dejar consultas más antiguas.

**Diferencia en esta revisión.** El foco de lectura de Orca se desplaza del editor
a la pestaña seleccionada al crear el documento y al regresar al archivo.
Los campos `reader_focus` y `tab_speech` cuentan esos desplazamientos y
los anuncios de pestaña. Se observaron dos de cada tipo por sesión tanto
en el control como en la versión final. La selección de la pestaña y el
foco de teclado del editor son correctos en la instantánea de AT-SPI.
La [medición posterior](../tab-focus/README.md) comprueba la corrección
del foco de lectura y cuenta también los anuncios de contexto.

Al empezar con una [carpeta](../blank-start/folder.json) y al cerrar
archivos homónimos desde la [barra](../close-identity/after.json) o
desde [Ctrl+Tab](../recent-close/after.json) se conservaron las trazas
en ambos perfiles. En los tres casos siguió apareciendo un aviso de
dbind sobre una señal ChildrenChanged sin origen válido por ejecución.
No hubo consultas a rutas caducadas ni interfaces inválidas en Qt.
La [prueba posterior del aviso de cierre](REMOVAL.md) identifica la causa
y comprueba el origen de la señal con un observador independiente.

## Validación local

Los 46 pasos de estado con tres referencias de VS Code por perfil pasaron
en Xvfb y Sway anidado. Los CSV de ventana y las 324 observaciones por
región coinciden con los de la [entrega anterior](../blank-start/README.md).
Se mantienen las diferencias visuales registradas.

Pasaron formato, Clippy, arquitectura, actionlint, las 244 pruebas del
workspace con rust-analyzer, una del laboratorio, 341 de Python y 16 de
CTest. Se repitieron arrastre, ciclo de vida y navegación en Xvfb con
accesibilidad, Weston anidado y Wine con FreeType. Se inspeccionó la
instalación cruzada con MinGW y CXX. Se comprobó Rust sin el puente
para Windows MSVC y ambos Mac. Hubo avisos de vigilancia de rutas de
rust-analyzer, compatibilidad futura de `block 0.1.6` en macOS y servicios
winebth y winemenubuilder en Wine. Pendientes la ejecución nativa de
este cambio en Windows 11 y ambos Mac y las sesiones físicas en los
cinco destinos. La entrega intermedia se validó sin gastar cuota de Actions.

## Repetición

Preparar la [sesión aislada](../orca/README.md#reproducción) y compilar
en release. Usar directorios nuevos y una sola instancia de Orca a la vez.

```bash
set -e
ctest --test-dir target/qt -C Release -R '^drop$' --output-on-failure
out=$(mktemp -d)
for n in 1 2 3; do
    VRS_FILES=start-file sh parity/orca.sh target/qt/vrs-qt "$out/x11-$n"
    VRS_FILES=start-file VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/wayland-$n"
done
```
