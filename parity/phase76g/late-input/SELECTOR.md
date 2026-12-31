# P04 y P06 · Entrada después de cerrar el acceso rápido

## Riesgo observado

En `ada0309`, sobre un archivo temporal con el texto `東京` y CRLF,
se escribió una `a` sin guardar. Tras abrir y cerrar el acceso rápido se
pulsó Ctrl+K. Se envió al campo oculto una confirmación tardía de `本`
mediante un evento de Qt y se pulsó Ctrl+S. El archivo pasó de
`e69db1e4baac0d0a` a `61e69db1e4baac0d0a`. La intención era abrir
Atajos. La edición pendiente se había guardado.

La confirmación activaba el filtrado de una consulta ya cancelada.
Al gestionar ese error el selector cancelaba la nueva secuencia de
teclas. El resolvedor de Rust recibía la última pulsación como una
orden independiente. En otro control, con el foco en el filtro de Atajos,
Ctrl+C enviado a la tabla anterior reemplazaba el portapapeles con la
asignación de la fila seleccionada.

Estos controles reproducen la entrega de eventos fuera de orden.
Queda por comprobar si un método de entrada físico genera esa secuencia.

## Corrección

El [control de foco](../../../qt/input_focus.h) comprueba la visibilidad del
destinatario dentro de la ventana y quién recibe el teclado. Lo comparten
el editor, la búsqueda, el acceso rápido, la paleta y Atajos. El filtro
de Qt consume las teclas tardías y deja sin aceptar los eventos de IME.
El [selector](../../../qt/picker.cpp) descarta también el filtrado de una
sesión cerrada. El resolvedor de comandos sigue en Rust.

Una primera versión requería que la ventana estuviera en pantalla.
La prueba de cierre de dos archivos homónimos prepara ambas ediciones
antes de mostrar la ventana y detectó que se perdían. Se corrigió la
comprobación de visibilidad para respetar el foco interno de esa ventana.

## Pruebas

- [Entrada](../../../qt/input_test.cpp) comprueba los bytes originales
  en disco y la apertura de Atajos. La tabla con foco copia un comando
  en formato JSON. Fuera de foco o cerrada conserva el portapapeles.
  También se comprueban Escape y la escritura en el filtro sin foco.
- Pasaron las 19 pruebas de CTest en Debian 13 con Qt 6.8.2. El caso
  de entrada se repitió con escalas 1, 1,25, 1,5 y 2 en offscreen.
  Entrada, edición, búsqueda y navegación pasaron con xcb en Xvfb y
  en Weston anidado con el cliente Wayland sin DISPLAY.
- Los mismos cuatro ejecutables compilados para Windows x64 con MinGW
  pasaron en Wine con FreeType. Se observaron los avisos de Wine sobre
  la integración del menú de inicio y el controlador Bluetooth.
- Las pruebas Wayland con [text-input-v3](../textv3/README.md) coincidieron
  con los registros de [composición](protocol-normal.json), [borde](protocol-edge.json)
  y [desplazamiento](protocol-vertical.json) excepto por la huella del editor.

Para repetir en Omarchy seguir [las instrucciones de entrada](README.md#repetir-en-omarchy).
Guardar antes el contenido del portapapeles. El caso usa un archivo temporal
y comprueba el resultado sin modificar los documentos del usuario.

## Comparación por paso

Se comprobaron los 46 pasos P01 a P06 contra tres referencias de VS Code
por perfil en Xvfb y Sway anidado. El [registro](selector.csv) conserva
el porcentaje de píxeles diferentes frente a la primera referencia de
cada perfil y la variación observada en las referencias. Las 92 capturas
RGB y los 12 archivos de traza coincidieron con los del ensayo anterior
de entrada tardía de Qt. El estado de los casos sigue siendo parcial.
En Atajos, la diferencia frente a la referencia de VS Code se mantiene
en 19,02070 % en Xvfb y 19,08125 % en Sway.

| Ejecutable | SHA-256 |
|---|---|
| Qt del ensayo anterior | `d80e9e6651c890970af56f99d06266aa885a8e1eeb5b5c1f2f3a9482679f2204` |
| Qt de esta corrección | `14ee7540783c8ff592e76b4bab07a6566b8872e28bda00ab0c96421220829e49` |
| Prueba de entrada Linux | `eedccb5c54a0332bb2129131b98aeff521c262ef8f3da57ca4cf011d4b638c07` |
| Prueba de entrada Windows GNU | `84c74ae9a0d3feea1ba3015ba416aeb17b63157f3af0b1906724b5f0a4b0b25e` |
