# P01 y P04 · Acciones de la barra lateral principal

El [registro de comandos](../../../crates/commands/src/registry.rs)
define los identificadores y contextos. El [puente](../../../crates/qt-bridge/src/picker/palette.rs)
filtra la paleta y ordena los resultados en Rust. El [adaptador](../../../qt/shell.cpp)
reordena los widgets de la ventana sin crear grupos nuevos ni sustituir
los filtros de búsqueda o de extensiones.

| Comando | Resultado |
|---|---|
| `workbench.action.focusSideBar` | Ctrl+0 o ⌘+0 muestra la barra principal y enfoca su última vista. En el Explorador contraído se enfoca la cabecera |
| `workbench.action.closeSidebar` | Cierra la barra visible. La paleta omite la acción cuando la barra está oculta |
| `workbench.action.toggleSidebarPosition` | Intercambia los lados de ambas barras y mueve los iconos de actividad y de distribución. La elección se restaura en la siguiente ventana del mismo perfil |

La [prueba de navegación](../../../qt/navigation_test.cpp) deja una edición
sin guardar y una selección antes del cambio de lado. Comprueba la
identidad de la vista, la selección, la revisión, el ancho de la barra y
la posición de los controles. También se vuelve a la búsqueda y a
Extensiones conservando el filtro `東京`. El [resolvedor](../../../crates/commands/tests/shortcuts.rs)
comprueba los tres mapas de teclado y evita interferir con la composición,
el selector de pestañas y las secuencias de dos pulsaciones.

## Comandos similares

En la consulta de P04, `Toggle Primary Side Bar Visibility`, la referencia
ofrece una coincidencia directa y cuatro sugerencias. Al mostrar la barra,
Qt presenta las cinco acciones en el orden observado. En la revisión
anterior solo aparecía la primera. Se comprueba la acción devuelta por cada
fila, incluso al cambiar el historial de comandos.

Para sugerir otros títulos se exigen tres palabras comunes y al menos el
60 % de la longitud en palabras del título y de la consulta. Se ignora
la categoría del título. Se ordena por número de palabras compartidas,
coincidencia del último término y nombre. Se muestran hasta cinco
sugerencias tras las coincidencias directas. La sección se identifica
en pantalla y en la descripción accesible de su primera fila.

Es una aproximación para el catálogo actual en inglés. Una consulta sin
coincidencia directa deja la lista vacía. Con la barra oculta, VS Code
1.151.1 llegó a sugerir alternar la barra secundaria en primer lugar al
buscar `Close Primary Side Bar`. En el ensayo preliminar Intro la ocultó.
VRS evita ejecutar una acción distinta en este caso. Se conserva esta
diferencia y se cancela con Escape en la comparación de los dos editores.

## Reproducción

Usar el entorno de [las pruebas de Linux](../../README.md) y los
[requisitos de Sway anidado](../sway/README.md). Desde la raíz, con
`CODE` apuntando al ejecutable de VS Code 1.151.1 y un directorio nuevo
en cada ronda, ejecutar tres controles por protocolo y la compilación
de Qt. Usar `--container` solo para Code en el contenedor aislado.

```bash
set -eu
out=$(mktemp -d)
for profile in x11 wayland; do
  args=()
  if [[ $profile == wayland ]]; then args+=(--wayland); fi
  for sample in ref1 ref2 ref3 qt; do
    app=(code "$CODE")
    if [[ $sample == qt ]]; then app=(qt target/qt/vrs-qt); fi
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
      python3 parity/quick_files.py --primary "${app[@]}" "$out/$profile-$sample" "${args[@]}"
  done
done
```

La [sonda](../../primary.py) espera el título de `a.txt` antes de
seleccionar `001`. Después de cada gesto comprueba el título, el foco de
ventana, el portapapeles y el fondo de tres puntos en y=406, x=320,
960 y 190. El fondo del editor es #1f1f1f y el de las barras #181818
en este perfil de 1280 × 800. Verifica los bytes del proyecto al terminar.
Los primeros ensayos con pausas fijas leían el estado anterior al cambio
de posición o enviaban teclas mientras se abría el editor. Se descartaron
y se acotó la espera por título y geometría sin repetir los gestos.

Para la prueba física consultar las [instrucciones de Omarchy](../../../packaging/arch/README.md#mover-y-enfocar-la-barra-principal-en-hyprland).

## Resultados en Linux x64

Los [seis estados por ejecución y las huellas de los binarios](sessions.json)
coincidieron en selección, foco de ventana y colores con los tres controles
de VS Code 1.151.1 por protocolo. El nombre de documento coincide y el
sufijo del título identifica a cada aplicación. Las dos sesiones usaron
Qt 6.8.2 con renderizado por software. El cambio a la derecha se muestra
en [Xvfb con Code](x11-ref1-right.png), [Xvfb con Qt](x11-qt-right.png),
[Sway anidado con Code](wayland-ref1-right.png) y [Sway con Qt](wayland-qt-right.png).
En X11 el texto del editor tras el cambio empieza cuatro píxeles más a
la izquierda en VRS. La barra de chat sigue sin servicio.

Se repitieron los 46 pasos frente a las tres referencias de cada sesión.
Pasaron las comprobaciones de gestos, título normalizado, foco de ventana,
portapapeles y archivos. Se comparó cada imagen RGB sin realineación ni
máscaras. La compilación anterior usa el código de `0159f7b` y la nueva
parte de `dce9a5a`. En la ventana solo cambiaron las cifras de dos pasos.

| Región y acción | X11 anterior → Qt | Wayland anterior → Qt |
|---|---:|---:|
| P04, paleta filtrada, 602 × 159 en (340, 6) | [62,73533 → 28,17756 %](x11-filtered.png) | [62,73533 → 28,17756 %](wayland-filtered.png) |
| P04, ventana al filtrar | [16,41201 → 13,18174 %](x11-results.csv) | [16,47285 → 13,24258 %](wayland-results.csv) |
| P06, ventana al abrir la tabla de atajos | 22,03281 → 22,02217 % | 22,09336 → 22,08418 % |

La variación máxima entre los tres controles de la paleta filtrada fue
0,03343 % en X11 y 0,55267 % en Wayland. Persisten diferencias en
tipografía, teclas y resaltado. De las 324 mediciones por sesión
mejoraron cuatro tanto en [X11](x11-regions.csv) como en
[Wayland](wayland-regions.csv). En Wayland empeoró la zona izquierda
cubierta por la tabla de P06, de 22,66192 % a 22,66865 % frente a un
ruido máximo de 0,00135 %. Queda fuera del margen observado. El resto
de las mediciones permanece igual al [control anterior](../secondary/README.md).

Pasaron formato, Clippy, arquitectura, actionlint, 235 pruebas Rust del
workspace con rust-analyzer, una del laboratorio, 305 pruebas Python y
16 de CTest en Linux. Se repitieron búsqueda, edición, ventana, entrada
y navegación en Xvfb y Weston anidado. Los chequeos cruzados de Rust
para Windows MSVC y ambos Mac excluyeron el puente. Persiste el aviso de
compatibilidad futura de `block 0.1.6` en macOS.

MinGW x64 compiló el puente y Qt. Se verificó la estructura del paquete
y las mismas cinco pruebas pasaron en Wine con FreeType. Hubo avisos de
`winebth` y `winemenubuilder`. Estas ejecuciones no acreditan una sesión
de Windows 11 ni un escritorio físico de macOS o Linux.

## Posición entre proyectos

La [prueba de reinicio](../../primary_restart.py) abre tres carpetas
nuevas con el mismo perfil de usuario. Inicia tres procesos sucesivos
y exige un cierre normal con Ctrl+Mayús+W antes de abrir el siguiente.
Usa los tres puntos de color de la prueba anterior y comprueba que los
archivos de cada proyecto mantengan sus huellas.

| Proceso | Al abrir | Acción en la paleta | Antes de salir |
|---|---|---|---|
| 1 | Izquierda | Toggle Primary Side Bar Position | Derecha |
| 2 | Derecha | Toggle Primary Side Bar Position | Izquierda |
| 3 | Izquierda | Ninguna | Izquierda |

En el control anterior de Qt en Xvfb, el segundo proyecto volvió a
la izquierda. El adaptador ahora lee el INI de usuario al crear la
ventana y solo escribe cuando se ejecuta la acción de cambio de lado.
El modelo de edición y los proyectos quedan al margen. La prueba
`navigation` comprueba el ancho de la barra al abrir a la derecha, la
disposición de los iconos, el aislamiento entre perfiles, una preferencia
desconocida y el aviso ante un fallo de escritura.

Para repetir, usar el entorno y las variables de la sección anterior.
En cada ejecución elegir una carpeta de salida nueva.

```bash
set -eu
out=$(mktemp -d)
for profile in x11 wayland; do
  args=()
  if [[ $profile == wayland ]]; then args+=(--wayland); fi
  for sample in ref1 ref2 ref3 qt; do
    app=(code "$CODE")
    if [[ $sample == qt ]]; then app=(qt target/qt/vrs-qt); fi
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
      python3 parity/primary_restart.py "${app[@]}" "$out/$profile-$sample" "${args[@]}"
  done
done
```

En [las mediciones](restart.json) coincidieron los cinco estados con
los tres controles de VS Code 1.151.1 en Xvfb y los tres en Sway
anidado sin XWayland. El registro conserva los colores y las huellas
de las capturas. Pasaron los 16 CTest y las cinco pruebas de ventana,
entrada, navegación, edición y disposición en xcb, Weston anidado y
MinGW bajo Wine. Los 46 pasos en Xvfb y Sway mantuvieron las tablas de
diferencias y de regiones del control anterior. Quedan pendientes el
escritorio físico, los cambios en vivo entre ventanas abiertas y la
paridad visual completa.
