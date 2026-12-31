# P06 · Entrada tardía después de cambiar de foco

En `aedca99`, con `001` seleccionado, se abrió Extensiones y se envió
al editor un `QInputMethodEvent` que confirmaba `本`. El foco estaba
en el filtro. El evento se aceptó, la revisión aumentó en uno y el
documento pasó de `001 café 🦀` a `本 café 🦀`. Es una entrega tardía
simulada con Qt sobre un archivo temporal. No se ha observado que un
teclado concreto la genere por sí solo.

El [editor](../../../qt/editor.cpp) comprueba el receptor del teclado
en su ventana antes de procesar una tecla o una composición. Consume la
tecla tardía para impedir que se propague y deja la composición sin
aceptar. La selección permanece disponible para los lectores de pantalla.
La comprobación se limita al cambio de receptor dentro de la ventana.
Las operaciones explícitas de accesibilidad y el pegado con el botón
central conservan sus rutas propias.

## Controles de regresión

- [Entrada](../../../qt/input_test.cpp). Con el foco en el filtro se
  enviaron confirmación, reemplazo, preedición, cortar, pegar y escritura
  al editor anterior. Se verificó después de cada evento el texto, la
  revisión, la selección, el foco, la composición y el portapapeles.
  Al volver con Ctrl+1, cortar edita una sola vez y deshacer recupera
  el texto. Tras Ctrl+K, las teclas A, Ctrl+X, Ctrl+V y Escape cancelan
  la espera sin alterar la selección ni enviar texto al portapapeles.
  Esto cubre la cancelación por teclado del
  [control de egui](../../../crates/desktop/src/tests.rs).
- [Navegación](../../../qt/navigation_test.cpp). El primer ensayo falló
  al ocultar la barra lateral. El control enviaba Ctrl+B siempre al
  primer editor incluso con el foco en el árbol de archivos. Ahora
  entrega las teclas al control enfocado y comprueba la misma secuencia
  de ocultar, abrir y volver a mostrar el archivo seleccionado.
- Ambos controles pasaron en Xvfb y en Weston anidado. Entrada también
  pasó con `offscreen` a 100 %, 125 %, 150 % y 200 %. Se verificaron los
  46 pasos P01–P06 con tres referencias en cada perfil de Xvfb y Sway
  anidado. Las 92 capturas de Qt coinciden en RGB con las de `aedca99`.
  Persisten las diferencias anteriores respecto de VS Code.

## Composición con foco

Se repitió la [prueba de IBus y Cangjie 5](../IME.md) en Linux x64.
En [X11](x11-normal.json) y [Wayland](wayland-normal.json), cancelar
conservó el archivo, confirmar sustituyó `foo` por `曰` y deshacer
recuperó los bytes originales. Con la selección [fuera de pantalla](../ime-scroll/VERTICAL.md)
se verificaron también el desplazamiento y las huellas de los archivos
en [X11](x11-scroll.json) y [Wayland](wayland-scroll.json). IBus usa
el panel de X11 incluso con el cliente de Qt en Weston.

Con [text-input-v3](../textv3/README.md) en Sway anidado se probaron
[confirmaciones sucesivas y reemplazo](protocol-normal.json), el
[borde horizontal](protocol-edge.json) y el [desplazamiento vertical](protocol-vertical.json).
Los siete registros corresponden al mismo ejecutable con Qt 6.8.2.

Pasaron 267 pruebas de Rust con rust-analyzer, una del laboratorio Rust,
494 de Python y 19 de CTest, además de formato, Clippy, actionlint y
arquitectura. Se observaron avisos de vigilancia de rutas ausentes
en rust-analyzer. Entrega intermedia con `[skip ci]`. Quedan pendientes
la ejecución nativa de esta revisión en macOS Intel, Apple Silicon y
Windows 11 y los teclados físicos en los cinco destinos.

La [prueba del selector](SELECTOR.md) cubre la entrega de un evento
de composición tras cancelar Ctrl+P y el portapapeles de Atajos.

La [prueba de los paneles](PANELES.md) cubre el árbol de archivos,
el filtro de extensiones, los diagnósticos y las sugerencias de lenguaje.

## Repetir en Omarchy

Desde la raíz con las [dependencias de Arch](../../../packaging/arch/README.md#preparar-el-equipo).
El control de entrada modifica el portapapeles. Guardar antes su contenido.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target input-test navigation-test --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/input-test
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/navigation-test
```

Los dos ejecutables deben salir con código cero. Anotar la versión de
Qt, el compositor y el método de entrada. Estos controles envían eventos
de Qt y se complementan con el [ensayo guiado](../../../packaging/arch/README.md#probar-qt-y-la-recuperación-en-un-solo-comando).
