# 7.6G · Consultas de Orca al cambiar de pestaña

Al abrir dos archivos con el mismo nombre en carpetas distintas, Qt
publicaba la ocultación de un editor y destruía el widget antes de
que Orca terminara de consultarlo. Los [seis controles de 8a70548](../history-reader/runs.json)
registraron 75 avisos por recorrido en el campo `qt`. Al repetir en X11
con la [caché de accesibilidad](../../atspi_cache.py) se identificaron 42
consultas a editores y 33 a áreas de desplazamiento que ya habían
desaparecido. El recuento incluye la preparación de las pestañas.

## Cambio y límites

El [grupo](../../../qt/group.cpp) mantiene el identificador original de
cada widget. Al retirarlo se desactiva la entrada y se liberan el texto
de composición, el contexto del método de entrada, los diseños de línea
y la caché de segmentos. Los documentos y el historial siguen en Rust.
Si Qt informa que la accesibilidad está activa, el grupo conserva el
último widget oculto. En el siguiente cambio de pestaña se programa su
destrucción. Sin accesibilidad se programa al retirarlo.
La [ADR](../../../docs/adr/0001-responsabilidades.md#aplicación-en-76c)
documenta el coste y la vida de los objetos.

La [prueba de ciclo de vida](../../../qt/tests.cpp) conserva punteros a
las interfaces de texto y edición. Tras abrir la segunda pestaña comprueba
que la primera no devuelve contenido ni geometría y que las órdenes
tardías de reemplazo, selección, teclado e IME dejan intactos los dos
archivos abiertos. Tras procesar las eliminaciones diferidas comprueba
el límite de retención. Pasó sin pantalla y con xcb en Xvfb con la
accesibilidad de Qt activada.

## Observaciones

Se usó el [recorrido de recientes](../history-reader/README.md) en
Debian 13 x64, Qt 6.8.2, Orca 48.1 y AT-SPI 2.56.2. Con Wayland solo
el editor se ejecutó en Weston anidado. La entrada y Orca permanecieron
en Xvfb. Los [resultados](runs.json) conservan todas las repeticiones.
La huella de `files.json` comprueba el foco, las rutas, la selección,
las dos acciones accesibles, el texto pendiente y el contenido en disco.

| Ejecución | Avisos de rutas en X11 | Avisos en Wayland |
|---|---|---|
| Tres recorridos sin sintetizador | 0, 0, 83 | 0, 0, 0 |
| Síntesis aislada con eSpeak NG | 0 | 0 |
| Registro de caché tras compilar | 0 | 0 |

En la tercera ejecución X11 coincidieron compilaciones y otras pruebas.
Orca recibió dos cambios de selección para objetos ya destruidos. Sin
registro de caché en esa ejecución no se puede asignar cada aviso a un
tipo de objeto ni atribuirlo con certeza a la carga. Las diez trazas de
estado coinciden con [la anterior](../history-reader/qt.json). Los ocho
anuncios con síntesis completaron la reproducción en una salida ALSA
privada. Persiste el aviso de suscripción `Window:Destroy`. Sigue
pendiente validar cambios rápidos bajo carga, cerrar grupos durante las
consultas y escuchar el resultado en los cinco escritorios físicos.

## Reproducción

Usar la [cuenta de pruebas aislada](../orca/README.md#reproducción) y los
[comandos del recorrido](../history-reader/README.md#reproducción).
Para clasificar los avisos por tipo, iniciar una sesión nueva por perfil.
El analizador usa el último registro de cada identificador de Qt y solo
muestra los totales por tipo. Las trazas sin procesar pueden incluir rutas
locales y deben permanecer en el directorio privado de prueba.

```sh
export VRS_FILES=history
export QT_LOGGING_RULES='qt.accessibility.cache.debug=true'
sh parity/orca.sh target/qt/vrs-qt target/cache-x11
VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt target/cache-wayland
python3 parity/atspi_cache.py target/cache-x11/qt.log
python3 parity/atspi_cache.py target/cache-wayland/qt.log
```

## Regresión

Se comprobaron los 46 pasos de estado ante los tres controles de cada
perfil. En [X11](x11-flows.csv) solo cambió `P04/query-cancel` respecto al
[informe previo](../palette/x11-flows.csv), de 12,27656 % a 12,27764 %
frente a una variación entre referencias de 2,94043 %. En Sway anidado
se reprodujo el [mismo informe](../palette/wayland-flows.csv).

Pasaron 197 pruebas del workspace Rust, 216 de Python y 16 de CTest.
Se comprobó Rust sin el puente para macOS Intel y arm64 y Windows
MSVC. Se verificó la instalación de Qt con MinGW x64 y se ejecutaron
las pruebas de ventana, entrada y navegación en Wine con los avisos
de inicio de Bluetooth y menús. La validación nativa de macOS y
Windows 11 sigue pendiente.
