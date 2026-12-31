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
