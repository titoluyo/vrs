# 7.6G · Alternar las vistas de la barra lateral

El [ensayo del contorno](outline/README.md) mide el borde de la barra con la vista lateral abierta y oculta.

El [recorrido](../../activity.py) amplía P01 y P02 en el perfil Linux de
[VS Code 1.151.1](../../reference.json). Abre `a.txt`, alterna el Explorador,
busca `tex`, alterna Búsqueda y Extensiones y vuelve al árbol. Usa tanto
los iconos como Ctrl+B. Se comprueban el título del documento, el foco de
ventana y los archivos del proyecto. En cada captura a 1280 × 800 se leen
por separado el fondo de los tres botones, la posición de las pestañas y
el color de la selección activa en el árbol. Son indicadores visuales
del perfil oscuro al 100 %.

| Sesión | Coincidencias anteriores | Coincidencias actuales | Ctrl+B desde Búsqueda |
|---|---:|---:|---|
| [X11 con Xvfb](x11.json) | 10/17 | 17/17 | [Antes](x11-before.png) · [Después](x11-after.png) |
| [Wayland con Sway anidado](wayland.json) | 10/17 | 17/17 | [Antes](wayland-before.png) · [Después](wayland-after.png) |

Se usaron tres controles de VS Code por sesión. Los tres dieron los mismos
estados en cada perfil. Los informes conservan las sumas de los programas,
los archivos iniciales y las capturas de cada recorrido. El ejecutable de
partida corresponde a `a6ad73d`. Los metadatos de los recorridos completos
identifican la revisión de partida y la suma de la compilación modificada.

En las pruebas iniciales una copia renombrada de Qt no fue localizable por
la clase de ventana. Se repitió con el nombre `vrs-qt`. Dos intentos de
la segunda referencia Wayland capturaron el título del proyecto antes de
que apareciera el documento. Se descartaron ambos y se repitió en un perfil
nuevo con una espera de hasta cinco segundos por el título inicial.
Se mantienen las comprobaciones del título y el foco en todos los pasos.

## Cambios

- El botón marcado sigue la vista que se ve. Al ocultar la barra o maximizar
  el panel se desmarcan los tres. Pulsar el icono visible oculta la barra.
- El [registro de Rust](../../../crates/commands/src/registry.rs) admite
  Ctrl+B, o ⌘B en macOS, en los campos de Búsqueda y Extensiones. La tabla
  de atajos y el despacho consultan la misma regla.
- Al mostrar la vista con el icono, el foco pasa al árbol o al filtro.
  Al restaurarla con Ctrl+B el foco permanece en el editor. El borde de
  Extensiones indica si el filtro tiene el foco.
- La [prueba de Qt](../../../qt/navigation_test.cpp) verifica el estado
  marcado mediante QAccessible, ambas consultas, la selección y el foco
  del segundo grupo y la restauración tras maximizar el panel. La búsqueda
  vuelve a consultar al mostrarse. No se conserva un proceso de búsqueda
  oculto.

## Repetición

En el [laboratorio Linux](../../README.md) ejecutar desde la raíz con
el entorno de Qt y Sway. Para la referencia sustituir `qt target/qt/vrs-qt`
por `code "$CODE"` y usar directorios nuevos en cada intento. La opción
`--container` de VS Code se reserva para el laboratorio aislado.

```bash
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/activity-x11
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/activity.py qt target/qt/vrs-qt target/activity-wayland --wayland
```

En [Omarchy](../../../packaging/arch/README.md#alternar-vistas-laterales-en-hyprland)
se puede comprobar el foco y la selección con un teclado físico.

## Regresión y límites

Pasaron los controles de estado de los 46 pasos de P01 a P06 frente a las
tres referencias de cada perfil. La diferencia visual en la región de
actividad de P01 con la barra lateral oculta disminuyó frente al
[recorrido anterior](../quit/README.md).

| Perfil | Píxeles distintos antes | Después | Informes completos |
|---|---:|---:|---|
| [X11](x11-meta.json) | 11,46260 % | 9,38495 % | [Ventana](x11-flows.csv) · [Regiones](x11-regions.csv) |
| [Wayland](wayland-meta.json) | 12,05662 % | 9,97897 % | [Ventana](wayland-flows.csv) · [Regiones](wayland-regions.csv) |

Los seis casos de paridad siguen abiertos. La forma de los iconos y la
presentación de las vistas aún difieren. Pasaron 211 pruebas del workspace
con integración de lenguaje, una del laboratorio, 242 de Python y 16 de
CTest, además de formato, Clippy, actionlint y arquitectura. Se repitieron
navegación, entrada, búsqueda y extensiones en xcb y Weston anidado.

Se verificaron las dependencias del paquete cruzado de MinGW. En Wine con
FreeType pasaron ventana, entrada, navegación y búsqueda. Persisten los
avisos de menús y Bluetooth de Wine. Las comprobaciones cruzadas de Rust
para Windows MSVC y ambas arquitecturas de macOS excluyen CXX. Sigue el
aviso de compatibilidad futura de `block 0.1.6`. Faltan las sesiones
físicas, las pruebas con lectores de pantalla y la validación nativa de
Windows 11 y macOS.
