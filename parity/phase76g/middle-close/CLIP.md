# P03 · Soltar el botón central al salir de la barra

En `03b682b`, si la última pestaña visible quedaba cortada, soltar el
botón central fuera de la barra podía cerrarla. Qt devuelve el índice
de la pestaña incluso en la parte de su rectángulo que queda fuera del
grupo o detrás de una flecha.

El adaptador conserva la identidad de la vista y exige que ambos extremos
del gesto estén en su zona visible. Se descuenta el espacio real de las
flechas, incluso si una está deshabilitada o ambas ocupan todo el ancho.
La pintura, la ×, la detección del puntero y la geometría de accesibilidad
usan el mismo límite. Seleccionar una pestaña desplazada sigue siendo
posible mediante el lector. La acción de cierre queda inactiva mientras
el botón está completamente fuera de la zona visible.

## Resultados en Linux x64

La [sonda](../../tab_clip.py) abre de A a H en un proyecto nuevo para
cada gesto. Desde H avanza a A y pulsa sobre la parte visible de G.
La pestaña A debe conservar el foco. Desde A, retroceder dos veces
lleva a G si todavía existe y a F si se cerró. Se comprueban el título,
el texto copiado y las huellas de los archivos.

| Soltar en | Antes, Qt 6.8.2 | Después, Qt 6.8.2 | Después, Qt 6.10.3 |
|---|---|---|---|
| Fuera de la barra | F | G | G |
| Flecha derecha | F | G | G |
| Parte visible de G | F | F | F |

Los [18 recorridos](clip.csv) dieron el mismo resultado en Xvfb y Sway
anidado. Se conserva el SHA-256 de cada `states.json`. El recorrido
habitual de tres pestañas pasó con las tres configuraciones por perfil.
Se comparó el ejecutable de [la prueba anterior](../runtime/estilo.md)
con el de SHA-256
`1964cd05d6e25f3a4d9abbb5b7e00005495e8df220ff0617a8564011277b0848`
compilado con GCC y el SDK de Qt 6.8.2. La sustitución solo cambió
las bibliotecas y los complementos en ejecución.

La prueba de ventana fallaba al soltar fuera de la barra con ambas
versiones. Ahora comprueba también el rechazo de un cierre accesible
oculto, el desplazamiento al seleccionar la pestaña y el cierre tras
ensanchar la barra. Con Orca y AT-SPI, en Xvfb y Weston anidado con
Qt 6.8.2, la [acción Press](../close-identity/README.md) conservó el
botón de la otra vista y el contenido `xdos`. Se registraron cero
consultas a rutas caducadas durante el cierre. Falta validar la voz
en equipos físicos.

## Repetición

Usar el [entorno aislado de Linux](../../README.md) a escala 1 con
1280 × 800. Desde la raíz, ejecutar en Bash

```bash
(
set -eu
out=$(mktemp -d)
echo "$out"
for profile in x11 wayland; do
    flags=()
    if test "$profile" = wayland; then flags=(--wayland); fi
    for release in outside arrow inside; do
        VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
            python3 parity/middle_close.py qt target/qt/vrs-qt "$out/$profile-$release" \
            "${flags[@]}" --release "$release"
    done
done
)
```

El control anterior falla en `outside` y `arrow` después de escribir
los estados. Ejecutar cada variante por separado para conservar los tres
informes de ese control. El ensayo mide un defecto de la barra de Qt.
Las coordenadas de sus flechas son específicas de ese perfil.

## Verificación general

Pasaron los 46 pasos frente a los tres controles de VS Code en cada
perfil y versión de Qt. Frente a la revisión anterior, coincidieron
las 92 capturas de Sway y 91 de 92 de Xvfb. En P04 `filtered` con
6.8.2 solo cambió el cursor de 14 píxeles que ya se había observado.
Los seis casos siguen parciales frente a VS Code.

Durante la prueba de navegación, Weston enviaba `popup_done` al menú
de sangría abierto por un evento sintético de Qt 6.10.3. Se reprodujo
tres veces al repetir la prueba. Ahora se comprueba la visibilidad
y el contenido del menú durante la respuesta síncrona a la pulsación,
antes de despachar los mensajes del compositor. Se conservaron las
comprobaciones de selección y de cambios en el documento. Pasaron las
tres repeticiones.

Como control separado en Xvfb y Sway se abrió un archivo con
`café\r\nfin\r\n`, se hizo clic en el estado de sangría y se pulsó
↓, →, ↓, ↓ e Intro. Con ambas versiones, Ctrl+Inicio, Tab y Ctrl+S
guardaron ocho espacios al comienzo. Ctrl+Z y Ctrl+S recuperaron los
bytes originales. En el primer ensayo, sustituir las últimas dos
flechas por Fin dejó seleccionados dos espacios.

Pasaron formato, Clippy, arquitectura, actionlint, las 258 pruebas del
workspace con rust-analyzer, una del laboratorio Rust, 418 de Python
y 19 de CTest por versión. Se repitieron ventana, arrastre y navegación
en Xvfb y Weston anidado y en Wine con FreeType, tras compilar con
MinGW e inspeccionar la instalación. Hubo avisos del observador de
rust-analyzer y de los servicios de menú y Bluetooth de Wine.
La entrega intermedia omite Actions con `[skip ci]`. Quedan pendientes
Windows 11 nativo, macOS en sus dos arquitecturas y los escritorios
físicos de Linux.

## Flechas de desplazamiento y accesibilidad

En la [matriz de `dcf16f3`](https://github.com/titoluyo/vrs/actions/runs/52926641075)
pasaron Rust en los cuatro destinos y Qt en Linux y Windows MSVC.
En ambos Mac falló la consulta de accesibilidad en el centro de una
flecha de la barra en `overflowingTabs`. La matriz sumó 28 minutos
redondeados de cómputo estándar público, sin cargo de ejecución.

En Linux se reprodujo la misma aserción al mover una × recortada
encima de la flecha. `QWidget::childAt` puede devolver esa × aunque el
área accesible y el dibujo la excluyan. La [prueba](../../../qt/tests.cpp)
mantiene la consulta con la geometría nativa y añade el solapamiento
forzado. El [adaptador](../../../qt/accessible_tabs.cpp) identifica primero
los botones visibles de desplazamiento por su geometría, incluidas las
flechas deshabilitadas. Después consulta los cierres y pestañas dentro
del área restante. Las anotaciones de los Mac no incluyen el orden de
apilamiento, por lo que no confirman el mecanismo exacto del fallo.

### Segunda matriz nativa

En [`cb539b7`](https://github.com/titoluyo/vrs/actions/runs/52927879599)
se repitió el fallo en ambos Mac con la geometría nativa, antes de mover
el cierre. La prueba añadida en Linux cubre un caso de apilamiento que
por sí solo no explica el resultado de los Mac. Pasaron las otras ocho
tareas. Se midieron 26 minutos redondeados de cómputo público gratuito.
Se amplió el diagnóstico de esta aserción con la geometría del botón,
el punto recibido en coordenadas locales y la identidad del control
devuelto al lector. Pasó en Linux con escalas 1, 1,25 y 2 con las dos
versiones de Qt. Se reserva el trabajo manual de Apple Silicon para
consultar la geometría nativa sin repetir la matriz entera.

### Separación de las flechas

La [ejecución de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52928713766)
de `2f5ff27` identificó las dos flechas. En una barra de 190 × 32, el
botón derecho empezaba en (169, 0) y medía 21 × 32. Al consultar su
centro (179, 15), el lector obtenía `ScrollLeftButton`. La coordenada
local era correcta y el botón derecho era visible y tenía interfaz.
La ejecución consumió cuatro minutos redondeados de cómputo público
gratuito. La tarea de Rust se omitió al elegir un único destino de Qt.

El [estilo de la barra](../../../qt/tabs.cpp) reserva dos franjas
contiguas y usa la misma métrica de ancho para colocarlas que Qt para
dimensionar los botones. Se refleja la posición según la dirección de
lectura. En la [prueba de ventana](../../../qt/tests.cpp) se exigen dos
flechas con área positiva, contenidas en la barra y sin intersección
entre sí. Se conservan las consultas en el centro de cada una, antes
y después de superponer el cierre de una pestaña.

La nueva aserción detectó intersección en Linux con Qt 6.8.2 tanto con
el estilo predeterminado de offscreen como con Windows. El alcance del
solapamiento en Linux no impedía distinguir los dos centros. Se probaron
los centros con xcb en Xvfb y Wayland en Weston anidado, con Qt 6.8.2 y
6.10.3. La inspección del paquete MinGW x64 y los ensayos de ventana y
navegación bajo Wine también pasaron.

Con los nuevos límites pasaron los doce recorridos de ratón de la tabla
anterior, los 19 casos de CTest en cada versión, arquitectura, actionlint
y 425 pruebas Python. Las pruebas con el estilo Windows de Linux y Wine
son distintas de la compilación nativa con MSVC.

### Verificación del cambio de geometría

En `eb12733` pasó la prueba de ventana en Linux a escala 1, 1,25 y 2
con Qt 6.8.2 y 6.10.3, además de las ejecuciones con los estilos Windows
y Fusion de 6.8.2. Se repitieron los recorridos completos en Xvfb y Sway.
Los 46 pasos en cada una de las cuatro series conservaron estado,
capturas RGB e informes de regiones respecto de `cb539b7`. Esta comparación
sirve para detectar regresiones. Los seis casos de paridad siguen abiertos.

Se prepararon dos veces los paquetes de esta revisión en Linux x64.
Coincidieron ambos directorios y el índice SHA-256
`088adb2bd6b4fc0d53df27a9b9e21898134cf95d0b9a46e5b5d83d1475dac608`.
La [recuperación en Debian 13.8](../indent-width/README.md#recuperación-en-debian-138)
con el nuevo Qt y con egui de la misma revisión y de `c6fa4dc` conservó
los tamaños y las huellas de los doce guardados del [control](../indent-width/recovery.json).
Los doce procesos terminaron con código cero. Los cuatro recorridos
recuperaron el contenido del primer guardado de Qt.

La [matriz de `eb12733`](https://github.com/titoluyo/vrs/actions/runs/52929338413)
pasó los diez trabajos. Se verificaron Rust y Qt en Linux x64, Windows
MSVC x64 y macOS Intel y Apple Silicon. En ambos Mac pasó la identificación
de cada flecha con la geometría nativa. La instalación pasó en las cuatro
máquinas y el arranque reubicado en Windows y en los dos Mac. La matriz
sumó 24 minutos redondeados de cómputo estándar público. Las cuatro
ejecuciones de esta investigación sumaron 82 minutos y 0 USD de cómputo.
El cálculo excluye almacenamiento. Queda la validación gráfica física
en los cinco destinos.
