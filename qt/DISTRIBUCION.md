# Candidatos internos de VRS

Estos paquetes son para la validación de la migración en Debian 13 x64.
La distribución a terceros sigue pendiente de la revisión de licencias
y de la aprobación de 7.6G. No se ha elegido una licencia de publicación
para el código propio.

El paquete de prueba vrs-qt utiliza Qt Core, GUI y Widgets, mediante
enlace dinámico. Qt es software de The Qt Company y sus colaboradores.
Se utiliza bajo GNU LGPL versión 3. El sistema proporciona también Qt DBus,
el complemento xcb, Qt Wayland Client y el complemento Wayland cuando
corresponde. Los binarios de Qt pertenecen a los paquetes de Debian.
El paquete vrs-qt incluye los textos GPL-3 y LGPL-3 y los avisos de
Debian para qtbase y qtwayland junto a este archivo.

En un equipo de prueba con escritorio se requieren libqt6core6t64,
libqt6gui6, libqt6widgets6, libqt6dbus6, libqt6waylandclient6 y qt6-wayland.
Qt debe poder encontrar el complemento de plataforma. Probar xcb y
wayland por separado con QT_QPA_PLATFORM. El paquete de recuperación
vrs-desktop requiere OpenGL, fuentes y bibliotecas X11 o Wayland.
El servicio de lenguaje opcional requiere Cargo, rust-src y rust-analyzer.

Las bibliotecas Qt del sistema se pueden reemplazar por versiones
compatibles de la misma ABI. Para probar una compilación modificada,
ejecutar el binario con LD_LIBRARY_PATH y QT_PLUGIN_PATH apuntando a sus
bibliotecas y complementos compatibles. Se permite la ingeniería inversa
para depurar las modificaciones de las bibliotecas bajo LGPL. Con repositorios
de fuentes de Debian habilitados, se pueden obtener las fuentes del sistema
con apt source qt6-base y apt source qt6-wayland, eligiendo las versiones
correspondientes a los binarios instalados.

El archivo dependencies.json enumera paquetes externos del grafo normal
de Cargo y sus licencias declaradas. El directorio rust contiene los
avisos localizados en esas fuentes. Si faltaban en el paquete se usaron
los del repositorio en el commit publicado por Cargo, indicado en upstream. El inventario es una ayuda de
auditoría. Queda pendiente revisar los avisos ausentes, fuentes tipográficas,
bibliotecas del compilador, componentes incorporados, licencias alternativas
y las obligaciones de cada distribución concreta.

Para volver a la versión de control, guardar el trabajo y cerrar vrs-qt.
Extraer el paquete de recuperación en un directorio nuevo, verificar sus
hashes y abrir los archivos guardados con bin/vrs-desktop. Las selecciones,
el historial y los cambios que solo existan en memoria no se transfieren.
