# Geometría de texto con escala de Qt

Se ejecutó la [misma prueba](../../qt/geometry_test.cpp) con el adaptador
de `c422581` y el de esta entrega en Debian 13 x64, Qt 6.8.2, release.
El [arnés](../scale.py) arranca Xvfb y, en el segundo perfil, también
Weston 14 con Pixman. En este último perfil el editor se conecta mediante
Wayland sin DISPLAY ni XAUTHORITY y se comprueba el protocolo del cliente.
Se fuerza la escala del proceso con QT_SCALE_FACTOR. El [segundo ensayo](#escalado-del-compositor)
cubre la escala del compositor. Siguen pendientes las pantallas físicas
con factores distintos, el IME del sistema y la repetición nativa en
Windows y macOS.

## Resultados por ejecución

| Medida | Control | Candidato |
|---|---:|---:|
| Errores al localizar 13 caracteres en tres líneas | 42 de 65 | 0 de 65 |
| Errores en una línea bidireccional con emoji | 23 de 45 | 0 de 45 |
| El clic en el borde inferior de la primera letra conserva la fila | No | Sí |
| El rectángulo IME coincide con el inicio de la primera letra hebrea | No | Sí |
| El cursor al final de una línea de 6000 unidades sigue visible al ampliar la fuente | No | Sí |
| El desplazamiento manual de 700 píxeles se conserva al reducir la fuente | No | Sí |

Se repitieron los resultados al 100 %, 125 %, 150 % y 200 % en
X11 ([control](scale/baseline-x11.json), [candidato](scale/after-x11.json))
y Wayland ([control](scale/baseline-wayland.json), [candidato](scale/after-wayland.json)).
La captura del área de edición, de 928 píxeles lógicos, midió 928, 1160,
1392 y 1856 píxeles. Cada registro incluye el SHA-256 de geometry-test.
El control devuelve 1 al detectar las diferencias. Ambos ejecutables
comprueban la selección con Mayús, la composición provisional y cancelación
de texto japonés, el contenido UTF-8 y la conservación de CRLF al cerrar.

La prueba consulta las cuatro esquinas y el centro de cada rectángulo
de carácter mediante QAccessibleTextInterface. Cubre una tabulación, un
acento combinado y cambios de dirección. El cálculo comparte el margen
vertical del dibujo con el del ratón. Al consultar el carácter se usa el
centro del píxel y, si los puntos de inserción resultan ambiguos, los
límites de los glifos. El IME usa el punto de inserción. El cambio de
métricas comprueba si el cursor era visible antes de descartar la caché
y evita componer columnas todavía sin medir para tomar esa decisión.

## Regresión

Los 46 pasos de X11 del [editor integrado](scale/meta.json) coincidieron
en los campos comprobados frente a las tres referencias. El campo revision
indica el commit de partida con los cambios locales aplicados. Las capturas,
trazas, estados iniciales y dos CSV coincidieron byte a byte con los
[archivos de la entrega previa](headers/x11). Siguen abiertos los seis
casos visuales, con una mediana del 11,146 % de píxeles distintos frente a
la primera referencia. La [sonda de Orca](scale/orca) reprodujo la selección
y el foco en Xvfb, con los cuatro avisos conocidos de Window:Destroy.

Pasaron 13 pruebas de Qt en cada configuración de Linux (offscreen, xcb
y Wayland anidado), incluidas las cuatro escalas y rust-analyzer. Un primer
intento de xcb no pudo conectar con Xvfb. Se repitió la serie completa
con un número de pantalla diferente por prueba. Pasaron 111 pruebas Rust
del workspace, una de laboratorio y 57 de Python, formato, Clippy, grafo
y comprobaciones cruzadas sin puente ni Qt. Se conservan los avisos
de notify y de futura incompatibilidad de block 0.1.6 en macOS.

## Reproducción

Seguir la [construcción nativa](../../qt/README.md#construcción-nativa).
Para el control, añadir solo geometry_test.cpp y el bloque de geometry-test
de CMakeLists.txt en una copia aparte de `c422581`. Usar directorios de
salida distintos. En Linux se necesitan Xvfb, xauth, Qt xcb, Qt Wayland
y Weston con su módulo de X11.

```sh
ctest --test-dir target/qt -C Release -R geometry --output-on-failure
python3 parity/scale.py target/qt/geometry-test target/escala-x11.json
python3 parity/scale.py target/qt/geometry-test target/escala-wayland.json --weston weston
python3 -m unittest discover -s parity -p test_scale.py
```

## Escalado del compositor

En Linux x64 con Sway 1.10.1 y wlroots 0.18.2 el [nuevo arnés](../output_scale.py)
crea cuatro salidas virtuales de 1280 × 800 puntos lógicos. Se usó el
backend headless, Pixman y Wayland nativo sin servidor X ni escalas
forzadas del cliente. Cada recorrido mueve la misma ventana de Qt 6.8.2
por las cuatro salidas y vuelve a la de partida, manteniendo el mismo
editor y el mismo documento. El controlador externo espera cada resultado
antes de ordenar el siguiente cambio de pantalla por IPC privado.

| Salida | Modo en píxeles | Escala | preferred_scale en unidades de 1/120 | Ancho de imagen del área de texto |
|---|---|---:|---:|---:|
| 1 | 1280 × 800 | 100 % | 120 | 928 px |
| 2 | 1600 × 1000 | 125 % | 150 | 1160 px |
| 3 | 1920 × 1200 | 150 % | 180 | 1392 px |
| 4 | 2560 × 1600 | 200 % | 240 | 1856 px |

La primera lectura inmediata en la segunda salida devolvió 1 antes de
recibir la notificación de escala. La sonda espera hasta ocho segundos
a que coincidan la exposición, el nombre de la pantalla y el factor que
informa Qt. También comprueba la secuencia de mensajes preferred_scale
de wp_fractional_scale_v1 observada en el cliente. Una escala anunciada
que nunca llega a aplicarse hace fallar la prueba.

Los [tres recorridos](scale/outputs/run1.json) dieron resultados idénticos
([segunda ejecución](scale/outputs/run2.json), [tercera](scale/outputs/run3.json)).
Se midieron 21 estados y 18 cambios de monitor virtual. Ninguna de las
2310 consultas de posición accesible falló. Se conservaron el ancho de
928 puntos lógicos, la selección de prueba, la posición del cursor en
texto hebreo, la cancelación de la preedición y los bytes al cerrar.
Se prueban la geometría de Qt y los eventos sintéticos de ratón dentro
del cliente. Faltan un lector de pantalla en esta configuración, el
arrastre físico entre pantallas y la inspección de los cuadros transitorios.

Instalar Sway y Qt Wayland. El ejecutable de prueba debe estar compilado
con el mismo proyecto de CMake. Usar un directorio nuevo.

```sh
python3 parity/output_scale.py target/qt/geometry-test target/escalas-sway
python3 -m unittest discover -s parity -p test_scale.py
```

Esta ampliación cambia exclusivamente la prueba de geometría y el arnés.
Pasaron las 14 pruebas de Qt en cada perfil de Linux (offscreen, Xvfb
y Weston anidado), 118 de Rust del workspace con rust-analyzer, una del
laboratorio y 70 de Python. Se verificaron formato, Clippy, grafo y las
comprobaciones cruzadas de Rust sin CXX en macOS y Windows.

## Desplazamiento solicitado por tecnologías de asistencia

El [control](scale/reveal/control.json) es el mismo binario de los
[paquetes internos](runtime/packages.json). Aceptaba ScrollSubstringTo
pero solo cambiaba la fila. La petición de mostrar los últimos 40
caracteres de una línea de 6000 unidades dejaba ambos extremos fuera
de pantalla en X11 y Weston. La prueba falló también al llamar directamente
a QAccessibleTextInterface en offscreen con el control.

El [adaptador](../../qt/accessible.cpp) consulta primero los dos extremos
en Rust. La [vista](../../qt/editor.cpp) ajusta ambas barras conservando
la selección. Si no cabe el intervalo da prioridad al inicio. Para varias
filas el desplazamiento horizontal se determina en la primera. El cálculo
progresivo limita la composición del resto de una línea larga. Se prueban
además extremos invertidos, fuera de rango y dentro de un grafema.

- La [prueba de geometría](../../qt/geometry_test.cpp) comprueba la columna
  lejana, el final del archivo y el retorno al inicio sin mover el cursor
  ni modificar el documento. Se añadieron 200 filas y la barra vertical
  deja ahora 914 píxeles lógicos de ancho. Pasó con las cuatro escalas en
  [Xvfb](scale/reveal/x11.json) y [Weston](scale/reveal/wayland.json).
  También superó los siete cambios de posición y escala de cada recorrido
  de Sway [1](scale/reveal/run1.json), [2](scale/reveal/run2.json) y
  [3](scale/reveal/run3.json). El primer paso coloca la ventana en la
  pantalla inicial y los seis siguientes la trasladan entre salidas.
- La [sonda externa](../atspi_scroll.py) usa AT-SPI con Orca activo y
  selecciona la palabra inicial con el teclado. Solicita tres intervalos
  fuera de la vista, consulta la geometría de ambos extremos y comprueba
  que cada centro devuelve el desplazamiento correcto. El [resultado](scale/reveal/candidate.json)
  conserva el foco, la selección y el cursor en 3. Las [trazas](scale/reveal/reader.json)
  registran la selección reconocida por Orca y las versiones de los
  ejecutables mediante SHA-256. Se usaron tres perfiles nuevos en cada
  protocolo y se conservó una copia del resultado común.

La sonda pide cualquier posición visible con ANYWHERE. Qt 6.8.2 advierte
que no distingue la alineación solicitada por AT-SPI. Persiste el aviso
de Window:Destroy. Se mantienen los límites del [ensayo de Orca](orca/README.md)
con voz y braille desactivados. El cliente Wayland usa Weston anidado
y el lector se ejecuta en Xvfb. Siguen pendientes los lectores del resto
de la matriz y las pantallas físicas.

Repetir las pruebas de escala anteriores y, en el mismo entorno de prueba
de Orca, ejecutar en directorios nuevos los dos perfiles de desplazamiento.

```sh
for n in 1 2 3; do
    VRS_SCROLL=1 sh parity/orca.sh target/qt/vrs-qt "target/lectura-x11-$n"
    VRS_SCROLL=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/lectura-wayland-$n"
done
```

Se repitió también la prueba previa con dos grupos y la tabla de atajos en
cada perfil. Las capturas, regiones y diferencias de los 46 pasos de Qt se
mantuvieron en X11 y Sway frente a la [serie anterior](header/README.md).
Las tres referencias de cada perfil pasaron las comprobaciones de estado.
Las seis comparaciones visuales siguen parciales. Pasaron 14 pruebas de Qt
en cada configuración de Linux (offscreen, xcb y Weston), 118 del workspace
con rust-analyzer, una del laboratorio y 79 de Python. Pasaron formato,
Clippy y arquitectura. Las comprobaciones de Rust para macOS y Windows
fueron cruzadas y excluyeron CXX. Persiste el aviso de compatibilidad
futura de block 0.1.6 en macOS.

## Ida y vuelta entre dos monitores

Con la [compilación nativa](../../qt/README.md#construcción-nativa),
abre una terminal en el escritorio con dos pantallas extendidas. Si es
posible, usa escalas distintas. Conserva las escalas del sistema sin
forzar factores en Qt. Ejecuta solo el comando del sistema correspondiente
y usa un nombre de salida nuevo. En macOS con un generador de varias
configuraciones busca el ejecutable en `target/qt/Release`.

```sh
# Omarchy o Wayland nativo
QT_QPA_PLATFORM=wayland target/qt/geometry-test --monitors > monitores.jsonl
# Linux en una sesión X11
QT_QPA_PLATFORM=xcb target/qt/geometry-test --monitors > monitores.jsonl
# macOS Intel o Apple Silicon con la arquitectura nativa
target/qt/geometry-test -platform cocoa --monitors > monitores.jsonl
```

```powershell
# Windows 11 x64 con MSVC y el bin de Qt en PATH
target\qt\Release\geometry-test.exe -platform windows --monitors > monitores.jsonl
```

Al primer aviso, mueve la ventana completa a otra pantalla. Al segundo,
devuélvela a la inicial. Usa el atajo del escritorio si el gestor de
ventanas organiza las aplicaciones en mosaico. Evita editar el texto.
La prueba deja un minuto para cada movimiento y espera 750 ms sin cambios
de monitor, escala o geometría antes de medir.

Se requiere salida cero y tres líneas JSON con `screen` igual a A, B y A.
Comparte el archivo, la revisión de Git, el sistema y las escalas del
escritorio. El modo guiado omite los nombres de las pantallas. Comprueba
que la misma ventana conserva selección, posición del cursor, texto
y geometría accesible al cambiar de pantalla. El archivo es temporal.
El IME y el ratón se simulan en el proceso. Quedan por comprobar el
método de entrada del sistema, el puntero físico y el lector de pantalla.
Dos pantallas con igual escala solo verifican el traslado.

### Control con Sway

En la [sonda de Sway](../output_scale.py), una salida de 150 % durante
1,5 segundos entre B y el retorno a A debe quedar fuera del informe del
editor. Se cotejan los cuatro factores del protocolo con las tres lecturas
de Qt. Con Sway y el entorno de pruebas anterior se ejecuta lo siguiente.

```sh
python3 parity/output_scale.py target/qt/geometry-test target/monitores --monitors
python3 parity/output_scale.py target/qt/geometry-test target/escalas
```

En Sway 1.10.1 sin XWayland, los tres recorridos guiados de Qt 6.8.2
dieron un [resultado idéntico](scale/monitors.json). La escala medida fue
1 → 1,25 → 1. La anchura de la captura pasó de 912 a 1140 píxeles y
volvió a 912. Las nueve muestras tuvieron cero errores de posición.
Una única salida en Xvfb se rechazó sin emitir muestras.

En el recorrido original con cuatro salidas hubo un fallo intermitente
de selección al medir durante el ajuste de la ventana. La prueba ahora
espera 150 ms de estabilidad tras recibir la escala solicitada. Se
repitieron los siete estados tres veces con éxito, además de las cuatro
escalas forzadas en Xvfb y las cuatro de Weston. El arnés rechaza una
recompilación entre muestras. Estos ensayos usan pantallas virtuales.

## Dos grupos a 640 puntos

Con Qt 6.8.2 en Linux x64, Weston anidado con kiosk-shell, salida de
1280 × 800 y `QT_SCALE_FACTOR=2`, abrir un proyecto y un archivo, dividir
el editor y abrir Buscar en archivos. Con ambas barras laterales visibles,
la revisión `0d62be2` podía solicitar 1336 × 800 en pantalla completa.
Weston abortaba la conexión al exceder el ancho de la salida. Existe riesgo
de perder ediciones pendientes si se corta la conexión.

Cada barra de pestañas pedía 125 puntos. El ancho mínimo explícito de cero
dejaba a Qt usar la medida del estilo. Ahora [Tabs](../../qt/tabs.cpp)
reserva el ancho de una pestaña corta (85 puntos) y conserva las flechas
para acceder a las demás. En Weston el ancho
mínimo del conjunto era 668. Tras el cambio el control offscreen midió 588.
A 640 cada editor conservó 140
puntos de ancho de área visible. En una prueba adicional tres grupos
todavía pidieron 729 puntos. El alcance de esta corrección es de dos grupos.

La [prueba de navegación](../../qt/navigation_test.cpp) reproduce el
ancho insuficiente sin compositor. Comprueba que el usuario pueda enfocar
la búsqueda, volver al segundo grupo, insertar «東京», guardar desde el
primero y recuperar los bytes de «東京abc». Para probarlo con el mismo
cliente en una sesión propia, desde la raíz del proyecto compilado usar

```sh
QT_SCALE_FACTOR=2 target/qt/navigation-test -platform wayland
```

Al 125 % la primera configuración de Wayland podía llegar entre dos
lecturas de geometría. Las pruebas que comparan tamaños esperan a que
la ventana esté expuesta. El ensayo de arrastre que necesita empezar con
1280 puntos usa una ventana fuera de pantalla para que el compositor no
estreche las barras antes del primer paso. El ensayo de sangría deja
espacio para la línea completa y la prueba de recientes desplaza la barra
hasta comprobar que el cierre recibe el clic.

Pasó navegación a 100, 125 y 200 % en Xvfb y Weston anidado. En Weston
se repitió dos veces más a 125 y 200 %. Los 19 CTest pasaron con Qt
6.8.2 y el runtime 6.10.3. Pasaron MinGW y navegación bajo Wine con
FreeType, 269 pruebas Rust con rust-analyzer, una del laboratorio,
524 de Python, Clippy, formato, arquitectura y actionlint. Faltan los
equipos físicos y el escalado real por monitor. Se reservó la CI nativa
para agrupar cambios con `[skip ci]` en esta entrega.

Se repitieron los 46 pasos de X11 y Sway contra los tres controles de
cada perfil. Pasaron los controles de estado y las 92 capturas y las
12 trazas coincidieron con `0d62be2`. El binario Release medido tiene
SHA-256 `0b53e793d678150782091037fc08d18121e5a269ac954d73f09f6d931e2a57a7`.
