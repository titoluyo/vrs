# 7.6G · Foco del Explorador desde el teclado

El [registro de Rust](../../../crates/commands/src/registry.rs) distingue
dos comandos. Las combinaciones usan la tecla principal de cada sistema.

| Acción | Comando | Linux y Windows | macOS |
|---|---|---|---|
| Mostrar el Explorador | `workbench.view.explorer` | Ctrl+Mayús+E | ⌘Mayús+E |
| Mostrar u ocultar la barra lateral principal | `workbench.action.toggleSidebarVisibility` | Ctrl+B | ⌘B |

En Qt, al pulsar Ctrl+Mayús+E desde el editor se muestra el árbol y se
le entrega el foco. Al repetir el atajo sobre el árbol, el teclado vuelve
al grupo activo y el Explorador permanece visible. El icono conserva el
[comportamiento del ratón](../activity/README.md). En el menú View se
añadió Explorer. En la paleta, la consulta `explorador` muestra
`View: Show Explorer` y `barra lateral principal` encuentra la otra acción.

Al probar el encabezado contraído, el árbol oculto perdía el foco sin
asignarlo al encabezado. El [Explorador](../../../qt/explorer.cpp) ahora
lo asigna al encabezado y dibuja allí el indicador. Una segunda pulsación
desde el editor vuelve al encabezado sin expandir la carpeta. Esta
comprobación de Qt se mantiene separada de la comparación con VS Code.

## Reproducción

Usar el [laboratorio de Linux](../../README.md) con Qt, Xvfb y Sway,
teclado estadounidense y proyectos desechables. La
[prueba de la barra de actividad](../../activity.py) conserva la posición
del puntero y las acciones en los dos perfiles. Para VS Code 1.151.1
sustituir `qt target/qt/vrs-qt` por `code "$CODE"` y elegir un directorio
nuevo para cada repetición. El parámetro `--container` se reserva para el
entorno aislado de referencia.

```bash
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/focus-x11 --explorer
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/focus-wayland --explorer --wayland
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/focus-slow --explorer --wayland --settle-ms 1500
```

En [Omarchy](../../../packaging/arch/README.md#pasar-del-editor-al-explorador-con-el-teclado)
la prueba manual añade una selección en el segundo grupo y la recuperación
del foco con la carpeta contraída.

## Resultados

Se abrió `a.txt` y se hizo clic en el texto. Se pulsó dos veces el atajo
del Explorador, se ocultó la barra con Ctrl+B y se recuperó con el atajo.
Se probó también el retorno desde Búsqueda y Extensiones. Cada captura
verifica la visibilidad de la barra lateral, el icono activo y el color de
selección del archivo en el árbol. Se comprobaron el título del documento,
el foco de la ventana y las sumas de los tres archivos del proyecto.

La versión de partida fue `2d7845abb4b839177e2f7bfcdd6f733c490e5cbd`.
Los informes conservan las sumas de los ejecutables y las capturas. Las
comparaciones de 650 ms usan como control el primer recorrido de VS Code
de cada sesión. Los intervalos indican cuánto esperó la prueba tras cada
acción. No son mediciones de latencia.

| Sesión | Antes | Después | Volver desde Extensiones |
|---|---:|---:|---|
| [X11 sobre Xvfb](x11.json) | 5/11 | 11/11 | [Antes](x11-before.png) · [Después](x11-after.png) |
| [Wayland sobre Sway anidado](wayland.json) | 5/11 | 11/11 | [Antes](wayland-before.png) · [Después](wayland-after.png) |

En X11 coincidieron las tres repeticiones de referencia. En Wayland,
a 650 ms, dos controles coincidieron en los once pasos. Uno seguía
[mostrando la barra tras Ctrl+B](wayland-ref3-hidden.png) y otro
[mostraba aún Extensiones](wayland-ref4-from-extensions.png). Cada uno
de esos dos controles coincidió en diez pasos. Se conservaron los cuatro
recorridos completos. En otro intento, VS Code agotó la espera de
arranque del proyecto antes de recibir las acciones. Se volvió a ejecutar
en un perfil nuevo.

Con el intervalo de 1500 ms coincidieron los once pasos de las tres
repeticiones de VS Code y del recorrido de VRS Qt en Wayland. También
cambió la carga de la máquina
entre series, por lo que queda abierta la causa de la variación.

## Regresión y límites

Los controles de estado de P01 a P06 pasaron en los 46 pasos frente a
cada una de las tres referencias por sesión. Se compararon las capturas
de la compilación final con la [versión anterior](../activity/README.md).

| Perfil | Capturas idénticas a la versión anterior | Diferencia con VS Code en P04, paleta | Evidencia |
|---|---:|---:|---|
| [X11](x11-meta.json) | 44/46 | 17,04365 % → 17,11299 % | [Ventana](x11-flows.csv) · [Regiones](x11-regions.csv) |
| [Wayland](wayland-meta.json) | 43/46 | 17,10576 % → 17,17510 % | [Ventana](wayland-flows.csv) · [Regiones](wayland-regions.csv) |

Cambió la lista de la paleta al incluir la nueva acción. En P06 cambió
una región de 9 × 13 píxeles de la tabla de atajos. En Wayland cambió
también una franja de 1 × 14 píxeles en la consulta de P04. Los seis
casos de paridad siguen abiertos.

La [prueba de navegación](../../../qt/navigation_test.cpp) comprueba el foco
en el segundo grupo, la selección, las consultas Unicode y el encabezado
contraído. El [puente](../../../crates/qt-bridge/src/tests.rs) comprueba el
despacho desde el panel y los campos, la selección sin cambios y la búsqueda
en español. La primera prueba de la paleta devolvía dos acciones para
`explorador`. Se corrigió el nombre en español de la acción de Ctrl+B.
La variante de recuperación egui muestra el árbol y conserva el documento
sin guardar. El ensayo gráfico de foco corresponde a Qt.

Se verificaron formato, Clippy, arquitectura, actionlint, 214 pruebas Rust
del workspace con integración, una del laboratorio, 243 de Python y 16 de CTest. Se
repitieron navegación, entrada, búsqueda y extensiones en xcb y Weston
anidado. La instalación cruzada con MinGW superó la inspección de
dependencias. En Wine con FreeType pasaron ventana, entrada, navegación y
búsqueda. Persisten avisos sobre menús y Bluetooth en Wine. Los controles
cruzados de Rust para Windows MSVC y macOS Intel y Apple Silicon excluyen
CXX. Sigue el aviso de compatibilidad futura de `block 0.1.6`. Faltan la
ejecución nativa en esos destinos y la validación con teclados físicos,
métodos de entrada y lectores de pantalla.
