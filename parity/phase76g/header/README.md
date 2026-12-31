# P01 · Menú compacto y búsqueda desde el título

Se comparó VS Code 1.151.1 con Qt 6.8.2 en Linux x64. El componente
[TitleBar](../../../qt/title_bar.cpp) reúne las acciones existentes en
un menú compacto al reducir el ancho. Se reutilizan las mismas acciones
de la barra horizontal. El botón central ejecuta la apertura rápida del
registro Rust. El nombre del proyecto no crea teclas de acceso al contener
un ampersand.

## Prueba del menú

1. Con el [perfil X11](../../README.md#captura-y-medida-en-linux-x11)
   abrir la carpeta y hacer clic en a.txt. Fijar el alto a 600 y variar
   el ancho en orden descendente por 1440, 1280, 1200, 1120, 1060, 1000,
   980, 960, 940, 920, 900, 880, 860, 840 y 820. En ambas ventanas el
   menú permanece horizontal a 900 y se agrupa a 880. El umbral de
   VRS es 900 y también agrupa si la fuente deja poco espacio disponible.
2. A 820 hacer clic en (54, 17). Comparar el menú de [VS Code](code/menu.png)
   y [Qt](qt/menu.png). Escape y clic en (420, 17) abren la búsqueda en
   [VS Code](code/query.png) y la lista de archivos en [Qt](qt/query.png).
   Al restablecer el ancho se recupera la barra horizontal.
3. En un perfil nuevo volver al menú compacto. Flecha abajo y derecha
   abren File en [VS Code](code/file.png) y [Qt](qt/file.png). Inicio y
   Enter crean un documento. La [referencia](code/new.png) muestra
   Untitled-1 y [VRS](qt/new.png) muestra Sin título-3. El identificador
   interno de VRS también aumenta al abrir archivos. La referencia
   reutiliza números libres. La [entrega siguiente](../untitled/README.md)
   separa la numeración de la identidad.

La [prueba de navegación](../../../qt/navigation_test.cpp) comprueba
los nombres accesibles, la identidad de las acciones, la apertura y
cancelación del buscador y el retorno al menú horizontal. Faltan el menú
global de macOS, las categorías de ejecución, terminal y ayuda, las
sugerencias iniciales y el ajuste a los controles del marco de cada sistema.
En X11 a 820 puntos la búsqueda de Qt empieza en x=280 y la de VS Code
en x=219. En Sway ambas empiezan en x=280.

## Comparación visual

Porcentaje de píxeles distintos frente al primer control de cada perfil.
Las medianas abarcan los 46 pasos. La columna de 820 mide solo el título
al reducir la ventana en P01.

| Perfil | Barra superior | Barra a 820 | Imagen completa |
|---|---:|---:|---:|
| [X11 anterior](../exit/flow/results.csv) | 15,319 % | 18,195 % | 10,979 % |
| [X11 actual](x11/results.csv) | 10,801 % | 12,892 % | 10,781 % |
| [Sway anterior](../sway/qt/results.csv) | 15,031 % | 19,125 % | 12,213 % |
| [Sway actual](wayland/results.csv) | 10,513 % | 11,523 % | 12,015 % |

En [X11](x11/regions.csv) y [Sway](wayland/regions.csv) la diferencia del
título bajó en 41 pasos y se mantuvo en los cinco con listas superpuestas.
La primera implementación desplazaba dos píxeles el menú horizontal.
Se recuperó su alineación vertical antes de repetir las series. Persisten
diferencias de forma e iconos, visibles a 820 en [X11](x11/diff-820.png)
y [Sway](wayland/diff-820.png).

Los 46 pasos pasaron las comprobaciones de estado contra cada uno de
los tres controles del mismo perfil. Se conservó la [composición en
Sway](wayland/P06/after-compose.json). Los metadatos indican la revisión
base y el hash del ejecutable medido. Pasaron las 14 pruebas de Qt en
offscreen, Xvfb y Weston anidado, las 115 pruebas Rust del workspace
con rust-analyzer, una de Rust del laboratorio, 69 de Python, Clippy,
formato y arquitectura. Las comprobaciones cruzadas de macOS y Windows
cubren Rust sin el puente CXX. Falta ejecutar Qt allí.

## Foco al redimensionar

Al pasar de una barra de menús enfocada al botón compacto, Qt enviaba
el foco al siguiente control visible. En una primera corrección aún emitía
un cambio intermedio. Ahora el adaptador muestra y enfoca el destino antes
de ocultar el origen. La [prueba](../../../qt/navigation_test.cpp) comprueba
el foco de ventana en ambos sentidos y, con ventana activa, la secuencia
exacta de señales. Si estaba en el buscador, permanece allí. El menú
global de Cocoa sigue a cargo de Qt.

En X11 el borde derecho del buscador deja 289 puntos para las acciones
y el marco cuando el espacio limita su posición central. Conservamos
el ancho del menú y evitamos solaparlo. En Wayland se conserva el centrado.
Repetimos los 15 anchos del paso 1, tomando los extremos del borde gris
RGB (60, 60, 60) a la altura y=17. Los [dos extremos](widths.csv) coinciden
con VS Code en 13 anchos. A 1060 y 1440 difieren en un píxel.

En [P01 a 820](../../linux/ref1/P01/820.png), la [captura Qt](compact.png)
pasa de x=280 a x=219. En Xvfb, el título pasó de 12,88153 % a 11,12195 %
de píxeles distintos y la ventana de 20,74939 % a 20,64675 %. El ruido
máximo entre referencias fue cero. Solo cambiaron 848 píxeles de esa
captura frente al control de `6f59b08`. Las otras 45 y las 46 de Sway
coincidieron píxel a píxel. Los 46 pasos de cada perfil superaron las
comprobaciones de estado contra sus tres referencias. Solo cambió el
identificador transitorio X11 en tres órdenes de tamaño. P01 sigue
parcial por los controles del marco, el catálogo de acciones y el chat.

Base `ee03a32`, Linux x64, Qt 6.8.2 Release, SHA-256 del ejecutable
`751aedeafdb22de1db65d4d4478087eaacf5b86632c806bc76ee27af5bc25036`.
Pasaron los 19 CTest con Qt 6.8.2 y 6.10.3, 269 pruebas Rust con
rust-analyzer y una del laboratorio, 524 Python, arquitectura, formato,
Clippy y actionlint. Navegación pasó con MinGW bajo Wine y en Xvfb a
100, 125 y 200 %. En Weston anidado pasó a 100 %. Al forzar 125 %
se observaron cambios de geometría durante la prueba y a 200 %
el compositor rechazó el ancho solicitado por dos grupos. Queda
pendiente corregir ambos casos y probar los equipos físicos. Entrega
local con `[skip ci]` para reservar la matriz nativa.
