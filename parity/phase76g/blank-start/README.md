# Arranque sin pestañas ocultas

En `129849f`, la ventana construía una vista antes de abrir las rutas
de la línea de comandos. El grupo ocultaba la barra inicial pero añadía
una pestaña seleccionada y su acción de cierre. Incluso con un archivo
como argumento, Qt registraba el botón de `Untitled-1` antes de retirarlo.

La [ventana](../../../qt/window.cpp) espera hasta la apertura o el primer
evento de presentación para crear una vista. El [grupo](../../../qt/group.cpp)
usa la marca `blank` de Rust. En la superficie inicial mantiene disponibles
el foco y la escritura, sin exponer una pestaña seleccionada. Al volver a
ese estado libera también la ruta, las migas de pan y los desplazamientos.
Un archivo de cero bytes o un documento nuevo explícito tienen su propia
pestaña aunque el texto esté vacío.

## Comprobación con AT-SPI

La [sonda](../../atspi_start.py) registra el nombre y texto del editor
enfocado y las pestañas seleccionadas al arrancar, después de Ctrl+N y
tras Ctrl+W. Antes de Ctrl+N cuenta cuántas veces Qt registró el botón
de cierre de `Untitled-1`. El archivo de prueba conserva el texto `uno`.

| Argumento | Pestaña al arrancar | Después de Ctrl+N | Después de Ctrl+W | Altas del botón inicial |
|---|---|---|---|---|
| [Carpeta anterior](before-folder.json) | Untitled-1 | Untitled-1 | Untitled-1 | 1 |
| [Carpeta actual](folder.json) | Ninguna | Untitled-1 | Ninguna | 0 |
| [Archivo anterior](before-file.json) | nota.txt | Untitled-1 | nota.txt | 1 |
| [Archivo actual](file.json) | nota.txt | Untitled-1 | nota.txt | 0 |

En Debian x64 con Qt 6.8.2 se usó xcb en Xvfb y Qt Wayland sin DISPLAY
en Weston anidado. Orca y la inyección del teclado permanecieron en
Xvfb. Se comprobó el árbol de accesibilidad sin síntesis de voz.
Los [datos](runs.json) separan el control, el piloto y tres repeticiones
finales por escenario y perfil. Las huellas SHA-256 corresponden a las
trazas anteriores. La lista `full_missing` conserva el recuento de
consultas fallidas de cada sesión completa en ese mismo orden.

En el arranque no hubo consultas fallidas en ninguno de los perfiles,
incluidos los controles. La presencia de la pestaña oculta se detectó
por la selección y la caché de Qt. Al comenzar con un archivo, el
cierre posterior del documento creado con Ctrl+N produjo dos consultas
a la interfaz PageTab retirada en cada ejecución, también con el control.
El [ensayo posterior de Ctrl+W](../tab-exit/README.md) resuelve esas
consultas. En las sesiones de carpeta el recuento completo fue cero.
El aviso intermitente de arranque de la [entrega anterior](../recent-close/README.md)
no se puede cuantificar como una reducción de frecuencia con estas muestras.

## Regresión

La [prueba de ciclo de vida](../../../qt/tests.cpp) falló con la barra
oculta que retenía una pestaña. Ahora comprueba también la selección
accesible vacía al cerrar la última, la apertura directa sin editor extra
y el foco tras un error. Escribe en un borrador, abre dos archivos, vuelve
por el identificador original y deshace la edición.

En Xvfb se repitió tres veces el [recorrido de once acciones](../untitled/README.md).
Los números de los documentos sin ruta coinciden con las tres referencias
de VS Code. Se conserva el sufijo propio del título. El recorrido de
[Ctrl+Tab](../recent-close/README.md) mantuvo la edición pendiente y la
identidad de los botones en ambos perfiles. Se repitió el aviso de dbind
sobre StateChanged sin origen válido al cerrar. En Xvfb y Sway anidado,
los 46 pasos de estado pasaron con tres referencias de VS Code por perfil.
Los CSV de ventana y de 324 observaciones por región fueron idénticos
a los de la entrega anterior. Persisten las diferencias visuales registradas.

Pasaron 244 pruebas del workspace Rust con rust-analyzer, una del
laboratorio, 339 de Python, 16 de CTest, formato, Clippy, arquitectura
y actionlint. Se repitieron ciclo de vida, navegación y entrada en Xvfb
con accesibilidad, Weston anidado y Wine con FreeType. Se inspeccionó la
instalación cruzada de MinGW con CXX. Para Windows MSVC y ambos Mac se
comprobó Rust sin el puente. Hubo avisos de vigilancia de rutas de
rust-analyzer, de compatibilidad futura de `block 0.1.6` en macOS y de
winebth y winemenubuilder en Wine. Las sesiones físicas de los cinco
destinos y la ejecución nativa en Windows 11 y ambos Mac siguen pendientes.
Se reservó Actions para hitos nativos.

## Repetición

Desde la raíz, en la [sesión aislada de Orca](../orca/README.md#reproducción),
con el ejecutable de confianza compilado en release.

```bash
set -e
ctest --test-dir target/qt -C Release -R '^lifecycle$' --output-on-failure
out=$(mktemp -d)
for test in start-folder start-file; do
    VRS_FILES="$test" sh parity/orca.sh target/qt/vrs-qt "$out/$test-x11"
    VRS_FILES="$test" VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/$test-wayland"
done
```
