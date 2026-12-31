# 7.6G · Acciones tardías al cerrar pestañas y grupos

## Riesgo y corrección

En `21c3178`, con dos pestañas A y B, el botón × de A pasaba a cerrar B
cuando B se desplazaba a la izquierda. El nombre accesible era correcto
pero una orden pendiente para A podía cerrar B. También era posible
dividir el grupo activo al pulsar un botón del grupo que acababa de
cerrarse, antes de que Qt procesara la destrucción diferida.

La [barra de pestañas](../../../qt/accessible_tabs.cpp) retira el botón
de la vista cerrada y conserva el de cada vista que permanece abierta.
El [grupo](../../../qt/group.cpp) enlaza cada botón al identificador
inmutable de la vista y desactiva sus controles al retirarse. La
[ADR 0001](../../../docs/adr/0001-responsabilidades.md#aplicación-en-76c)
documenta la decisión. Rust sigue controlando la apertura y el cierre.

- [Arrastre y accesibilidad](../../../qt/drop_test.cpp) mantiene los
  identificadores de dos botones, cierra la primera pestaña con Ctrl+W
  y envía una acción a la interfaz anterior si todavía existe. Comprueba
  el botón restante, el título, los dos grupos y los archivos guardados.
- [Ciclo de vida](../../../qt/tests.cpp) cierra el segundo grupo, pulsa
  el botón de división retirado, comprueba el foco del primer editor y
  fuerza la entrega de las eliminaciones diferidas.

Las dos regresiones se reprodujeron con el producto anterior en la
plataforma offscreen de Qt. Pasaron ambas tras la corrección.

## Prueba con Orca y AT-SPI

La [sonda](../../atspi_close.py) abre `a/nota.txt` y `b/nota.txt` desde
Ctrl+P. En B inserta una `x` sin guardar. Conserva referencias a las dos
acciones y pulsa la de A mediante AT-SPI. Cuando ambas pestañas tienen
el mismo nombre se muestra también la carpeta. Tras cerrar A desaparece
el sufijo de B. El editor debe conservar el foco y el texto `xdos`.
Los archivos deben seguir conteniendo `uno` y `dos`.

| Observación tras el cierre | [Control](before.json) | [Qt corregido](after.json) |
|---|---|---|
| Botón visible | Cerrar nota.txt | Cerrar nota.txt |
| Conserva la referencia de B | No | Sí |
| Reutiliza la referencia de A | Sí | No |
| Edición pendiente y archivos intactos | Sí | Sí |

En Debian x64 con Qt 6.8.2 y Orca, se ejecutó el editor en Xvfb y en
Weston anidado sin DISPLAY. Orca y la inyección de teclado permanecieron
en Xvfb. Se usó el registro del lector sin sintetizador. Los [datos](runs.json)
distinguen el piloto (`before`, `new1` a `new3`) de la repetición que
mide el intervalo de cierre (`control`, `after1` a `after3`).
La huella de cada recorrido corresponde al JSON de la sonda. El piloto
carecía del contador de consultas fallidas durante el cierre.

Los dos controles de cada perfil reproducen la reutilización del botón
retirado. Las seis ejecuciones corregidas por perfil conservan el de B.
En la segunda serie los controles y las seis repeticiones de Qt registraron
cero consultas a rutas caducadas desde la acción de cierre hasta la
comprobación del foco. Contar avisos por sí solo habría pasado por alto
el cambio de identidad.

Durante los recorridos completos persisten consultas a filas caducadas
de Ctrl+P y selecciones que Orca recibe después de la destrucción del
objeto. En la primera prueba corregida de X11 se observaron además
43 consultas al botón oculto de cierre de `Untitled-1` durante la
preparación. Queda pendiente investigar la vida de esos controles.
El [ensayo posterior de Ctrl+P](../quick-pending/README.md) resuelve
el caso de las filas. El botón de `Untitled-1` se sigue por separado.

## Alcance y pruebas

Pasaron los 46 pasos de estado con tres referencias de VS Code por perfil
en Xvfb y Sway anidado. Las 46 medidas de ventana y las 324 por región
de cada perfil fueron idénticas a las de [la paleta de líneas](../line-commands/README.md).
Se mantienen las diferencias visuales anteriores.

Pasaron las 244 pruebas de Rust con rust-analyzer, una del laboratorio,
330 de Python, formato, Clippy, arquitectura, actionlint y 16 de CTest.
Se repitieron ciclo de vida, arrastre y navegación en Xvfb con la
accesibilidad de Qt activada, en Weston anidado y bajo Wine con FreeType.
La instalación cruzada de MinGW con CXX pasó la inspección. Wine registró
avisos de winemenubuilder y winebth. Rust se comprobó para Windows MSVC
y ambos Mac sin el puente, con el aviso de compatibilidad futura de
`block 0.1.6` en macOS. Faltan las pruebas nativas del cambio en esos
sistemas y las sesiones físicas con lector en los cinco destinos. Esta
entrega intermedia se valida localmente para reservar la cuota de Actions.

## Repetición

En la [sesión aislada para Orca](../orca/README.md#reproducción), con
el ejecutable de confianza compilado en release y Qt Wayland disponible,
usar una carpeta nueva por ejecución.

```bash
set -e
out=$(mktemp -d)
ctest --test-dir target/qt -C Release -R '^(drop|lifecycle)$' --output-on-failure
for n in 1 2 3; do
    VRS_FILES=close sh parity/orca.sh target/qt/vrs-qt "$out/x11-$n"
    VRS_FILES=close VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/wayland-$n"
done
```

En un escritorio físico se puede abrir el mismo par de archivos temporales,
escribir en B y usar el lector para cerrar A. Comprobar que el foco sigue
en B y que la siguiente operación de deshacer revierte la edición de B.
