# 7.6G · Consultas de Orca al cambiar de pestaña

Al abrir dos archivos con el mismo nombre en carpetas distintas, Qt
publicaba la ocultación de un editor y destruía el widget antes de
que Orca terminara de consultarlo. Los [seis controles de 8a70548](../history-reader/runs.json)
registraron 75 avisos por recorrido en el campo `qt`. Al repetir en X11
con la [caché de accesibilidad](../../atspi_cache.py) se identificaron 42
consultas a editores y 33 a áreas de desplazamiento que ya habían
desaparecido. El recuento incluye la preparación de las pestañas.

El [ensayo con varias pestañas](MULTIPLES.md) amplía el límite inicial
que se documenta a continuación.

## Cambio y límites iniciales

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

## Regreso inmediato a la misma vista

En `e4f6c23` se conservaba un solo editor oculto, pero se destruía al
regresar a su propia pestaña. Un ensayo inicial en Xvfb con un observador
AT-SPI persistente acabó sin respuesta al consultar el foco. Para separar
la caché de ese cliente de la de Orca, el [recorrido reproducible](../../atspi_burst.py)
mantiene el mismo lector durante la sesión y consulta el texto y el foco
desde un proceso nuevo en cada punto de control.

Al regresar a la vista que conserva el grupo, Qt recupera el mismo widget
solo si coincide su identificador inmutable de Rust. Mientras está oculto
no ofrece texto ni admite órdenes. Al volver, se sincroniza de nuevo con
el modelo. La prueba de ciclo de vida comprueba también el descarte al
activar una tercera vista. Se mantiene el límite de una vista oculta
por grupo tras procesar los borrados diferidos.

### Resultados con Orca 48.1 y Qt 6.8.2 en Debian x64

Se abrieron `a/nota.txt` y `b/nota.txt` y se insertó una x sin guardar en
el segundo. Se enviaron tres series de 16 cambios con Ctrl+AvPág. En cada
serie se comprobó el foco tras un cambio y tras otros 15 consecutivos.
Los retardos de xdotool fueron 100, 30 y 10 ms. El [registro](burst.json)
incluye los identificadores de los ejecutables, el orden de las pestañas
observado en la cola de Orca y los recuentos de la caché de accesibilidad
de Qt. Los avisos cuentan consultas a rutas inexistentes, incluyendo la
preparación. Se cuenta cada alta de un editor durante las series.

| Perfil | Altas antes | Avisos antes | Altas después | Avisos después |
|---|---|---|---|---|
| X11 en Xvfb | 48 | 18 190 | 0, 0, 0 | 0, 0, 0 |
| Wayland en Weston anidado | 48 | 14 306 | 0, 0, 0 | 0, 0, 0 |

Se cotejó cada traza con la secuencia completa de selecciones. En las
seis repeticiones se conservaron el texto pendiente `xdos` y los archivos
`uno` y `dos` en disco. La prueba mide eventos y estado accesible. No
mide locuciones completadas ni latencia. Orca se ejecutó en Xvfb, sin
síntesis. Los avisos dependen del ritmo del lector y de la carga del
equipo. Queda pendiente alternar tres o más vistas bajo carga, cerrar
grupos durante las consultas y verificar lectores en equipos físicos.

### Repetición

En la cuenta de laboratorio con Orca, AT-SPI, xdotool, Xvfb y Weston,
ejecutar de forma consecutiva. Cada orden requiere un destino nuevo.

```sh
VRS_FILES=burst sh parity/orca.sh target/qt/vrs-qt target/burst-x11
VRS_FILES=burst VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt target/burst-wayland
```

### Comprobaciones de regresión

Pasaron el ciclo de vida en Xvfb con accesibilidad, los anuncios del
selector de Ctrl+Tab en Xvfb y Weston y las pruebas de ventana, entrada,
navegación y edición compiladas con MinGW y ejecutadas en Wine.
Persisten en Wine los avisos de inicio de Bluetooth y del generador
de menús. Se mantuvo la separación de la validación de Windows 11.

En la [matriz de e4f6c23](https://github.com/titoluyo/vrs/actions/runs/52935424817)
pasaron los cuatro trabajos de Rust y los de Qt de Linux y ambos macOS.
El trabajo de Qt en Windows falló en la línea 67 de la
[prueba de búsqueda](../../../qt/search_test.cpp) al comprobar el salto
de la primera a la última coincidencia. Se midieron 27 minutos redondeados
de runners estándar públicos y 0 USD de cómputo.

El servicio de Rust notifica cada hallazgo antes de notificar el fin.
El panel espera el final para retroceder desde la primera coincidencia.
El ensayo daba por hecho que ambos mensajes llegaban a la vez. La
anotación de CI identifica la aserción. No se pudo consultar el registro
completo para confirmar el orden de los mensajes en ese proceso. La prueba
actual espera hasta cinco segundos procesando eventos y comprueba la
fila, la columna y el foco. También pide el último resultado con
Mayús+Intro al enviar una consulta con 257 coincidencias. El servicio
procesa como máximo 128 mensajes por sondeo. Se mantuvo el comportamiento
del producto. Pasaron 30 repeticiones con Qt 6.8.2, 30 con 6.10.3 en
Linux y diez con MinGW en Wine.

### Verificación de 8566448

Se repitió la prueba inicial con el observador AT-SPI persistente en
Xvfb y Weston anidado. Se recuperaron el foco y el contenido tras cada
serie sin agotar la espera. Se comprobó además el recorrido con clientes
nuevos en ambos perfiles con Qt 6.10.3. Se observaron los 48 cambios
en orden en cada sesión sin altas de editores ni rutas caducadas.
Persisten avisos de Qt sobre `Window:Destroy` y, en 6.10.3, sobre
`GetApplicationBusAddress`.

Pasaron formato, Clippy, arquitectura, actionlint, 261 pruebas Rust
del workspace con rust-analyzer, una del laboratorio, 441 pruebas de
Python y 19 de CTest con cada una de las dos versiones de Qt.
Los 46 pasos de estado se comprobaron contra tres referencias por perfil
con cada versión en Xvfb y Sway anidado. En las 184 comparaciones con el
ejecutable anterior de VRS coincidieron las capturas RGB y los informes
de regiones. P01 a P06 siguen abiertos frente a VS Code.

Se prepararon dos veces los mismos binarios con el
[empaquetador de Linux](../../../scripts/linux_candidate.py).
Los archivos comprimidos y el índice fueron idénticos. La huella SHA-256
de `packages.json` fue
`69f07b6f075db85a4ed3a8f0d8934df8d10c479236f207b2304f5c669d8b6fa2`.
En la [imagen de Debian 13.8](../debian13/README.md) sin SDK ni red
exterior, se probaron ambos perfiles gráficos con egui de esta revisión
y de `c6fa4dc`. Los doce procesos salieron con código cero. Las huellas
y los tamaños de los doce guardados coincidieron con los del
[control](../indent-width/recovery.json).

La [matriz de 8566448](https://github.com/titoluyo/vrs/actions/runs/52936751700)
pasó los diez trabajos. Se verificaron Rust, el puente CXX y Qt en
Linux x64, Windows x64 con MSVC y macOS Intel y Apple Silicon. Pasaron
CTest, la instalación en los cuatro runners y el arranque reubicado
en Windows y ambos Mac. Se midieron 28 minutos redondeados, 55 al
sumar el intento anterior. El coste de cómputo con runners estándar
públicos fue de 0 USD. Se excluye el almacenamiento. Sigue pendiente la
validación de los cinco escritorios físicos.
