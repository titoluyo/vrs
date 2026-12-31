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
y [Mac Intel](https://github.com/titoluyo/vrs/actions/runs/52903108162/job/163782517872)
fallaron `reader` y `cocoa-reader` al comparar el nombre en Qt, antes de
la consulta de AppKit. La misma aserción falló en Linux al crear
`edición 東京.txt` con el acento descompuesto.

Ahora la prueba crea el nombre en NFD en todos los sistemas y compara el
nombre accesible en NFC, igual que en las pruebas de arrastre. Se sigue
exigiendo el documento original, la selección exacta y los bytes en disco
sin normalizar. La modificación solo afecta a las pruebas.

La [segunda matriz](https://github.com/titoluyo/vrs/actions/runs/52903726736)
de `6d7d626` completó los diez trabajos. Pasaron las consultas nativas
de AppKit en [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52903726736/job/163784534591)
e [Intel](https://github.com/titoluyo/vrs/actions/runs/52903726736/job/163784534652)
y la de [UI Automation con MSVC](https://github.com/titoluyo/vrs/actions/runs/52903726736/job/163784534582).
Se ejecutaron en máquinas de CI. Windows Server no cubre la comprobación
de escritorio en Windows 11.

Al consultar ambas ejecuciones terminadas con `scripts/ci_usage.py` se
midieron 26 minutos redondeados por ejecución, 52 en total. Los runners
estándar del repositorio público suponen 0 USD de cómputo. La consulta
de caché devolvió 13 entradas con 3 157 503 083 bytes en conjunto. Estas
medidas no determinan el importe de la factura de la cuenta.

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

### Síntesis local de voz

Con [Speech Dispatcher y eSpeak NG](quick-reader/VOZ.md) se puede seguir
cada anuncio hasta la salida PCM de ALSA en un archivo privado. Para
repetir el ensayo anterior con síntesis, usar un directorio nuevo por
ejecución y añadir `VRS_VOICE=1`.

```sh
VRS_FILES=unicode VRS_VOICE=1 sh parity/orca.sh target/qt/vrs-qt target/voz-x11
VRS_FILES=unicode VRS_VOICE=1 VRS_WESTON="$(command -v weston)" sh parity/orca.sh target/qt/vrs-qt target/voz-wayland
```

Al ejecutar los gestos seguidos, Speech Dispatcher interrumpió el nombre
del segundo editor tras 88 202 bytes. En la siguiente prueba, dos pulsaciones
de Mayús+Derecha hicieron que se anunciaran por separado los dos ideogramas.
Para obtener una consulta de la línea completa, el modo con voz espera
1,5 segundos tras cambiar de pestaña y un segundo después de llegar al
inicio de la línea. Usa Mayús+Fin para seleccionar los dos caracteres.
Las pausas solo se aplican en el guion del laboratorio.

El [analizador](../orca_voice.py) exige, en este orden, el nombre del
primer editor, el globo al ampliar la selección, el nombre del segundo
editor, los dos ideogramas y el nombre del primero al volver. Descarta
el eco de teclas ajenas a esa secuencia y rechaza interrupciones de
cualquiera de los cinco mensajes. Comprueba la señal y su duración en
muestras a 22 050 Hz, un canal y 16 bits con signo. La prueba comprueba
la emisión de señal para esas órdenes. La pronunciación y la comprensión
requieren escucha.

Las [seis pruebas de síntesis](orca/unicode/voice.json), tres en Xvfb y
tres con Weston anidado, completaron los 30 mensajes esperados con señal
y sin interrupciones. En las seis coincidió el SHA-256 de la traza de
estados y consultas con el del ensayo sin voz. Se publican las cantidades
de muestras y los picos de amplitud. No se guardó audio en el repositorio.

## Comprobación humana

Con el lector de pantalla activo, usar un directorio de prueba nuevo.
El generador se detiene si el directorio ya existe. Desde la raíz, en
Linux con el editor compilado, ejecutar

```sh
python3 parity/reader_files.py target/lector
target/qt/vrs-qt target/lector/otro.txt "target/lector/edición 東京.txt"
```

En macOS con Ninja usar `target/qt/vrs-qt.app/Contents/MacOS/vrs-qt`.
En Windows con Visual Studio usar `target/qt/Release/vrs-qt.exe` y
sustituir `python3` por `python -X utf8` en ambos comandos de Python.
En los tres sistemas pasar los dos archivos en el orden indicado.

1. En la pestaña activa `edición 東京.txt` seleccionar desde la «e» hasta
   el globo incluido. En Linux usar Ctrl+Inicio, cuatro veces Derecha
   y tres veces Mayús+Derecha.
2. Cambiar a `otro.txt` (Ctrl+RePág en Linux). Seleccionar los dos
   ideogramas de la segunda línea sin incluir su salto final.
3. Cerrar esa pestaña y comprobar que la primera conserva su selección.
   En cada paso pedir a Orca, VoiceOver o Narrador que anuncie la
   selección y el editor. Anotar el sistema, el lector, el teclado,
   el foco visible y lo que se oye. Al volver, comprobar que el lector
   identifica el archivo correcto.

Cerrar el editor y comprobar que se conservaron los bytes de ambos archivos.

```sh
python3 parity/reader_files.py target/lector --check
```

Repetir en X11, Wayland, Mac Intel, Mac Apple Silicon y Windows 11.
