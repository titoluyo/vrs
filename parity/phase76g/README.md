# 7.6G · Validación del editor integrado

**Decisión provisional.** Se mantiene egui como interfaz predeterminada.
Los cinco destinos deben cumplir los [criterios de cambio](../../FASE76.md#paso-a-la-fase-8).
La evidencia de Linux permite ensayar la recuperación de archivos guardados.
Faltan pruebas en equipos independientes y siguen abiertos los seis casos de
paridad, la accesibilidad y la validación de rendimiento.

| Destino | Evidencia disponible para la versión integrada | Trabajo pendiente |
|---|---|---|
| Linux x64 X11 | [46 pasos en Xvfb y atajos](ATAJOS.md), 14 pruebas Qt con [contraste](CONTRASTE.md) y [escala forzada](ESCALA.md), [arrastre de archivos](ARRASTRE.md), [selección entre ventanas](SELECCION.md), [selección con Orca](LECTORES.md) y [recuperación con cierre normal](exit/x11-recovery.json) | Instalación en otro equipo, GPU, escalado del escritorio, IME y escucha de Orca en sesión física |
| Linux x64 Wayland | [46 pasos con Sway anidado](sway/README.md), 14 pruebas con Weston anidado, [selección entre procesos](SELECCION.md#wayland-anidado), [contraste](CONTRASTE.md) y [escalado del compositor](ESCALA.md#escalado-del-compositor), [arrastre de archivos](ARRASTRE.md), [selección con Orca](LECTORES.md), [recuperación sin DISPLAY](exit/wayland-recovery.json) y [Hyprland físico con entrada simulada](omarchy/README.md) | Recorrido guiado, el traslado manual entre pantallas, [confirmaciones consecutivas](composition/README.md) y Orca en sesión física |
| macOS Intel | Rust, CTest y [arranque reubicado con Cocoa en CI](macos/README.md#ejecución-nativa-en-actions), [menú](macos/README.md#menú-global) [selección en AppKit](LECTORES.md) y [entrada del sistema automatizada](sessions/README.md) con recuperación | Retina, menú con teclado, IME, VoiceOver, firma y rendimiento |
| macOS Apple Silicon | Rust, CTest y [arranque reubicado nativo sin Rosetta](macos/README.md#ejecución-nativa-en-actions), [menú](macos/README.md#menú-global) [selección en AppKit](LECTORES.md) y [entrada del sistema automatizada](sessions/README.md) con recuperación | Retina, menú con teclado, IME, VoiceOver, firma, rendimiento y prueba con dos pantallas |
| Windows 11 x64 | [MSVC con instalación y arranque en CI](windows/README.md), [selección por UI Automation](LECTORES.md), [compilación cruzada con Qt y CXX usando MinGW](mingw/README.md) [ejecución bajo Wine](wine/README.md) y [entrada del sistema automatizada](sessions/README.md) con recuperación en Windows Server 2025 x64 y Windows 11 ARM64 bajo emulación | Comprobar Windows 11 x64 nativo sin SDK. DPI por monitor, AltGr, IME, Narrador y rendimiento |

El [control de P03](switch/README.md) cotejó en Xvfb y Sway la vuelta
al documento anterior, la cancelación y la edición en los tres editores.
En macOS 15 Intel y Apple Silicon pasaron los 23 pasos de P03–P05 en
Qt y egui. En [Windows 11 ARM64 con x64 emulado](switch/README.md#resultado-con-ambos-editores-en-windows-11)
pasaron 31 pasos por editor, incluidas las dos variantes de Ctrl+Tab.
En ese escritorio, Escape con Ctrl mantenido activa la segunda fila.
Para conservar el documento se volvió a la primera fila con ↑.
El [control de P04](quick/README.md) comprobó las consultas y el retorno
del foco en Xvfb y Sway con los tres editores y en Windows 11 ARM64 con
Qt y egui x64 emulados. También pasó en Apple Silicon y, al repetir con
la comprobación del triple clic, en Intel. La acción de egui difiere.
El [control de P05](groups/README.md) añadió siete posiciones y comprobaciones
de guardado en ambos editores en los cinco destinos, con Xvfb, Sway anidado,
ambas arquitecturas de macOS y Windows 11 ARM64 con x64 emulado.
El control adicional de alternancia y posición visible solo se ejecutó
en Linux. Sigue abierta la [diferencia de RSS en Mac](save-trial/memory/README.md)
y se mantiene la [precaución sobre Cortar en egui](release-order/README.md).

El [ensayo de rendimiento de Qt](steady/README.md) incluye comandos para
cada destino. Se puede enviar el JSON sin el proyecto ni capturas personales.
El lanzador verifica 36 procesos por perfil gráfico y distingue la
primera edición de las mediciones posteriores a la indexación.

En el [ensayo de paginación](steady/pages/README.md) se cotejan
latencia y máximo residente al volver a una página de texto Unicode.
La [medición del proceso](steady/isolated/README.md) distingue este
control de las pruebas del árbol completo.

La [prueba de anchos](columns/README.md) registra la corrección de
Windows, los cambios por captura en Linux y el retorno a egui en Debian
sin SDK. Para comprobar la geometría con escalas del escritorio, usar
[dos monitores](ESCALA.md#ida-y-vuelta-entre-dos-monitores) después de
compilar las pruebas de Qt. Se necesitan escritorios reales para cerrar G.

La [matriz de `eb12733`](https://github.com/titoluyo/vrs/actions/runs/52929338413)
pasó los diez trabajos después de [separar las flechas de las pestañas](middle-close/CLIP.md#verificación-del-cambio-de-geometría)
en macOS. En Linux se verificaron el [selector de sangría](indent-width/README.md)
con los ocho anchos, la voz sintetizada de Orca y cuatro recorridos de
recuperación en Debian sin SDK. La comprobación física con lectores y
la validación de rendimiento siguen pendientes.

La [primera matriz pública](https://github.com/titoluyo/vrs/actions/runs/52894832335)
de `39a12d8` pasó los diez trabajos. En Linux x64, Windows MSVC x64 y
macOS Intel y Apple Silicon se probaron Rust, rust-analyzer, Qt y la
instalación. En Windows y ambos Mac también pasó el arranque reubicado.
Los trabajos sumaron 43 minutos redondeados de cómputo estándar gratuito.
La primera matriz usó Windows Server. La [prueba de Windows 11](sessions/README.md#resultado-de-windows-11) se ejecutó después.

Las [pruebas nativas de distribución](diagnostic/packages.md)
verificaron los dos tar.gz en cada arquitectura de macOS y ambos ZIP
en Windows MSVC, incluida la repetición tras corregir la compatibilidad
con Python 3.15. En el [ensayo de Arch](arch/README.md#revisión-pública-de-76g)
coincidieron los 124 archivos instalados y se comprobaron 52 guardados
con dos versiones de egui en Xvfb y Weston anidado.

El [recorrido ampliado](guided/README.md#recorrido-ampliado) permite
comprobar los 13 guardados de palabras, pestañas, ratón y recuperación
en una sola sesión. Pasaron los dos perfiles en Debian 13 sin SDK con
entrada automatizada. La [prueba combinada de paquetes](paired-keys/README.md) verifica
atajos y recuperación con la misma copia de Qt y un informe por destino.

Los [botones del título](panel-buttons/README.md) indican las barras
visibles y permiten recuperarlas cuando se maximiza el panel inferior.
El [menú compacto](header/README.md#foco-al-redimensionar) conserva el foco
al cambiar de tamaño. En P01 a 820 puntos se alineó el buscador de X11.
La [división a 640 puntos](ESCALA.md#dos-grupos-a-640-puntos) permite abrir
la búsqueda y guardar desde el otro grupo en Weston al 200 %.
El [relevo de 7.6G](../../RELEVO.md) describe la prueba de 15 grupos y los
pendientes de validación en equipos reales.

La [barra principal](primary/README.md) puede cambiar de lado. Ctrl+0
enfoca la vista lateral actual y la acción de cierre solo aparece
en la paleta si la barra está visible.
Al cambiar de lado con [Orca](command-reader/README.md), el lector
anuncia el comando seleccionado y deja de indicar foco en la fila oculta.

La [prueba del engranaje bajo el puntero](palette-hover/README.md)
comprueba el comando asignado, el retorno al documento y la diferencia
visual de la paleta al filtrar sin mover el ratón.

La [barra lateral secundaria](secondary/README.md) se alterna con
Ctrl+Alt+B o con la paleta. El recorrido incluye dos cambios de visibilidad
por cada vía y comprueba el texto seleccionado después de cada uno.

En la [barra de actividad](activity/README.md) se comprobaron el Explorador,
la Búsqueda y las Extensiones con ratón y teclado. Al ocultar la barra
lateral se desmarcan los botones y se vuelve al grupo activo.
El [recorrido con Ctrl+Mayús+E](explorer-focus/README.md) prueba el cambio
de foco entre el grupo activo y el árbol manteniendo la barra a la vista.

La [comprobación de salida](quit/README.md) compara Ctrl+Q tras guardar
en VRS Qt y en VS Code. Cubre también el caso de cancelar el cierre del
segundo documento después de descartar provisionalmente el primero.

Las [pestañas de archivos homónimos](tab-labels/README.md) muestran la
carpeta mientras coincidan los nombres dentro del mismo grupo. Se verificó
el nombre accesible de las pestañas, los botones de cierre y el editor.

La [apertura junto a la pestaña activa](tab-order/README.md) contrasta
el orden de las vistas previas y permanentes con el historial de Ctrl+Tab.
Incluye seis recorridos de referencia y las dos interfaces de VRS.

El [recorrido por teclado](tab-keys/README.md) distingue el orden
visible del historial del grupo, incluso con el mismo archivo en dos
grupos. Incluye los saltos circulares y las secuencias con Ctrl+K.

La [prueba de pestañas desde una instalación reubicada](tab-mac/README.md)
verifica el archivo guardado en dos ventanas consecutivas. En Mac usa los
atajos con corchetes. Los dos perfiles de Linux usan las teclas de página.

La [prueba del puntero sobre las pestañas](tab-hover/README.md) compara
la × y el punto de cambios pendientes en 16 pasos. Incluye el cierre de
una pestaña inactiva y el regreso a otra para deshacer sin guardar.

La [identidad del botón de cierre](close-identity/README.md) se mantiene
al quitar la pestaña de la izquierda. La prueba con Orca conserva dos
referencias de AT-SPI mientras cambia el nombre visible del botón.

La [confirmación de guardado](save-target/README.md) distingue archivos
homónimos en la pregunta y en el anuncio de Orca. Se comprobó el texto
en memoria y en disco después de cancelar el cierre.

El [ensayo con rust-analyzer](CARGA-LSP.md) cubre proyectos anidados,
avisos de carga, completado de nombres y conservación
de las ediciones pendientes al detener el servidor.

Se añadió una [prueba de guardado desde dos ventanas](conflicts/README.md)
con recuperación del documento y mediciones del coste en Unicode.
El [aviso de conflicto](conflicts/LECTOR.md) se comprueba también con
Orca tras pulsar Ctrl+S y al confirmar el cierre de una pestaña.
El [ensayo de conflicto entre Qt y egui](guided/CONFLICTO.md) verifica
la conservación de la edición pendiente al recuperar el archivo original.
El [ensayo de portapapeles](guided/PORTAPAPELES.md) comprueba la vuelta
desde Extensiones, el corte de un emoji compuesto y la recuperación
en disco con dos versiones de egui.
Al [guardar simultáneamente](concurrency/README.md), 48 pares de procesos
de VRS en Linux y Wine conservaron ambas ediciones, una en disco y la otra
disponible para su recuperación.

La [prueba entre pestañas](conflicts/README.md#ruta-reservada-tras-el-borrado-externo)
comprueba que el borrado externo conserva la identidad del documento y
permite guardar una segunda edición en otra ruta.

En Linux se comprobó la [instalación en Debian 13.8 sin SDK](debian13/README.md)
con sistemas de archivos nuevos en Docker. Faltan instalaciones en otros
equipos y las pruebas de ventanas simultáneas, arrastre, pérdida y
recuperación de foco y contraste en los escritorios reales.
Las pruebas anteriores de [Orca](../phase76e/README.md) verificaron
eventos y árboles accesibles en Xvfb. Se repitieron con la [consulta de
atajos](ATAJOS.md#accesibilidad-y-validación). Tras [corregir las etiquetas](headers/README.md)
desapareció el aviso de interfaz inválida. El de suscripción Window:Destroy
también se reproduce en una ventana de Qt independiente.
La [comparación de xcb y Wayland](orca/README.md) extiende la comprobación
de coordenadas al bus AT-SPI desde otro proceso y conserva las trazas de
foco y teclado de tres ensayos por perfil.
La [prueba de Orca en Sway sin X11](orca/sway/README.md) separa los
cambios de foco de los mensajes que el sintetizador llega a completar.
La [prueba de pestañas](orca/tabs/README.md) verifica el foco al dividir
y la activación por AT-SPI con dos grupos y tres pestañas.
La [prueba de arranque](blank-start/README.md) distingue una carpeta sin
documentos abiertos de una pestaña creada explícitamente con Ctrl+N.
El [cierre con Ctrl+W](tab-exit/README.md) comprueba el aviso de retirada
y que la referencia antigua deje de responder a la acción de selección.
El [foco de lectura](tab-focus/README.md) cubre los anuncios de selección
mientras se crea y cierra un documento y el regreso al texto original.
El [cierre con el botón central](middle-close/README.md) comprueba el
orden de Ctrl+Tab tras cerrar una pestaña de fondo y luego la activa.
El [cierre de grupos](orca/close/README.md) comprueba las peticiones
tardías de edición y el cursor que conserva la vista abierta.

El [ensayo de entrada con IBus](IME.md) compara la composición sobre
una selección con VS Code 1.151.1. En el perfil Wayland solo el editor
es un cliente nativo del compositor anidado. El [recorrido guiado
con IME](guided/IME.md) verifica la recuperación en egui tras confirmar
un carácter en Qt y registra las observaciones sobre la vista.

La [prueba de AltGr](altgr/README.md) compara Qt, egui y Code con el mapa
español en Xvfb y Sway. Incluye una comprobación separada de las dos
interfaces de VRS en Wine con MinGW.

El [acceso rápido en P04](quick-files/README.md) compara seis aperturas
por abreviatura, ruta o nombre exacto y el texto copiado de cada archivo.
Las [cinco consultas adicionales](path-rows/README.md) combinan carpeta
y nombre sin separador y verifican la navegación hasta la tercera opción.
El [historial de Ctrl+P](quick-cycle/README.md) comprueba el orden y la
apertura al soltar Control en un proyecto con más de cien archivos.
La [prueba de quitar rutas](history-action/README.md) comprueba que la
lista puede quedar vacía sin descartar el texto pendiente de guardar.
La [activación con AT-SPI](history-reader/README.md) identifica la ruta
que se quitó y comprueba las frases preparadas por Orca.
La [comprobación de referencias caducadas](tab-reader/README.md) cubre
también la apertura de ambas pestañas y el acceso tardío al editor oculto.
El [cierre de divisiones con Orca](tab-reader/GRUPOS.md) verifica
el foco y los cambios compartidos entre las vistas al volver al primer grupo.
La [prueba de Ctrl+Tab con Orca](cycle-reader/README.md) mide por separado
la vida de las filas al recorrer los editores del grupo sin soltar Control.
La [prueba de los botones de Ctrl+Tab](recent-close/README.md) comprueba
que una acción pendiente de un lector no cierre una vista distinta.
La [consulta de atajos desde la paleta](palette/README.md) verifica que el
engranaje permite inspeccionar el comando sin ejecutarlo y volver al editor.
La [prueba de la paleta](palette-order/README.md) abre un comando por
iniciales, lo repite y comprueba la confirmación para borrar el historial.
La [captura en la tabla de atajos](record/README.md) comprueba que pulsar
Ctrl+W durante una consulta mantiene abierto el documento. Se verificó el
botón de captura y el retorno a dos vistas con AT-SPI.
La [prueba de edición por palabra](words/README.md) compara lo que se
copia al ampliar una selección en ambas direcciones y los bytes que se
guardan después de cada borrado y al deshacer los dos recorridos.

La [selección con el ratón](mouse-words/README.md)
compara doble y triple clic y arrastre en ambas direcciones. Comprueba
el contenido copiado y distingue la selección de línea de la copia
automática de la fila sin selección.

La [prueba de orden y borrado de atajos](priority/README.md) comprueba
el foco al cambiar de consulta y distingue los catálogos de comandos.
La [apertura en una posición](locations/README.md) verifica línea y
columna al abrir un archivo, volver a una pestaña o abrir a la derecha.
La [apertura lateral](quick-side/README.md) comprueba qué archivo queda
activo en cada grupo después de abrir con Ctrl+Intro, usar el botón de
la fila y cerrar una pestaña. La [prueba con Orca](quick-reader/README.md)
compara la selección y los anuncios del selector antes y después de
distinguir dos archivos del mismo nombre por su carpeta. El
[ensayo de síntesis](quick-reader/VOZ.md) comprueba el audio de los
cinco anuncios del selector en una salida de ALSA aislada.
El [inventario de Ctrl+P](quick-pending/README.md) verifica las consultas
de Orca al pasar de recientes a una búsqueda pendiente y comprueba el
nombre del editor al cambiar entre archivos homónimos.

La [sangría por documento](spaces/README.md) añade detección y ajuste
de espacios y tabuladores. La [prueba inicial](indent/README.md) cubre selección, guardado,
deshacer y rehacer. Incluye el coste del historial en documentos de 10 MiB.

El [recorrido de cortar y pegar](paste/README.md) compara 27 observaciones
de bytes y portapapeles, con cambios externos y deshacer en Xvfb y Sway.
La [prueba de pérdida de foco](paste/README.md#transferencias-interrumpidas)
comprueba que una respuesta tardía no modifique el documento al pasar a
otro control o desactivar la ventana.

El [desplazamiento en grupos de P05](scroll/README.md)
conserva la fracción de fila visible al cambiar de pestaña y cancelar
Ctrl+G. Tras el salto a la línea 150 la diferencia del editor bajó
de 13,690 a 10,215 % en Xvfb y de 14,856 a 11,456 % en Sway anidado.
La [alineación de los números de línea](scroll/README.md#alineación-de-los-números-de-línea)
compara las unidades antes y después de pasar a dos cifras y conserva
el borde izquierdo al saltar a la línea 150.
Al [dividir con el cursor fuera de pantalla](scroll/track/README.md#dividir-con-la-selección-fuera-de-pantalla)
los dos grupos conservan la línea 108 en el punto de lectura de la prueba.

El [recorrido de posición y selección](status/README.md) verifica las
columnas, el tamaño de la selección y el retorno del foco al abrir el
salto desde la barra de estado. Incluye el coste del índice en 10 MiB.

La [prueba del método de entrada de Sway](textv3/README.md) comprueba
el texto alrededor del cursor y ambas orientaciones de una selección larga.
También se verificaron las [consultas absolutas](units/README.md) y
los [avisos de inserción y borrado](edits/README.md) con dos vistas.
La [consulta de línea](reader-lines/README.md) compara 1536 lecturas
directas de la interfaz de accesibilidad con el mismo conjunto de
archivos en ambas versiones. La [comparación de líneas vecinas](reader-lines/adjacent.md)
añade las consultas anterior y siguiente y verifica los dos extremos
de la última línea vacía. La [lectura por párrafos](reader-lines/paragraphs.md)
mide esas tres operaciones y comprueba las consultas relativas al cursor
con Qt 6.8.2 y 6.10.3.

El [ensayo de composición al final de una línea](ime-scroll/README.md)
verifica el cursor provisional a cuatro escalas y la restauración del
desplazamiento al cancelar. Incluye las trazas de Wayland y el ensayo de
geometría en Wine con dos resoluciones.
Al [componer tras desplazar la selección](ime-scroll/VERTICAL.md), la
vista recupera la fila de escritura y comunica al compositor un cursor
visible. La cancelación restaura la posición de lectura.

En P01, el [arrastre de los separadores](columns/README.md) seguido de
una reducción a 820 píxeles conserva el ancho de la barra secundaria
y la selección. Se midieron los extremos del editor en siete estados.

En P06, [maximizar y restaurar los atajos](shortcut-size/README.md) conserva
la consulta y el foco. La diferencia visual de la tabla completa bajó
de 22,36 % a 17,52 % en ambos perfiles virtuales de Linux.

## Integración continua

Actions de `a0fadc5`
ejecutó la matriz completa. Los resultados corresponden a los runners de
GitHub con Qt 6.8.2 y CTest sin pantalla.

| Runner | Rust | Qt Widgets |
|---|---|---|
| ubuntu-latest | Pasó | Pasaron CTest, instalación y comprobación de estructura |
| windows-latest | Pasó | MSVC compiló y pasó CTest. Falló `cmake --install` antes de validar la copia reubicada |
| macos-15-intel | Falló `cargo test --locked --workspace` | Compiló y falló CTest |
| macos-15 | Falló `cargo test --locked --workspace` | Compiló y falló CTest |

En Linux se reprodujeron fallos de tres aserciones de búsqueda y arrastre
al entregar a las pruebas nombres con acentos descompuestos. Las etiquetas
se comprueban ahora con formas Unicode equivalentes. Se conserva la ruta
nativa al abrir y guardar. Se comprueba la selección de dos archivos
homónimos en carpetas distintas en todos los sistemas y la colisión de
etiquetas con bytes no válidos en UTF-8 en Linux. APFS exige UTF-8 válido.

Actions de 4a58558
volvió a completar las pruebas de Linux. Pasaron ambos trabajos de Windows
y el [arranque reubicado con MSVC](windows/README.md). El trabajo de Rust
en Apple Silicon pasó con la integración de rust-analyzer. En Intel pasó
la suite ordinaria y falló la aserción de selección tras F12 de
`lsp::tests::real_server`. La anotación indica la línea de la aserción.
La descarga del registro devolvió Forbidden. En Linux la misma prueba
pasó cinco veces seguidas. Para identificar una posible repetición se
añadió a las anotaciones el texto seleccionado y el estado del editor
de la prueba sintética. Se sigue exigiendo la selección exacta de
`saludo` en la segunda línea y se mantienen los tiempos de espera.
El [cálculo local](../../scripts/ci_usage.py) de los diez trabajos
de esa ejecución da 1,134 USD brutos antes de descuentos.

### Intro en los resultados de la carpeta

En Apple Silicon
y macOS Intel
la lista de Qt encontró `ñ.txt` en forma descompuesta y la fila correcta se
seleccionó con Fin. Tras Intro, el título no contenía el nombre esperado.
En Linux se reprodujo la falta de activación bloqueando las señales de
la lista. Qt podía entregar la tecla sin emitir `itemActivated`.

El [panel](../../qt/search.cpp) procesa Intro y el Intro del teclado
numérico sobre la fila seleccionada. Conserva la activación nativa
y por ratón. La [prueba](../../qt/search_test.cpp) verifica también la
vuelta a `a.txt` sin señales de la lista. Se mantiene la selección
de `café` tras el emoji y la validación de revisión y ruta en Rust.

Se repitió la [prueba para Omarchy](../../packaging/arch/README.md#abrir-una-coincidencia-con-intro-en-hyprland)
en Xvfb y Sway anidado, eligiendo por nombre. Intro abrió `ñ.txt` y el
Intro numérico abrió `a.txt`. Ctrl+C entregó `café` en los cuatro casos
y los archivos conservaron sus bytes. El orden de los resultados puede
variar, por lo que Fin no siempre apunta a `ñ.txt`.

Pasaron formato, Clippy, arquitectura, actionlint, 233 pruebas del
workspace con rust-analyzer, una del laboratorio, 301 de Python y las
16 de CTest en Linux. Búsqueda, edición, ventana, entrada y navegación
pasaron en Xvfb, Weston anidado y Wine con FreeType y avisos de winebth
y winemenubuilder. MinGW compiló el paquete y se verificó la instalación.
Persistió el aviso de compatibilidad futura de `block 0.1.6` en los
chequeos cruzados para macOS. Se contrastaron los 46 pasos de Xvfb y Sway
con tres referencias por perfil. Los CSV por ventana y región coinciden
con los de [la barra secundaria](secondary/README.md).

### Inspección del paquete instalado

En dacaa96
pasaron todos los trabajos de Rust, incluidos los dos con F12 en macOS.
Queda por explicar el fallo intermitente de Intel. Los cuatro destinos
pasaron CTest con la corrección de Intro. Linux y Windows completaron
la verificación. En Apple Silicon
e Intel
pasó la instalación y falló `check_install.py` antes de lanzar la copia.

La [CI](../../.github/workflows/ci.yml) anota las excepciones del
verificador y del lanzador. Si falla alguno en macOS, muestra las rutas de
búsqueda y dependencias ajenas al sistema declaradas por el editor, Cocoa
y los frameworks Qt para la arquitectura nativa. Se mantiene el fallo
original. En Linux se ensayó el filtro con `llvm-otool` sobre las seis
imágenes de la [sonda](macos/README.md) y pasaron los casos negativos
de arquitectura, dependencia ausente y referencia al SDK.

### Matriz completa de 0159f7b

Los diez trabajos de Actions
terminaron correctamente. Los cuatro runners pasaron Rust con rust-analyzer,
CTest y la inspección del paquete instalado. En Intel la prueba de F12
pasó tres veces consecutivas desde el fallo de `4a58558`. La causa de ese
fallo sigue sin determinarse. Pasó el arranque reubicado con MSVC y en
[ambos Mac](macos/README.md#ejecución-nativa-en-actions). Linux probó el
arranque sin pantalla por CTest y la estructura de la instalación en CI.
La copia reubicada de Linux pasó en Debian local con Qt 6.8.2 y offscreen.

En Linux local también pasaron formato, Clippy, arquitectura, actionlint,
233 pruebas del workspace con rust-analyzer, una del laboratorio, 303 de
Python y 16 de CTest. Persiste el aviso de compatibilidad futura de
`block 0.1.6` en la comprobación cruzada de Rust para macOS.

### Seguimiento de Actions

En `47687f5`, `531e080` y `ca45c44` pasaron Rust y Qt en los cuatro runners, incluido
el arranque reubicado en macOS Intel, Apple Silicon y Windows con MSVC.
También se probó [la recuperación en Linux](command-reader/README.md#recuperación-después-de-la-corrección-de-foco)
con egui de la revisión actual y una anterior. Faltan las pruebas de
escritorio físico en los cinco destinos.

| Revisión | Resultado | Cómputo bruto estimado en USD |
|---|---|---:|
| 4a58558 | Intro en ambos Mac y F12 en Intel fallaron | 1,134 |
| dacaa96 | Falló la inspección del paquete de macOS | 1,052 |
| 83b9294 | Se identificó la ruta ausente en ambos Mac | 0,928 |
| 0159f7b | Pasaron los diez trabajos | 1,046 |
| 47687f5 | Barra principal, diez trabajos correctos | 0,876 |
| 531e080 | Foco y anuncios de paleta, diez trabajos correctos | 0,804 |
| ca45c44 | Engranaje bajo el puntero, diez trabajos correctos | 0,990 |
| e6f84f7 | Lanzador de Arch, ocho trabajos correctos | 0,298 |

En `e6f84f7` se comprobó la matriz habitual de Linux, Windows y macOS
Apple Silicon. Las pruebas de Rust y CTest pasaron en los tres destinos.
El arranque del paquete reubicado pasó en Windows y macOS. Esta entrega
cambia los scripts de validación y conserva los binarios de producto
sin cambios de código desde la última matriz completa. El [ensayo del
lanzador de Arch](paired-keys/README.md#prueba-del-lanzador-de-arch)
se ejecutó por separado en Linux con dos escritorios virtuales.

El [cálculo](../../scripts/ci_usage.py) incluye los trabajos de resumen
ya terminados y suma 7,128 USD antes de descuentos. Excluye el
almacenamiento y el consumo de otras ejecuciones de la cuenta.

## Rendimiento en Linux x64

La [comparación de los tres editores](RENDIMIENTO.md) cubre 216 arranques
en Xvfb y cuantifica el efecto de reutilizar la geometría de filas y
segmentos. Una segunda prueba mide el efecto de componer las columnas
progresivamente. Mejora la latencia con fragmentos distintos y prolonga
el trabajo de medición tras el arranque.
La medición es posterior a los paquetes del primer ensayo de recuperación.

La [medición de memoria con líneas largas](glyphs/README.md) compara el
pico durante la edición y la evolución de la memoria al dejar el editor
abierto 35 segundos con fragmentos de texto distintos.

El [ensayo de lectura de filas](rows/README.md) compara el coste de
obtener el texto con y sin posiciones de cursor. Repite la edición con
ambas versiones de Qt en X11 y Wayland sobre archivos de 10 MiB.
La [búsqueda de saltos](rows/scan/README.md) aprovecha el resumen de cada
bloque y compara el efecto en Rust y en la entrega de teclas de Qt.
El [seguimiento del p95 de insertar y pulsar Fin](rows/keys/README.md)
distingue el temporizador de indexación de la navegación por fila.
La [medición del índice completo](rows/paint/README.md) abarca el coste
de repintar al descubrir filas que quedan fuera del área visible.
La [comparación visual](rows/paint/README.md#regresión-visual-del-repintado)
conserva los resultados por paso y región de X11 y Wayland.
La [medición con carga fija](rows/latency/README.md) registra el p50 y
el p95 de tecla a pintura durante la indexación y después de completarla.
La [comparación del fondo opaco](rows/thread/README.md) distingue el
tiempo de CPU del hilo de Qt y el tiempo transcurrido por tecla.

La [actualización de una sola fila](single-row/README.md)
limita las copias entre Rust y Qt al editar texto sin resaltado. Compara
dos versiones con archivos Unicode de 10 MiB y comprueba la edición y
el deshacer en dos vistas del mismo documento.

La [reutilización de anchos](row-widths/README.md)
conserva el alcance de la barra al editar el inicio de una línea larga
ya medida. Se contrastan la posición del cursor, la selección y el tiempo
de saltar al final tras insertar texto o deshacer.

El [desplazamiento horizontal](hscroll/README.md)
conserva la posición mientras Qt mide una línea larga. Al dividir el
editor o sustituir la línea, la barra desaparece si cabe el texto.
El ensayo contrasta el archivo guardado con su reapertura en X11 y Wayland.

El [ensayo de anchos con emoji](widths/README.md) comprueba el avance
horizontal, la posición del cursor y los píxeles de selección. Registra
la CPU al abrir sin editar y el coste de desplazar líneas Unicode largas.

En [Wayland con Sway anidado](RENDIMIENTO.md#medición-en-wayland-anidado)
se repitieron las 24 condiciones con los tres editores y tres rondas.
La [tabla por condición](TABLA-WAYLAND.md) muestra los intervalos del
control y las diferencias de latencia en el desplazamiento.

La [conversión de sangría de P06](convert/README.md) contrasta con VS Code
los bytes guardados y la selección al convertir espacios y tabuladores,
deshacer y rehacer desde la paleta.

La [continuación de sangría con Intro](enter/README.md) compara nueve
casos de texto plano, la posición de escritura y dos pasos de deshacer
en X11 y Wayland.

La [inserción de líneas con Ctrl+Intro y Ctrl+Mayús+Intro](insert-line/README.md)
comprueba el extremo activo de la selección, la sangría, el cursor y la
recuperación del texto al deshacer. La [prueba de la paleta y la tabla de
atajos](line-commands/README.md) compara la ejecución y la consulta de
las dos asignaciones. El [guardado rápido](save-burst/README.md) comprueba
que el primer Ctrl+S tras confirmar la edición desde F1 llega al disco,
incluso cuando egui recibe ambas pulsaciones en el mismo fotograma.

El [corte con Mayús+Supr](shift-delete/README.md) compara el archivo,
el portapapeles y la restauración al deshacer en seis casos de P06.

## Paquetes y licencias

El [ensayo de empaquetado en macOS](macos/README.md#paquetes-internos-de-macos)
utiliza en Linux un ejecutable universal de prueba y sondas de recuperación
por arquitectura. Se revisa el grafo Mach-O tras extraer cada par.

El [ensayo de ZIP de Windows](windows-zip/README.md) comprueba ambos
manifiestos y los archivos guardados entre Qt y egui en Wine. Incluye
instrucciones para construir y verificar el par de MSVC en Windows 11.

El [ensayo del paquete de Arch](arch/README.md) compara dos compilaciones
en rutas distintas y la recuperación en Xvfb y Weston anidado. La
[guía de Omarchy](../../packaging/arch/README.md) permite repetir la prueba
en Hyprland.

Se probaron las fuentes del editor de `afebdef` con las reglas de instalación
de esta entrega. Debian 13 x64, Rust 1.101.0, CMake 3.31.6, GCC 14.2,
Qt 6.8.2 dinámico y CXX 1.0.206. Se usó egui release con características
predeterminadas. La sonda opcional native-probe de F no forma parte del
ejecutable de recuperación.

| Paquete interno | Tamaño comprimido | Dependencias externas del grafo normal de Cargo |
|---|---:|---:|
| vrs-qt | 2 593 860 bytes | 58 |
| vrs-desktop | 6 940 045 bytes | 260 |

[Inventario con SHA-256](packages.json). Dos empaquetados de los mismos
binarios, documentación, avisos y revisión produjeron archivos idénticos.
Esto comprueba el empaquetador. Las [dos compilaciones limpias](rebuild/README.md)
de `2ba6c65` en rutas distintas del mismo equipo también produjeron paquetes
idénticos y cuatro recuperaciones completas en Debian 13.8 sin SDK. La
reproducibilidad entre equipos sigue pendiente. Los archivos comprimidos se conservan
localmente fuera de Git para ensayos internos. Conservar también el paquete
de recuperación verificado en el canal de distribución antes de pasar a H.

Los ejecutables de Linux carecen de RPATH y RUNPATH. El paquete Qt utiliza
las bibliotecas instaladas por Debian. Se observaron Core, Gui, Widgets,
DBus, XcbQpa y el complemento xcb en X11. En Wayland se observaron
WaylandClient y qwayland-generic. Versiones de Debian para qtbase
`6.8.2+dfsg-9+deb13u2` y qtwayland `6.8.2-4`. En este sistema el complemento
de Wayland se extrajo de qt6-wayland en un directorio de ejecución aparte.

En el [ensayo de sustitución dinámica](runtime/README.md) el mismo
ejecutable completó la recuperación con Qt 6.8.2 y 6.10.3 en X11 y
Wayland anidado. Los informes identifican las bibliotecas cargadas.

En el [ensayo de sustitución de Qt Core](swap/README.md) se recompiló
la biblioteca con una marca identificable por el editor. Se verificó la
carga y la recuperación de archivos bajo Wine con los binarios de MinGW.
Queda pendiente la comprobación con MSVC y ambas arquitecturas de macOS.

Los [avisos e instrucciones](../../qt/DISTRIBUCION.md) acompañan a
cada paquete. Se incluyeron los textos GPLv3, LGPLv3 y los avisos de
Debian en el de Qt. El [inventario de recuperación](../../packaging/recovery/README.md)
identifica 15 avisos recuperados de la revisión de origen publicada por Cargo.
La comprobación de archivos de licencia no sustituye una revisión de las
obligaciones de distribución. Quedan por revisar atribuciones, fuentes y
bibliotecas incluidas por el compilador, reemplazo de Qt en los demás destinos, fuentes
correspondientes de las bibliotecas distribuidas, versión mantenida de Qt,
licencia de VRS y condiciones de firma e instalación en cada plataforma.
No se publicaron binarios. La [revisión multiplataforma](notices/README.md)
corrigió el tratamiento de licencias que contienen rutas y de archivos
fuente llamados copying.rs. Incluye las comprobaciones del paquete actualizado.

## Arranque desde otra ubicación

Se ejecutó el [diagnóstico del binario instalado](../../qt/README.md#verificar-una-instalación)
en Debian 13 x64 con Qt 6.8.2. El [registro](relocation.json) incluye
el SHA-256 de la aplicación, tres repeticiones por plataforma y la salida
del diagnóstico. Se usó una copia nueva en una ruta con espacio, acento
y caracteres japoneses en cada intento. Se excluyeron del proceso hijo
las rutas del SDK, las variables de búsqueda de bibliotecas y el perfil
habitual. Se conservaron las bibliotecas del sistema.

- Offscreen y xcb en Xvfb usaron los complementos de Debian instalados.
  En offscreen aparecieron los avisos de propagateSizeHints.
- El cliente Wayland usó Weston 14 anidado sin DISPLAY ni XAUTHORITY en
  el editor. En este anfitrión se copiaron los directorios `platforms`,
  `wayland-shell-integration` y `wayland-decoration-client` de qt6-wayland
  6.8.2-4 junto al ejecutable de prueba. En el primer intento sin el último
  directorio Qt avisó de que faltaban decoraciones. Los tres ensayos
  finales se hicieron con el complemento presente. Es una instalación
  interna temporal y los binarios de Qt quedan fuera de Git.
- Los nueve arranques verificaron la edición, el guardado y el cierre.
  Al forzar el complemento minimal en Linux, el control devolvió 2.
  Se probaron además rutas externas, enlaces relativos internos,
  tiempos de espera y terminaciones con error en el lanzador.

En Linux la CI ejecuta el diagnóstico offscreen con el SDK antes de instalar
e inspecciona la estructura de la instalación. En macOS y Windows se añadió
la ejecución de la copia después de instalar en el mismo trabajo existente.
La copia reubicada arrancó con [MSVC](windows/README.md). Una prueba reubicada
en la máquina de compilación todavía requiere contrastarse con un equipo
limpio sin SDK. Tampoco acredita firma, permisos de instalación, foco,
lectores de pantalla ni recuperación de archivos en esos otros destinos.

En esta revisión pasaron 15 pruebas CTest en Linux, las 14 pruebas de
ventana en xcb y Weston y el diagnóstico en los tres modos descritos.
También pasaron 118 pruebas del workspace con rust-analyzer, una de Rust
del laboratorio, 83 de Python, formato, Clippy, actionlint y la verificación
del grafo. Las comprobaciones cruzadas sin el puente CXX para macOS y Windows
siguen sin cubrir sus API nativas de carga. Persiste la advertencia de
compatibilidad futura de block 0.1.6 en macOS.

El [diagnóstico ampliado](diagnostic/README.md) contrasta los datos del
lanzador con los del proceso Qt en la copia reubicada. Se repitieron los
tres perfiles de Linux y el ensayo de Windows GNU bajo Wine.

## Recorrido de recuperación

1. Extraer ambos paquetes de confianza en un destino vacío y verificar
   cada archivo contra su manifiesto. Abrir en Qt una ruta con espacio,
   acento y caracteres japoneses. El archivo contiene 200 pares de líneas
   con CRLF, emoji con ZWJ y acento combinado.
2. Seleccionar el primer grafema con Mayús+Derecha, sustituirlo por
   `x` y guardar. Reabrir en egui con otro HOME. Insertar `r` al
   principio y guardar. Reabrir con una tercera sesión de Qt, suprimir
   ese carácter y guardar.
3. Comprobar después de cada guardado todos los bytes. En ambos entornos,
   el primer y el último archivo de Qt tienen 6 786 bytes y SHA-256
   `16833858976892892291e0bf4df1a5443e421e89534f9928105cba9b3868d5f2`.
   El archivo intermedio de egui tiene 6 787 bytes. El primer ensayo en
   [Xvfb](x11-recovery.json) y [Weston](wayland-recovery.json) finalizaba
   los procesos desde el arnés. La repetición con el [comando de cierre](exit/README.md)
   verifica además la salida normal. Quedan fuera la recuperación tras
   fallo y el traspaso de cambios en memoria.

Los clientes usan entornos mínimos con PATH del sistema, sin rutas del SDK
ni LD_LIBRARY_PATH. La sonda lee las bibliotecas cargadas desde /proc y
rechaza las que estén fuera de las rutas del sistema o de los complementos
de ejecución indicados. Xvfb aporta la pantalla privada y los eventos.
En Wayland, Weston usa esa pantalla como anfitrión. Los clientes reciben
solo el socket de Wayland. Las dos ejecuciones se realizaron en el mismo
sistema de compilación mediante perfiles y directorios de instalación nuevos.

La [prueba de teclado sobre una instalación o un paquete Arch](host/README.md)
usa Qt en tres procesos. Identifica el ejecutable y contrasta los bytes
guardados con lo esperado tras seleccionar, borrar y deshacer.

El [recorrido guiado de escritorio](guided/README.md) reutiliza la
secuencia con rutas y atajos propios de cada sistema. Verifica las tres
escrituras y los códigos de salida sin solicitar permisos de automatización.
En Linux puede [verificar la recuperación desde el paquete de Arch](pkg-recovery/README.md)
sin instalarlo ni descomprimirlo manualmente.

La [recuperación entre revisiones](rollback/README.md) usa el editor
actual de Qt y un egui conservado de una revisión distinta. Se documentan
el control, los dos índices y los comandos para las pruebas nativas.

## Repetición en Debian 13 x64

Se requieren los [componentes de ejecución](../../qt/DISTRIBUCION.md),
el [entorno de X11](../README.md), python-xlib y Weston. Usar Python 3.12,
Cargo con las dependencias descargadas, binutils, file, CMake y el SDK
durante la compilación. Usar destinos nuevos y solo paquetes propios de
confianza. El índice detecta modificaciones accidentales y carece de firma.

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt --config Release --parallel 2
ctest --test-dir target/qt -C Release --output-on-failure
cmake --install target/qt --config Release --prefix "$PWD/target/install"
python3 scripts/check_install.py target/install
cargo build --release --locked -p vrs-desktop
python3 scripts/linux_candidate.py target/install target/release/vrs-desktop target/candidatos
python3 scripts/linux_candidate.py target/install target/release/vrs-desktop target/repeticion
diff -qr target/candidatos target/repeticion
python3 scripts/check_recovery.py target/candidatos target/recuperacion-x11
python3 scripts/check_recovery.py target/candidatos target/recuperacion-wayland --weston "$(command -v weston)"
```

Cuando el complemento de Wayland está en un directorio de ejecución
aparte, añadir `--plugins` con la ruta que contiene `platforms` y
`wayland-shell-integration`. Los cambios de revisión, dependencias o
avisos se reflejan en los hashes de los paquetes.

La [instalación con CMake](../../qt/deploy.cmake) usa las herramientas
de despliegue de Qt en macOS y los destinos importados del SDK en
[Windows con MSVC](windows/README.md). La [comprobación estructural](../../scripts/check_install.py)
busca el ejecutable, los módulos dinámicos y el complemento de plataforma.
En macOS verifica la arquitectura con lipo y las dependencias con otool.
En Windows comprueba el formato PE x64. Esta verificación no acredita el
arranque en una máquina limpia ni la accesibilidad de los escritorios.
