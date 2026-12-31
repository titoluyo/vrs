# Texto y selección al cambiar de pestaña

La [prueba de ventana](../../qt/reader_test.cpp) crea dos archivos
temporales. Abre el primero y selecciona un acento combinado, un espacio
y un globo. Abre el segundo y selecciona dos ideogramas después de un
emoji y un CRLF. Cierra la segunda pestaña y vuelve a consultar el primer
editor sin restablecer la selección desde la prueba.

| Archivo | Texto literal con escapes | Selección | Rango UTF-16 |
|---|---|---|---|
| edición 東京.txt | `uno e\u0301 🌍\r\ndos` | `e\u0301 🌍` | [4, 9) |
| otro.txt | `a🌍\r\n東京\r\n` | `東京` | [5, 7) |

En los tres estados se exige foco interno en el editor, nombre con
archivo y grupo, rol de edición multilínea, texto completo y selección.
Al terminar se comparan los bytes de ambos archivos. Las muestras son
pequeñas para poder comparar el contenido entero. No se mide el coste
de leer un documento grande.

## Capas comprobadas

- `reader` comprueba las interfaces de Qt con `offscreen` y sirve de
  control portátil. En Linux también se ejecutó con xcb en Xvfb y Wayland
  en Weston anidado. Pasaron 17 pruebas de CTest con rust-analyzer y seis
  pruebas de ventana en cada perfil.
- `cocoa-reader` consulta el [elemento enfocado de AppKit](../../qt/macos/reader_test.mm)
  desde la vista de la propia ventana. Exige área de texto, título, valor,
  número de unidades UTF-16, intervalo y contenido de la selección.
- `windows-reader` abre un [cliente de UI Automation](../../qt/windows/uia_reader.cpp)
  en un proceso independiente para que Qt siga atendiendo la ventana.
  Busca un único control de edición con el nombre esperado entre los
  descendientes de esa ventana. Pide a TextPattern el documento y el
  rango seleccionado. Los textos elegidos aparecen una sola vez.
  El foco de escritorio de Windows se debe observar por separado.

Los clientes son exclusivos de CTest. El producto mantiene el puente
CXX y sus componentes de Qt Widgets. No se inicia un lector de pantalla
ni se solicita permiso para inspeccionar el escritorio de otras aplicaciones.

## Reproducción

En una [compilación nativa](../../qt/README.md#construcción-nativa) con
Qt 6.8.2 y las pruebas habilitadas, desde la raíz y en una sesión gráfica,
ejecutar en cada máquina

```sh
ctest --test-dir target/qt -C Release -R "^(reader|cocoa-reader|windows-reader)$" --output-on-failure
```

En macOS y Windows comprobar que aparecen dos pruebas, incluida la del
sistema. En Linux se registra solo el control portátil. Para ejecutar
el mismo control sobre los complementos de Linux en sesiones independientes

```sh
QT_QPA_PLATFORM=xcb target/qt/reader-test
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/reader-test
```

El ensayo con MinGW cruzado compiló el cliente. Wine 10 de Debian
reconoció el control de edición y su nombre, pero registró
`uia_element_GetCurrentPattern: stub`. Al repetir también se observó
el vencimiento del plazo del cliente. Este ensayo no acredita el texto
ni la selección en Windows.

## Comprobación humana

En un equipo de pruebas con Orca, VoiceOver o Narrador, abrir el primer
archivo, seleccionar el texto de la tabla, abrir el segundo y seleccionar
los ideogramas. Cerrar la segunda pestaña y pedir al lector que anuncie
la selección y el nombre del editor. Registrar el sistema, el lector,
el teclado, el foco visible y lo que se oye en los tres estados. Comprobar
que ningún anuncio se refiere a la pestaña cerrada. Repetir en X11,
Wayland, Mac Intel, Mac Apple Silicon y Windows 11.
