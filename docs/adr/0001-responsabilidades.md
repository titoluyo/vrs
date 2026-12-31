# ADR 0001 · Responsabilidades y dependencias del escritorio

**Estado** · Aceptada en [7.6A.1](../../FASE76.md#fase-76a). Aplica al
workspace de producto durante la transición de egui a Qt 6 Widgets y después.

## Contexto

Al iniciar 7.6A ya había un documento por recurso, historial compartido y
selección por vista. Probar el cierre tras un fallo de guardado requería
construir `egui::Context`. El transporte LSP pedía repintados y el registro
de comandos conocía teclas de egui. Repetir estas decisiones en Qt permitiría que las
dos interfaces guardaran, cortaran o cerraran de formas distintas.

## Decisión

Mantener las reglas en Rust y separar los detalles gráficos mediante
adaptadores. Cada flecha significa «puede depender de». El estado de destino
describe responsabilidades lógicas. Un módulo puede bastar para implementarlas.

```text
egui → aplicación ← CXX ← Qt Widgets
aplicación → espacio de trabajo → edición → vrs-core
aplicación → comandos → edición
servicios → contratos de la aplicación ← adaptadores de plataforma
CLI → vrs-core
```

La aplicación define las entradas, respuestas y efectos que necesita.
El ejecutable conecta los servicios concretos. Usar valores y funciones
simples cuando basten. Introducir un trait solo cuando exista una operación
que deba poder sustituirse. El sentido de entrega de un evento puede ser
distinto del sentido de dependencia del código.

| Responsable | Decisiones que le corresponden | Límite observable |
|---|---|---|
| Documento | Texto, grafemas, índice progresivo, historial acotado y persistencia segura | Una edición produce un cambio identificable sin depender de la ventana |
| Edición | Selecciones, movimiento, anclas y operaciones sobre el documento | El mismo comando conserva los límites Unicode desde cualquier vista |
| Espacio de trabajo | Identidad de documentos y vistas, grupos, orden, recientes y vista previa | Cerrar una vista conserva el historial de las demás. Los índices compactados son privados |
| Comandos | Identificadores, contexto, prioridades y secuencias sobre teclas normalizadas | Un gesto produce a lo sumo una acción semántica. El adaptador traduce la entrada física y la composición |
| Aplicación | Coordinar casos de uso, validar respuestas y decidir el siguiente efecto | Un fallo de guardado cancela el cierre sin construir un diálogo |
| Servicios | Buscar, hablar con un servidor de lenguaje o interpretar extensiones, cada uno con su propio estado | Devolver resultados acotados, cancelables e identificados por solicitud y revisión |
| Plataforma y presentación | Ventanas, disposición, fuente, traducción de coordenadas, IME, accesibilidad, portapapeles y repintado | Entregar intenciones y representar resultados. Una caché visual se puede reconstruir sin perder ediciones |

### Ejemplo de revisión

Al cerrar la última vista modificada, el espacio de trabajo informa del
estado. La aplicación solicita confirmación. El adaptador presenta las
opciones y devuelve la decisión. Si se elige guardar y falla la escritura,
la aplicación conserva documento y selección, cancela el cierre y comunica
el error. Una prueba sin ventana simula el fallo. Una prueba por interfaz
verifica el diálogo y la devolución del foco. Cambiar el aspecto del diálogo
debe dejar intacta la primera prueba.

## Reglas ejecutables

| Miembro Cargo | Dependencias directas permitidas dentro del workspace | Acceso gráfico |
|---|---|---|
| `vrs-core` | Ninguna | No |
| `vrs-editor` | `vrs-core` | No |
| `vrs-workspace` | `vrs-editor` | No |
| `vrs-commands` | `vrs-editor` | No |
| `vrs-extensions` | Ninguna | No |
| `vrs-services` | `vrs-workspace`, `vrs-editor`, `vrs-extensions` | No |
| `vrs` (CLI) | `vrs-core` | No |
| `vrs-app` | `vrs-workspace`, `vrs-commands`, `vrs-editor` (solo pruebas) | No |
| `vrs-qt-bridge` | `vrs-app`, `vrs-workspace`, `vrs-commands`, `vrs-editor`, `vrs-services` | No |
| `vrs-desktop` (egui) | `vrs-app`, `vrs-workspace`, `vrs-editor`, `vrs-commands`, `vrs-services` | Sí |

[check_architecture.py](../../scripts/check_architecture.py) lee el grafo
resuelto por Cargo con el lockfile y todas las características, por separado
para Linux x64, macOS x64 y arm64 y Windows x64 MSVC. Incluye dependencias
de compilación y pruebas presentes en el grafo. La excepción de pruebas
de `vrs-app` solo se concede si Cargo informa exclusivamente `dev` en la
arista. Permitirla sin revisar el tipo también autorizaría el uso directo
en producción. Comprueba la tabla, ciclos
que pasen por un miembro, miembros sin clasificar, paquetes locales externos
al workspace y rutas a familias gráficas conocidas, incluso transitivas y
renombradas. Ejecutar desde la raíz con Python 3.12 y Rust estable.

```sh
python3 scripts/check_architecture.py
python3 -m unittest discover -s scripts
```

Toda nueva crate de producto declara su responsabilidad, se incorpora a la
tabla y a las reglas del verificador y añade una prueba del límite relevante.
Los experimentos independientes de `lab75` quedan fuera del grafo de producto.
El análisis de paquetes no identifica por sí mismo una biblioteca gráfica
nueva, el enlace nativo de CMake, los tipos expuestos ni el acoplamiento
entre módulos de la misma crate. Revisarlos en cada cambio. Linux comparte
triple de compilación entre X11 y Wayland. Ambos requieren pruebas de sesión.

### Aplicación en 7.6A.2

El editor del escritorio exponía el documento mutable, la selección y
la caché de sintaxis. Cambiar el texto desde fuera permitía omitir la
actualización de anclas y de la revisión usada por LSP. Mantenerlo como
módulo del ejecutable obligaba a compilar egui para comprobar esas reglas.
Incorporarlo a `vrs-core` habría llevado al núcleo de la CLI decisiones
sobre navegación y resaltado.

La biblioteca [vrs-editor](../../crates/editor/src/lib.rs) posee el documento
y presta acceso de lectura. Reexporta los tipos de posición, selección y
error del núcleo. El escritorio depende de esta API y reserva los colores,
la geometría y los eventos para el adaptador. La selección se valida antes
de aplicarla. El registro asigna las identidades de vista.
El modelo solo necesita distinguirlas dentro del documento.

Ejecutar `cargo test --locked -p vrs-editor` por separado. Las pruebas de
arquitectura comprueban también que el escritorio pase por el modelo y
que este permanezca independiente de las bibliotecas gráficas.

### Aplicación en 7.6A.3

El registro anterior exponía índices de vectores a la interfaz y compactaba
todas las listas al cerrar un documento. Usar la pareja de grupo y documento
como única identidad permitía que una operación pendiente actuara en una
vista cerrada y abierta de nuevo. Mantener el registro en el ejecutable
también obligaba a compilar egui para probar las reglas de pestañas.

[vrs-workspace](../../crates/workspace/src/lib.rs) administra un editor por
documento, ordenado por identificador de creación, y una vista por pareja de
grupo y documento. `DocumentId`, `GroupId` y `ViewId` tienen tipos distintos y
vigencia local a la sesión. Al reabrir se asigna otra identidad de vista.
Los grupos conservan su orden en un vector privado. El coste de buscar un
documento por identificador en el árbol es logarítmico. Cerrar una pestaña
ya no obliga a renumerar las demás.

El escritorio recibe préstamos de las líneas y la selección de cada vista.
Consultar otra selección conserva el foco. La geometría, el desplazamiento,
las etiquetas traducidas y la presentación de diálogos quedan en egui.
El editor mantiene las anclas y el historial. La búsqueda identifica
documentos y cada solicitud LSP registra además la vista que la originó.

Probar [el registro](../../crates/workspace/tests/workspace.rs) con
`cargo test --locked -p vrs-workspace`. Verificar que el grafo impida el
acceso directo al núcleo desde el registro y las dependencias gráficas
transitivas. Repetir los gestos en el escritorio según el
[informe de A.3](../../FASE76.md#registro-de-documentos-vistas-y-grupos).

### Aplicación en 7.6A.4

Los atajos dependían de las teclas de egui y la prioridad entre edición,
búsqueda y secuencias se decidía al pintar la ventana. Portar esas ramas a
Qt duplicaría reglas sensibles al foco y obligaría a probarlas con una
ventana. Ponerlas en el editor haría que este conociera la paleta y los
grupos de la aplicación.

[`vrs-commands`](../../crates/commands/src/lib.rs) recibe plataforma, foco,
pulsación normalizada, instante monotónico y altura de página en filas.
Resuelve la secuencia antes que el atajo simple. Durante la espera guarda
el prefijo y el instante. Elegir una acción al recibir Ctrl+K ocultaría las
demás continuaciones. La segunda pulsación se contrasta con las secuencias
completas admitidas por el foco. Para [recorrer pestañas](../../parity/phase76g/tab-keys/README.md),
`vrs-app` traduce la acción a dirección y alcance. `vrs-workspace`
resuelve la vista por orden visible y actualiza los recientes únicamente
al activar el destino. El selector de Ctrl+Tab conserva su propio orden.

Un [atajo alternativo](../../parity/phase76g/tab-mac/README.md) comparte
identificador y contextos con el principal. El registro resuelve primero
las pulsaciones principales. Una alternativa es una combinación completa
que no se acepta como segunda parte de una secuencia. La tabla de atajos
muestra cada combinación en su fila y la paleta sigue enumerando acciones.

`vrs-commands` reutiliza `Command` y
`Target` de `vrs-editor` para expresar ediciones sin duplicar sus tipos.
Desconoce el documento activo. El registro de acciones y la navegación de
listas se prueban sin ventana. El [adaptador](../../crates/desktop/src/input.rs)
recupera los modificadores de entrada, traduce la composición, maneja el
portapapeles y entrega la decisión a la aplicación. El despacho de efectos
permanece en el ejecutable hasta A.6.

Ejecutar `cargo test --locked -p vrs-commands` y las pruebas de arquitectura.
El grafo rechaza la dependencia inversa desde edición, el acceso al registro
de documentos y las rutas gráficas transitivas. Los gestos de P04 y P06
se verifican también en el [escritorio](../../FASE76.md#comandos-y-contextos-de-teclado).
El adaptador de egui se retirará en 7.6H. El registro y el modelo de
teclado seguirán en Rust.

### Aplicación en 7.6A.5

Las pruebas de cancelación y sincronización requerían construir la ventana
o el estado de la aplicación. La lectura de extensiones ya era independiente,
pero cada interfaz habría tenido que resolver la reimportación, el tema de
la sesión y el alcance de los fragmentos.

Se eligió una biblioteca [`vrs-services`](../../crates/services/src/lib.rs)
con módulos independientes. Así se puede comprobar el límite gráfico en
Cargo sin crear una biblioteca y una API de integración por operación. Los
módulos tienen las siguientes responsabilidades.

- `search` gestiona las consultas, los límites, la cancelación y la selección
  por identidad y revisión. `files` enumera y filtra rutas para el acceso
  rápido. Cada operación tiene su propio receptor y una señal de cancelación.
- `lsp` sincroniza revisiones, interpreta diagnósticos y valida respuestas.
  `lsp::transport` posee el proceso, los canales acotados y los hilos de E/S.
  El adaptador proporciona una función de aviso segura entre hilos. El
  cliente devuelve el plazo hasta la siguiente consulta. Así se evita
  sondear periódicamente un servidor inactivo. El adaptador decide cuándo
  repintar y qué mostrar. El JSON del protocolo queda dentro de la biblioteca.
- `extensions` administra los paquetes y el tema de la sesión, comprueba el
  lenguaje e inserta los fragmentos con las operaciones del editor. Delega
  la lectura local en `vrs-extensions`. El escritorio obtiene del servicio
  los datos de colores y temas necesarios para dibujar.

El servicio utiliza los tipos de edición y del espacio de trabajo. El grafo
prohíbe la dependencia inversa, el acceso a tipos gráficos y el acceso
directo al importador desde el escritorio. La coordinación de los diálogos,
apertura de archivos y presentación de resultados sigue en el ejecutable
hasta A.6. El coste de las instantáneas de búsqueda y de la sincronización
LSP de texto completo se debe considerar al medir A.7.

Verificar con `cargo test --locked -p vrs-services -p vrs-extensions`,
las pruebas del grafo y la [integración con rust-analyzer](../../FASE4.md#prueba-de-integración).
El [informe de A.5](../../FASE76.md#servicios-sin-interfaz) distingue la
simulación de mensajes de la ejecución del servidor y de la prueba gráfica.

### Aplicación en 7.6A.6

Los cierres podían quedar pendientes mientras el selector de archivos
esperaba una ruta. Implementar esa secuencia en cada ventana duplicaría
la política de cancelación. Hacerla parte del registro mezclaría las
decisiones de interacción con la identidad y la vida de los documentos.

Se adopta [vrs-app](../../crates/app/src/lib.rs). Cada ventana posee una
coordinación de documentos que toma prestado el registro en cada llamada.
La intención produce un efecto tipado. Cada respuesta lleva la pregunta
original, ligada a una vista, una revisión y un número de solicitud.
El adaptador conserva los diálogos y la traducción de eventos. La lectura
por demanda del proyecto se separa de la presentación del explorador.

El cierre de ventana debe recordar los descartes autorizados hasta resolver
la última pregunta. Cancelar conserva las vistas y los cambios en memoria.
Los guardados ya completados persisten. Se mantiene la E/S síncrona de
apertura y guardado, con indexación progresiva en el modelo. Verificar
con las [pruebas de coordinación](../../crates/app/tests/documents.rs),
el grafo y la [prueba del adaptador](../../FASE76.md#coordinación-de-documentos).

### Aplicación en 7.6B

La primera ventana de Qt necesita leer filas y observar el progreso de la
sesión. Replicar el archivo en un QTextDocument introduciría un segundo
propietario del texto. Enlazar Qt desde el modelo obligaría a instalar
el SDK para probar sus reglas.

Se adopta una [biblioteca estática de enlace](../../crates/qt-bridge/src/lib.rs)
con CXX y un [ejecutable CMake](../../qt/CMakeLists.txt) que requiere
Widgets dinámico. Qt y el SDK quedan fuera del grafo Cargo. El puente sí
necesita un compilador C++17. Solo el módulo generado por CXX admite la
excepción local de código inseguro. Se deniega en el resto del puente.
Las demás crates mantienen `forbid(unsafe_code)`.

La ventana posee la sesión en un Box de Rust y detiene el temporizador y
destruye el editor antes de liberar la sesión. La ruta se presta durante
la llamada. Las filas visibles cruzan la frontera como cadenas propias.
Los errores recuperables viajan por Result y se presentan en la ventana.
Queda un coste de copia por fila visible, importante para líneas largas.
Se verifica mediante [pruebas de Rust, CTest y sesiones Linux](../../qt/README.md).

### Aplicación en 7.6C

La segunda interfaz necesita los mismos comandos de edición, selección y
cierre que egui. Resolver las combinaciones en C++ o mantener dos tablas
de acciones convertiría cada cambio de atajo en un cambio de producto
por plataforma. `vrs-app` consume ahora los identificadores de
`vrs-commands` y coordina [un único despacho](../../crates/app/src/actions.rs)
para documentos, grupos y edición en los dos adaptadores. La traducción
de acciones a comandos de texto pertenece a `vrs-commands`. Las acciones
de interfaz vuelven al adaptador. Sigue restringido a pruebas el acceso
directo de `vrs-app` a `vrs-editor`.

El puente usa `vrs-commands` para resolver la entrada y `vrs-editor`
para aplicar comandos y convertir grafemas a posiciones de pantalla en
UTF-16. Se exponen identificadores opacos por sesión de las vistas y
preguntas. Qt devuelve el identificador de la operación que originó el
evento. Rust rechaza respuestas caducadas y vistas cerradas. Cada grupo
tiene un área de desplazamiento y una caché de disposición por vista,
revisión, fuente y pantalla. Dos vistas de un mismo documento consumen
un solo avance de índice por turno. Cerrar una vista durante un evento
requiere diferir su destrucción. Las vistas retiradas también se destruyen
antes que la sesión.

Pruebas en [Rust](../../crates/qt-bridge/src/tests.rs) y
[Qt](../../qt/editing_test.cpp), [grafo](../../scripts/test_architecture.py)
y [recorrido P05](../../parity/phase76c/README.md). Una fila larga visible
todavía se transfiere entera para conservar la disposición bidireccional.
Medir el coste al validar la interfaz completa.

**Vida de la vista accesible en 7.6G.** Al procesar el evento de
ocultación, un lector puede consultar todavía la vista anterior. Con la
accesibilidad activa, cada grupo conserva hasta siete editores ocultos,
ordenados por uso reciente. Se reactiva un widget solo si vuelve la misma
vista, identificada por el número de serie inmutable y único de Rust. Se
vuelve a sincronizar con el modelo. Reabrir la misma ruta tras cerrar una
vista genera otro número. Una acción tardía no puede pasar al documento
que ocupa la posición anterior.

Mientras está oculto, el editor pierde acceso a texto, selección y entrada.
Se liberan la composición, el contexto de entrada y las cachés de líneas y
segmentos. El grupo destruye con `deleteLater` la vista menos reciente
cuando rebasa el límite. Sin accesibilidad activa, en cada transición se
programa la destrucción de todos los editores que quedan ocultos. Al
destruir el grupo se liberan todos sus widgets antes de cerrar la sesión.

Reservar una vista por pestaña haría crecer el coste con los documentos.
Un plazo fijo dependería del ritmo del lector. Retener una sola vista
adicional resolvió la alternancia entre dos pestañas, pero reproducía
consultas caducadas con tres y cuatro. Se [compararon límites de una,
tres y siete](../../parity/phase76g/tab-reader/MULTIPLES.md). Siete
permite alternar ocho pestañas con identidad estable y limita el número
de widgets una vez procesados los borrados. La [prueba de ciclo de
vida](../../qt/tests.cpp) comprueba el descarte al pasar a nueve.
Un lector puede consultar una referencia caducada tras superar esta
capacidad.

Al [cerrar una división](../../parity/phase76g/tab-reader/GRUPOS.md),
Orca seguía consultando tanto el contenedor como el editor y sus hijos
después de la destrucción diferida. Retener solo el editor dejaría sin
resolver las consultas al grupo. Con accesibilidad activa, la ventana
conserva la última división retirada, oculta y deshabilitada. El grupo
vacía sus pestañas y desplazamientos, retira el editor y programa el
borrado de las vistas inactivas. Ninguna señal tardía de división debe
actuar sobre el grupo que recibe el foco. El cierre siguiente programa
la destrucción del grupo anterior. El contenedor pertenece a la ventana
y se destruye antes que la sesión Rust. Un lector muy retrasado podría
todavía consultar divisiones anteriores.

La [identidad de los botones de cierre](../../parity/phase76g/close-identity/README.md)
sigue a la vista. Reutilizar el botón por posición permitía cerrar otra
pestaña al ejecutar una acción tardía. Se conservan la pestaña y su botón
al desplazar la vista. Al cerrarla se desactiva el botón antes de quitar
la pestaña. Si hay accesibilidad, Qt separa el botón de la fila antes
de eliminarla y lo libera junto con la última identidad retirada de la
barra. Se borran el nombre, el detalle y las acciones que exponía. Dejar
la × a cargo de `removeTab` producía consultas caducadas aun conservando
el editor. Al retirar un grupo se desactivan sus controles hasta la
destrucción diferida. La sesión Rust mantiene la autoridad sobre la vista.

La [confirmación de guardado](../../parity/phase76g/conflicts/LECTOR.md)
se crea de nuevo en cada pregunta. La ventana mantiene deshabilitada
la última alerta cerrada mientras el lector procesa sus botones. Al
responder la pregunta siguiente programa la eliminación de la anterior.
Una alerta local en la pila caducaba durante estas consultas. Reutilizar
los botones para la pregunta siguiente expondría otra decisión a una
acción tardía. Rust sigue ligando cada respuesta a la vista y revisión
correspondientes. Qt anuncia el mensaje completo al comunicar un error
o confirmar un guardado. El adaptador usa el resultado de la operación
y no clasifica los errores por su texto traducido.

### Aplicación en 7.6D

**Contexto y decisión.** El árbol de Qt consume la proyección de
`vrs_app::project::Project` mediante QAbstractListModel. Cada fila se
identifica por generación e índice. Se descartó mantener un segundo árbol
con QFileSystemModel porque podría ordenar y resolver rutas de forma
distinta. Solo las etiquetas se convierten a texto para mostrarlas.
La ruta de apertura se obtiene de la misma generación en Rust. Al abrir
una carpeta nueva se preservan las pestañas existentes.

`GroupId` y `ViewId` exponen identificadores opacos separados. El widget
de grupo conserva los desplazamientos por vista y solo mantiene una
superficie activa. `vrs-workspace` conserva el orden, recientes, selección
y contenido. El [puente](../../crates/qt-bridge/src/navigation.rs) retiene
el candidato al recorrer el selector. Confirmarlo es la única transición
que cambia los recientes. Al ocultar una vista se difiere la destrucción
del widget para que puedan terminar los eventos en curso.

La [ventana](../../qt/window.cpp) construye la primera superficie al abrir
una ruta o, si no hay grupos, cuando Qt va a mostrarla. Preparar siempre
una vista en el constructor exponía un editor transitorio al lector.
El [grupo](../../qt/group.cpp) usa `Pane.blank` de Rust para distinguir la
superficie inicial de un documento creado con Ctrl+N. Mientras esté vacía
no crea pestañas ni acciones de cierre. El [ensayo de arranque](../../parity/phase76g/blank-start/README.md)
comprueba también la edición directa y el retorno tras cerrar la última
pestaña.

El [grupo de Rust](../../crates/workspace/src/group.rs) inserta la nueva
vista a la derecha de la activa antes de retirar la vista previa sustituida.
El ancla pertenece al grupo de destino incluso al abrir desde otro grupo.
La reapertura de una vista existente conserva su posición. Esta regla
permite a Qt y egui consumir el mismo orden sin recalcular índices ni
alterar los recientes. La [prueba de inserción](../../parity/phase76g/tab-order/README.md)
comprueba también la identidad de los controles desplazados.

Las [pestañas accesibles](../../qt/accessible_tabs.cpp) distinguen
la vida de la referencia de Qt de su pertenencia a la barra. El cierre
elimina primero la asociación con el identificador de vista y desactiva
la acción. Con lector activo se comunica la retirada y se conserva
como máximo la última referencia por barra para consultas tardías.
Carece de texto, geometría y acciones. La siguiente retirada difiere
su destrucción. El [ensayo de Ctrl+W](../../parity/phase76g/tab-exit/README.md)
compara este orden con destruir inmediatamente después de avisar.

La [barra](../../qt/tabs.cpp) forma un único nombre accesible para la
pestaña y su editor a partir de la etiqueta de Rust y el grupo. El rol
distingue ambos controles. Se conservan la jerarquía de Qt y las señales
de selección. Con nombres distintos Orca trasladaba el foco a la pestaña.
Exponer el editor como hijo de la pestaña añadía anuncios al dividir
el grupo. La [comparación](../../parity/phase76g/tab-focus/README.md)
incluye ambas alternativas y la activación de la pestaña por AT-SPI.

En [Ctrl+Tab](../../qt/recent.cpp) las filas se reutilizan mientras
conserven su vista. Cada botón de cierre captura un único identificador.
Reasignarlo al mover el resaltado podía cerrar otra vista por una orden
pendiente. Al cambiar de destino se deshabilita y oculta el botón.
Con accesibilidad activa, hasta 32 botones retirados pueden atender
consultas durante una ráfaga antes de la destrucción diferida. El límite
es independiente del número de documentos. La [prueba de cierre](../../parity/phase76g/recent-close/README.md)
justifica la pausa y registra los límites de la comprobación.

**Coste y comprobaciones.** Las operaciones de carpeta recorren las
entradas expandidas y todavía leen directorios en el hilo de la ventana.
Evaluar directorios grandes en G. Sin nuevas dependencias de Cargo.
Las [pruebas del puente](../../crates/qt-bridge/src/tests.rs) cubren filas
obsoletas, vistas cerradas, cancelación y protección de cambios. La
[prueba de Qt](../../qt/navigation_test.cpp) comprueba los controles
y la recuperación del desplazamiento al volver a una vista.

### Aplicación en 7.6E

**Contexto y decisión.** La apertura rápida usa el recorrido cancelable
de `vrs-services::files` mediante la nueva dependencia permitida desde
`vrs-qt-bridge`. Se descarta repetir en C++ la lectura de directorios y
la política de enlaces. El [selector](../../crates/qt-bridge/src/picker.rs)
retiene rutas y acciones junto con la generación de resultados. Qt aporta
el filtro, los eventos y la presentación. Cerrar libera el receptor de
archivos. La paleta despacha las mismas acciones que el teclado y el menú.

En [Ctrl+P](../../qt/file_rows.cpp) un lote vacío aún pendiente puede
interrumpir una consulta de AT-SPI si se destruyen todas las filas.
Qt conserva como máximo el primer índice previo, oculto, deshabilitado
y sin identidad, texto, selección ni acciones. Lo reutiliza al recibir
datos o lo retira al confirmar la lista vacía. Rust sigue decidiendo
cuándo termina el inventario y qué acciones pertenecen a la generación.
La [prueba con Orca](../../parity/phase76g/quick-pending/README.md)
comprueba las consultas y los anuncios durante la transición.

El [adaptador de entrada](../../qt/input.cpp) traduce modificadores
físicos y consulta `vrs-commands` antes de usar el portapapeles de Qt.
La [composición](../../qt/ime.cpp) es provisional por vista. Solo el
texto confirmado entra en el historial. Al deshacer un reemplazo explícito
se reconstruyen los dos extremos a partir de los límites restaurados y
su orientación. El coste de esa orientación entra en el límite del
historial. Retroceso y Supr sin selección conservan un cursor simple.

Cada [interfaz accesible](../../qt/accessible.cpp) se vincula a la
identidad de una vista. La [conversión UTF-16](../../crates/qt-bridge/src/text.rs)
rechaza posiciones de edición dentro de un grafema. El coste de obtener
un desplazamiento absoluto crece con el prefijo solicitado. Se calcula
bajo demanda para evitar mantener otra copia del documento y debe
medirse con el lector activo en G.

**Pruebas.** El [grafo](../../scripts/test_architecture.py) verifica
la dependencia. Las pruebas de [Rust](../../crates/qt-bridge/src/tests.rs)
y [Qt](../../qt/input_test.cpp) cubren eventos caducados, composición,
portapapeles, retorno de foco y límites Unicode. Ver la [evidencia
con Orca](../../parity/phase76e/README.md).

### Aplicación en 7.6F

**Decisión.** Las dos ventanas consumen los servicios de Rust. La
[búsqueda](../../crates/qt-bridge/src/search.rs) conserva en Rust el
canal y las rutas nativas. Cada inicio invalida la generación anterior.
Qt recibe las filas nuevas del lote, conserva la posición en la lista y
devuelve generación e índice. El servicio valida el texto al navegar.

El [cliente de lenguaje](../../crates/qt-bridge/src/language.rs) asocia
los diagnósticos a la vista, revisión y versión del lote. El menú tiene
identidad propia. El servicio vuelve a comprobar la edición al aceptarla.
Un temporizador de 40 ms consulta el canal solo mientras el servidor está
activo. Este diseño evita que los hilos de transporte retengan referencias
a widgets destruidos. Medir el coste en reposo y la latencia en G.
Cambiar de proyecto descarta servidor, búsquedas y selectores anteriores.

El [catálogo](../../crates/qt-bridge/src/extensions.rs) expone recursos
declarativos y avisos. El resolvedor solo acepta comandos de VRS.
El [adaptador de estilo](../../crates/qt-bridge/src/style.rs) convierte
los tokens visibles a rangos UTF-16 y colores RGB. Cada vista reconstruye
sus disposiciones cuando cambia el tema. El estado léxico se calcula
por bloques en el editor compartido. La importación sigue siendo síncrona
y acotada. No hay cambios en el grafo de crates.

**Pruebas.** Ver [comparación y pruebas de eventos](../../parity/phase76f/README.md).

### Aplicación en 7.6G al guardar desde varias ventanas

Dos instancias pueden abrir la misma ruta sin compartir registro. La fecha
y el tamaño pueden coincidir tras una edición externa y el historial puede
haber expulsado el estado guardado. Retener otra copia del texto duplicaría
el almacenamiento de documentos grandes.

[El módulo de almacenamiento](../../crates/core/src/storage.rs) mantiene
la ruta y una huella SHA-256 de 32 bytes por archivo. El editor consulta
esa ruta en lugar de conservar una segunda copia. Se usa la biblioteca
`sha2` sin características opcionales para calcular la huella en memoria
y contrastarla con el disco mediante un búfer de 64 KiB. Esta decisión
añade trabajo lineal al abrir y guardar. Los adaptadores conservan el flujo
de error existente y la CLI puede recuperar el texto por salida estándar.
El grafo entre crates propias se mantiene.

Comparar la huella sin exclusión permite dos verificaciones correctas
seguidas de dos reemplazos incompatibles. La [reserva privada](../../crates/core/src/storage/guard.rs)
se adquiere después de sincronizar el temporal y se libera por RAII tras
el reemplazo o al propagar el error. Evitamos esperar a otra instancia en
el hilo de interfaz. El documento conserva sus cambios si recibe `SaveBusy`.

En Unix se bloquea el archivo con `File::try_lock` y se comprueban dispositivo
e inodo bajo bloqueo para descartar descriptores anteriores al reemplazo.
En Wine el primer prototipo falló con acceso denegado al mantener abierto
el destino. En Windows se crea en el mismo directorio una reserva oculta,
exclusiva y de nombre acotado derivado del nombre de archivo en mayúsculas.
Se pide al sistema eliminarla al cerrar. Un marcador preexistente se respeta.
La implementación usa API seguras de la biblioteca estándar y mantiene el
grafo actual. Solo coordina escritores que participen en el protocolo.

Ver [cambios externos](../../parity/phase76g/conflicts/README.md) y
[pruebas de concurrencia](../../parity/phase76g/concurrency/README.md).

### Aplicación en 7.6G al cerrar el servidor de lenguaje

El transporte podía terminar rust-analyzer mientras un Cargo descendiente
seguía reteniendo canales. Esperar la respuesta de cierre en el hilo de
interfaz introducía latencia y en el ensayo previo seguían apareciendo
excepciones. Buscar procesos por nombre podría afectar a otras sesiones.

El [transporte](../../crates/services/src/lsp/transport.rs) crea un grupo de
procesos por servidor en Linux y macOS y un Job Object por servidor en
Windows. La API segura de `process-wrap` permite asignar el trabajo en
Windows antes de que el servidor pueda lanzar auxiliares. El trabajo se
configura para terminar al cerrar su último identificador. Un error de
asignación impide iniciar el servidor y se comunica a la sesión. No se
incorpora código de plataforma a las ventanas ni cambian las dependencias
entre crates propias.

El cierre sigue siendo forzado y espera la terminación del grupo según
las reglas del sistema. Solo alcanza a los procesos que siguen asociados.
En Unix, un auxiliar que cree su propia sesión podría sobrevivir.
La [prueba de aislamiento](../../crates/services/src/lsp/transport/lifecycle.rs)
usa dos servidores simulados y el bloqueo de archivos por sus auxiliares.
Consultar [ensayos y límites](../../parity/phase76g/wine/LENGUAJE.md#cierre-por-sesión).

### Aplicación en 7.6G a la selección del explorador

Qt reconstruía rutas uniendo etiquetas. Dos nombres no UTF-8 podían
mostrar la misma etiqueta y el árbol plegado no incluía el archivo
seleccionado desde acceso rápido. Hacer lecturas en Qt duplicaría
la política de exploración y ordenación de `Project`.

El proyecto descubre las ramas necesarias. El puente conserva la última
ruta del proyecto y la fila seleccionada. Ante un cambio de ruta o de árbol
recalcula la posición en el orden de las filas visibles. En cada edición
basta consultar el resultado ya calculado. Qt recibe fila, presencia y
generación y reemplaza la lista cuando la generación cambia. Un fallo
al leer la carpeta se comunica sin cerrar el archivo ya abierto.
Ver [pruebas de navegación y comparación](../../parity/phase76g/explorer/README.md).

### Aplicación en 7.6G al previsualizar un salto

El cuadro de Qt interpretaba el número de línea al aceptar. Mover la
selección en cada tecla exigiría restaurarla al cancelar, afectaría a
la selección primaria y podría forzar la construcción de todo el índice.

El [modelo](../../crates/editor/src/jump.rs) interpreta la consulta y
resuelve posiciones UTF-16 válidas sobre el prefijo conocido. Si faltan
líneas, informa de que la posición está pendiente. El puente comprueba
la identidad de la vista activa antes de consultar. Solo la confirmación
usa la operación de movimiento existente. Qt guarda el desplazamiento
original mientras dura el cuadro y pinta el destino provisional en esa
vista. Si se edita la consulta o se pierde el foco, caduca cualquier
confirmación pendiente. La [prueba de P05](../../parity/phase76g/jump/README.md)
cubre desplazamiento, selección y vistas divididas.

### Aplicación en 7.6G al cambiar el prefijo de acceso rápido

Fijar el modo al abrir el cuadro impedía pasar de archivos a comandos o
a una línea sin salir. Interpretar el prefijo también en Qt duplicaría
la decisión y permitiría aceptar una fila de la consulta anterior.

El [selector de Rust](../../crates/qt-bridge/src/picker.rs) interpreta la
consulta, descarta la búsqueda al cambiar de modo e identifica cada lista
con una generación. Conserva por sesión un registro de comandos distintos
despachados desde la paleta. La tabla de atajos tiene su propio filtro.
El registro de comandos admite identificadores sin combinación asignada.
El adaptador Qt presenta los atajos de la plataforma y restaura el
desplazamiento al salir de la vista previa.

Para maximizar, Qt mueve solo el panel y conserva los grupos ocultos.
Reconstruir los editores perdería información de presentación. Al cancelar
la paleta, el contenedor elige entre panel y editor según la superficie
visible. El contexto de teclado del panel excluye los atajos de edición.
La [prueba de P04](../../parity/phase76g/prefix/README.md) cubre el cambio
de modo, el foco y la conservación de las vistas.

### Aplicación en 7.6G a consultas absolutas de texto

El puente recorría el texto desde el inicio para traducir cada consulta
absoluta del lector de pantalla o del método de entrada. Una tabla por
vista duplicaría memoria y obligaría a invalidarla al editar desde otro
grupo. Forzar la indexación de todo el archivo para conocer su longitud
interrumpiría la apertura progresiva.

El [índice del documento](../../crates/core/src/index.rs) suma también
las unidades UTF-16 por bloque. Una consulta de longitud cuenta el
sufijo pendiente sin segmentarlo y guarda el total hasta la siguiente
edición. Los rangos de lectura admiten límites entre escalares, incluidos
los de un grafema compuesto. El [puente](../../crates/qt-bridge/src/text.rs)
sigue exigiendo límites de grafema para colocar un cursor, seleccionar
o escribir. El documento presta el fragmento y solo se copia al enviarlo
a Qt. Se midieron el [coste del índice y de las consultas](../../parity/phase76g/units/README.md)
y se repitieron las pruebas de dos grupos con Orca.

Para las [líneas vecinas](../../parity/phase76g/reader-lines/adjacent.md)
el adaptador traduce el tipo de consulta de Qt y normaliza el desplazamiento
especial de fin de archivo. El puente resuelve la dirección en una llamada
y devuelve texto propio, posición y presencia. Pedir primero la línea
actual para deducir el inicio de la siguiente también copiaría una línea
potencialmente muy larga que el lector nunca solicitó.

### Aplicación en 7.6G a los avisos de edición

El evento genérico de cambio de documento permitía consultar el texto
actual, pero Orca no recibía los fragmentos insertados o borrados. Derivar
el cambio de la tecla pulsada fallaría con deshacer, reemplazos y métodos
de entrada. Guardar una copia del documento por vista duplicaría memoria.

El historial de Rust presta los fragmentos de la última operación en el
sentido aplicado, también al deshacer. El núcleo traduce el byte inicial
a UTF-16 aunque una marca combinante haya unido dos grafemas. El puente
exporta esos fragmentos bajo demanda para una sola revisión consecutiva
y hasta 64 KiB UTF-8 en total. Si el historial los descartó o se superó
ese límite, Qt conserva el aviso general. Cada vista que ya mostraba el
documento comunica el cambio con su propio cursor. Abrir una vista evita
repetir la última edición. Véase la [prueba de notificaciones](../../parity/phase76g/edits/README.md).

### Aplicación en 7.6G al contexto del método de entrada

La línea completa del editor podía exceder los 4000 bytes permitidos
por Wayland. Truncar el texto en Qt obligaría a copiar inicialmente
la línea y volver a calcular la selección en el adaptador. El puente
Rust obtiene un fragmento UTF-8 de la fila alrededor del cursor con
ambos extremos expresados en UTF-16. Prioriza incluir la selección de
la fila y conserva sus límites verdaderos en el modelo. En selecciones
multilínea solo se proyecta el cursor en la fila activa.

La vista Qt conserva un fragmento bajo demanda para las distintas
consultas del sistema. Lo invalida al cambiar de revisión, posición o
selección y al desactivar la vista. La posición absoluta y la lectura
explícita de la selección completa siguen disponibles por separado.
La [sonda del compositor](../../parity/phase76g/textv3/README.md)
tiene dependencias exclusivas de laboratorio en Linux y queda fuera
del workspace de producto.

El adaptador expone al sistema el mismo ancho que usa para pintar el
cursor. Separar el texto y la geometría resolvió los [dos primeros
desfases](../../parity/phase76g/composition/README.md), pero seguía
fallando al [mantener el cursor inmóvil](../../parity/phase76g/stationary/README.md).
Se comunica el estado al final del evento y, en Wayland, se solicita
la confirmación mediante la API pública de Qt al reemplazar texto o
conservar el rectángulo anterior. Se requiere contexto recién consultado
y ausencia de preedición para evitar confirmar texto provisional. Las
reglas de edición y del historial se mantienen en Rust.

## Consecuencias

- Se conserva egui operativo y se extrae una responsabilidad cada vez.
  Durante A.2 a A.6 habrá adaptaciones temporales dentro de `vrs-desktop`.
  Registrar en la entrega qué acoplamiento se eliminó y cuál queda.
- Separar por archivos los bloques `impl App` deja el mismo propietario del
  estado. Extraer la operación a quien protege sus invariantes y limitar
  la visibilidad de campos y colecciones.
- Crear de entrada una crate por cada fila añadiría contratos y compilaciones
  antes de conocer las necesidades de reutilización. Extraer una biblioteca
  cuando permita comprobar una frontera útil o reutilizarla entre adaptadores.
- Comparar memoria y latencia en A.7. Mantener un único texto por documento
  y enviar cambios o rangos visibles. Investigar las regresiones antes de Qt.
