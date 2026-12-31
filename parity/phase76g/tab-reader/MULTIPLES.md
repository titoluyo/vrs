# 7.6G · Cambio consecutivo entre varias pestañas

## Problema y decisión

En `cd720a9`, volver de B a A conservaba la identidad accesible de A.
Al pasar por C antes de volver, Qt destruía el editor que Orca aún
estaba consultando. Se reprodujo con tres y cuatro archivos de igual
nombre en carpetas distintas. La selección final era correcta pese a
los avisos de rutas AT-SPI inexistentes.

El [grupo](../../../qt/group.cpp) conserva hasta siete vistas ocultas con
accesibilidad activa. Las ordena por uso reciente. Cada widget conserva
su identificador inmutable de Rust, sin depender del nombre de archivo,
la posición de la pestaña ni el índice del grupo. Al salir de pantalla
se libera la composición y se vacían las cachés de texto y geometría.
Un lector que aún tenga la referencia no puede editar desde la vista
oculta. En la siguiente activación, el modelo vuelve a suministrar el
estado. La [ADR](../../../docs/adr/0001-responsabilidades.md#aplicación-en-76c)
detalla los límites y las alternativas.

## Orca con dos, tres, cuatro y ocho pestañas

Se usaron Debian x64, Qt 6.8.2, Orca 48.1 y AT-SPI en Xvfb. En el
perfil Wayland, Qt se ejecutó en Weston anidado. Se preparó una edición
sin guardar en el último archivo y se alternó con Ctrl+AvPág. Cada una
de las tres series hizo un número entero de vueltas, con 100, 30 y
10 ms de retardo de xdotool. Los [registros](many.json) conservan la
secuencia recibida por el lector, los recuentos por tipo de objeto y
las consultas de foco y contenido al principio y al final de cada serie.

| Pestañas | Cambios por perfil | Avisos previos X11 | Avisos previos Wayland | Avisos actuales X11 / Wayland |
|---:|---:|---:|---:|---:|
| 2 | 48 | [Ver prueba anterior](README.md#regreso-inmediato-a-la-misma-vista) | [Ver prueba anterior](README.md#regreso-inmediato-a-la-misma-vista) | 0 / 0 |
| 3 | 45 | 12 714 | 16 055 | 0 / 0 |
| 4 | 48 | 13 253 | 13 871 | 0 / 0 |
| 8 | 48 | Sin medición | Sin medición | 0 / 0 |

Se verificaron los 378 cambios de las ocho sesiones con Qt 6.8.2. No
hubo altas de editores durante las series, consultas a rutas caducadas
ni selecciones recibidas para objetos destruidos. Se conservaron las
ediciones sin guardar y los contenidos originales en disco. Con Qt
6.10.3 se repitieron las dos sesiones con ocho pestañas. Los dos informes
coincidieron byte a byte con los respectivos informes de 6.8.2.

El recuento de avisos incluye la preparación. Las tres series de cada
sesión se midieron sin sintetizador. La prueba verifica el orden de las
selecciones y el texto pendiente por separado. La escucha y el tiempo
de respuesta de un lector físico siguen pendientes. El número de avisos
varía con el ritmo al que el lector procesa los eventos.

Para repetir en la cuenta de laboratorio, usar un directorio de salida
nuevo cada vez. El [lanzador](../../orca.sh) crea su pantalla privada.
Usar una sola instancia de Orca a la vez.

```sh
VRS_FILES=burst VRS_BURST_TABS=8 sh parity/orca.sh target/qt/vrs-qt target/ocho-x11
VRS_FILES=burst VRS_BURST_TABS=8 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt target/ocho-wayland
```

## Coste de retener vistas

Se compararon tres límites por grupo en Linux x64 con Qt 6.8.2 en
release, Xvfb a 1440 × 960, 96 dpi y AT-SPI activo sin Orca. La
[prueba](../../../qt/tab_bench.cpp) abre documentos Unicode con CRLF,
hace una vuelta de calentamiento y mide 48 cambios mediante la orden de
foco, el procesamiento de eventos y los borrados diferidos. Comprueba
la identidad activa, el foco y la desactivación de las vistas ocultas.
El tiempo no incluye la espera de una tecla física ni la presentación
por el monitor.

Cada ronda usa procesos nuevos. Se cubrieron los seis órdenes de las
tres variantes, con 288 muestras por celda. La memoria es la mediana del
pico de RSS de seis procesos individuales medido con `wait4`. Las
[muestras](cost.jsonl) incluyen los tiempos en nanosegundos. La tabla
presenta p50 y p95 en milisegundos y la memoria en KiB.

| Pestañas | Una vista oculta | Tres vistas ocultas | Siete vistas ocultas |
|---:|---:|---:|---:|
| 2 | 8,70 / 12,68 · 37 622 | 8,72 / 12,46 · 37 630 | 8,67 / 12,02 · 37 662 |
| 4 | 9,57 / 13,13 · 38 084 | 8,78 / 12,02 · 38 054 | 8,88 / 13,25 · 38 000 |
| 8 | 10,05 / 15,76 · 38 868 | 10,26 / 15,15 · 38 902 | 8,65 / 12,02 · 38 802 |
| 16 | 9,97 / 13,44 · 40 516 | 9,99 / 15,15 · 40 442 | 10,35 / 14,62 · 40 440 |

El límite de siete permite mantener la identidad al alternar ocho
pestañas. La diferencia de medianas de pico de RSS frente al control
fue de hasta 84 KiB en valor absoluto, dentro de la dispersión observada
entre procesos. Estas cifras incluyen el resto de la aplicación y no
permiten atribuir un ahorro a la retención. Con 16 pestañas se descarta
una vista por cambio al recorrerlas todas en orden.

Se [repitió el caso de 16 pestañas](repeat.jsonl) con doce rondas por
versión, alternando el orden sin otras pruebas simultáneas. Con 576
muestras por versión, ambas medianas fueron 9,91 ms. El p95 pasó de
14,07 a 14,68 ms y las medianas del pico de RSS fueron 40 460 y
40 434 KiB. El p95 de la versión nueva fue mayor en siete de las doce
rondas. En el propio control varió entre 11,08 y 19,48 ms por proceso.
Queda por determinar en hardware independiente si se reproduce la
diferencia de cola. El ensayo no establece el presupuesto de rendimiento
del producto.

## Validación y límites

Con la accesibilidad inactiva, las tres compilaciones conservaron cero
vistas ocultas al recorrer 16 pestañas sin pantalla. Con accesibilidad
activa, la [prueba de ciclo de vida](../../../qt/tests.cpp) reactivó la
segunda pestaña y verificó que la novena expulsaba a la primera. Pasó en
Xvfb con ambas versiones de Qt. Quedan por verificar las consultas al
recorrer más de ocho vistas distintas o cerrar un grupo con el lector
ocupado, además de las pruebas físicas de los cinco destinos.

Pasaron formato, Clippy, arquitectura, actionlint, 261 pruebas Rust del
workspace con rust-analyzer, una del laboratorio, 445 pruebas de Python
y 19 de CTest con Qt 6.8.2 y otras 19 con 6.10.3. Se ejecutaron los 46
pasos de estado frente a tres referencias en Xvfb y Sway por versión de
Qt. Se conservaron las 184 capturas RGB y los informes por región del
control de VRS. Sigue pendiente la paridad visual con VS Code.

Se compiló también con MinGW para Windows x64 y se verificó la
instalación. En Wine pasaron las pruebas de ventana, entrada, navegación
y edición, con avisos de arranque del generador de menús y Bluetooth.
La validación nativa de esta entrega intermedia en macOS y Windows
queda para la siguiente matriz agrupada.

## Repetición del ensayo de rendimiento

Conservar tres compilaciones release del [instrumento](../../../qt/tab_bench.cpp)
con la misma cadena de herramientas. Para el control, añadir solo
`qt/tab_bench.cpp` y su objetivo CMake a `cd720a9`. Para la variante
intermedia, usar el código nuevo con límite tres en `Group::switchEditor`.
En cada árbol, compilar con `cmake --build target/qt --target tab-bench`
tras configurar como se indica en la [guía de Qt](../../../qt/README.md#construcción-nativa).

En Linux con una sesión de prueba Xvfb, bus D-Bus privado y AT-SPI
instalado, usar las rutas de los tres ejecutables de confianza. El
[lanzador](../../tab_cost.py) rechaza una sesión sin accesibilidad
activa y la sobrescritura de resultados.

```sh
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.a11y.Bus.GetAddress
python3 parity/tab_cost.py target/medicion.jsonl --base "$base" --three "$tres" --seven "$siete"
python3 parity/tab_cost.py target/repeticion.jsonl --base "$base" --seven "$siete" --repeat
```

Para calcular las tablas sin abrir aplicaciones, desde la raíz del
repositorio y con Python 3.12

```sh
python3 parity/tab_cost.py parity/phase76g/tab-reader/cost.jsonl
python3 parity/tab_cost.py parity/phase76g/tab-reader/repeat.jsonl --repeat
```
