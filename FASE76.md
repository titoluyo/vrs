# Fase 7.6 · Integración de Qt 6 Widgets con Rust

**Decisión aceptada.** Qt 6 Widgets será la interfaz de escritorio de VRS.
El modelo, la edición y los servicios seguirán en Rust. Se conserva el
repositorio. Esta fase prepara el cambio de interfaz antes de ampliar el
escritorio en la [fase 8](PLAN.md#4-orden-de-ejecución).

**Punto de partida.** En [7.5](FASE75.md), Widgets obtuvo 4,75/5 tanto en
X11 como en Wayland anidado. Se midió una escena parcial con renderizado por
software. Las cifras de esa ventana sirven para elegir tecnología. El
producto se evaluará con el editor completo frente a egui y
[VS Code 1.151.1](parity/reference.json) en el mismo equipo.

**Primer hito visible.** Abrir el proyecto de prueba, editar `a.txt` en dos
grupos, deshacer desde el segundo y guardar desde la vista restante. Los
bytes en disco, el historial, las selecciones y el desplazamiento deben
corresponder a la secuencia P05. Validar este recorrido antes de portar
el resto de la interfaz.

## Arquitectura y límites aceptados

| Responsabilidad | Punto de partida | Destino |
|---|---|---|
| Documento | [vrs-core](crates/core/src/lib.rs) | Mantener UTF-8, posiciones por grafema, índice progresivo, historial acotado y guardado seguro |
| Edición | [vrs-editor](crates/editor/src/lib.rs) | Comandos de texto, navegación, selección por vista y clasificación léxica en Rust |
| Estado del escritorio | [vrs-workspace](crates/workspace/src/lib.rs) | Una identidad estable por documento y grupo, una vista por pareja, un historial por documento |
| Comandos | [vrs-commands](crates/commands/src/lib.rs) | Resolver gestos y contextos en Rust. Sustituir el adaptador de entrada de egui por el de Qt al completar la transición |
| Servicios | [Búsqueda](crates/services/src/search.rs), [LSP](crates/services/src/lsp/mod.rs), [extensiones](crates/services/src/extensions.rs) | Conectar las vistas a las operaciones de Rust. Conservar cancelación, revisiones, límites y pruebas |
| Aplicación | [vrs-app](crates/app/src/lib.rs) | Coordinar apertura, guardado, confirmaciones y cierre. El adaptador presenta los efectos |
| Interfaz entre lenguajes | [Puente CXX](crates/qt-bridge/src/lib.rs) | Biblioteca Rust mínima con API tipada y pruebas. Reutilizar el mecanismo de enlace. Sustituir las celdas de tamaño fijo por datos de la ventana visible |
| Presentación | [Ventana actual](crates/desktop/src/main.rs) y [ventana Qt](qt/window.cpp) | Ejecutable separado `vrs-qt`. C++ limitado a Qt Widgets, modelos de presentación, dibujo, eventos e integración del sistema. Mantener `vrs-desktop` como control durante la transición |

Aplicar la [ADR 0001](docs/adr/0001-responsabilidades.md). Los nombres nuevos
son propuestas. La dirección de dependencias será
`Qt → CXX → modelo Rust → vrs-core` y, hasta 7.6H, `egui → modelo Rust → vrs-core`.
El núcleo, la CLI y las pruebas del modelo deben compilar sin el SDK de Qt.

### Contrato de integración

- El hilo de interfaz posee la sesión Rust y los objetos Qt. Un evento genera
  una intención y un único despacho. Rust devuelve el resultado, la revisión
  y las regiones o filas invalidadas. Guardar, cerrar o cortar se resuelven
  en el mismo registro de comandos desde teclado, menú y paleta.
- Pedir por vista solo las líneas visibles, fragmentos de estilo, selección,
  cursor y progreso del índice. Mantener cachés por revisión, fuente y escala.
  Invalidar lo afectado. Evitar duplicar el documento en un QTextDocument
  o transferir el archivo entero por pulsación.
- Convertir entre UTF-16 de Qt y grafemas de VRS con mapas por línea y límites
  comprobados. Usar la misma disposición de texto para pintar y localizar el
  cursor con el puntero. Probar CRLF, caracteres combinados, emoji con ZWJ,
  texto bidireccional, tabuladores y líneas largas.
- Las tareas en segundo plano entregan mensajes acotados al hilo gráfico.
  Descartar respuestas obsoletas por identidad y revisión. Cancelar al cerrar
  la vista o sesión correspondiente. Probar cierre durante búsqueda e indexado.
- Seguir [AGENTS.md](AGENTS.md). Mantener `#![forbid(unsafe_code)]` en
  el código propio. Si CXX exige una excepción, aislarla en el módulo
  generado de la biblioteca mínima, con justificación `// SAFETY:` y pruebas
  de vida útil, errores y cierre. Intercambiar valores propios o préstamos
  limitados a la llamada. Traducir fallos en resultados explícitos y contener
  las excepciones en la frontera.

## Etapas y criterios de salida

Cada etapa, incluidas A.1 a A.7, termina con pruebas, registro de diferencias,
commit, push a `main`, comprobación del SHA remoto y revisión de CI. Mantener las etapas
compilables por separado. Los identificadores P01 a P06 remiten a
[PARIDAD.md](PARIDAD.md).

| Etapa | Trabajo | Evidencia para cerrar |
|---|---|---|
| [A · Modelo compartido](#fase-76a) | Extraer las responsabilidades en siete entregas antes de introducir Qt | egui consume el modelo sin duplicar las reglas. Las pruebas de modelo funcionan sin ventana y se conservan los flujos de la fase 7 |
| [B · Primer ejecutable](qt/README.md) | Preparar CMake, Cargo y CXX con Qt Widgets enlazado dinámicamente. Abrir una ruta real en QMainWindow, mostrar texto, errores y progreso del índice | Compilar en cada destino disponible. Abrir, redimensionar y cerrar repetidamente, incluso con una ruta inválida. Registrar versiones y dependencias del paquete |
| [C · Edición y grupos](#fase-76c) | Superficie propia con QAbstractScrollArea, QPainter y disposición de texto por línea. Conectar teclado, selección, desplazamiento, división, guardado y protección de cambios | Completar el primer hito P05, incluida la línea 150. Verificar edición durante el indexado, guardado fallido, cancelación de cierre y último grupo con cambios |
| [D · Ventana y navegación](#fase-76d) | Componer título, actividad, explorador con modelo Qt, pestañas, panel y estado. Ajustar geometría, tipografía y colores al perfil de referencia. Implementar vista previa, fijación y recientes | P01 a P03. Comparar capturas por región, espacio recuperado, doble clic, orden de pestañas y selector al mantener, soltar o cancelar Ctrl+Tab |
| [E · Entrada y accesibilidad](#fase-76e) | Conectar acceso rápido, paleta, vista de Extensiones, atajos por contexto y secuencias. Resolver ShortcutOverride, texto confirmado, preedición IME, portapapeles y foco. Exponer el editor mediante QAccessible | P04 y P06. Abrir Extensiones conserva selección y portapapeles. Cortar actúa una vez. Cancelar composición no edita. Confirmar inserta una vez. Comprobar lector de pantalla y dos vistas accesibles |
| **F · Servicios existentes** | Integrar búsqueda de archivo y proyecto, LSP, diagnóstico, navegación, temas e importación declarativa disponibles en egui | Mismo proyecto en ambos ejecutables. Cancelar una búsqueda, descartar una respuesta tardía y probar rust-analyzer, apertura de resultados e importación sin ejecutar código de extensiones |
| **G · Validación y transición** | Ejecutar la matriz completa, medir el editor integrado, probar distribución limpia y revisar licencias | Publicar informe por destino y decisión de cambio predeterminado. Mantener trazabilidad de los fallos, la ruta de recuperación y las diferencias pendientes |
| **H · Retirada de egui** | Tras aprobar G, eliminar del producto el ejecutable anterior, los adaptadores de egui y sus dependencias exclusivas | Instalar y ejecutar solo la interfaz Qt en los cinco destinos. Verificar el grafo, la CI y la recuperación de la versión anterior según el [paso a la fase 8](#paso-a-la-fase-8) |

## Fase 7.6A

El objetivo es poder sustituir la ventana manteniendo una sola implementación
de las reglas de negocio. Extraer primero módulos con API pequeña y probar
cada responsabilidad antes de exponerla a otro adaptador. La tabla describe
el orden de entrega. Se completaron A.1, [A.2](#modelo-de-edición),
[A.2.1](#integración-continua), [A.3](#registro-de-documentos-vistas-y-grupos),
[A.4](#comandos-y-contextos-de-teclado), [A.5](#servicios-sin-interfaz),
[A.6](#coordinación-de-documentos) y [A.7](#validación-de-la-extracción).

| Etapa | Trabajo acotado | Resultado verificable |
|---|---|---|
| **7.6A.1 · Arquitectura** | Fijar responsabilidades, dirección de dependencias, reglas de revisión y referencia de egui | [ADR 0001](docs/adr/0001-responsabilidades.md), comprobación automática en CI, pruebas de infracciones y [control de partida](#control-de-partida) |
| **7.6A.2 · Edición** | Extraer a `vrs-editor` el movimiento, selecciones, anclas y comandos de texto. Separar tokens de sintaxis de los colores de egui | Pruebas sin ventana de CRLF, grafemas, columna preferida, deshacer y edición durante el indexado. El modelo compila sin bibliotecas gráficas |
| **7.6A.2.1 · CI** | Ajustar la matriz de pruebas, compartir caché por destino y medir los reintentos | [Flujo](.github/workflows/ci.yml), [pruebas de selección y coste](scripts/test_ci.py) y resumen por ejecución |
| **7.6A.3 · Documentos, vistas y grupos** | Encapsular en `vrs-workspace` el registro, la selección por vista, la vista previa y el orden de recientes. Exponer identificadores estables | Reproducir P02, P03 y P05 en el modelo. Cerrar una vista y compactar índices conserva las demás identidades, posiciones e historial |
| **7.6A.4 · Comandos y atajos** | Separar identificadores, condiciones de contexto, secuencias y resolución de `Key`, `Modifiers` y controles de la paleta | Con entradas normalizadas de Windows, macOS y Linux, P04 y P06 despachan una acción o cancelan. Abrir Extensiones conserva la selección y el portapapeles |
| **7.6A.5 · Servicios** | Separar búsqueda, cliente y transporte LSP e importación declarativa de sus vistas. Eliminar los repintados desde el transporte | Sin egui, cancelar búsquedas, rechazar respuestas a revisiones caducadas y probar la importación. Conservar la integración real con rust-analyzer |
| **7.6A.6 · Aplicación** | Extraer de `App` los casos de apertura, guardado y cierre. Dejar la traducción de efectos y eventos en el adaptador y la composición en `main.rs` | Simular cancelación y fallo de guardado sin diálogos reales. Probar cierre con varias pestañas modificadas. egui usa el mismo despacho para menú, paleta y teclado |
| **7.6A.7 · Validación** | Auditar límites del modelo, repetir los casos de paridad y comparar memoria y latencia con el control anterior a la extracción | Publicar resultados y diferencias por destino. Corregir regresiones de datos y flujos antes de 7.6B. Mantener visibles las comprobaciones nativas pendientes |

En cada extracción, trasladar la prueba de la regla al modelo y mantener
la prueba del gesto en egui. Evitar dos implementaciones permanentes.
Conservar el ejecutable operativo en cada commit. Al crear una crate,
actualizar la matriz de la ADR y su prueba en la misma entrega.

### Control de partida

Se repitieron P01 a P06 sobre la revisión `72fd2c6` en Linux x64 con Xvfb,
Glow y renderizado por software. Se usó el mismo binario de
[fase 7](parity/phase7/glow/meta.json), verificado por SHA-256.
Las seis trazas coincidieron byte por byte con las archivadas. El verificador
confirmó los 46 pasos frente a la referencia de VS Code con los ajustes de
perfil de [fase 7](FASE7.md). Esto preserva un control funcional parcial.

Frente a las capturas de egui de fase 7, 43 imágenes fueron idénticas.
Variaron P01/panel (0,20020 %), P04/palette y P06/extensions (0,00313 %
cada una). Conservar esas diferencias para revisión sin convertirlas en
tolerancias. Repetir con los [requisitos de X11](parity/README.md) en un
destino nuevo y registrar el binario de cada entrega.

```sh
cargo build --release --locked -p vrs-desktop --features native-probe
python3 parity/x11.py vrs target/release/vrs-desktop target/control-761
python3 parity/check_state.py target/control-761 parity/linux/ref1
python3 parity/compare.py target/diff-761 target/control-761 parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
```

En A.1 también se verificó el grafo y se comprobó la compilación con
`cargo check` para los cuatro triples de la ADR, incluida la característica
`native-probe`. En macOS la ruta opcional de wgpu arrastra `block 0.1.6`
con un aviso de incompatibilidad futura. Revisar al actualizar esa ruta.
Falta repetir el control gráfico en Wayland, macOS Intel y Apple Silicon
y Windows 11. Las mediciones del editor integrado se rigen por la matriz
siguiente.

### Modelo de edición

En 7.6A.2 se extrajo [vrs-editor](crates/editor/src/lib.rs) según la
[ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76a2).
El escritorio usa la misma API de comandos que las
[pruebas sin ventana](crates/editor/tests/editing.rs).

- [Navegación](crates/editor/src/navigation.rs) consulta las líneas visibles,
  mueve el cursor por grafemas y rechaza columnas UTF-16 que corten uno.
  LSP usa esa conversión. Cada vista recuerda su columna en líneas cortas.
- [Cursores](crates/editor/src/cursors.rs) conserva los dos extremos de cada
  selección y traduce las anclas de las vistas inactivas con cada edición,
  incluidas las de deshacer y rehacer. En A.3 el registro asigna a cada vista una identidad propia.
- [Sintaxis](crates/editor/src/syntax.rs) clasifica los fragmentos de Rust
  por bloques. La [paleta](crates/desktop/src/colors.rs) asigna los colores
  según el tema. El modelo compila y se prueba sin egui ni SDK de Qt.

**Verificación en Linux x64.** Pasaron las 12 pruebas de
`cargo test --locked -p vrs-editor`, incluidas la edición con índice parcial
sobre 100 000 líneas Unicode y la selección inversa entre vistas. El workspace
completo pasó 63 pruebas con `--include-ignored`, incluida la integración real
con rust-analyzer. Pasaron la prueba de Rust de lab75, 18 pruebas de Python,
formato, Clippy y la comprobación de dependencias.

**Control X11.** Se repitió el procedimiento de A.1 en directorios nuevos
con el código de A.2 sobre `71260e7`. SHA-256 del ejecutable de entrega
`3c814e675b4cd7fd5c18d4debd57da9ac21d89869ed6b9a3d70e6c2817c7e73a`.
Pasaron 46 pasos y coincidieron las seis trazas byte por byte con A.1.
De 46 capturas, 44 coincidieron píxel por píxel. P01/panel cambió en la zona
de la ruta del proyecto temporal (0,11328 %) y P06/extensions en un rectángulo
de 2 × 16 píxeles (0,00313 %). Frente a VS Code, la mediana de píxeles
distintos se mantiene en 32,40 %. En el [informe de fase 7](parity/phase7/glow/results.csv)
solo cambia la cifra de P01/panel, de 42,87012 % a 42,92754 %. Se mantienen
las diferencias de entrada de P02/pinned, P04/filtered y P06/compose.

**Wayland y otros destinos.** En Weston 14.0.2 anidado sobre Xvfb, se inició
el editor sin `DISPLAY` con un archivo UTF-8 que contenía `👩🏽‍💻a`, CRLF y
`東京`. Con Ctrl+Inicio, Mayús+Derecha, X y Ctrl+S se sustituyó el emoji
completo por `x` y se conservaron los demás bytes. Ctrl+Z y Ctrl+S restauraron
el archivo original. Se verificaron los cuatro destinos de la ADR con
`cargo check --locked --workspace --all-targets --all-features --target <triple>`.
Persiste el aviso de `block 0.1.6` en macOS. Queda pendiente la matriz gráfica
completa en Wayland, macOS Intel y Apple Silicon y Windows 11.

### Integración continua

El [flujo Rust](.github/workflows/ci.yml) se ejecuta en pushes a `main`,
etiquetas y pull requests. En ramas y PR se omiten cambios exclusivamente
Markdown. Una actualización de un PR cancela la anterior. Cada entrega en
`main` conserva su propia evidencia.

**Uso de la cuota durante 7.6G.** Ejecutar primero las pruebas de
[AGENTS.md](AGENTS.md) y los recorridos afectados en el workspace.
En las entregas intermedias verificadas localmente, incluir `[skip ci]`
en el mensaje del commit que se publica directamente en `main`.
Comprobar el SHA remoto y registrar que se omitió la ejecución.
Reservar Actions para los cierres de etapa y las validaciones nativas
importantes, por ejemplo un cambio de ABI, de distribución o de entrada
específica de un sistema que el laboratorio local no pueda reproducir.
Agrupar los cambios pendientes en una ejecución completa sobre el SHA
que se quiera validar. Revisar el margen disponible antes de lanzarla.
Las comprobaciones de un PR con verificaciones requeridas deben poder
ejecutarse. La tabla siguiente describe las matrices cuando se activa CI.

| Caso | Máquinas de prueba |
|---|---|
| Corrección ordinaria | Linux x64, Windows x64 y macOS Apple Silicon |
| Cierre de etapa, etiqueta o ejecución manual | Las tres anteriores y macOS Intel |
| Cambios de dependencias, compilación, CI, código nativo o condiciones específicas de Apple o arquitectura | Las cuatro |
| Intervalo Git inaccesible | Las cuatro |

Para cerrar una etapa empezar el asunto del commit por `Fase` y su número,
por ejemplo `Fase 7.6A.3: separar el registro de documentos`. También se puede
anteponer `[ci full]`. En los PR se usa el título. Para comprobar una revisión
sin otro commit, elegir **Actions → Rust → Run workflow** y la rama deseada
o ejecutar `gh workflow run ci.yml --ref main`. Repetir un trabajo fallido
conserva el evento original. El [selector](scripts/ci_matrix.py) revisa el
intervalo completo de Git e incluye archivos eliminados o renombrados.

Linux concentra las pruebas de Python, formato, grafo de los cuatro destinos,
modelos aislados y laboratorio. Cada máquina ejecuta Clippy con todas las
características, pruebas del workspace y compilación nativa. La integración
con rust-analyzer se ejecuta en Linux y en todos los destinos de la matriz
completa. Se conservan las comprobaciones locales de [AGENTS.md](AGENTS.md)
y las validaciones gráficas de cada plataforma.

Los trabajos Rust y Qt [comprueban el sistema y el host de rustc](scripts/ci_host.py)
antes de compilar. Cada etiqueta exige su arquitectura y ABI. La prueba de
[instalación reubicada](parity/phase76g/diagnostic/README.md) en macOS y
Windows exige que el proceso Qt y el sistema coincidan con ese destino.
Linux usa el SDK en la CI y comprueba la reubicación por separado en Debian.

Para validar cambios importantes de distribución con la matriz completa,
usar `gh workflow run ci.yml --ref main -f packages=true`. Esta opción
añade la compilación release de egui y el
[ensayo de empaquetado](scripts/ci_packages.py) a los trabajos Qt de macOS y
Windows. Cada uno crea dos pares desde los mismos binarios, verifica los
archivos extraídos, compara los índices y comprueba el arranque de Qt desde
una copia reubicada. El trabajo anota la huella del índice y elimina los
archivos temporales. Consultar los [resultados por sistema](parity/phase76g/diagnostic/packages.md).
Los [textos de Qt Base](packaging/qtbase/README.md)
corresponden al SDK 6.8.2. El ensayo mide la repetibilidad del empaquetado
con entradas idénticas. Quedan por comprobar las compilaciones independientes,
la recuperación interactiva con egui y las instalaciones en equipos sin SDK.

Para comprobar una corrección exclusiva de un paquete en un SHA nuevo,
usar `gh workflow run ci.yml --ref main -f retry_package=windows-latest`.
También admite `macos-15` y `macos-15-intel`. Esta opción manual tiene
prioridad sobre `packages` y ejecuta la preparación, el trabajo Qt completo
del destino con la prueba de distribución y el resumen de consumo. Omite
el trabajo de Rust que ya se ejecutó en la matriz de referencia. Para
cerrar una etapa sigue siendo necesaria la matriz completa. Las opciones
manuales no cambian la selección automática de pushes y PR.

La caché de dependencias compiladas distingue sistema, arquitectura, versión
de Rust y entradas de Cargo. Solo se guarda desde `main` tras una validación
correcta. La primera ejecución por clave incluye el coste de poblarla.

**Seguimiento del consumo.** Abrir el resumen de la ejecución de Actions.
Para incluir la duración del propio resumen o revisar una ejecución cancelada,
usar GitHub CLI autenticada y Python 3.12 desde la raíz.

```sh
gh run list --workflow ci.yml --limit 5
python3 scripts/ci_usage.py 52894832335
```

Sustituir el número por el identificador de la ejecución. El [informe](scripts/ci_usage.py)
lee los tiempos de cada intento, descarta trabajos reutilizados y redondea
cada duración al minuto superior antes de sumar los minutos. En el repositorio
público los [runners estándar de GitHub](https://docs.github.com/en/billing/reference/actions-runner-pricing)
de esta matriz tienen cómputo gratuito. Los importes por trabajo representan
el equivalente bruto en privado. La facturación de la cuenta determina
el saldo, descuentos, almacenamiento y cargos. Revisar las tarifas al cambiar
los runners. Una ejecución bloqueada antes de arrancar carece de resumen.

En el repositorio privado, las seis últimas ejecuciones correctas anteriores a A.2.1
promediaron 0,564 USD por matriz completa, de los cuales 0,424 USD
correspondieron a Intel. A igualdad de tiempos, una corrección sin Intel
costaría unos 0,152 USD contando un minuto de Linux para cada uno de los
dos trabajos auxiliares. Contrastar esta previsión con las ejecuciones
reales tras llenar la caché.

### Registro de documentos, vistas y grupos

En 7.6A.3 se extrajo [vrs-workspace](crates/workspace/src/lib.rs).
Cada grupo conserva el orden visible y los recientes por separado. Al editar
se fijan las vistas previas del documento en todos los grupos. Al cerrar una
vista, solo se libera el documento si era la última. Las decisiones de
identidad y dependencia figuran en la [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76a3).

Las [pruebas del registro](crates/workspace/tests/workspace.rs) reproducen
P02, P03 y P05 sin ventana. Cubren también el cierre de un grupo anterior,
la reapertura con identidad nueva, los conflictos al guardar y la creación
de un documento vacío al cerrar la última pestaña. Ejecutar con
`cargo test --locked -p vrs-workspace`. El escritorio prueba los gestos,
el rechazo de un resultado de búsqueda del documento cerrado y la validez
del autocompletado al cambiar de vista.

**Resultados en Linux x64.** Pasaron 71 pruebas del workspace con
`--include-ignored`, incluida la integración con rust-analyzer, una prueba
Rust del laboratorio y 25 pruebas de Python. Pasaron formato, Clippy,
el verificador de arquitectura y `cargo check --locked --workspace
--all-targets --all-features` para los cuatro destinos de la ADR. En macOS
persiste el aviso de incompatibilidad futura de `block 0.1.6`.

**X11.** Se repitió el [control de partida](#control-de-partida) con el código
de A.3 sobre `3be8d1f` y el ejecutable con SHA-256
`2197f58741a9a23e81bbd8d3de8d8e2921fc5665e8aaff6cf11e72178af3706d`.
Pasaron los 46 pasos frente a la referencia. Respecto a A.2 coincidieron
todas las capturas y trazas de P02, P03 y P05. En el conjunto completo,
43 de las 46 capturas resultaron idénticas. Variaron P01/panel en la zona
de la ruta temporal (0,11406 %), P04/palette y P06/extensions en regiones
de 2 × 16 píxeles (0,00313 % cada una). En las trazas solo cambió el
identificador de ventana X11 de tres operaciones de redimensionado en P01.

**Wayland.** Se probó el cliente sin `DISPLAY` en Weston anidado sobre Xvfb.
Con 200 líneas de `👩🏽‍💻a` y CRLF se dividió el editor y se insertó `x` en la
línea 150 del segundo grupo. Se reemplazó el primer emoji desde el primero,
se deshizo desde el segundo y se comprobó el archivo guardado. Tras insertar
`y` al inicio y cerrar el primer grupo, el segundo guardó ambas inserciones.
Se compararon los bytes después de cada guardado. Quedan pendientes las
sesiones gráficas en Wayland real, ambos macOS y Windows 11.

### Comandos y contextos de teclado

En 7.6A.4 se extrajo [vrs-commands](crates/commands/src/lib.rs). Su única
dependencia directa es `vrs-editor`. La [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76a4)
delimita el registro, la resolución y el adaptador de entrada. La paleta,
el acceso rápido y el autocompletado utilizan la misma navegación de listas.
El teclado y la paleta pueden abrir la lista de atajos mediante el comando
`workbench.action.openGlobalKeybindings`.

Las [pruebas sin ventana](crates/commands/tests/shortcuts.rs) se ejecutan con
`cargo test --locked -p vrs-commands`. Cubren los modificadores de Linux,
Windows y macOS, el foco, las acciones de P04 y P06 y la prioridad del segundo
atajo sobre Guardar. La espera de cuatro segundos termina con Escape, una
tecla incorrecta, pérdida de foco o composición. Al expirar, la siguiente
pulsación vuelve a resolverse de forma independiente. Los atajos con
modificadores ajenos a la combinación ya no se interpretan como pulsaciones
simples de edición. Ctrl+Tab, Ctrl+G y Ctrl+Espacio conservan Control también
en macOS. La ejecución de efectos y la traducción de eventos físicos siguen
en el escritorio.

**Resultados locales.** En Linux x64 pasaron las 81 pruebas del workspace
con `--include-ignored`, incluida la integración con rust-analyzer, una
prueba Rust del laboratorio y 26 de Python. Pasaron formato, Clippy,
actionlint, las reglas de arquitectura y `cargo check --locked --workspace
--all-features --all-targets` en los cuatro destinos de la ADR. Se mantiene
el aviso de incompatibilidad futura de `block 0.1.6` en ambos macOS.

**X11.** Se repitió el [control de partida](#control-de-partida) sobre
`0acf95a` con los cambios de A.4 y el ejecutable de SHA-256
`f3caca168d6baf4f00e70e626b66dfee9edd39a81942d2592c244a1bf085989e`.
Pasaron los 46 pasos. En P04, cancelar dejó activo A y confirmar abrió
`c.txt`. En P06, Extensiones y el retorno al editor conservaron `BASE`
en el portapapeles. Cortar copió `001` y Deshacer restauró el texto.
Frente a A.3, las trazas coincidieron salvo por el identificador X11
al redimensionar en P01. Coincidieron 43 de las 46 capturas. Variaron
P01/panel en la ruta temporal (0,11455 %), P04/palette (0,00098 %)
y P06/chord (0,00176 %) en las barras de desplazamiento de las listas.
El registro ahora incluye la propia lista de atajos. Sigue pendiente la
paridad visual con VS Code. En P06/chord difiere el 81,96289 % de píxeles.

**Wayland.** En Weston anidado sobre Xvfb, con el cliente sin `DISPLAY`,
se repitieron la edición de la línea 150, el deshacer compartido y el cierre
de grupo de A.3. Se canceló una consulta rápida, se seleccionó la primera
letra, se abrió Extensiones y se volvió con Ctrl+1. Se comprobaron los bytes
guardados tras cortar y después de deshacer, abrir los atajos con Ctrl+K
Ctrl+S, salir con Escape y volver a guardar. Quedan pendientes las sesiones
gráficas de Wayland real, macOS Intel y Apple Silicon y Windows 11.

### Servicios sin interfaz

En 7.6A.5 se extrajo [vrs-services](crates/services/src/lib.rs). El
[adaptador de escritorio](crates/desktop/src/lsp/mod.rs) conserva el dibujo,
los diálogos y los repintados. La [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76a5)
describe las dependencias y las alternativas consideradas.

- [Búsqueda](crates/services/src/search.rs) procesa hasta 128 mensajes por
  consulta al canal y mantiene el límite de 2.000 resultados. Cancelar
  desconecta al productor. Para seleccionar una coincidencia de una pestaña
  se exigen la misma identidad y revisión. Para archivos en disco se
  comprueban la ruta y el texto al abrirlos. El [acceso rápido](crates/services/src/files.rs)
  combina las rutas abiertas con las encontradas en la carpeta.
- [LSP](crates/services/src/lsp/mod.rs) gestiona versiones, plazos y reintentos.
  Las pruebas inyectan mensajes por canales en memoria. Comprueban respuestas
  sustituidas, cambios de selección y vista, edición seguida de deshacer,
  diagnósticos desactualizados y sugerencias caducadas al aceptarlas. El
  [transporte](crates/services/src/lsp/transport.rs) señala la llegada de
  datos y errores. El adaptador decide cómo despertar la ventana.
- [Extensiones](crates/services/src/extensions.rs) conserva el catálogo si
  falla una reimportación, resuelve temas y expande fragmentos del lenguaje
  activo. Se mantiene el [lector declarativo](crates/extensions/src/lib.rs)
  y los comandos de terceros permanecen inactivos.

**Verificación local.** Ejecutar `cargo test --locked -p vrs-services
-p vrs-extensions` para probar los servicios y el lector sin ventana.
En Linux x64 pasaron las 88 pruebas del workspace con `--include-ignored`
(incluidas 13 de servicios), la prueba Rust del laboratorio y 27 de Python.
La [integración con rust-analyzer](FASE4.md#prueba-de-integración) verificó
diagnósticos, desconexión y reinicio, completado y salto a la definición.
Pasaron formato, Clippy, actionlint, las reglas de arquitectura y
`cargo check --locked --workspace --all-targets --all-features` para los
cuatro destinos de la ADR. Persiste el aviso de incompatibilidad futura
de `block 0.1.6` en ambas arquitecturas de macOS.

**X11.** Se repitió el [control de partida](#control-de-partida) sobre
`a2c1b0d` con los cambios de A.5 y el ejecutable de SHA-256
`c93a5de4da12d256a3ebbda74c3c2b7a0fc0e6c722ecaa82cc38fabe00e48e77`.
Pasaron los 46 pasos. Frente a A.4 coincidieron las seis trazas completas
y 45 capturas. Solo varió la zona de la ruta temporal de P01/panel
(0,11445 %). Frente a VS Code persisten las diferencias de A.4 en
P04/query-open (34,65381 %) y P06/extensions (33,15557 %).

**Wayland.** En Weston anidado sobre Xvfb se inició el cliente sin
`DISPLAY` con `--extension examples/aurora`, una carpeta y un archivo
de 200 líneas Unicode con CRLF. Se repitieron los gestos de A.4. Además
se abrió `demo.rs` con Ctrl+P, se expandió `hola` con Tab y se verificó
en disco `println!("Hola 🌍");` tras la línea inicial con CRLF. Se hizo
una búsqueda de proyecto y, tras salir con Escape, Deshacer y Guardar
recuperaron el prefijo original. Siguen pendientes las sesiones gráficas
en Wayland real, macOS Intel y Apple Silicon y Windows 11.

### Coordinación de documentos

En 7.6A.6 [vrs-app](crates/app/src/lib.rs) gestiona las solicitudes de
apertura, guardado y cierre. [El explorador](crates/app/src/project.rs)
lee la nueva raíz antes de sustituir la anterior. El menú, la paleta y los
atajos pasan por el mismo [despacho](crates/desktop/src/commands.rs).
[El adaptador](crates/desktop/src/documents.rs) traduce efectos en diálogos
y comandos de ventana. El dibujo se trasladó a [frame.rs](crates/desktop/src/frame.rs).
Véase la [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76a6).

**Pruebas.** `cargo test --locked -p vrs-app` cubre lectura por demanda,
reapertura, guardado con CRLF, cancelación, destino inválido, respuestas
tardías, cambios después de descartar, cierre de varias pestañas y última
vista compartida. egui comprueba el veto al cierre nativo y la vuelta a
la edición tras Escape. En Linux x64 pasaron 93 pruebas del workspace
con rust-analyzer, la prueba Rust del laboratorio, 28 de Python, formato,
Clippy, actionlint, el grafo y la comprobación de los cuatro triples con
todas las características. Continúa el aviso de `block 0.1.6` en macOS.

**X11.** Se repitió el [control de partida](#control-de-partida) sobre
`5bf2caa` con los cambios de A.6, SHA-256 del ejecutable
`d3236b218a38d371d09805d4f97c9ee961486653ed32d456254c7d0f44acfa76`.
Pasaron los 46 pasos. Coincidieron las seis trazas y 45 capturas con A.5.
Solo cambió la zona de la ruta temporal de P01/panel (0,00527 %).
Frente a VS Code siguen las diferencias de P04/query-open (34,65381 %)
y P06/extensions (33,15557 %).

**Wayland.** Se repitió el recorrido de A.5 en Weston anidado sin
`DISPLAY` en el cliente. Tras editar de nuevo se pulsó Ctrl+W, Escape
y Ctrl+S. El archivo conservó el CRLF y el texto final `holax`.
Pendientes las sesiones gráficas en Wayland real, macOS Intel y Apple
Silicon y Windows 11.

### Validación de la extracción

El [informe de 7.6A.7](parity/phase76a/README.md) detalla la auditoría,
los resultados por plataforma, el procedimiento reproducible y las
[muestras de escritorio](parity/phase76a/samples.json) de antes y después
de la extracción. La CI de A.6
validó el código nativo de `81691b4` en los cuatro runners de la matriz.
Los resultados de egui sirven de control para 7.6B a G. El cambio de
interfaz predeterminada sigue sujeto a la validación por destino.

## Fase 7.6B

[Compilación, pruebas y resultados del primer ejecutable](qt/README.md).
Se reutilizó el mecanismo de enlace de 7.5 con una sesión de producto
y filas visibles. `vrs-qt` permite inspeccionar un archivo y el progreso
de indexación. Las operaciones de escritura y grupos se conectarán en C.
La [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76b)
describe la propiedad de la sesión y la excepción de CXX.

## Fase 7.6C

[El editor Qt](qt/editor.cpp) usa QAbstractScrollArea, QPainter y
QTextLayout. La misma disposición sirve para pintar, situar el cursor
y seleccionar con el ratón. El [puente](crates/qt-bridge/src/panes.rs)
consulta los dos extremos de la selección y las filas visibles por
identidad de vista. Véanse la [ADR](docs/adr/0001-responsabilidades.md#aplicación-en-76c)
y las [instrucciones de edición](qt/README.md#edición-y-grupos).

**Validación.** En Linux x64 pasaron 98 pruebas del workspace con
rust-analyzer, una del laboratorio, 35 de Python, formato, Clippy, grafo
y actionlint. Se comprobó el workspace completo en Linux y, sin la
biblioteca CXX que exige el compilador nativo, los triples de macOS y
Windows MSVC. Persiste el aviso de incompatibilidad futura de `block 0.1.6`
en macOS. CTest y las sesiones de Linux verificaron P05, selecciones,
deshacer, cierre cancelado, guardado fallido y edición durante el indexado.
Se conservan [las siete capturas, las trazas y las diferencias](parity/phase76c/README.md).
La interfaz de control egui pasó los 46 pasos. Coincidieron las seis trazas
y 45 capturas frente a A.7. Solo cambió la zona de la ruta temporal de
P01/panel (0,12207 %).

**CI.** La primera matriz con Qt
pasó en Linux, Windows y macOS Intel y Apple Silicon. De los 0,996 USD
brutos estimados, 0,414 USD correspondieron a los trabajos de Qt. Desde C
se guarda también la caché de dependencias de Cargo del puente por sistema
y arquitectura. Es independiente del SDK y del workspace de pruebas de Rust.

## Fase 7.6D

El [marco de Qt](qt/shell.cpp) integra título, actividad, explorador,
grupos, paneles y estado. La [ADR](docs/adr/0001-responsabilidades.md#aplicación-en-76d)
describe las identidades y el modelo. Se pueden abrir carpetas y archivos
como se explica en [navegación](qt/README.md#ventana-y-navegación).

En Linux x64 pasaron 100 pruebas del workspace incluido rust-analyzer,
una del laboratorio, 37 de Python, formato, Clippy, grafo y actionlint.
Se comprobó el workspace completo para Linux y los triples macOS Intel,
Apple Silicon y Windows MSVC sin el puente que requiere el SDK nativo.
Se mantiene el aviso futuro de `block 0.1.6` en macOS. Las tres pruebas
CTest pasaron en offscreen y se repitieron en X11 y Wayland anidado.

Se registran [30 pasos de Qt, diferencias por región y límites](parity/phase76d/README.md).
Los cuatro casos siguen parciales. El control egui recorrió los 46 pasos
en X11. Frente a C coincidieron las trazas al normalizar el identificador
de ventana y 45 capturas exactas. P01/panel varió un 0,00508 % en la ruta
temporal.

La matriz de C
pasó los diez trabajos con un coste bruto estimado de 0,804 USD según
`scripts/ci_usage.py`. Las sesiones gráficas de macOS y Windows 11, Wayland
real y los lectores de pantalla permanecen pendientes.

## Fase 7.6E

El [adaptador de entrada](qt/input.cpp) integra portapapeles, composición
provisional por vista y comandos por contexto. El [selector](qt/picker.cpp)
permite buscar archivos y comandos, saltar a una línea y consultar
atajos. La vista de Extensiones conserva la selección al recibir el foco.
La conexión de los servicios de lenguaje e importación queda para F.
Véanse la [ADR](docs/adr/0001-responsabilidades.md#aplicación-en-76e) y
las [instrucciones](qt/README.md#entrada-y-accesibilidad).

Se ejecutaron los [46 pasos con Qt](parity/phase76e/README.md). En una
sesión aparte se comprobó el foco con Orca.
Los seis casos permanecen parciales. Las cuatro pruebas de Qt pasaron
con offscreen, xcb sobre Xvfb y Weston anidado. El control egui pasó los
46 pasos en X11. Respecto a D coincidieron las trazas normalizadas y 41
capturas. En P06 cambiaron la selección tras deshacer y el texto tras
componer. También variaron la ruta temporal en P01 y el cursor de los
filtros en P04 y P06.

En Linux pasaron 103 pruebas de Rust con rust-analyzer, una del laboratorio,
38 de Python, formato, Clippy, grafo y actionlint. La comprobación local
incluye el puente para Linux. Los triples de macOS x64, arm64 y Windows
MSVC excluyen el puente por los SDK. Persiste el aviso de incompatibilidad
futura de `block 0.1.6` en macOS. El último control de costes de la
matriz de D
registró 0,592 USD brutos estimados en diez trabajos correctos.

En la primera CI de E
pasaron los cuatro trabajos de Rust y los de Qt en Linux y ambos macOS.
En Windows falló la compilación de Qt antes de CTest. Coste bruto estimado
de la ejecución completa de Actions, 0,938 USD. Sin acceso al registro de
MSVC se reprodujo en Linux con C++17 estricto un error en la captura de
la lambda del texto accesible. Se enumeraron sus tres capturas y se
activó la comprobación estricta en CMake. El binario de Linux conservó
el SHA-256 registrado y pasaron de nuevo las cuatro pruebas en los tres
entornos de Linux. La CI incluye ahora anotaciones de compilación y enlace
de MSVC y una prueba de su formato. Falta confirmar la corrección en Windows.

## Fase 7.6F

La ventana Qt integra búsqueda en archivo y carpeta, diagnósticos del
archivo activo, navegación a definición, autocompletado, resaltado
incremental de Rust y recursos declarativos. Consultar los
[atajos](qt/README.md#servicios), la [decisión de arquitectura](docs/adr/0001-responsabilidades.md#aplicación-en-76f)
y la [comparación con egui](parity/phase76f/README.md). El cliente LSP
requiere inicio explícito. Scripts y comandos de extensiones quedan inactivos.

En Linux pasaron 106 pruebas de Rust con rust-analyzer, 39 pruebas Python,
la prueba del laboratorio, formato, Clippy, grafo, compilaciones y actionlint.
Las siete pruebas Qt pasaron sin pantalla y con los complementos xcb
sobre Xvfb y Wayland sobre Weston anidado. La CI de Rust incorpora el
servidor real para el puente. CTest permite activar por separado la
prueba de ventana con rust-analyzer en equipos con las herramientas instaladas.

La comprobación cruzada para Windows MSVC y ambos macOS excluye el
puente por los SDK nativos. Persiste en macOS el aviso de incompatibilidad
futura de `block 0.1.6`. Están pendientes la verificación nativa de CI,
las sesiones gráficas reales y la validación de G. Se conserva egui
como interfaz predeterminada y de recuperación.

## Fase 7.6G en curso

La [prueba del selector de sangría con Orca](parity/phase76g/indent-width/README.md#foco-y-lectura-de-las-listas)
comprueba los nombres anunciados al cambiar de lista y la vuelta al editor
al confirmar o cancelar. Se añadió además una [prueba de solapamiento](parity/phase76g/middle-close/CLIP.md#flechas-de-desplazamiento-y-accesibilidad)
entre cierres y flechas al consultar la barra por accesibilidad.

La [lectura de líneas vecinas](parity/phase76g/reader-lines/adjacent.md)
usa el índice UTF-16 sin copiar el documento completo. En Linux, con
10 MiB de líneas cortas, pedir la anterior y la siguiente pasó de 12,97
y 12,88 ms a 2,39 y 2,32 µs de mediana. La línea actual corta pasó
de 2,40 a 2,47 µs. Se verificaron los extremos contra Qt y diez anuncios
de Orca en Xvfb y Weston anidado. Queda pendiente la escucha física.

La [repetición de Windows](parity/phase76g/columns/README.md#repetición-nativa-en-windows)
de `20cba19` pasó tras ajustar los mínimos de las vistas. En Linux,
los 46 pasos en Xvfb y Sway y la recuperación en Debian sin SDK con dos
versiones de egui pasaron sus comprobaciones de estado. Las seis
comparaciones visuales siguen parciales. Los paquetes de macOS se
comprobaron con [la revisión previa](parity/phase76g/ime-scroll/README.md#primera-matriz-nativa).

El [ensayo de dos monitores](parity/phase76g/ESCALA.md#ida-y-vuelta-entre-dos-monitores)
verifica la ida y el regreso de la misma ventana sin guardar nombres
de pantallas. Se comprobó con salidas virtuales de Sway. En la
[prueba de columnas](parity/phase76g/columns/README.md#mínimo-del-explorador-en-windows)
se reprodujo en Wine el fallo de MSVC al calcular el ancho mínimo del
explorador con extensiones ocultas.

El [cursor del método de entrada](parity/phase76g/ime-scroll/README.md)
permanece visible al componer en el extremo de una línea larga.
Se verificaron los rectángulos enviados a Sway con Qt 6.8.2 y 6.10.3.
En Wine se corrigió la selección con una fuente de sustitución.
Faltan las pruebas con los métodos de entrada y fuentes de los equipos reales.

En [P01](parity/phase76g/columns/README.md) se corrigió el reparto
de espacio al redimensionar después de arrastrar un separador. Coinciden
los límites del editor en siete estados con Xvfb y Sway anidado.
En ventanas muy pequeñas siguen influyendo los mínimos de Qt.

En [P06](parity/phase76g/shortcut-size/README.md) la tabla de atajos
admite maximizar y restaurar con el botón y con doble clic en la cabecera.
Se contrastaron siete estados en Xvfb y Sway anidado. Siguen abiertos
el catálogo, las diferencias de dibujo y la validación en equipos físicos.

La [lectura accesible por línea](parity/phase76g/reader-lines/README.md)
transfiere por CXX solo la línea solicitada, incluidos los caracteres
del salto. En Linux con Qt 6.8.2 y archivos de 10 MiB, la mediana de
la consulta pasó de 13,25 ms a 2,37 µs en líneas cortas y de 13,04 ms
a 82,19 µs en líneas largas. Falta la medición del recorrido completo
con lectores en los cinco destinos.

La [consulta accesible por carácter](parity/phase76g/reader-lines/characters.md)
usa la línea que contiene el grafema y consulta la vecina al cruzar el
salto. En archivos Unicode de 10 MiB, la mediana de la lectura directa del
grafema actual bajó de 84,21 ms a 6,25 µs en líneas cortas y de 82,71 ms
a 199,87 µs en largas. La prueba de AT-SPI revisa también los grafemas
anterior y siguiente al cambiar de pestaña. Faltan las sesiones físicas.

La [lectura por palabra y oración](parity/phase76g/reader-lines/words.md)
evita bloqueos al consultar los extremos del documento en Qt 6.8.2.
En 10 MiB la mediana de la consulta directa de palabra bajó de 97,56 ms
a 3,64 µs en líneas cortas y de 91,94 ms a 223,71 µs en largas.
Se comprobaron 150 respuestas de AT-SPI en Xvfb y Weston anidado.
La [matriz nativa de `3d13abb`](parity/phase76g/reader-lines/words.md#matriz-nativa)
pasó los diez trabajos. En Debian 13 se verificó además la recuperación
del archivo con egui de `9dcced9` en ambos perfiles de Linux.

La [prueba de texto y selección](parity/phase76g/LECTORES.md) contrasta
el control de Qt con AppKit y UI Automation al cambiar de pestaña y
volver al documento anterior. En `6d7d626` pasaron los diez trabajos,
incluidas ambas arquitecturas de macOS y Windows con MSVC. En Linux,
Orca y eSpeak NG completaron los 30 anuncios previstos en Xvfb y
Weston anidado. Queda pendiente la escucha en los cinco escritorios.

La [matriz por destino](parity/phase76g/README.md) registra los paquetes de
prueba, licencias pendientes y recuperación de archivos guardados desde
Qt mediante egui y viceversa. Se comprobó la integridad en X11 sobre Xvfb
y Wayland con Weston anidado. CMake prepara la instalación y la CI incluye
una inspección estructural del resultado. La [primera ejecución de la versión
integrada](parity/phase76g/README.md#integración-continua) pasó en Linux.
Windows superó la compilación y las pruebas, pero falló la instalación.
En macOS fallaron las pruebas de Rust y CTest en las dos arquitecturas.
Los artefactos se mantienen para validación interna. No se autoriza el
cambio predeterminado ni la retirada de egui.

En la [matriz de integración de 4a58558](parity/phase76g/README.md#integración-continua)
pasaron los dos trabajos de Linux y los dos de Windows, incluido el
arranque con MSVC desde la instalación reubicada. En macOS se aisló
un fallo al pulsar Intro en los resultados de búsqueda. La ventana
procesa ahora esa tecla explícitamente, incluido el teclado numérico.
Se mantiene la comprobación de F12 con rust-analyzer en los dos Mac.
En dacaa96
pasaron Rust y CTest en los cuatro runners. En ambos Mac falló la
inspección posterior a la instalación, antes del arranque reubicado.
La [sonda Mach-O](parity/phase76g/macos/README.md) reprodujo el fallo de
resolución de QtWidgets al omitir la ruta relativa a los frameworks en
el ejecutable. La instalación de macOS la establece en CMake.

La matriz de 0159f7b
completó los diez trabajos. Pasaron Rust y Qt en los cuatro runners,
incluido el arranque del paquete reubicado en Windows con MSVC y en
ambas arquitecturas de macOS con Cocoa. Sigue pendiente la validación
en los cinco escritorios físicos y en instalaciones independientes.

Dos [compilaciones limpias](parity/phase76g/rebuild/README.md) de la
misma revisión en rutas distintas del mismo anfitrión Debian produjeron
paquetes idénticos para Qt y la versión de recuperación. Se verificaron
ambos pares en instalaciones aisladas sin SDK, en Xvfb y con Weston anidado.

El [ensayo de paquetes para macOS](parity/phase76g/macos/README.md#paquetes-internos-de-macos)
compara dos empaquetados por arquitectura, incluidos enlaces relativos,
nombres Unicode y permisos. Las sondas sustituyen a los ejecutables de
VRS en Linux. Quedan pendientes la firma y la ejecución nativa en Intel
y Apple Silicon y nueve avisos del editor de recuperación en cada destino.

Los [ZIP portátiles de Windows](parity/phase76g/windows-zip/README.md)
separan el paquete de Qt del de recuperación. En MinGW se reprodujeron
ambos ZIP a partir de los mismos binarios. Se verificaron tres recorridos
de recuperación en Wine. Queda repetir el proceso con MSVC en Windows 11.

El [ensayo de empaquetado para Arch](parity/phase76g/arch/README.md)
compara el contenido instalado y los metadatos de dos compilaciones.
Comprueba la recuperación con el ejecutable extraído de makepkg.
El [ciclo de pacman en una raíz temporal](parity/phase76g/arch/README.md#instalación-cambio-de-versión-y-retirada-con-pacman)
probó actualización, vuelta atrás y retirada bajo Xvfb y Weston. Se
recuperó un documento de Qt con el egui y el Qt anteriores. Falta la
instalación nativa con dependencias de Arch y Hyprland en Omarchy.

El [ensayo de teclado con paquetes locales](parity/phase76g/host/README.md)
permite comprobar tres ediciones sucesivas en cada escritorio sin compilar
egui. Se compara el contenido guardado al cerrar cada proceso. El mismo
[paquete local de Arch](parity/phase76g/pkg-recovery/README.md) sirve
para la prueba independiente de recuperación con egui. Ambos informes
identifican el archivo comprimido y el ejecutable de Qt.
La [prueba combinada](parity/phase76g/paired-keys/README.md) permite
hacer ambos recorridos con una misma instalación verificada y un solo
informe. Se contrastaron las huellas de los guardados en Xvfb, Weston
anidado y Wine. Siguen pendientes las sesiones en equipos físicos.

Una [sonda Mach-O](parity/phase76g/macos/README.md) permitió probar en Linux
el verificador de paquetes de macOS para Intel y Apple Silicon. Detectó una
dependencia indirecta ausente, arquitecturas incompletas y rutas absolutas
del SDK. Faltan instalaciones nativas de VRS en ambos destinos.

El [desplazamiento en grupos de P05](parity/phase76g/scroll/README.md)
conserva la fracción de fila visible al cambiar de pestaña y cancelar
Ctrl+G. Tras el salto a la línea 150 la diferencia del editor bajó
de 13,690 a 10,215 % en Xvfb y de 14,856 a 11,456 % en Sway anidado.
El [ensayo de rueda](parity/phase76g/scroll/RUEDA.md) verifica el destino
de cada giro y registra la latencia y la memoria de ambos ejecutables.
La [prueba de la barra](parity/phase76g/scroll/track/README.md) verifica
el salto directo y el arrastre en los dos ejes. Los cinco gestos verticales
coincidieron con la referencia en Xvfb y Sway anidado.
La [medición de pintura](parity/phase76g/scroll/PINTURA.md) separa
la espera de Qt del dibujo y compara el coste de pedir al puente solo
las filas nuevas al desplazar la vista.

El [inventario de avisos de Rust](parity/phase76g/notices/README.md)
cubre los cuatro destinos de Cargo y el ensayo de Windows GNU. Los
[avisos de winapi para MinGW](packaging/recovery/README.md#paquetes-sin-revisión-de-cargo)
se recuperaron tras cotejar los 1419 archivos originales con el repositorio.
Siguen pendientes nueve entradas de egui en cada arquitectura de macOS.
Se repitió el empaquetado y la recuperación en Debian con los textos
corregidos.

El [guardado desde dos ventanas](parity/phase76g/conflicts/README.md)
detecta si otra instancia modificó o borró el archivo. Se comprobó la
recuperación en otra ruta y se midió el tiempo de apertura y guardado
hasta 50 MiB. La [reserva durante el guardado](parity/phase76g/concurrency/README.md)
evitó la pérdida de ediciones en 48 pares de procesos de VRS en Linux
y Wine. Otros programas pueden escribir entre la lectura y el reemplazo.
La [prueba del conflicto con Orca](parity/phase76g/conflicts/LECTOR.md)
verifica el error al guardar, el intento al cerrar y la confirmación del
reintento. Se comprobó la conservación de los dos textos en Xvfb y en
Weston anidado con Qt 6.8.2 y 6.10.3.

Se verificó la [sustitución de Qt sin recompilar](parity/phase76g/runtime/README.md)
en Linux con dos versiones de las bibliotecas y tres repeticiones por
perfil. Se conservó el mismo ejecutable y se compararon los bytes
guardados en los doce recorridos de recuperación.
Al ampliar la [prueba de sustitución](parity/phase76g/runtime/README.md#metadatos-de-qt-en-linux)
a toda la suite de Qt se corrigieron las copias de metadatos en Linux.
Pasaron 19 pruebas con cada juego de bibliotecas, incluido el arranque.
Se repitió con [Clang 19](parity/phase76g/runtime/clang/README.md).
En Xvfb y Sway anidado, las 92 capturas coincidieron con GCC al mantener
Qt 6.8.2. Con Qt 6.10.3 cambiaron 40 capturas por perfil, sobre todo
la tabla de atajos. El [comparador de recuperación](scripts/check_qt_swap.py)
verificó los 18 guardados en Xvfb y Weston anidado, incluida la vuelta
a las bibliotecas del sistema. Esta entrega intermedia se valida en el
workspace y omite Actions con `[skip ci]`.

Se corrigieron los [desplazamientos de los cierres y la tabla de atajos](parity/phase76g/runtime/estilo.md).
Con el mismo editor y las dos versiones de Qt coincidieron 46 de 46
imágenes en Sway anidado y 45 de 46 en Xvfb. La diferencia de 14
píxeles en el cursor de P04 desapareció al repetirlo. Los 16 estados
del puntero sobre las pestañas coincidieron en ambos perfiles.
Los seis casos siguen parciales frente a VS Code.

Se probó también una [compilación modificada de Qt Core](parity/phase76g/swap/README.md)
con Windows GNU bajo Wine. El diagnóstico registra la versión en uso y
los hashes de los módulos del paquete. Se incorporó la comprobación de
sustitución y restauración para Windows MSVC y macOS. Sigue pendiente
su ejecución en los tres destinos nativos.

El [recorrido guiado de recuperación](parity/phase76g/guided/README.md)
comparte el caso de prueba con los ensayos de Linux y Wine. Valida el
resultado de las ediciones sin instalar herramientas de compilación en
el escritorio. Quedan pendientes Windows 11 y ambos macOS nativos.

El [diagnóstico de instalación](parity/phase76g/README.md#arranque-desde-otra-ubicación)
comprueba el arranque desde una copia reubicada y el guardado de un
documento temporal. Se verificó en Linux. La CI de macOS y Windows
incluye ahora la prueba con los módulos de Qt de la instalación.

Se repitió la [instalación sin SDK en Debian 13.8](parity/phase76g/debian13/README.md)
en tres contenedores nuevos, sin red durante la prueba. Los nueve arranques
reubicados y los seis recorridos de recuperación en Xvfb y Weston anidado
dieron los mismos resultados en todas las repeticiones. Siguen pendientes
las comprobaciones en escritorios físicos independientes.

El [ensayo entre revisiones](parity/phase76g/rollback/README.md) prueba
si egui de una versión anterior puede abrir y editar el documento de Qt.
Conserva ambos pares de paquetes intactos, identifica los dos ejecutables
y compara cada guardado con el recorrido de una sola revisión. En Debian
13.8 sin SDK se recuperó el texto exacto en Xvfb y Weston anidado.

Se incorporó la [comprobación cruzada de Windows GNU](parity/phase76g/mingw/README.md)
desde Linux. Incluye el puente CXX y los objetos de Qt con MinGW x64
POSIX. La comprobación cruzada de Windows MSVC sigue limitada a Rust
sin el puente. Hay que confirmar el enlace, las pruebas y la instalación
de la revisión integrada en Windows 11 con MSVC.

El [despliegue de Windows](parity/phase76g/windows/README.md) instala
Core, Gui, Widgets y el complemento de plataforma desde los destinos de
CMake del SDK seleccionado. MSVC y el ensayo cruzado comparten esa regla.
Queda por verificar la nueva instalación con Visual Studio, la ejecución
sin SDK en Windows 11 y la recuperación en hardware nativo.

En el [ensayo de Windows GNU bajo Wine](parity/phase76g/wine/README.md)
se corrigieron un error de posicionamiento de emoji en Qt y un cierre
de egui al faltar fuentes. Los tres recorridos de recuperación dieron
los mismos bytes que los controles en Linux X11 y Wayland. Esta evidencia
corresponde a Wine sobre Linux.

El [ensayo de lenguaje en Wine](parity/phase76g/wine/LENGUAJE.md)
añade las herramientas de Windows GNU. Pasaron los 18 casos del puente
y los 14 de Qt con el servidor real habilitado. Se reprodujo una excepción
de rustc con los canales cerrados en un control independiente. Falta
comprobar los procesos auxiliares y la entrada rápida en Windows 11.

Se aisló [el ciclo de vida de cada servidor](parity/phase76g/wine/LENGUAJE.md#cierre-por-sesión).
Al cerrar una sesión se detienen también los auxiliares de su grupo.
Se comprobó el aislamiento entre dos sesiones y se repitió la integración
con rust-analyzer en Xvfb, Weston anidado y Wine. Se mantiene pendiente
la verificación nativa en macOS y Windows 11.

La [comparación de motores de fuentes](parity/phase76g/wine/FUENTES.md)
detectó solicitudes de varios TiB al dibujar Noto Color Emoji con el
motor predeterminado de Wine. Se eligió FreeType solo para el laboratorio
y se repitieron la instalación, las pruebas y la recuperación. En Windows
11 queda por medir la memoria con el motor nativo y con ambas familias
de emoji.

La [comparación en Xvfb](parity/phase76g/RENDIMIENTO.md) registra la
primera edición, latencias de teclado, desplazamiento, CPU y RSS de las
tres aplicaciones con perfiles nuevos y reutilizados. La reutilización de
geometría reduce la demora de Qt en el corpus repetitivo. La
[composición progresiva de columnas](parity/phase76g/RENDIMIENTO.md#composición-progresiva-de-columnas)
reduce la demora con fragmentos distintos. Sigue pendiente reducir el
trabajo fuera de pantalla y validar el rendimiento en máquinas reales.

La [caché de glifos](parity/phase76g/glyphs/README.md) permite liberar
segmentos de columnas ocultas aunque la fila siga en pantalla. Se
conservan las coordenadas para el desplazamiento y se vuelve a componer
el texto al necesitarlo. Las líneas con dirección mixta o formatos
todavía requieren composición completa. La medición progresiva de
[tabulaciones iniciales](parity/phase76g/row-widths/TABULADORES.md)
se amplió a las [tablas de texto plano](parity/phase76g/row-widths/TABLAS.md).
Los cortes después de una parada conservan la cuadrícula. Una celda muy
larga todavía puede requerir trabajo síncrono.

El [acceso al texto de las filas visibles](parity/phase76g/rows/README.md)
evita contar los grafemas de toda la ventana para pintar y resaltar en Qt.
La navegación sigue usando posiciones en grafemas. La comparación separa
el coste del modelo del tiempo observado desde la pulsación hasta el
cambio de imagen. El [ensayo de búsqueda de saltos](parity/phase76g/rows/scan/README.md)
mide el uso del índice en los límites de bloque y la separación de filas
en documentos Unicode de 10 MiB.

La [medición de edición y Fin](parity/phase76g/rows/keys/README.md) separa
el avance periódico del índice del trabajo necesario para cada tecla. Las
vistas de un mismo documento comparten un único turno y el modelo usa las
posiciones en grafemas del índice para Inicio y Fin.
El [ensayo de repintado durante la indexación](parity/phase76g/rows/paint/README.md)
mide el tiempo hasta descubrir todas las filas, la CPU y el desplazamiento
antes de terminar, con y sin escritura.
La [prueba con 40 teclas](parity/phase76g/rows/latency/README.md) compara
la entrega de la tecla, la espera y la pintura con una carga fija.
La [medición de CPU del hilo](parity/phase76g/rows/thread/README.md)
repite el caso de X11 y contrasta el fondo opaco en los dos perfiles de Linux.

La [actualización de una sola fila](parity/phase76g/single-row/README.md)
limita las copias entre Rust y Qt al editar texto sin resaltado. Compara
dos versiones con archivos Unicode de 10 MiB y comprueba la edición y
el deshacer en dos vistas del mismo documento.

La [reutilización de anchos](parity/phase76g/row-widths/README.md)
conserva el alcance de la barra al editar el inicio de una línea larga
ya medida. Se contrastan la posición del cursor, la selección y el tiempo
de saltar al final tras insertar texto o deshacer.

El [desplazamiento horizontal](parity/phase76g/hscroll/README.md)
conserva la posición mientras Qt mide una línea larga. Al dividir el
editor o sustituir la línea, la barra desaparece si cabe el texto.
El ensayo contrasta el archivo guardado con su reapertura en X11 y Wayland.

La [medición de anchos con emoji](parity/phase76g/widths/README.md)
reutiliza fragmentos Unicode entre identificadores distintos. La selección
se dibuja con los segmentos originales para conservar la altura que
determinan las fuentes de reserva. Se mide por separado la CPU durante
la edición y tras 35 segundos sin entrada.

La [medición en Wayland anidado](parity/phase76g/RENDIMIENTO.md#medición-en-wayland-anidado)
cubre otros 216 arranques y 4320 teclas. Qt redujo la mediana por tecla y
el pico de RSS frente a egui y VS Code en las 24 condiciones. Se conservan
las diferencias de AvPág y del percentil 95 para contrastarlas en hardware.

En [dos ventanas de X11](parity/phase76g/SELECCION.md) se comprobó la
selección primaria, el botón central, el portapapeles independiente y
la cancelación del acorde al desactivar la ventana. Los cambios breves
de foco dieron resultados variables en la referencia de VS Code.
El [ensayo con dos clientes Wayland](parity/phase76g/SELECCION.md#wayland-anidado)
verificó el mismo recorrido de Qt en Sway anidado con XWayland desactivado.
En las seis repeticiones se conservaron ambos archivos y las selecciones.

El [arrastre desde otro proceso](parity/phase76g/ARRASTRE.md) abre
archivos en el grupo de destino sin perder cambios pendientes. Se comparó
con VS Code en X11 y se repitió con dos clientes Qt en Weston anidado.

La [apertura sin carpeta](parity/phase76g/ARRASTRE.md#archivos-sueltos)
oculta el explorador al iniciar y permite usar las mismas coordenadas
de selección en Qt y en la referencia de X11.

La [tabla de atajos de P06](parity/phase76g/ATAJOS.md) usa los contextos
del registro de Rust. La prueba de Orca y AT-SPI cubre la consulta de una
fila y la vuelta a la selección previa en dos grupos. La [prueba con
encabezados estáticos](parity/phase76g/headers/README.md) separa los
eventos de texto inválidos del aviso de suscripción propio de Qt 6.8.2.

La [prueba de escala del cliente](parity/phase76g/ESCALA.md) compara
el cursor, el ratón y las coordenadas accesibles en cuatro escalas con
Xvfb y Weston anidado. La [prueba de escala del compositor](parity/phase76g/ESCALA.md#escalado-del-compositor)
mueve una misma ventana entre cuatro salidas de Sway sin servidor X.
Faltan las transiciones entre pantallas físicas.
Se corrigió el ancho mínimo con [dos grupos a 640 puntos](parity/phase76g/ESCALA.md#dos-grupos-a-640-puntos)
al abrir Buscar en archivos en Wayland.
El [desplazamiento entre grupos](RELEVO.md#evidencia-del-paso-de-grupos)
mantiene el tamaño de la ventana y la posición del texto al trabajar con hasta 15 grupos en la prueba.
Los [resultados en Omarchy](parity/phase76g/omarchy/README.md) añaden la navegación y
el rendimiento de Qt en una sesión Hyprland física. El recorrido guiado sigue pendiente.

En P01 se verificaron los [botones de distribución](parity/phase76g/panel-buttons/README.md)
con el ratón, atajos y acciones de AT-SPI. Quedan diferencias en el marco
y la colocación de los controles del título.

La [barra lateral secundaria](parity/phase76g/secondary/README.md)
se puede alternar desde el teclado, el menú y la paleta. La prueba de P01
compara la selección, la zona derecha de la ventana y los cambios de foco.
Orca recibe un anuncio al mostrar u ocultar la barra en Qt 6.8.

En P01 y P04 se incorporaron las acciones de [posición, cierre y foco
de la barra principal](parity/phase76g/primary/README.md). La paleta
distingue las coincidencias directas de los comandos similares.
Al filtrar la paleta con el [puntero quieto](parity/phase76g/palette-hover/README.md),
el engranaje permite consultar una asignación sin ejecutar el comando.
El [recorrido con Orca](parity/phase76g/command-reader/README.md)
comprueba el anuncio de los comandos y sus atajos, el retorno del foco
y la selección al cambiar de lado sin salir del teclado.
La [prueba entre proyectos](parity/phase76g/primary/README.md#posición-entre-proyectos)
comprueba que otro proceso del mismo perfil restaure el lado elegido
antes de cerrar. Quedan pendientes las pruebas en escritorios físicos.

La [sonda de Orca y AT-SPI](parity/phase76g/orca/README.md) comprueba
desde otro proceso el foco, las selecciones y las coordenadas de los dos
grupos al consultar los atajos. Se usaron xcb y un cliente Wayland en Weston
anidado, con Orca en Xvfb. En una [sesión de Sway sin servidor X](parity/phase76g/orca/sway/README.md)
el editor y Orca usaron Wayland. Se corrigió el paso del foco por la barra
de estado al cerrar Atajos. Al dividir, el lector distingue la
[pestaña seleccionada del foco del editor](parity/phase76g/orca/tabs/README.md).
Al volver con AT-SPI, el editor [recupera la selección](parity/phase76g/orca/tabs/README.md#retorno-al-editor)
sin pasar por un botón de la barra de estado. Al [cerrar un grupo](parity/phase76g/orca/close/README.md)
se desactiva la interfaz de edición de la vista antes de ocultarla.
Persisten interrupciones de voz al cambiar de grupo o de vista. Falta comprobar el lector en un escritorio físico.

El [desplazamiento solicitado por AT-SPI](parity/phase76g/ESCALA.md#desplazamiento-solicitado-por-tecnologías-de-asistencia)
muestra columnas lejanas y conserva la selección, el cursor y el foco.
Se verificó con Orca activo en Xvfb y con el editor en Weston anidado.

La [comparación de contraste](parity/phase76g/CONTRASTE.md) cubre la
selección de dos grupos, el número de línea y el resaltado de la fila
actual con colores declarativos. El resto de la interfaz aún usa colores
fijos. Siguen pendientes los temas completos y los modos del sistema.

La [prueba con IBus y Cangjie 5](parity/phase76g/IME.md) cubre candidatos,
cancelación, confirmación y deshacer. El editor Qt conserva el texto al
cancelar. Se registra la diferencia con VS Code y la posición del panel
en el ensayo de Wayland anidado.

La [prueba de cierre](parity/phase76g/exit/README.md) compara el atajo
de ventana tras guardar con VS Code en X11. Al cancelar una confirmación
sobre un documento compartido se conserva la vista activa del documento.

La [salida de la aplicación](parity/phase76g/quit/README.md) mantiene
separados los comandos de cerrar una pestaña, cerrar una ventana y salir.
Con una ventana por proceso las dos últimas acciones usan la misma
confirmación por documento. El registro asigna Ctrl+Q en Linux y ⌘Q en
macOS. En Windows se conserva Ctrl+Q para Quick Open View.

La [prueba de la barra de actividad](parity/phase76g/activity/README.md)
compara la visibilidad de las vistas laterales, el icono seleccionado y
el foco del árbol tras alternar clics y Ctrl+B. Coincidieron los 17 pasos
en Xvfb y Sway anidado. Queda validar el teclado y los lectores de
pantalla en los escritorios físicos.

La [prueba de foco del Explorador](parity/phase76g/explorer-focus/README.md)
distingue abrir una vista de ocultar la barra. Ctrl+Mayús+E o ⌘Mayús+E
en macOS lleva el teclado al árbol. Al repetirlo se recupera el grupo
activo sin ocultar el Explorador. Se prueba también la carpeta contraída.

La [prueba de historial de comandos](parity/phase76g/palette-order/README.md)
busca por iniciales en P04 y repite la acción con Intro. El orden
alfabético desempata tras las coincidencias exactas y el uso reciente.
El borrado requiere confirmación y se limita a los comandos de la ventana.

La [comparación en Wayland](parity/phase76g/sway/README.md) recorre los
46 pasos en Qt y egui con tres referencias propias en Sway anidado. Se
comprobó la composición con Alt derecho y el contenido del archivo al
guardar. Persisten diferencias visuales en los seis casos.

El [menú compacto de P01](parity/phase76g/header/README.md) conserva las
acciones al estrechar la ventana. El botón de proyecto abre la búsqueda
de archivos. Se revisó el efecto sobre los 46 pasos en X11 y Sway.
El [foco del menú](parity/phase76g/header/README.md#foco-al-redimensionar)
se transfiere en ambos sentidos al redimensionar. Se ajustó el buscador en X11.
Con Cocoa se usa el [menú global por ventana](parity/phase76g/macos/README.md#menú-global).
AppKit solo se invoca directamente en CTest. La aplicación usa Widgets y
despacha las acciones al mismo registro en Rust.

La [numeración de documentos sin ruta](parity/phase76g/untitled/README.md)
coincidió en once acciones de creación, cambio de grupo y cierre en X11.
El registro conserva una identidad independiente del nombre visible.
El [arranque con archivo o carpeta](parity/phase76g/blank-start/README.md)
evita crear una pestaña oculta para el editor inicial. La superficie
acepta escritura y Ctrl+N expone la primera pestaña. AT-SPI verifica la
selección y el foco al crear y cerrar un documento sin ruta.
La [comprobación de Ctrl+W](parity/phase76g/tab-exit/README.md) cubre
las consultas tardías a la pestaña retirada y la reapertura de la misma
ruta. La [prueba del foco de lectura](parity/phase76g/tab-focus/README.md)
verifica que Orca reciba la selección de la pestaña y mantenga el foco
en el editor tras Ctrl+N y Ctrl+W. La etiqueta visible se conserva.
Al quitar la primera pestaña, [el aviso de cierre](parity/phase76g/tab-exit/REMOVAL.md)
identifica la barra y la pestaña retirada. Orca procesó un único aviso por
cierre en tres sesiones de Xvfb y tres de Weston anidado.

El [orden de apertura en P02 y P03](parity/phase76g/tab-order/README.md)
se decide en Rust. Al abrir desde una pestaña intermedia, la nueva se
inserta a su derecha. Al sustituir una vista previa desde otra pestaña,
la posición sigue a la pestaña activa. Se verificaron los destinos por
clic, Ctrl+Tab y portapapeles en Qt y en el editor de recuperación.

El [recorrido de P03 y P05 por teclado](parity/phase76g/tab-keys/README.md)
sigue el orden visible de toda la ventana o de un único grupo.
Ctrl+K admite tres continuaciones en el editor. Ctrl+Tab usa los
recientes del grupo de destino. La prueba comprueba título, foco y
contenido copiado en 17 pasos en X11 y Wayland anidado.

Los [atajos alternativos de macOS](parity/phase76g/tab-mac/README.md)
comparten el comando y su contexto con ⌘+Opción+flecha. El ensayo
`native_editing.py --tabs` comprueba el archivo guardado al volver a la
primera pestaña. Se ejecutó en Xvfb y Weston anidado. Falta validar
la entrada de Cocoa en Mac Intel y Apple Silicon.

El [cierre al pasar el puntero por una pestaña](parity/phase76g/tab-hover/README.md)
conserva el foco del editor y el indicador de cambios pendientes. En Xvfb
y Sway anidado se comprobó que cerrar B mantiene D activa y permite
volver a A para deshacer. La barra tiene la misma altura que su contenedor
también al abrir archivos antes de mostrar la ventana.

El [selector de editores recientes de P03](parity/phase76g/recent/README.md)
permite recorrer las filas con flechas, aceptar con Enter y cerrar desde
la lista. En X11 coincidieron las 16 observaciones con tres referencias
y se comprobó en Rust la cancelación del cierre con cambios sin guardar.
La [prueba de Ctrl+Tab con Orca](parity/phase76g/cycle-reader/README.md)
comprueba dos rutas homónimas, la repetición de Tab y la cancelación.
Qt mantiene las filas durante el recorrido mientras coincidan las vistas
y su orden. Los grupos, la selección y las modificaciones siguen en Rust.
La [prueba de cierre desde Ctrl+Tab](parity/phase76g/recent-close/README.md)
reproduce una acción tardía sobre la selección y el puntero. El botón
conserva el destino original y se desactiva al cambiar de fila. Incluye
las mediciones de AT-SPI y la comparación de 16 estados en X11.

El [explorador en P04](parity/phase76g/explorer/README.md) despliega la
ruta del archivo elegido en acceso rápido. El puente usa la ruta nativa
para seleccionar la fila y respeta el plegado manual durante la edición.

En [P02](parity/phase76g/explorer/keys/README.md) el clic simple conserva
el foco en el explorador. Las flechas recorren las filas sin modificar
el documento y Enter abre el archivo en el editor. Se contrastaron diez
pasos adicionales con tres ejecuciones de VS Code en Xvfb.

En [P05](parity/phase76g/jump/README.md) Ctrl+G muestra el destino antes
de confirmar. Reconoce columnas UTF-16 y líneas relativas al final.
El modelo espera el índice progresivo sin modificar la selección.
En Xvfb coincidieron las 18 observaciones con tres controles de VS Code.
Persisten diferencias de centrado y representación de texto.

En [P06](parity/phase76g/indent/README.md), Tab y Mayús+Tab respetan
las selecciones de varias líneas en ambas interfaces. El modelo aplica
un lote reversible y traslada las anclas de las demás vistas. El historial
conservó las seis operaciones de prueba sobre archivos de 10 MiB.
La [copia explícita sin selección](parity/phase76g/indent/README.md#copia-sin-selección)
incluye el salto de línea. Se mantuvieron independientes la selección
primaria, la composición y la acción de cortar. Qt permite
[cortar y pegar líneas completas](parity/phase76g/paste/README.md).
Antes del corte se comprueban los datos del portapapeles y que la vista,
la revisión y la selección sigan siendo las mismas. El
[pegado diferido](parity/phase76g/paste/README.md#lectura-diferida) verifica
también el destino antes de insertar por teclado o con el botón central.
Se reprodujo un reemplazo involuntario al cambiar la selección durante
la lectura y se comprobó que ahora se conserva el texto.

El [diagnóstico del paquete](parity/phase76g/diagnostic/README.md)
registra las versiones y arquitecturas de Qt en ejecución, distingue
la traducción por Rosetta y diferencia Windows Server de Windows 11
en el informe nativo.

En [P04](parity/phase76g/prefix/README.md) se puede pasar de archivos
a comandos o líneas escribiendo o borrando el prefijo. Se verificaron
18 observaciones en Xvfb con tres referencias, incluida la maximización
y restauración del panel. Persisten diferencias en la lista de comandos
y el contenido del panel. La terminal integrada queda pendiente.

Las [consultas de accesibilidad y del método de entrada](parity/phase76g/units/README.md)
reutilizan el índice progresivo para traducir posiciones UTF-16 absolutas.
Se midieron tres tamaños de archivo y dos longitudes de línea. La lectura
de un rango lejano conserva el avance del índice. Se comprobó el foco de
dos vistas con Orca y AT-SPI en Xvfb y Weston anidado.

Se contrastaron los [avisos de edición de dos vistas](parity/phase76g/edits/README.md)
con lo recibido por Orca. Cada una de las tres repeticiones de X11 y
Wayland anidado produjo los 16 avisos de inserción y borrado esperados
al reemplazar texto, deshacer, rehacer, borrar y deshacer otra vez.

Se verificó el [contexto del método de entrada de Wayland](parity/phase76g/textv3/README.md)
con Sway anidado y dos versiones de Qt. La selección y la navegación
actualizan los extremos de un fragmento de hasta 4000 bytes UTF-8.
En [confirmaciones consecutivas](parity/phase76g/composition/README.md)
se corrigieron los dos desfases observados en el compositor. Las dos
versiones de Qt entregaron el texto y la selección antes de la siguiente
confirmación. También se verificaron [reemplazos sin movimiento del cursor](parity/phase76g/stationary/README.md)
y su deshacer. Queda pendiente la verificación en los escritorios físicos.

Con el [teclado español](parity/phase76g/altgr/README.md) se corrigió una
sustitución involuntaria de la selección con Alt+2 en las dos interfaces.
El ensayo incluye AltGr, tecla muerta, deshacer y guardado con CRLF. La
prueba GNU en Wine deja pendiente AltGr con MSVC y el teclado de Windows 11.

La [posición y selección de la barra de estado](parity/phase76g/status/README.md)
usan escalares Unicode y tabulaciones del índice progresivo. Se comprobó
en Xvfb el salto desde el botón de posición y el foco al cancelar. Los
46 pasos de X11 y Sway conservan las señales del control. Quedan diferencias
visuales.

El [corte con Mayús+Supr](parity/phase76g/shift-delete/README.md)
usa la misma confirmación del portapapeles que Ctrl+X en el editor Qt
de Linux y Windows. En macOS se conserva ⌘X para cortar.

La [sangría por documento](parity/phase76g/spaces/README.md) se detecta
al abrir. Qt permite ajustar el ancho y el uso de espacios o tabuladores
desde la barra de estado. El [selector en dos pasos](parity/phase76g/indent-width/README.md)
admite anchos de 1 a 8 y conserva el índice, las selecciones y el
historial. También permite volver a detectar la sangría y recortar
espacios finales en un paso de historial. La [conversión explícita](parity/phase76g/convert/README.md)
cambia los prefijos del documento entero desde la paleta o la barra de
estado. Se puede deshacer en un solo paso. Al pulsar
[Intro](parity/phase76g/enter/README.md) se continúa la sangría de texto
plano con el modo y el ancho del documento. La [inserción de líneas
encima y debajo](parity/phase76g/insert-line/README.md) conserva el texto
seleccionado y se puede deshacer en un solo paso. El [registro de ambos
comandos](parity/phase76g/line-commands/README.md) permite ejecutarlos desde
la paleta y consultar sus combinaciones en la tabla. El [guardado inmediato
al confirmar una edición](parity/phase76g/save-burst/README.md) protege
también el recorrido de recuperación cuando egui recibe Intro y el atajo
de guardar en un mismo fotograma. Quedan pendientes otros anchos,
preferencias persistentes y las pruebas de escritorio en los cinco destinos.

El [selector de archivos de P04](parity/phase76g/quick-files/README.md)
acepta abreviaturas y da prioridad al nombre exacto incluso si llega en
un lote posterior. Las seis consultas coinciden con la primera opción de
VS Code en Xvfb y Sway anidado. Sigue pendiente la comparación del resto
del orden de resultados y de la presentación en los cinco destinos.

La [selección por carpeta y nombre](parity/phase76g/path-rows/README.md)
añade cinco consultas sin separador, incluida la navegación hasta la
tercera fila con las flechas. El servicio Rust calcula los intervalos
de coincidencia. Qt destaca las letras en el nombre y en la carpeta y
expone la ruta completa como texto accesible. Quedan pendientes los
demás criterios de puntuación y las pruebas con lectores de pantalla.

La [apertura lateral desde Ctrl+P](parity/phase76g/quick-side/README.md)
conecta P04 y P05. El modelo Rust elige o crea el grupo de la derecha
y conserva los cambios sin guardar. Qt admite Ctrl+Intro y un botón
por fila activa o bajo el puntero. Los siete estados coinciden con
la referencia en Xvfb y Sway anidado. Quedan pendientes la comprobación
en escritorios físicos y los anuncios con lectores de pantalla.

La [prueba de Ctrl+P con Orca](parity/phase76g/quick-reader/README.md)
verifica la selección de homónimos, la ausencia de resultados y la
cancelación. Se registró el texto generado por el lector con xcb en
Xvfb y con Qt Wayland en Weston anidado. Quedan pendientes el audio
en equipos reales, los avisos de accesibilidad de Qt y los demás lectores.

La [prueba del inventario de Ctrl+P](parity/phase76g/quick-pending/README.md)
abre dos archivos homónimos mientras Rust recorre el proyecto. En Xvfb y
Weston anidado se eliminan las consultas a filas retiradas de ese recorrido.
Los dos anuncios y el foco tras cerrar la primera pestaña se conservan.

El [ensayo del botón con AT-SPI](parity/phase76g/quick-reader/CONTROLES.md)
comprueba la apertura lateral sin emular el teclado o el ratón para
activar el botón. Al retirar filas, el cambio de selección se comunica
sobre la lista. Desaparecen los avisos de referencias caducadas y de
enumeración de controles en este recorrido. Persiste el aviso de
suscripción a Window:Destroy.

El [ensayo de síntesis de voz](parity/phase76g/quick-reader/VOZ.md)
verifica que los cinco anuncios de cada recorrido de Ctrl+P generan
audio en eSpeak NG, con teclado y con la acción accesible del botón.
Se usaron Xvfb y Weston anidado. Siguen pendientes la escucha y el
comportamiento del lector en los escritorios físicos.

El [ensayo de carga de proyectos de Rust](parity/phase76g/CARGA-LSP.md)
verifica que los avisos de rust-analyzer llegan a la barra de estado,
incluido el rechazo de un proyecto por Cargo. Los proyectos temporales
de las pruebas de lenguaje declaran su propio workspace. Se conserva la
edición en memoria y el archivo original al detener el servidor.

La [apertura en una posición](parity/phase76g/locations/README.md)
desde Ctrl+P admite línea y columna UTF-16, también en el grupo vecino.
Las seis consultas coinciden en archivo, foco y texto copiado con la
referencia en Xvfb y Sway anidado. El salto espera al índice progresivo
y se descarta si cambian la revisión, la vista o la selección.

La [consulta desde la paleta](parity/phase76g/palette/README.md) abre
la tabla de atajos filtrada por el ID de la acción, incluso sin tecla
asignada. Se comprobó la copia del comando y el retorno al documento
en Xvfb y Sway anidado, y la activación por AT-SPI en Xvfb y Weston.
Quedan diferencias en los contextos, las sugerencias y la presentación.

La [captura de teclas en P06](parity/phase76g/record/README.md) permite
buscar una combinación o el inicio de una secuencia sin ejecutar comandos.
Se compararon tres búsquedas y el retorno al editor en Xvfb y Sway anidado.
AT-SPI verificó el control y las celdas de la tabla con xcb y Weston.
Falta validar los teclados físicos y la edición de asignaciones.

La [ordenación por precedencia](parity/phase76g/priority/README.md)
refleja el orden de resolución de VRS. Se puede alternar con Alt+P y
vaciar la consulta sin perder el foco de la tabla. El catálogo de
comandos sigue siendo menor que el de la referencia.

El [movimiento y borrado por palabra](parity/phase76g/words/README.md)
respeta los grafemas y distingue entre avanzar sobre puntuación y
eliminarla. Los atajos se resuelven en Rust según la plataforma y el
foco. La prueba cubre selecciones, guardado y deshacer con CRLF.
Falta validar los gestos físicos, incluida Opción en macOS.

La [selección con el ratón](parity/phase76g/mouse-words/README.md)
compara doble y triple clic y arrastre en ambas direcciones. Comprueba
el contenido copiado y distingue la selección de línea de la copia
automática de la fila sin selección. La [numeración](parity/phase76g/mouse-words/numbers/README.md)
permite seleccionar filas completas y extender desde el texto con Mayús.
El [arrastre fuera del editor](parity/phase76g/mouse-words/ARRASTRE.md)
continúa con el puntero quieto y conserva el ancla en ambos ejes.
Se comparó el texto copiado en Xvfb y Sway anidado.
El [ensayo guiado de ratón](parity/phase76g/mouse-words/README.md#guardado-guiado)
comprueba cinco guardados y reaperturas consecutivas con perfiles aislados.

Las [marcas de selección](parity/phase76g/selected-spaces/README.md)
muestran puntos y flechas al seleccionar espacios y tabuladores. La prueba
comprueba las celdas y el fondo entre filas además del texto copiado.
En Xvfb y Sway anidado, el porcentaje de píxeles distintos de la referencia
en esas cuatro filas bajó de 23,87 % a 17,77 %. Sigue pendiente la paridad
visual. Las filas de espacios se miden progresivamente por tramos.

El [color de la selección en P06](parity/phase76g/selection-focus/README.md)
sigue el foco del teclado también al pasar a Extensiones y al Explorador.
En las cuatro líneas seleccionadas la diferencia RGB con el foco en la
barra lateral bajó de 83,20 % a 17,59 % en Xvfb y Sway anidado. Sigue
abierta la diferencia de color para la palabra `001` de P06.

La [prueba de entrada tardía](parity/phase76g/late-input/README.md)
reproduce la sustitución de una selección después de enfocar Extensiones.
El editor descarta las teclas y la composición dirigidas a la vista
anterior. Se probó la cancelación de Ctrl+K, la edición con IBus y los
reemplazos del protocolo de Wayland en sesiones virtuales de Linux.

El [filtro de Extensiones](parity/phase76g/resources-filter/README.md)
reutiliza las filas del catálogo local. Se impide que una selección tardía
aplique un tema o inserte un fragmento oculto. El recuento de paquetes
se conserva al filtrar y plegar la sección. El catálogo remoto queda fuera
de esta prueba.
El [regreso al editor](parity/phase76g/resources-filter/TECLADO.md)
desde los botones de Extensiones usa el mismo contexto que la lista.
Se conservan el filtro y la selección al alternar la barra sin cambios
de lenguaje o catálogo. Se probó que una tecla tardía en la lista
no inserte un fragmento en el documento.

El [guardado entre pestañas](parity/phase76g/conflicts/README.md#ruta-reservada-tras-el-borrado-externo)
reserva la ruta del documento abierto tras un borrado externo. Se probó
el reintento en otra ruta con Qt en Xvfb y Sway anidado y la conservación
de la selección al cerrar en el puente de Rust.

El [recorrido de recientes con Ctrl+P](parity/phase76g/quick-cycle/README.md)
usa un historial de rutas de la ventana independiente de Ctrl+Tab.
Se comprobaron nueve secuencias frente a VS Code en Xvfb y Sway anidado.
La [prueba de quitar rutas](parity/phase76g/history-action/README.md)
añade 18 pasos, incluido vaciar la lista con cambios pendientes y volver
a buscar un archivo. Las vistas siguen abiertas.
Las [pestañas con el mismo nombre](parity/phase76g/tab-labels/README.md)
indican la carpeta en cada grupo. Se comprobaron el cambio de foco con
Orca y los 46 pasos frente a tres referencias de X11 y tres de Wayland.
La [confirmación de documentos homónimos](parity/phase76g/save-target/README.md)
muestra la ruta del archivo de la pregunta pendiente. Se verificaron los
anuncios de Orca y la recuperación de las dos ediciones después de cancelar.
El [cierre con el botón central](parity/phase76g/middle-close/README.md)
recupera el gesto de egui. Qt comprueba la identidad de la vista entre
la pulsación y la liberación. Al cerrar en segundo plano, el registro de
Rust conserva el grupo activo y el historial de archivos recientes. La
última vista con cambios se activa antes de confirmar el cierre.
Si la [barra se desborda](parity/phase76g/middle-close/CLIP.md),
soltar sobre una flecha o fuera del grupo cancela el gesto. El lector
puede seleccionar una pestaña desplazada y cerrar la vista cuando la
× vuelve a estar visible. Se verificó con Qt 6.8.2 y 6.10.3 en Linux.

La [prueba de retirada con Orca](parity/phase76g/history-reader/README.md)
activa la × mediante AT-SPI y distingue dos archivos del mismo nombre.
Se verifica el anuncio de la lista vacía y la vuelta al editor modificado.
El [ensayo de cambio de pestaña](parity/phase76g/tab-reader/README.md)
mide las referencias caducadas mientras Orca procesa la ocultación del
editor anterior. Al [volver a la misma vista](parity/phase76g/tab-reader/README.md#regreso-inmediato-a-la-misma-vista)
se mantiene la identidad del editor. Con dos pestañas, Orca recibió los
288 cambios de las seis repeticiones sin consultas a rutas inexistentes.
Al [alternar más pestañas](parity/phase76g/tab-reader/MULTIPLES.md) cada
grupo conserva hasta siete vistas ocultas con accesibilidad activa tras
procesar los borrados pendientes. Al [cerrar una división](parity/phase76g/tab-reader/GRUPOS.md)
la ventana conserva hasta 15 grupos inactivos fuera del árbol visible
solo con accesibilidad activa. Tras cinco segundos sin cierres solicita
su eliminación. La prueba de ráfagas exige que Orca identifique los
31 cambios de foco en orden sin consultas a rutas inexistentes.
Se comprobaron tres cierres sucesivos con edición compartida en Xvfb y
Weston anidado. Falta comprobar lectores lentos que superen estos límites.

La [prueba de identidad al cerrar pestañas](parity/phase76g/close-identity/README.md)
comprueba que una acción tardía de accesibilidad no cierre la pestaña
vecina. También verifica que un grupo cerrado no acepte otra división
antes de que Qt lo destruya.

Quedan diferencias visuales y falta la prueba nativa de los modificadores.

Para probar atajos y recuperación en Omarchy, el
[lanzador de Arch](packaging/arch/README.md#probar-qt-y-la-recuperación-en-un-solo-comando)
compila Qt y egui desde las mismas fuentes y permite repetir el ensayo
sin reconstruir el paquete. Con [`--full-input`](parity/phase76g/guided/README.md#recorrido-ampliado)
también se recorren las pestañas y se prueba la selección con el ratón.
Los 13 guardados coincidieron en Xvfb y en Weston anidado sobre Debian 13.
Los [informes de las sesiones guiadas](parity/phase76g/paired-keys/README.md#entorno-del-ensayo)
distinguen el complemento Qt de los indicios disponibles sobre la sesión
gráfica del equipo. Hace falta identificar por separado el hardware físico.

El [piloto de guardado con entrada del sistema](parity/phase76g/save-trial/README.md)
contrasta el resultado de cada edición en disco para Qt, egui y VS Code.
En [Xvfb y Sway](parity/phase76g/save-trial/LINEAS.md) se verificaron
648 guardados en 216 procesos con perfil nuevo o reutilizado y tema base.
El caso de 10 MiB con líneas de 128 bytes exige comprobar selección y título
y se compara por separado. Los [trabajos de Actions](parity/phase76g/save-trial/NATIVOS.md)
usan una pareja de procesos por editor y documentan los intentos fallidos.
Estos tiempos incluyen el acceso al disco. Queda medir la respuesta visible
en cada destino y acreditar los restantes criterios de salida.

La [prueba de rendimiento para los cinco destinos](parity/phase76g/steady/README.md)
registra primera edición, repintados al editar y pasar páginas, CPU y
RSS del árbol con los seis documentos Unicode. Se repiten los perfiles
base y Aurora. La salida conserva los intervalos de muestreo y verifica
el texto en memoria y en disco después de cada proceso.
Los [ensayos manuales de CI](parity/phase76g/steady/README.md#medición-opcional-en-actions)
pueden registrar la serie de Qt en ambos Mac y Windows. Se distingue
el cliente Windows 11 ARM64 con emulación de Windows Server x64.
El [control de memoria del proceso](parity/phase76g/steady/isolated/README.md)
permite repetir la serie sin enumerar procesos al editar. La comparación
con egui y VS Code sigue requiriendo el mismo equipo y método de medida.

La [paginación de documentos Unicode](parity/phase76g/steady/pages/README.md)
reutiliza la composición de líneas cortas sin estilos en la caché
de cada vista. El ensayo de ida y vuelta distingue una página nueva
de las ya visitadas y comprueba el coste en memoria.
El [avance consecutivo](parity/phase76g/steady/forward/README.md) mide
la paginación sin retroceder y registra las filas alcanzadas.

La [primera composición de las filas largas](parity/phase76g/steady/first-span/README.md)
aplaza parte de la medición horizontal al avanzar por páginas nuevas
sin cambiar los límites del documento.
La [repetición tras los cambios de grupos](parity/phase76g/steady/after-groups/README.md)
coteja los recorridos y distingue los saltos de pantalla completa.
El [informe sin interfaz](parity/forward_report.py) acepta también las
mediciones de Omarchy de un solo ejecutable.

Las [consultas de accesibilidad desde el cursor](parity/phase76g/reader-lines/paragraphs.md)
usan el extremo activo de la selección. Se comprueban las seis unidades
de Qt y el coste de leer párrafos sin copiar el documento completo.

La [lectura anterior al primer grafema, palabra u oración](parity/phase76g/reader-lines/words.md#antes-de-la-primera-unidad-de-texto)
devuelve el intervalo ausente completo con Qt 6.8.2 y 6.10.3. Las
pruebas incluyen todas las posiciones UTF-16 del primer emoji compuesto.

La [sustitución de Qt con portapapeles](parity/phase76g/runtime/PORTAPAPELES.md)
incluye la restauración del entorno inicial y los guardados con la pareja
actual y con egui de reserva en los dos perfiles Linux.

En P04 y P06, [cerrar el acceso rápido](parity/phase76g/late-input/SELECTOR.md)
impide que una confirmación tardía del IME anule la secuencia para
abrir Atajos y provoque un guardado involuntario. También se comprueba
que la tabla de Atajos solo copie una asignación cuando tiene el foco.

En el [Explorador, Extensiones y Problemas](parity/phase76g/late-input/PANELES.md)
se comprueba que al volver al editor los eventos pendientes no cambien
la barra secundaria, el filtro ni la posición de edición. La prueba
con rust-analyzer verifica también la navegación con la lista enfocada.

En [Problemas](parity/phase76g/late-input/DIAGNOSTICOS.md) una publicación
idéntica de rust-analyzer o un cambio de otro documento conserva la fila
seleccionada. Se rechazan acciones de una versión o un lote obsoletos.

El [ensayo de búsqueda](parity/phase76g/BUSQUEDA.md) comprueba que un
resultado tardío no cambie el archivo ni el foco del editor. Recorre
257 coincidencias por lotes, la cancelación con Escape y la llegada de
teclas y texto de IME a controles que perdieron el foco.

Con [`--clipboard`](parity/phase76g/guided/PORTAPAPELES.md) se prueba
el foco de Extensiones, la cancelación de una secuencia de atajos y
el corte de un grafema. Qt deshace, pega y guarda. egui vuelve a abrir
el documento y Qt recupera los bytes originales tras la segunda edición.
En Xvfb y Weston anidado se comprobaron los tres guardados con egui
de `d1adcf0` y con el de `17f3617`. Los cuatro informes coincidieron
al repetir la prueba con los paquetes de `f81c113` y el mismo egui de
reserva en [Debian sin SDK](parity/phase76g/guided/PORTAPAPELES.md#paquetes-instalados-sin-sdk).
Para repetir el corte y la recuperación en una pantalla privada, usar
`bash packaging/debian13/check.sh actual --clipboard` y después añadir
`--fallback anterior` con la pareja de paquetes de otra revisión.

Con [`--conflict`](parity/phase76g/guided/CONFLICTO.md) egui escribe
mientras Qt conserva una edición sin guardar. El ensayo verifica los bytes
del otro proceso tras el intento fallido, la restauración y el reintento
desde la misma ventana. El cotejo exige la misma variante en ambas sesiones.

El [cotejo de informes](parity/phase76g/paired-keys/README.md#comparar-los-informes)
verifica por separado los guardados del control y los del ensayo con
egui de otra revisión. El lanzador de Arch admite `--fallback` con otra
compilación conservada. En macOS y Windows se identifica la revisión
del inventario en los dos informes. Se requiere la sesión gráfica
de cada destino para acreditar la recuperación.

La [matriz nativa de `17f3617`](https://github.com/titoluyo/vrs/actions/runs/52942897916)
agrupó los cambios de pestañas, grupos y confirmaciones de guardado. Pasaron
los diez trabajos, incluidos Qt y Rust en Linux, Windows MSVC y ambas
arquitecturas de macOS. El [registro de resultados](parity/phase76g/guided/CONFLICTO.md#matriz-nativa)
distingue la CI del ensayo guiado posterior.

## Matriz de validación

| Destino | Comprobaciones específicas |
|---|---|
| Linux X11 | Reutilizar el arnés de [paridad](parity/README.md), Qt xcb, teclado, selección primaria, portapapeles y Orca |
| Linux Wayland | Cliente Wayland nativo, composición, escalado fraccional, foco y Orca. Distinguir Weston anidado de una sesión real |
| macOS Intel x86_64 | Paquete nativo, Retina, menú global, atajos con ⌘ y Control, VoiceOver y carga de complementos Qt |
| macOS Apple Silicon arm64 | Repetir en hardware arm64 sin traducción. Verificar arquitectura del ejecutable y bibliotecas, firma y comportamiento con dos pantallas |
| Windows 11 x64 | Rust y Qt con ABI MSVC, complemento de plataforma, rutas Unicode, DPI por monitor, AltGr, IME y Narrador |

En cada destino probar instalación sin SDK, arranque y cierre, dos ventanas,
teclado y ratón, arrastre, pérdida y recuperación de foco, portapapeles,
contraste y escalado. Registrar versión y módulos de Qt, licencias, avisos
y forma de sustituir las bibliotecas conforme a la licencia elegida.
Usar Qt 6.8.2 como punto de reproducción del ensayo y revisar la versión
mantenida antes de distribuir.

### Evidencia exigida

- **Paridad.** Tres repeticiones de referencia por perfil. Ejecutar los
  46 pasos de [fase 7](FASE7.md) en egui y Qt. Guardar capturas, diferencias
  por región, trazas de acciones, foco interno, selecciones, pestañas,
  desplazamiento, portapapeles y hashes finales. Adaptar
  [check_state.py](parity/check_state.py) por perfil antes de reutilizar sus
  ajustes de coordenadas e idioma. Comparar con la referencia del mismo
  sistema. Distinguir los pasos recorridos de los casos aprobados.
- **Rendimiento.** Antes de cambiar la interfaz, medir en release egui y
  VS Code en el mismo equipo. Repetir con Qt, archivos Unicode de 100 KiB,
  1 MiB y 10 MiB, líneas largas, arranque frío y caliente, con y sin
  extensiones comparables. Registrar tiempo hasta la primera edición,
  p50 y p95 de tecla a repintado, desplazamiento, CPU en reposo y RSS máximo
  del árbol de procesos. Rotar el orden y publicar muestras. Establecer
  el margen de variación con repeticiones del control antes de evaluar Qt.
  Investigar regresiones reproducibles fuera del margen. Separar GPU física
  y software.
- **Pruebas.** Ejecutar formato, Clippy y pruebas del workspace según
  AGENTS.md, incluidas las pruebas de integración ignoradas que requieren
  rust-analyzer. Ejecutar las suites Python de `parity` y `lab75`. Añadir
  pruebas del puente y pruebas de eventos de Qt al incorporar cada capa.
  Mantener una tarea de CI con SDK Qt separada de las pruebas sin Qt.
  Documentar destinos sin ejecución y el motivo. Compilar o pasar CTest en un
  runner no acredita una sesión gráfica de Windows o macOS. Sí la acredita
  el recorrido con entrada del sistema de la
  [ADR 0002](docs/adr/0002-acreditacion-automatizada.md), con los riesgos que enumera.

## Paso a la fase 8

Cambiar la opción predeterminada cuando los cinco destinos acrediten los
flujos existentes, los 46 pasos sin regresiones, entrada y accesibilidad
verificadas, rendimiento dentro del presupuesto y distribución reproducible.
Una pérdida de datos, un comando involuntario, una regresión de foco o una
plataforma sin validar bloquean el cambio. En G, conservar un paquete y la
revisión de egui que permitan volver a la versión anterior. Verificar que
esa versión puede reabrir los archivos guardados desde Qt.

**7.6H · Retirada de egui.** Una vez comprobado el cambio a Qt, retirar
`vrs-desktop`, sus adaptadores, las dependencias exclusivas y las tareas de CI
específicas de egui. Antes de retirar las pruebas de gestos, acreditar su
cobertura en Qt. Conservar las pruebas del modelo, las referencias históricas
y el laboratorio de comparación. Comprobar en una instalación limpia de cada
destino que el producto solo incluye la interfaz Qt y que el grafo de Cargo
del producto queda libre de egui y eframe. Actualizar la ADR y el verificador.

Las diferencias que ya existían frente a VS Code, como el terminal completo
o el catálogo de extensiones, siguen asignadas a sus fases. Registrar cada
una con caso, plataforma y evidencia. Aplicar los criterios estrictos de
PARIDAD.md para declarar un caso aprobado. La fase 8 ampliará el
escritorio y los proyectos sobre Qt.
