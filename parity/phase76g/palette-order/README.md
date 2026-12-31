# P04 · Orden, iniciales e historial de comandos

Con `a.txt` abierto y el foco en el editor, pulsar Ctrl+Mayús+P, escribir
`tpsbv` y pulsar Intro. Debe ocultarse la barra lateral. Pulsar Escape y
abrir otra vez la paleta. Intro debe restaurarla. El paso intermedio con
Escape permite repetir la prueba aunque la búsqueda no encuentre nada.

En el binario de `eb7d79e`, Intro no hacía nada al filtrar y la paleta
seguía abierta. El siguiente Intro en la lista sin filtro maximizaba el
panel de problemas. En la nueva versión se selecciona
`View: Toggle Primary Side Bar Visibility` en ambos casos.

| Perfil | Consulta anterior | Final anterior | Consulta actual | Comando reciente |
|---|---|---|---|---|
| [X11](x11.json) | [Sin resultados](x11-before-initials.png) | [Panel](x11-before-restore.png) | [Referencia](x11-ref1-initials.png) · [Qt](x11-after-initials.png) | [Referencia](x11-ref1-recent.png) · [Qt](x11-after-recent.png) |
| [Wayland](wayland.json) | [Sin resultados](wayland-before-initials.png) | [Panel](wayland-before-restore.png) | [Referencia](wayland-ref1-initials.png) · [Qt](wayland-after-initials.png) | [Referencia](wayland-ref1-recent.png) · [Qt](wayland-after-recent.png) |

El [filtro de Rust](../../../crates/qt-bridge/src/picker/palette.rs) acepta
iniciales de palabras en orden en los títulos ingleses. Para `tpsbv`
devuelve las posiciones UTF-16 de las cinco letras. Qt resalta esas
posiciones. Se conservan el filtro por términos, la búsqueda en español,
los identificadores y las combinaciones. Tras una coincidencia exacta y
los comandos usados recientemente, se ordena por título. La tabla de
atajos conserva su opción de ordenar por prioridad del resolvedor.

El comando `workbench.action.clearCommandHistory` pide confirmación. Se
prueban ambas respuestas en [Qt](../../../qt/navigation_test.cpp).
Cancelar conserva el orden y el foco vuelve al editor. Confirmar limpia
la lista de comandos de la ventana. El comando de borrado se excluye del
historial. El modelo conserva el texto y la lista de archivos recientes
por separado. Las descripciones accesibles de las primeras filas indican
`recently used` y `other commands` incluso en ventanas estrechas.

## Repetición en Linux

Usar el [laboratorio de paridad](../../README.md) con un directorio nuevo
por ejecución. Para medir VS Code 1.151.1, sustituir `qt target/qt/vrs-qt`
por `code "$CODE"`. Usar `--container` solo en el contenedor aislado.

```bash
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/history-x11 --palette --settle-ms 1500
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/history-wayland --palette --settle-ms 1500 --wayland
```

Cada paso comprueba el título y el foco de ventana. El estado compara
la visibilidad de la barra lateral y del campo de la paleta en la
captura. Se contrasta el contenido de los tres archivos con el proyecto
inicial. El intervalo entre pasos es fijo y no mide la latencia.
La [prueba de Omarchy](../../../packaging/arch/README.md#repetir-y-borrar-comandos-de-la-paleta)
incluye un cambio sin guardar y el diálogo de borrado.

## Evidencia y límites

En cada perfil los tres controles de VS Code coincidieron en ocho
estados. El binario anterior coincidió en cuatro y la nueva compilación
en ocho. En la tercera apertura de [X11](x11-ref3-open.png) y de
[Wayland](wayland-ref3-open.png), VS Code aún mostraba el tema de arranque.
El observador inicial rechazó el color del icono. Se volvieron a analizar
las diez trazas completas admitiendo ese estado inicial únicamente
cuando el fondo de la barra de título, la posición del árbol y la fila
seleccionada coinciden. Se conservaron todas las ejecuciones.

Los [metadatos de X11](x11-meta.json) y [Sway](wayland-meta.json)
indican el commit de partida en `revision`. El campo `binary` identifica
la compilación con los cambios de esta entrega. Se comprobaron los
46 pasos de P01 a P06 frente a cada uno de los tres controles por perfil.

Solo cambiaron dos capturas por perfil respecto del
[recorrido anterior](../explorer-focus/README.md). La paleta muestra el
catálogo ordenado y seis píxeles de la fila siguiente. En P06 la tabla
de atajos incluye el comando nuevo. El porcentaje mide píxeles RGB
distintos en la ventana respecto del primer control de VS Code.

| Flujo y regiones | P04 antes | P04 ahora | P06 chord antes | P06 chord ahora |
|---|---:|---:|---:|---:|
| [X11](x11-flows.csv) · [regiones](x11-regions.csv) | 17,113 % | [16,679 %](x11-palette.png) | 22,381 % | 22,216 % |
| [Wayland](wayland-flows.csv) · [regiones](wayland-regions.csv) | 17,175 % | [16,741 %](wayland-palette.png) | 22,442 % | 22,278 % |

En X11 la variación entre controles de la paleta llegó al 2,891 %.
La reducción observada es menor. En Sway los tres controles de esa
captura fueron idénticos. Persisten diferencias en el catálogo, las
sugerencias similares, la barra de desplazamiento y la presentación
de las teclas. El historial de VRS se limita a la sesión de la ventana.
La prueba de iniciales no cubre toda la búsqueda aproximada de VS Code.

En Linux pasaron los 16 casos CTest y las pruebas de navegación,
entrada, búsqueda y extensiones en Xvfb y Weston anidado. Se comprobó
Rust sin el puente para macOS Intel y ARM y Windows MSVC. MinGW compiló
el editor con Qt y CXX. Bajo Wine pasaron ventana, entrada, navegación
y búsqueda con FreeType. Wine registró avisos de winemenubuilder y
winebth. Quedan las pruebas nativas en Windows 11 y ambas arquitecturas
de macOS, el escritorio físico de Linux y los lectores de pantalla.
