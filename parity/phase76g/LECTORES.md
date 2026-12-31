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

## Pruebas nativas y nombre de archivo

La [primera matriz](https://github.com/titoluyo/vrs/actions/runs/52903108162)
de `c4dc506` verificó en [Windows MSVC](https://github.com/titoluyo/vrs/actions/runs/52903108162/job/163782518046)
la selección mediante UI Automation. En [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52903108162/job/163782517867)
fallaron `reader` y `cocoa-reader` al comparar el nombre en Qt, antes de
la consulta de AppKit. La misma aserción falló en Linux al crear
`edición 東京.txt` con el acento descompuesto.

Ahora la prueba crea el nombre en NFD en todos los sistemas y compara el
nombre accesible en NFC, igual que en las pruebas de arrastre. Se sigue
exigiendo el documento original, la selección exacta y los bytes en disco
sin normalizar. La modificación solo afecta a las pruebas.

## AT-SPI y Orca en Linux

Con las [dependencias del ensayo de Orca](../phase76e/README.md#lector-de-pantalla)
y en una cuenta de prueba, ejecutar desde la raíz. El lanzador crea un
directorio nuevo por sesión y usa una pantalla y un bus D-Bus privados.

```sh
VRS_FILES=unicode sh parity/orca.sh target/qt/vrs-qt target/unicode-x11
VRS_FILES=unicode VRS_WESTON="$(command -v weston)" sh parity/orca.sh target/qt/vrs-qt target/unicode-wayland
```

El [cliente de AT-SPI](../atspi_unicode.py) abre ambos archivos en el
editor de producto y selecciona el texto con el teclado. Cambia de
pestaña con Ctrl+RePág y cierra la segunda con Ctrl+W. Comprueba en
cada paso el nombre y el contenido del editor enfocado, el cursor,
el rango de selección y el texto obtenido al consultar ese rango. Los
desplazamientos que publicó Qt 6.8.2 coinciden con las unidades UTF-16
de la tabla. No equivalen al recuento de escalares después del emoji.

En Debian 13 x64, Orca 48.1 y AT-SPI 2.56.2, las
[seis ejecuciones](orca/unicode/unicode-runs.json) produjeron el
[mismo registro](orca/unicode/unicode.json). Tres usaron xcb en Xvfb y
tres Wayland en Weston anidado sin DISPLAY en el proceso del editor.
La traza de Orca muestra el nombre de cada editor preparado para voz y
la consulta de la selección completa en los tres estados. Se agrupan
las consultas idénticas consecutivas. Se mantuvo desactivada la conexión
al sintetizador. El aviso de Qt sobre la suscripción a `Window:Destroy`
persiste. Se repitió también el control `start-file` en ambos perfiles.

## Comprobación humana

En un equipo de pruebas con Orca, VoiceOver o Narrador, abrir el primer
archivo, seleccionar el texto de la tabla, abrir el segundo y seleccionar
los ideogramas. Cerrar la segunda pestaña y pedir al lector que anuncie
la selección y el nombre del editor. Registrar el sistema, el lector,
el teclado, el foco visible y lo que se oye en los tres estados. Comprobar
que ningún anuncio se refiere a la pestaña cerrada. Repetir en X11,
Wayland, Mac Intel, Mac Apple Silicon y Windows 11.
