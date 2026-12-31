# 7.6G · Atajos alternativos de pestañas y prueba desde el paquete

En la referencia de VS Code 1.151.1, las acciones de ventana
`workbench.action.previousEditor` y `workbench.action.nextEditor`
declaran en macOS las combinaciones secundarias 3164 y 3166 en
`workbench.desktop.main.js`. En la distribución estadounidense
corresponden a `⌘+Mayús+[` y `⌘+Mayús+]`. En VRS `b0f1991` se podía
usar ⌘+Opción+flecha y faltaban ambas alternativas.

El [registro de Rust](../../../crates/commands/src/registry.rs) conserva
un identificador por acción. Keyboard Shortcuts ofrece dos filas por
acción en Mac y la paleta muestra solo el atajo principal. Una alternativa
no completa la secuencia de ⌘+K. Ctrl+Tab sigue consultando los recientes.
El puente añade dos valores al final de `Button` y conserva los anteriores.
Al compilar, regenerar juntos el código CXX y el adaptador Qt.

El [adaptador de Qt](../../../qt/shortcut_key.h) y la grabadora interpretan
las llaves como corchetes para Cmd+Mayús en Mac. El texto original se
mantiene disponible para escribir o componer. El adaptador de recuperación
egui acepta los códigos de ambas teclas y deja la decisión al registro.

## Prueba desde una instalación de confianza

Desde la raíz, usar una [instalación de CMake](../../../qt/README.md#construcción-nativa)
en `target/install` o sustituir esa ruta por el prefijo reubicado. Elegir
un directorio de salida nuevo por ensayo. En [Arch u Omarchy](../../../packaging/arch/README.md#probar-los-atajos-sin-instalar)
se puede usar el paquete local con su suma SHA-256.

| Sesión | Comando |
|---|---|
| Linux X11 | `python3 scripts/native_editing.py target/install ensayo-x11 --linux xcb --tabs` |
| Linux Wayland | `python3 scripts/native_editing.py target/install ensayo-wayland --linux wayland --tabs` |
| macOS Intel o Apple Silicon | `python3 scripts/native_editing.py target/install ensayo-mac --tabs` |
| Windows 11 x64 | `python -X utf8 scripts/native_editing.py target/install ensayo-win --tabs` |

En Mac usar el binario y Python de la arquitectura nativa. Registrar la
distribución del teclado. Para comprobar las combinaciones indicadas en la
tabla, seleccionar la distribución estadounidense durante la prueba.
En otra distribución registrar también las teclas físicas utilizadas.

El [lanzador](../../../scripts/native_editing.py) hace un diagnóstico,
abre dos ventanas consecutivas y comprueba los archivos al cerrarlas.
Mantener la terminal visible. En cada ventana hacer clic en el texto,
ir al inicio y crear dos documentos sin nombre con Ctrl+N o ⌘+N.
Deben quedar tres pestañas. El archivo está a la izquierda y el foco
en la tercera pestaña.

| Ventana | Linux y Windows | macOS | Resultado |
|---|---|---|---|
| 1 | Ctrl+Av Pág | `⌘+Mayús+]` | Avanzar desde la tercera pestaña a la primera |
| 2 | Ctrl+Tab, soltar Ctrl, Ctrl+Re Pág | Ctrl+Tab, soltar Ctrl, `⌘+Mayús+[` | Volver a la segunda por historial y retroceder a la primera |

Antes de escribir comprobar que está activa `sesión 東京.txt`. Si queda
activo un documento sin nombre, cerrar sin escribir ni guardar. Si el
destino es correcto, escribir `x` en la primera ventana e `y` en la
segunda. Seguir las indicaciones de guardado y cierre de la terminal.
El resultado es el prefijo `yx` seguido del texto original, incluidos
el acento combinado, el emoji y CRLF. Conservar `report.json` y el SHA
de la compilación. El lanzador no envía información ni inyecta teclas.

En el Mac comprobar además que Record Keys encuentra una sola fila por
combinación y que las teclas sin ⌘ insertan texto. Esto requiere observación
directa. El informe verifica el resultado guardado y no detecta una
corrección manual de la pestaña elegida.

## Evidencia local

El [informe](guided.json) corresponde a Qt 6.8.2 reubicado en una imagen
Debian 13 x64 sin SDK ni red. Un controlador de laboratorio externo
introdujo las teclas en Xvfb y Weston anidado. Los dos recorridos por
perfil dejaron los mismos informes. En ambas ventanas se verificaron
los bytes antes y después, las huellas del programa y el cierre con
código cero. Se pasó de 27 a 28 y a 29 bytes. Las pruebas de Python
rechazan una primera ventana que deja el archivo intacto.

Las pruebas de Rust ejercitaron el perfil Mac en Linux con ambos adaptadores,
la selección de dos vistas del mismo archivo, las teclas de edición y los
focos bloqueados. La prueba C++ normaliza eventos sintéticos para Mac y
Windows. Los casos de captura y navegación específicos de Cocoa se
ejecutarán en la matriz nativa. Para MSVC, macOS Intel y Apple Silicon se
comprobó Rust sin el puente. La instalación Windows x64 se compiló con
MinGW y CXX y se inspeccionó antes de ensayar ventana, entrada, navegación
y edición en Wine con FreeType. Se probaron también estos cuatro ejecutables
en XCB con accesibilidad y Weston anidado.

Frente a `b0f1991`, Qt conservó en Xvfb y Sway anidado los 46 pasos
frente a tres controles por perfil. Los CSV de diferencias generales y
por región coincidieron byte a byte con los anteriores. También coincidieron
las [trazas de 17 pasos](../tab-keys/sessions.json) en Qt y egui. Se mantienen
las diferencias de imagen descritas en [la prueba anterior](../tab-keys/README.md).

Pasaron formato, Clippy, arquitectura, actionlint, 252 pruebas del
workspace con rust-analyzer, una de Rust del laboratorio, 352 de Python
y 16 de CTest en Linux. Persisten avisos del observador de rust-analyzer,
de compatibilidad futura de `block 0.1.6` y de servicios auxiliares de Wine.
Los cinco escritorios físicos, la entrada real de Cocoa y la ejecución
nativa de esta entrega en Windows 11 y los dos Mac siguen pendientes.
