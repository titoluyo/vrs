# VRS con Qt 6 Widgets

La ventana de Qt permite editar un archivo UTF-8 con varias vistas.
La ventana anterior sigue disponible mediante
`cargo run --locked -p vrs-desktop` durante la [migración](../FASE76.md).

## Edición y grupos

Abrir un archivo con `target/qt/vrs-qt ruta/al/archivo`. Se puede escribir
antes de terminar de construir el índice. Usar las flechas, Inicio, Fin,
Av Pág o Re Pág para navegar, Mayús para extender la selección y arrastrar
con el ratón para seleccionar texto. Pulsar un [número de línea](../parity/phase76g/mouse-words/numbers/README.md)
selecciona la fila con su salto. Arrastrar desde el número selecciona filas
completas. Mayús+clic amplía o reduce la selección desde el punto original.
Al seleccionar texto, los [espacios y tabuladores](../parity/phase76g/selected-spaces/README.md)
se indican con puntos y flechas. Estas marcas desaparecen al quitar la
selección y quedan fuera del texto copiado y del documento accesible.
Con el botón izquierdo pulsado,
[mantener el puntero fuera del editor](../parity/phase76g/mouse-words/ARRASTRE.md)
amplía la selección. Volver al interior detiene el desplazamiento y
permite ajustar el extremo. Soltar termina el gesto. Para comprobar el flujo
[P05](../parity/phase76c/README.md) abrir un archivo con al menos 150 líneas.

1. Dividir con Ctrl+\ y saltar a la línea 150 con Ctrl+G.
2. Volver al primer grupo con Ctrl+1 y editar. El segundo conserva su vista.
3. Pulsar Ctrl+2 y deshacer con Ctrl+Z. Volver al primero, editar y cerrar
   esa vista con Ctrl+W. Ctrl+S guarda el documento desde el segundo grupo.

Al dividir con el atajo, el menú o el botón, el grupo nuevo conserva
la selección y la [posición visible](../parity/phase76g/scroll/track/README.md#dividir-con-la-selección-fuera-de-pantalla)
del editor de origen. Se puede seguir leyendo en el mismo sitio incluso
si el cursor quedó fuera de pantalla. Desplazar una vista después de
dividirla deja la otra en su posición.

Al pulsar la pista de la barra vertical u horizontal, el editor salta
al punto indicado. Sin soltar el botón izquierdo se puede continuar el
[arrastre](../parity/phase76g/scroll/track/README.md) sin cambiar la selección.

Usar Ctrl+N para crear, Ctrl+O para abrir, Ctrl+Mayús+S para guardar
como y Ctrl+A para seleccionar todo. Desde el editor, Ctrl+Mayús+W cierra
la ventana tras resolver los cambios pendientes de cada documento.
En macOS usar ⌘ en lugar de Ctrl
en estos atajos salvo Ctrl+G, que conserva Control. La última vista con
cambios pide confirmación. Un error de escritura conserva el documento
y cancela el cierre. Al deshacer un corte se recuperan el texto y la selección.

Para salir, usar File → Exit o la opción Salir del menú de la aplicación
en macOS. También se puede buscar `workbench.action.quit` en la paleta.
En Linux se puede pulsar Ctrl+Q y en macOS ⌘Q. En
Windows Ctrl+Q está reservado para Quick Open View, pendiente de
implementar. Salir y cerrar la ventana pasan por la [misma confirmación
de cambios](../parity/phase76g/quit/README.md).

## Ventana y navegación

En macOS, Cocoa presenta las acciones de la ventana activa en el
[menú global](../parity/phase76g/macos/README.md#menú-global). En Linux,
Windows y plataformas sin barra nativa, al estrechar la ventana el
[menú compacto](../parity/phase76g/header/README.md)
reúne las acciones de la barra superior. Pulsar el nombre del proyecto
abre la búsqueda de archivos. Escape devuelve el foco al editor.

Ctrl+Alt+B (⌘+Opción+B en macOS) alterna la barra lateral secundaria.
También se puede usar View → Secondary Side Bar o buscar
`View: Toggle Secondary Side Bar Visibility` en la paleta. Ctrl+B
(⌘+B en macOS) sigue controlando la barra principal. El servicio de chat
no está implementado.

Ctrl+0 (⌘+0 en macOS) muestra la barra principal y enfoca la última
vista elegida. Con F1, `View: Close Primary Side Bar` la cierra si está
visible. `View: Toggle Primary Side Bar Position` intercambia las dos
barras y mueve los iconos de actividad junto a la principal. Qt recuerda
el lado elegido al abrir otro proyecto con el mismo perfil. La clave
`workbench/sideBarLocation` se guarda en el archivo INI de usuario de
`vrs/vrs-qt`, separado del proyecto y de VS Code. Si falla la escritura,
la barra cambia de lado en la ventana actual y aparece un aviso en la
barra de estado. La paleta agrupa las sugerencias bajo
`similar commands` después de las coincidencias directas.

Al mover los separadores se conservan los anchos elegidos en la ventana.
Si falta espacio se estrechan primero el editor, luego la barra principal
y después la secundaria. Al ampliar la ventana, el editor recupera el
espacio disponible. Los nombres de proyecto largos se abrevian en pantalla
y se conservan completos en la ayuda y en el nombre accesible.

Cuando dos pestañas del mismo grupo tienen el mismo nombre se muestra
también la carpeta. El editor y los botones de cierre incluyen esa
distinción en su nombre accesible.

Al iniciar con archivos sueltos se oculta el explorador. Ctrl+B lo muestra.
Abrir una carpeta activa el explorador y conserva las pestañas abiertas.
Al pasar el puntero por una [pestaña inactiva](../parity/phase76g/tab-hover/README.md)
aparece la × sin cambiar de editor. El punto indica cambios sin guardar.
En ese caso, la × solo aparece al apuntar al propio punto. El nombre
accesible del botón de cierre identifica el archivo.

Ejecutar `target/qt/vrs-qt ruta/de/proyecto` o elegir File → Open Folder.
La línea de comandos admite una carpeta y archivos adicionales. Las carpetas
se despliegan al hacer clic y el botón de actualización vuelve a leer las
carpetas expandidas. Ctrl+B oculta o muestra el explorador y Ctrl+J el
panel inferior. En macOS se usa ⌘ para estas dos acciones.
Los [tres botones del título](../parity/phase76g/panel-buttons/README.md)
alternan la barra principal, el panel inferior y la barra secundaria.
Cada icono muestra rellena la zona que está visible.

Al [soltar archivos](../parity/phase76g/ARRASTRE.md) sobre un grupo se
abren como pestañas permanentes. Se activa el primero y se conservan las
ediciones de los que ya estaban abiertos. Fuera de los grupos se usa el
grupo activo. Una carpeta cambia la raíz del explorador. Se requieren URL
locales absolutas sin autoridad y una operación que permita copiar. La
barra de estado informa de las rutas que no pudieron abrirse.

Un clic abre una vista previa en cursiva. Otro archivo puede sustituirla.
Un doble clic en la fila o pestaña la conserva, al igual que editarla.
Para seguir el orden visible de las pestañas usa Ctrl+Av Pág y Ctrl+Re Pág.
En Mac usa ⌘+Opción+Derecha e Izquierda, o [los atajos alternativos](../parity/phase76g/tab-mac/README.md)
`⌘+Mayús+]` y `⌘+Mayús+[`. Para quedarte dentro del grupo pulsa primero
Ctrl+K (⌘+K en Mac) y después el atajo principal de avance o retroceso.
Las alternativas con corchetes se usan sin prefijo.

Ctrl+Tab recorre los recientes del grupo y Ctrl+Mayús+Tab invierte el
recorrido. Mantener Control para ver el selector incluso en macOS.
Recorrer la lista con las flechas y confirmar con Enter o al soltar
Control. Escape o desactivar la ventana cancela. La
[X del selector](../parity/phase76g/recent/README.md) cierra la pestaña
indicada. Si quedan otras y el cierre fue inmediato, el selector queda
sin fila resaltada. Cada vista conserva sus desplazamientos horizontal
y vertical al cambiar de pestaña.
Con Qt 6.8 o posterior, al hacer una pausa con Control pulsado, el
[anuncio de la fila](../parity/phase76g/cycle-reader/README.md) indica
la posición, la ruta y si el documento tiene cambios sin guardar.
Al soltar Control o cancelar se detiene el anuncio pendiente.

La [prueba de navegación](navigation_test.cpp) utiliza los widgets reales
y eventos de ratón y teclado. Las [capturas de X11](../parity/phase76d/README.md)
documentan las diferencias pendientes. Los iconos de servicios aún sin
conectar están deshabilitados. El panel secundario se puede ocultar y
no inicia sesiones ni establece conexiones externas.

## Entrada y accesibilidad

- Ctrl+P busca por nombre o [abreviatura](../parity/phase76g/quick-files/README.md).
  Por ejemplo, `qbp` encuentra `QueryBitmapParser.rs` y `src/qo` encuentra
  `src/quick_open.rs`. También se pueden [combinar iniciales de la
  carpeta y el nombre](../parity/phase76g/path-rows/README.md) con `sqop`.
  Añade [línea y columna](../parity/phase76g/locations/README.md) con
  `src/qo:20`, `src/qo:20:5` o `src/qo:20,5`. Ambas empiezan en uno.
  La columna cuenta unidades UTF-16 y respeta los límites de grafema.
  Las flechas cambian la opción, Intro abre el archivo y Escape cancela.
  Con el selector abierto, mantén Ctrl (⌘ en macOS) y pulsa P para
  [recorrer los resultados](../parity/phase76g/quick-cycle/README.md).
  Suelta el modificador para abrir la selección o pulsa Escape antes de
  soltarlo para cancelar.
  Ctrl+Intro (⌘+Intro en macOS) o el botón de la fila [abre a la
  derecha](../parity/phase76g/quick-side/README.md). Si ya hay un grupo
  vecino, lo reutiliza. A partir de Qt 6.8 se [anuncian la posición
  y la ruta](../parity/phase76g/quick-reader/README.md) sin sacar el foco
  del filtro. El botón de apertura lateral expone la ruta y una
  [acción accesible](../parity/phase76g/quick-reader/CONTROLES.md)
  independiente de la lista. Ctrl+G abre el selector de línea.
- F1 o Ctrl+Mayús+P abre la paleta. Filtra por el título en inglés, el
  título en español o el identificador. Ctrl+K seguido de Ctrl+S dentro
  de cuatro segundos muestra los [atajos](../parity/phase76g/ATAJOS.md).
  El [engranaje de la paleta](../parity/phase76g/palette/README.md)
  permite consultar el atajo de esa fila sin ejecutar el comando.
  Con la fila enfocada, Ctrl+C copia la asignación en JSON y Ctrl+F
  lleva el foco al filtro. En macOS usar ⌘. La tabla es de consulta.
  Filtrar por título, por contexto como `searchInputFocus`, por secuencia
  exacta como `"Ctrl+K Ctrl+S"` o por ID como `@command:workbench.action.files.save`.
  El [botón del teclado](../parity/phase76g/record/README.md) o Alt+K
  activa la captura. Una pulsación busca también las secuencias que
  empiezan por ella. La tercera inicia una nueva consulta. El botón
  detiene la captura y selecciona el filtro. Escape vuelve al documento.
  Durante la captura Ctrl+W se consulta sin cerrar la tabla.
  Con la captura desactivada, Alt+P o el [botón de orden](../parity/phase76g/priority/README.md)
  alterna entre títulos y precedencia. Las acciones sin atajo quedan al
  final al ordenar por precedencia. El último botón borra la búsqueda.
  Las flechas seleccionan una fila. Cerrar con Ctrl+W o Escape. En macOS
  usar ⌘ para la secuencia y el cierre.
- Ctrl+Mayús+X abre Extensiones y enfoca su filtro. Ctrl+1 vuelve al
  primer grupo sin alterar la selección. El botón + permite importar una carpeta.
  La sección [Installed](../parity/phase76g/resources-filter/README.md)
  cuenta los paquetes importados. Se puede plegar sin borrar la búsqueda.
  Flecha abajo desde el filtro enfoca el primer recurso disponible.
  Intro aplica el tema o inserta el fragmento seleccionado.
  Ctrl+1 desde la lista, el filtro, + o Installed vuelve al primer grupo.
  Escape vuelve al grupo activo. La búsqueda se conserva al ocultar
  la barra con Ctrl+B y se actualizan los recursos disponibles al cambiar
  el lenguaje del archivo.
  Al dejar el editor, la [selección](../parity/phase76g/selection-focus/README.md)
  usa el color inactivo del tema aunque el mismo grupo permanezca activo.
- Tab aplica [sangría](../parity/phase76g/indent/README.md) a un bloque
  o una línea completa. Omite las líneas vacías. Mayús+Tab quita un nivel
  de sangría. Con un cursor, Tab conserva la expansión de fragmentos y,
  si no hay coincidencia, avanza a la siguiente parada con espacios o
  inserta un tabulador según el documento.
- Pulsa **Spaces** o **Tab Size** en la barra de estado. En el
  [selector](../parity/phase76g/indent-width/README.md), busca **Indent
  Using Spaces** o **Indent Using Tabs**, pulsa Intro y elige un ancho de
  1 a 8. **Change Tab Display Size** conserva el modo de inserción.
  Esc cancela. El cambio se aplica en todas las vistas del documento y
  conserva el texto, la selección y el historial. **Detect Indentation
  from Content** repite la [detección](../parity/phase76g/spaces/README.md)
  que se realiza al abrir. En documentos nuevos se usan cuatro espacios.
- **Trim Trailing Whitespace** quita los espacios y tabuladores al final
  de cada línea. Ctrl+Z deshace el recorte de todo el documento.
- Intro [continúa la sangría](../parity/phase76g/enter/README.md)
  hasta donde empieza la selección o está el cursor. El prefijo nuevo
  usa el modo del documento. El resto de la línea conserva sus espacios.
  Ctrl+Z deshace el salto y su sangría juntos.
- Para [convertir la sangría existente](../parity/phase76g/convert/README.md),
  usa **Convert Indentation to Spaces** o **Convert Indentation to Tabs**
  en el selector de sangría o desde F1. Se aplica al documento completo con el ancho
  actual, incluso si solo hay una palabra seleccionada. Ctrl+Z recupera
  el texto anterior. Las inserciones siguientes usan el modo elegido.
- Ctrl+← y Ctrl+→ desplazan el cursor [por palabra](../parity/phase76g/words/README.md).
  Añade Mayús para extender la selección. Ctrl+Retroceso y Ctrl+Supr
  borran hacia atrás y hacia adelante. Con una selección, ambos borran
  solo el texto seleccionado. En macOS usa Opción en lugar de Ctrl
  para estos cuatro gestos.
- Ctrl+C copia la selección o, si está vacía, la línea actual con el salto
  del documento. Ctrl+X corta la selección o la línea actual. En Linux y
  Windows también se puede cortar con [Mayús+Supr](../parity/phase76g/shift-delete/README.md).
  Ctrl+V reemplaza la selección, pega una [línea completa](../parity/phase76g/paste/README.md)
  antes de la actual o inserta el resto del texto en el cursor. En macOS
  estos atajos de edición y comandos usan ⌘. Ctrl+G conserva Control.
- En plataformas con selección primaria, al seleccionar con el teclado
  o arrastrar se publica el texto tras 100 ms, hasta 65 536 unidades UTF-16.
  El botón central lo pega en el punto pulsado. Contraer la selección
  conserva el último texto publicado. Ctrl+C usa un portapapeles independiente
  y permite copiar selecciones mayores. Si cambia la vista activa, el texto
  de destino o la selección mientras se espera el portapapeles, se cancela
  el pegado. Ver [pruebas en X11](../parity/phase76g/SELECCION.md).
- La [composición provisional](../parity/phase76g/IME.md) aparece subrayada.
  En una selección de una línea desplaza el texto posterior al lugar que
  ocuparía tras confirmar. Cancelar conserva la selección. El documento
  cambia al confirmar. Si el [cursor provisional](../parity/phase76g/ime-scroll/README.md)
  queda fuera del ancho visible, el editor se desplaza temporalmente.
  Si la [fila de composición](../parity/phase76g/ime-scroll/VERTICAL.md)
  está oculta o cortada, se muestra antes de calcular la posición del
  candidato. Cancelar recupera la primera fila, el recorte de la parte
  superior y el desplazamiento horizontal de la vista.
- Con accesibilidad activa, cada grupo [conserva hasta siete vistas ocultas](../parity/phase76g/tab-reader/MULTIPLES.md)
  para atender las consultas pendientes al alternar pestañas. Las vistas
  ocultas no permiten leer ni editar texto.
  Al [cerrar una pestaña](../parity/phase76g/tab-exit/REMOVAL.md) se inhabilitan
  sus acciones antes de avisar al lector. Qt puede consultar la barra y
  la posición original hasta que termine la notificación de cierre.
  Cada grupo expone un editor de texto accesible, con
  contenido, geometría, cursor y selección propios. El ratón elige la posición
  de inserción más cercana. La [consulta accesible](../parity/phase76g/ESCALA.md)
  identifica el carácter bajo el píxel. Al cambiar de fuente se conserva la
  visibilidad del cursor o el desplazamiento manual si estaba fuera de la vista.
  Para [leer una línea](../parity/phase76g/reader-lines/README.md),
  `textAtOffset`, `textBeforeOffset` y `textAfterOffset` con `LineBoundary`
  solicitan a Rust la línea actual, anterior o siguiente y su inicio en
  UTF-16. La consulta conserva el progreso del índice y distingue una
  línea vacía al final del archivo de una línea inexistente.
  Con [`CharBoundary`](../parity/phase76g/reader-lines/characters.md),
  Qt segmenta los grafemas de la línea consultada y, al cruzar el salto,
  de la vecina. Devuelve el grafema completo incluso si la posición
  indicada cae dentro de un par de sustitutos o de un salto CRLF.
  Para [palabras y oraciones](../parity/phase76g/reader-lines/words.md)
  se detiene la búsqueda al alcanzar el principio o el final del texto.
  Si un separador entre palabras cubre varias líneas, el adaptador amplía
  la consulta hasta encontrar sus extremos.

Ver [las pruebas y sus límites](../parity/phase76e/README.md). La búsqueda
por nombre muestra hasta 100 resultados del servicio. Con el campo de Ctrl+P
vacío solo aparecen las últimas 100 rutas de la ventana, incluidas las de
pestañas cerradas. La [× de cada fila](../parity/phase76g/history-action/README.md)
quita la ruta de la lista. Las pestañas, los cambios pendientes y los archivos
se conservan. Con Qt 6.8 o posterior el [anuncio accesible](../parity/phase76g/history-reader/README.md)
incluye la ruta retirada e indica si quedan archivos recientes. El
botón contiguo abre en otro grupo. Para buscar aunque
la lista esté vacía, escribe parte de la ruta o del nombre. La búsqueda
incluye el proyecto y los archivos abiertos. Si una nueva tanda desplaza el archivo seleccionado
fuera de la lista, hay que elegir otro con las flechas o el ratón.

## Servicios

Ctrl+F abre la búsqueda de texto en el archivo, Ctrl+Mayús+F en la
carpeta. Se busca una cadena literal con distinción de mayúsculas.
En el campo de texto, Intro y Mayús+Intro recorren las coincidencias.
En la búsqueda de carpeta, ↓ lleva el foco a los resultados. Elige una
fila con las flechas y pulsa Intro o el Intro del teclado numérico para
abrir el archivo y seleccionar el texto encontrado. Escape cancela una
búsqueda en curso y conserva el foco. Si ya terminó, cierra el control.
Al [recorrer resultados parciales](../parity/phase76g/BUSQUEDA.md), Intro
espera al siguiente lote antes de volver al inicio. Si vuelves al editor,
el panel sigue recibiendo filas y descarta el salto pendiente.
Los resultados de documentos
modificados se toman de memoria. Si una posición caducó, repetir la consulta.

En una carpeta de confianza con código Rust, Ctrl+Mayús+R inicia o
detiene rust-analyzer. Instalarlo junto con rust-src y Cargo. La variable
`VRS_RUST_ANALYZER` permite elegir el programa. El cliente se comunica por
entrada y salida estándar, sin iniciar un servidor al abrir un archivo.
La barra de estado muestra los [avisos de rust-analyzer](../parity/phase76g/CARGA-LSP.md)
durante seis segundos. Si falla la carga del proyecto, ejecuta
`cargo metadata --format-version 1 --no-deps` desde esa carpeta para
revisar el manifiesto. Una vez corregido, detén y reinicia el servidor.
Los problemas del archivo activo se muestran en el panel inferior.
Seleccionar uno con clic o Enter para ir a la posición. Ctrl+Espacio
pide sugerencias y F12 va a la definición. Enter o Tab acepta una
sugerencia, Escape descarta la lista.

Ctrl+Mayús+I importa la carpeta que contiene `package.json`.
También se puede iniciar una sesión con un paquete local.

```sh
target/qt/vrs-qt --extension examples/aurora crates/editor/src/lib.rs
```

En Extensiones se pueden cambiar o restaurar temas, consultar avisos
e insertar fragmentos compatibles con el archivo. En Rust, escribir
`hola` y pulsar Tab expande un saludo. Los recursos duran una sesión.
Los comandos, scripts y entradas ejecutables permanecen inactivos.
En macOS se usa ⌘ en los atajos anteriores salvo Ctrl+Espacio y F12.

El [tema de prueba](../parity/phase76g/CONTRASTE.md) define por separado
el fondo y borde de la línea actual, el número activo y los fondos de
selección activa e inactiva. Si la extensión proporciona
`editor.selectionForeground`, se usa para el texto seleccionado. El IME
muestra el candidato subrayado con el color de texto del editor. Las claves del editor admiten RGB opaco. La ventana
y los paneles mantienen el estilo oscuro.

## Tamaño de la tabla de atajos

Abre Keyboard Shortcuts con Ctrl+K Ctrl+S (⌘K ⌘S en macOS).
El botón junto al de cierre y el doble clic en la cabecera alternan
entre tamaño normal y maximizado. Cada ventana recuerda su elección al
volver a abrir la tabla. El filtro y la fila seleccionada se conservan
al redimensionar. Consulta la [comparación de P06](../parity/phase76g/shortcut-size/README.md).

## Construcción nativa

Desde la raíz del repositorio, con Rust estable, CMake 3.21 o posterior,
un compilador C++17 y Qt 6.5 o posterior con Widgets dinámico. Usar
`CMAKE_PREFIX_PATH` para indicar el prefijo del SDK si CMake no lo encuentra.
El SDK de referencia es Qt 6.8.2. CMake llama a Cargo para compilar la
biblioteca de Rust en release y generar los encabezados de CXX.

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --config Release --parallel 2
ctest --test-dir target/qt -C Release --output-on-failure
target/qt/vrs-qt README.md
```

CTest comprueba la [selección accesible al cambiar de pestaña](../parity/phase76g/LECTORES.md).
En macOS y Windows activa ventanas de prueba en la sesión gráfica.

Con un generador de múltiples configuraciones, buscar el ejecutable
dentro de `target/qt/Release`. En Windows se llama `vrs-qt.exe`.

| Destino | Requisitos y comprobación adicional |
|---|---|
| Linux X11 y Wayland | Compilador y cabeceras de OpenGL, complementos xcb y Wayland del SDK. Probar `QT_QPA_PLATFORM=xcb target/qt/window-test` y `env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/window-test` en sus sesiones respectivas. Si hay varios SDK, indicar en `QT_PLUGIN_PATH` el directorio que contiene `platforms` del SDK elegido |
| macOS Intel y Apple Silicon | Xcode, SDK de macOS y Qt para la arquitectura activa. Construir en cada arquitectura nativa. Verificar `file` y `otool -L` sobre el ejecutable. CTest incluye `cocoa-menu`, que requiere una sesión gráfica y activa dos ventanas de prueba |
| Windows 11 x64 | Herramientas de Visual Studio 2022, Windows SDK y Rust y Qt x64 MSVC. Usar `-A x64` con el generador de Visual Studio. Incluir `bin` de Qt en PATH. Comprobar `dumpbin /dependents` y el complemento qwindows |

En Linux se puede [comprobar Windows GNU en cruzado](../parity/phase76g/mingw/README.md).
Utilizar un directorio de compilación independiente. La instalación de
ese ensayo utiliza MinGW x64 POSIX. La ejecución en Windows 11 con
MSVC sigue siendo obligatoria para validar el destino.

`cargo test --locked -p vrs-qt-bridge` requiere C++17 y funciona sin SDK de
Qt. El modelo también puede probarse por separado con
`cargo test --locked -p vrs-app -p vrs-workspace -p vrs-editor`.

## Verificar una instalación

Para probar ambos paquetes en Debian 13 x64 sin SDK se puede repetir el
[ensayo en Docker](../parity/phase76g/debian13/README.md). Se requieren
los paquetes internos de Qt y egui y su índice. El contenedor solo recibe
los paquetes y los guiones necesarios.

Construir en release como se indica arriba. Usar un destino nuevo para cada
paquete de confianza. El último paso copia y ejecuta el binario instalado
en una ubicación temporal distinta. El directorio de trabajo y los datos
de prueba también son temporales.

```sh
cmake --install target/qt --config Release --prefix target/install
python3 scripts/check_install.py target/install
python3 scripts/smoke_install.py target/install
```

Para comprobar el teclado en una sesión gráfica real, usar la
[prueba guiada de edición](../parity/phase76g/host/README.md) sobre
`target/install`. El lanzador crea una copia y un archivo Unicode
desechable. En Omarchy también admite el paquete de makepkg directamente.

En macOS, `check_install.py` usa `lipo` y `otool` para recorrer las
[dependencias Mach-O](../parity/phase76g/macos/README.md) de la arquitectura
activa, incluido Cocoa. Para inspeccionar desde Linux un paquete de macOS,
instalar las herramientas de LLVM y añadir al comando de inspección
`--macos-cross x86_64` o `--macos-cross arm64`. El arranque requiere macOS.

En Windows se puede usar `python`. Para MSVC x64, la
[instalación de Widgets](../parity/phase76g/windows/README.md) incluye
`bin/Qt6Core.dll`, `bin/Qt6Gui.dll`, `bin/Qt6Widgets.dll`, `bin/qt.conf` y
`bin/platforms/qwindows.dll` junto al ejecutable. Copiar el directorio
completo. En el equipo de prueba se necesita el redistribuible oficial
de Visual C++ x64 compatible con la versión del compilador. Se mantiene
como requisito del sistema y no se empaqueta en el ensayo.

Para macOS seguir la [preparación de paquetes internos](../parity/phase76g/macos/README.md#paquetes-internos-de-macos)
en cada arquitectura nativa. Extraer ambos archivos en una carpeta nueva
y comprobar la firma, el arranque y la recuperación en el Mac de destino.

Para preparar y verificar los [ZIP internos de Windows](../parity/phase76g/windows-zip/README.md)
usar una instalación limpia, el ejecutable de recuperación del mismo
destino y los textos de licencia de qtbase. Se genera un índice común
para comprobar ambos paquetes antes de probarlos en otro equipo.

El [lanzador](../scripts/smoke_install.py)
elige windows en Windows, cocoa en macOS y offscreen en Linux. Para probar
una sesión gráfica Linux, añadir `--linux xcb` o `--linux wayland` según
corresponda. Las bibliotecas y complementos de la distribución deben estar
instalados. El diagnóstico se puede lanzar sin Python ejecutando el binario
instalado con `--check-install` como único argumento. Para abrir un archivo
llamado literalmente así, usar `-- --check-install`.

El [diagnóstico](install_check.cpp) crea un documento temporal Unicode
con CRLF, abre una ventana sin interacción, captura su contenido en memoria,
inserta texto a través de Rust y guarda mediante el comando normal.
Compara los bytes y cierra la ventana. En macOS y Windows comprueba las
rutas de los módulos cargados en el proceso. Se exige que Core, Gui,
Widgets y el complemento de plataforma provengan de la copia del paquete.
El diagnóstico respeta la posibilidad de sustituir las bibliotecas dentro
de la instalación. El arranque normal no impone esas comprobaciones.

El lanzador solicita un informe al proceso del editor mediante
`VRS_INSTALL_REPORT=1` y un directorio temporal vacío. Solo con esa opción
y `--check-install` se crea `installation.json` en el directorio de trabajo.
El resultado JSON del lanzador incluye el SHA-256 del ejecutable, las
versiones de Qt de compilación y ejecución, las arquitecturas comunicadas
por Qt, el sistema y el complemento efectivo. El [ensayo de 7.6G](../parity/phase76g/diagnostic/README.md)
explica qué datos identifican Rosetta, Windows Server o la ABI MinGW.

En macOS y Windows el informe incluye también los hashes de Core, Gui,
Widgets y el complemento de plataforma. Para [ensayar el reemplazo de
Qt Core](../parity/phase76g/swap/README.md) se necesitan dos paquetes
internos de confianza de la misma aplicación. El segundo debe contener
la biblioteca de laboratorio marcada. El verificador ejecuta copias
temporales del original, la variante y el original de nuevo.

```sh
python3 scripts/check_qt_swap.py native target/install target/install-modified
```

En Linux se comprueban por separado las rutas de las bibliotecas del
sistema [durante la recuperación](../parity/phase76g/runtime/README.md).

| Código | Resultado del diagnóstico |
|---:|---|
| 0 | Lectura, edición, guardado y cierre correctos |
| 2 | Plataforma o ubicación de módulos inesperada |
| 3 | Error del directorio o del archivo temporal |
| 4 | Falló la apertura en VRS |
| 5 | Falló la creación del editor o la captura |
| 6 | No se pudo leer el archivo guardado o los bytes cambiaron |
| 7 | Se rechazó el cierre de la ventana |
| 8 | La aplicación salió antes de completar el ejercicio |
| 9 | No se pudo escribir el informe solicitado o ya existía el archivo |

Un error del cargador puede impedir incluso el inicio de Qt. El lanzador
exige una salida correcta en 30 segundos. Ver la [evidencia de Linux
y los límites de la prueba](../parity/phase76g/README.md#arranque-desde-otra-ubicación).

## Geometría de texto en 7.6G

Para probar el cambio de escala en dos pantallas del escritorio, ejecutar
[`geometry-test --monitors`](../parity/phase76g/ESCALA.md#ida-y-vuelta-entre-dos-monitores)
y seguir los dos avisos en la terminal. CTest usa escalas forzadas
con el complemento `offscreen`.

Cada vista conserva las filas visibles. Para texto plano, al cambiar la
revisión se verifica el contenido antes de volver a componer cada fila.
[LineLayout](line_layout.cpp) protege el cálculo de posiciones UTF-16,
la composición de líneas largas y el dibujo de los segmentos visibles.
En líneas que admiten cortes independientes, la vista mide las columnas
bajo demanda y completa el ancho en turnos del bucle de eventos. La barra
horizontal puede crecer mientras se mide el resto de la línea.
La fila mantiene su primer segmento y los límites y coordenadas de los
demás. Los glifos del resto se comparten en una caché por vista de hasta
65 536 unidades UTF-16 de claves. Si una entrada ya salió de la caché,
la vista la vuelve a componer al dibujarla o consultar su geometría.
En [filas con tabulaciones](../parity/phase76g/row-widths/TABLAS.md),
la clave incluye la distancia entre paradas para los fragmentos que la usan.
Un cambio de distancia invalida la reutilización de anchos.
El límite de claves no incluye el texto de la fila ni la memoria de Qt.
Ver [mediciones de memoria](../parity/phase76g/glyphs/README.md).
[La prueba de geometría](layout_test.cpp) usa un QTextLayout completo como
control. Ver [mediciones de edición y límites](../parity/phase76g/RENDIMIENTO.md).

## Medición en escritorio

El [laboratorio de rendimiento de Qt](../parity/phase76g/steady/README.md)
usa el destino opcional `steady-bench`. La medición incluye el primer
repintado tras escribir, la edición y paginación con el índice completo,
el consumo de CPU en reposo y el máximo observado de RSS.
El [modo opcional `--isolated`](../parity/phase76g/steady/isolated/README.md)
mide únicamente el proceso de Qt, sin depender de psutil.

## Pruebas de servicios de 7.6F

CTest incluye [búsqueda](search_test.cpp) e [importación](extensions_test.cpp).
Para añadir las [pruebas de ventana con rust-analyzer](language_test.cpp)
configurar CMake con `-DVRS_TEST_RUST_ANALYZER=ON` y repetir la compilación
y CTest. Las pruebas de Rust con el servidor se ejecutan por separado
con `cargo test --locked -p vrs-desktop -p vrs-qt-bridge real_server -- --ignored`.
Ver [evidencia y límites](../parity/phase76f/README.md).

## Pruebas de edición de 7.6C

El caso de CTest `editing-test` recorre los grupos con eventos de
teclado y ratón, comprueba cursor y desplazamiento, y verifica los archivos
finales completos. Incluye CRLF, emoji con ZWJ, una línea de 8192 caracteres,
cancelación al cerrar y un fallo de escritura provocado al sustituir un
destino de prueba por un directorio. El archivo original queda preservado.
Puede repetirse con los mismos complementos de plataforma que `window-test`.

## Verificación de 7.6B

[CTest](tests.cpp) usa el complemento offscreen. Crea seis ventanas en
secuencia y prueba ruta inexistente, ruta Unicode, directorio, archivo de
50 000 líneas con CRLF, dos tamaños, captura, desplazamiento y cierre
durante y después de la indexación. Al final compara todos los bytes con
el original. Al mostrar un documento nuevo, el puente prepara los primeros
ocho bloques. El temporizador solicita otros ocho por turno y por documento
visible. Las teclas locales dejan ese trabajo al temporizador. Saltar fuera
del tramo conocido puede ampliar el índice bajo demanda. Ver las
[mediciones de Inicio y Fin](../parity/phase76g/rows/keys/README.md).
La lectura inicial del archivo sigue siendo síncrona.
Cuando el temporizador descubre filas fuera del área visible se actualizan
el progreso y las barras. Se vuelve a pintar el editor si cambia el margen
o si aparecen filas visibles. Para medirlo durante la escritura en un equipo
real, usar [index-bench](../parity/phase76g/rows/paint/README.md#prueba-en-un-escritorio-real). Para
medir el tiempo desde la tecla hasta el final del dibujo en Qt, usar
[el modo latency](../parity/phase76g/rows/latency/README.md). En Linux se puede
[medir la CPU del hilo de Qt](../parity/phase76g/rows/thread/README.md). Las
[pruebas del puente](../crates/qt-bridge/src/lib.rs) cubren además UTF-8
inválido, texto combinado y emoji con ZWJ, líneas parciales y límites
del rango solicitado.

Se verificó en Linux x64 con Rust 1.101.0, GCC 14.2, CMake 3.31.6,
CXX 1.0.206 y Qt 6.8.2. Pasaron CTest, xcb sobre Xvfb y Wayland sin
DISPLAY con Weston anidado. En X11 se inspeccionó además el ejecutable
con texto latino, japonés y emoji, números monoespaciados y una ruta
inexistente. SHA-256 del ejecutable local
`ab25df585195847a4c919f78ebf2b3bc2f4d4fe4fbea86fbe9f14d423a131ff3`.

`readelf -d` y `ldd` confirmaron enlace dinámico con Qt6Widgets, Qt6Gui,
Qt6Core, GL, libstdc++, libgcc_s, libc y el cargador x86_64. Qt6DBus llega
de forma transitiva. Los complementos de plataforma se cargan en ejecución.
La compilación local usa el SDK y sus fuentes del sistema. La distribución
limpia, las licencias, los avisos y la sustitución de bibliotecas se
validarán antes de la transición de G.

Pasaron 95 pruebas del workspace con rust-analyzer, la prueba de laboratorio,
33 de Python, formato, Clippy, actionlint y el grafo de diez miembros.
Se verificó el workspace completo para el triple de Linux. La comprobación
cruzada local de macOS x64, arm64 y Windows MSVC excluye `vrs-qt-bridge`
por los compiladores y SDK nativos. Persiste el aviso futuro de
`block 0.1.6` en macOS. El [flujo de CI](../.github/workflows/ci.yml)
separa la compilación nativa con SDK de los trabajos de Rust. La prueba
offscreen no acredita accesibilidad ni una sesión de escritorio. Quedan
pendientes Wayland real, ambos escritorios de macOS y Windows 11.

## Recuperación en el escritorio

Para verificar que egui puede abrir los archivos guardados con Qt y
devolverlos al nuevo editor, seguir el [recorrido guiado](../parity/phase76g/guided/README.md)
de cada sistema. El lanzador comprueba las tres escrituras y los cierres
con perfiles de prueba separados.
