# VRS para Windows x64 · Validación interna

Usar solo en el laboratorio. No se ha aprobado la distribución a terceros
ni la licencia del código de VRS. Conservar el índice de confianza
`packages.json` y comprobar las sumas de los ZIP antes de extraerlos en
un directorio vacío. No mezclar MSVC con el ensayo cruzado GNU.

`vrs-qt/bin/vrs-qt.exe` requiere las DLL y el complemento de plataforma
que lo acompañan. En MSVC se necesita el redistribuible oficial de
Visual C++ x64 compatible con el compilador. La variante GNU se limita
a ensayos de compilación cruzada y ejecución en Wine.

VRS utiliza Qt Core, Gui, Widgets y el complemento de Windows mediante
enlace dinámico. Qt es software de The Qt Company y sus colaboradores.
Se usa bajo GNU LGPL versión 3. Los textos LGPLv3 y GPLv3 se incluyen
en `vrs-qt/notices`. Se permite sustituir las bibliotecas por versiones
compatibles y realizar ingeniería inversa para depurar modificaciones
de las bibliotecas bajo LGPL. Para ello, cerrar el editor, trabajar en
una copia separada y reemplazar las DLL compatibles bajo `bin` y
`bin/platforms`. La verificación del paquete original detecta los cambios.
El arranque del editor no exige los hashes originales.

Los archivos `notices/dependencies.json` y `notices/rust` contienen el
inventario y los avisos de las dependencias normales de Rust. Antes de
cualquier distribución externa revisar atribuciones, fuentes de Qt
correspondientes a cada DLL y sus cambios, componentes incorporados,
fuentes tipográficas y bibliotecas del compilador.

Para volver al editor anterior, guardar los archivos y cerrar Qt antes
de abrirlos con `vrs-desktop/bin/vrs-desktop.exe`. El historial de edición,
las selecciones y los cambios sin guardar no pasan de un editor al otro.
