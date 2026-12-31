# Qué recibe el lector al cerrar la primera pestaña

El control `88870c0` restauraba la selección Unicode del editor vecino,
pero Orca perdía el aviso del cierre. El registro de la barra ya no
contenía la primera pestaña cuando Qt preguntaba por su padre. La barra
se consideraba inválida durante la notificación.

Ahora la pestaña y su botón quedan inactivos antes de emitir
`ObjectDestroyed`. La pestaña deja de tener nombre, geometría y selección.
Durante el aviso sigue siendo posible identificar la barra y consultar
la posición original. Al volver de Qt se elimina la asociación y la
vecina puede ocupar esa posición conservando su identidad.

## Comparación en Linux x64

Se usó Qt 6.8.2 Release en Xvfb y en Weston anidado. Al cerrar
`otro.txt` con Ctrl+W se compararon tres observaciones independientes
de la misma operación.

- En el bus AT-SPI privado, `dbus-monitor` registró la ruta de origen y
  el objeto de la señal `ChildrenChanged` de tipo `remove`. Se cotejaron
  los identificadores con los roles del registro de Qt.
- [La prueba Unicode](../../atspi_unicode.py) conserva las referencias
  a la barra y sus dos pestañas antes del cierre. Comprueba el origen y
  el objeto retirado de cada evento y exige que solo quede la vecina
  original. Falla ante un aviso ausente, duplicado o de otra pestaña.
- Se contó cuántas veces Orca procesó la retirada de una pestaña de la
  barra y cuántas veces dbind informó de un origen inválido.

| Perfil | Versión | Sesiones | Origen en el bus | Objeto | Eventos recibidos por el observador | Procesados por Orca | Avisos de dbind |
|---|---|---:|---|---|---:|---:|---:|
| X11 | Control | 1 | `null` | PageTab | 0 | 0 | 1 |
| X11 | Cambio | 3 | PageTabList | PageTab | 3 | 3 | 0 |
| Wayland | Control | 1 | `null` | PageTab | 0 | 0 | 1 |
| Wayland | Cambio | 3 | PageTabList | PageTab | 3 | 3 | 0 |

[Resultados por sesión](removal.json) con SHA-256 de ambos ejecutables.
El [adaptador Linux de Qt 6.8.2](https://code.qt.io/cgit/qt/qtbase.git/tree/src/gui/accessible/linux/atspiadaptor.cpp?h=v6.8.2#n1409)
envía `-1` como índice desconocido en `notifyAboutDestruction`. Se observó
ese valor seis veces. El ensayo también admite la posición real cero.
Dentro de Qt, [drop-test](../../../qt/drop_test.cpp) exige el índice
exacto al cerrar en las posiciones cero y uno con accesibilidad activa.
El control falló en cero. El cambio pasó en ambos perfiles. La opción
`--require-accessibility` falla si el puente está inactivo.

Se conservaron las [selecciones](../orca/unicode/unicode.json), los
bytes originales y las [111 consultas por sesión](../reader-lines/atspi-characters.json).
Se comprobó la síntesis de cinco anuncios por sesión con señal de audio.
Falta evaluar la pronunciación con una persona. También se repitieron
`start-folder`, `start-file`, `close` y `recent` una vez por perfil para
cubrir la última pestaña, la segunda y los archivos homónimos. En los
ocho ensayos desapareció el aviso de origen inválido. Las trazas
`files.json` de cada caso coinciden en X11 y Wayland.

## Repetición

En una [cuenta de prueba aislada](../LECTORES.md) con las dependencias
de Orca y síntesis preparadas, usar directorios nuevos y sesiones sucesivas.

```bash
set -e
out=$(mktemp -d)
for i in 1 2 3; do
    VRS_FILES=unicode VRS_VOICE=1 sh parity/orca.sh target/qt/vrs-qt "$out/x11-$i"
    VRS_FILES=unicode VRS_VOICE=1 VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/wayland-$i"
done
```

Cada sesión escribe `removal.json`, `files.json`, `characters.json` y
`voice.json`. El monitor adicional del bus se usó solo para el diagnóstico.
Los registros completos pueden contener texto privado.

En Omarchy, con Qt instalado y Orca activo, ejecutar desde la raíz del
repositorio en la sesión gráfica del usuario.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target drop-test vrs-qt --parallel 2
dbus-send --session --print-reply --dest=org.a11y.Bus /org/a11y/bus org.a11y.Bus.GetAddress >/dev/null &&
    env -u DISPLAY QT_QPA_PLATFORM=wayland QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 target/qt/drop-test --require-accessibility
dir=$(mktemp -d)
python3 parity/reader_files.py "$dir/muestra"
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/vrs-qt "$dir/muestra/otro.txt" "$dir/muestra/edición 東京.txt"
python3 parity/reader_files.py "$dir/muestra" --check
```

El control de Qt debe devolver cero. En el editor, pulsar Ctrl+Inicio,
cuatro veces Derecha y tres veces Mayús+Derecha. Cambiar con Ctrl+RePág,
pulsar Ctrl+Inicio, Abajo, Inicio y Mayús+Fin para seleccionar 東京.
Cerrar con Ctrl+W. Comprobar que Orca vuelve al editor de edición 東京.txt
con la selección `é 🌍` intacta. Cerrar la ventana para comprobar los bytes.

## Alcance

Pasaron las 19 pruebas de CTest, 267 del workspace Rust con rust-analyzer,
una del laboratorio Rust y 491 de Python. Pasaron formato, Clippy,
actionlint y los cuatro grafos de arquitectura. rust-analyzer emitió
avisos de vigilancia de una ruta ausente. Los 46 estados de P01–P06
coinciden con los tres controles de cada perfil. Las 92 capturas en
Xvfb y Sway anidado coinciden con las de Qt en `88870c0`. Continúan las
diferencias visuales frente a VS Code.

Entrega intermedia con `[skip ci]`. Quedan pendientes la ejecución nativa
de esta revisión en Windows 11 y ambos Mac y la [prueba humana](../LECTORES.md#comprobación-humana)
en los cinco destinos. Se mantiene egui para recuperación.
