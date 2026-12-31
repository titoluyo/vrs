# 7.6G · Carga de proyectos en rust-analyzer

## Fallo reproducido

En `1af95b3`, al crear los proyectos temporales bajo `target/` de VRS,
Cargo encontraba el manifiesto del repositorio en un directorio superior.
Rechazaba el proyecto de prueba porque no era miembro de ese workspace.
El servidor enviaba esta notificación por su salida estándar.

```json
{"jsonrpc":"2.0","method":"window/showMessage","params":{"type":1,"message":"Failed to load workspaces."}}
```

El cliente procesaba los diagnósticos del archivo, pero descartaba el
aviso del servidor. La ventana esperaba diagnósticos que nunca llegaban.
La siguiente comparación se hizo en Linux x64 con Qt 6.8.2, Cargo y
rust-analyzer de Rust 1.101.0.

| Control anterior | Resultado |
|---|---|
| CTest `language` bajo el workspace, con un directorio simple, un enlace o un nombre Unicode | Falló en los tres casos al esperar el primer diagnóstico |
| CTest `language` fuera del workspace, con enlace, espacios y Unicode | Pasó |
| Rust `real_server` y `real_server_in_qt_session` bajo el workspace | Ambos agotaron los 40 s |
| Dos pruebas de servicio con un mensaje de carga y una sugerencia simultánea | Fallaron al faltar el aviso o el siguiente turno de entrega |

Estos resultados identifican un problema de aislamiento reproducible en
Linux. No determinan la causa de los [fallos de macOS](README.md#integración-continua).
El ensayo de la ventana requiere una opción de CMake que está desactivada
por defecto.

## Cambios

El [cliente de Rust](../../crates/services/src/lsp/mod.rs) entrega los
avisos de `window/showMessage` a través de la misma respuesta de texto
que ya procesan Qt y egui. Si una consulta de completado o definición
termina en el mismo lote, se entrega primero su respuesta y se programa
otra consulta inmediata para el aviso. La notificación no modifica la
versión del documento, el menú ni los diagnósticos.

La [selección de avisos](../../crates/services/src/lsp/notice.rs) conserva
solo el más grave de los pendientes y, a igual gravedad, el último.
Se aceptan errores, advertencias e información. Se descartan trazas y
mensajes vacíos. Se condensan espacios y controles en una sola línea de
hasta 1024 bytes de contenido, con puntos suspensivos si se trunca en un
límite de grafema. La barra de estado de Qt lo muestra durante seis segundos.
Quedan fuera de este ensayo las notificaciones interactivas de VS Code.

Los proyectos de prueba válidos declaran `[workspace]` en su propio
manifiesto. La [prueba de ventana](../../qt/language_test.cpp) crea un
workspace exterior en un directorio temporal con un proyecto hijo
`proyecto café 東京-XXXXXX`. El caso `language-load-error` omite
deliberadamente la declaración interior. Comprueba que se presenta el
error y que al desconectar el servidor se conservan el cambio en memoria
y los bytes originales en disco. El caso `language` conserva el recorrido
de diagnóstico, deshacer, completado tras un emoji y F12.

## Reproducción

En una copia de confianza con rust-analyzer, rust-src y el
[SDK nativo](../../qt/README.md#construcción-nativa), ejecutar desde la raíz.

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt --config Release --parallel 2
ctest --test-dir target/qt -C Release --output-on-failure -R '^language'
cargo test --locked -p vrs-services lsp::
cargo test --locked -p vrs-desktop -p vrs-qt-bridge real_server -- --ignored
```

Para comprobar además el aislamiento de los dos casos Rust en Linux
o macOS, ejecutar la última orden con `TMPDIR` apuntando a un directorio
nuevo bajo `target/`. Por ejemplo, en Bash se puede anteponer
`TMPDIR="$(mktemp -d "$PWD/target/prueba.XXXXXX")"` a la orden de Cargo.
La configuración de Qt anterior añade dos casos opcionales. El empaquetado
normal de Arch usa los 14 casos que funcionan sin el servidor.

## Resultados

En Linux pasaron las 188 pruebas del workspace con las opcionales, una
del laboratorio, 193 de Python y 16 de CTest. El directorio temporal fue
un enlace con espacios y Unicode dentro del workspace. También pasaron
formato, Clippy, arquitectura y las comprobaciones cruzadas de Rust para
macOS x64 y arm64 y Windows MSVC sin el puente. Persisten avisos de
vigilancia de archivos temporales y de compatibilidad futura de
`block 0.1.6`.

En un Xvfb privado se ejecutó `target/qt/language-test -platform xcb`
con y sin `--invalid-workspace`. Se repitió con Weston anidado, sin
DISPLAY para el cliente y con `-platform wayland`. Pasaron las tres
repeticiones de cada caso en ambos perfiles. Se comprobó en la salida
del servidor la presencia de `textDocument/publishDiagnostics` para el
proyecto válido y de `Failed to load workspaces.` para el rechazado.
Solo se usaron textos y proyectos de prueba. No se publican las trazas
del servidor que incluyen rutas locales.

El ejecutable `vrs-qt` también mostró el aviso al abrir la carpeta del
proyecto inválido y pulsar Ctrl+Mayús+R en Xvfb. La imagen corresponde
a los 32 píxeles inferiores de la ventana de 1280 × 800.

![Aviso de error de carga en la barra de estado de VRS](lsp-status.png)

### Windows GNU bajo Wine 10

Se compiló el puente y Qt con MinGW x64 y se verificó el paquete.
En un primer ensayo del proyecto válido, ejecutado en paralelo con
otras pruebas y sin el límite de memoria del laboratorio, se agotó
el plazo de espera del diagnóstico. Wine registró una excepción en
la pila de señales. No se identificó qué proceso la produjo.

Se repitió la [prueba de cierre por sesión](wine/LENGUAJE.md#cierre-por-sesión)
con el límite de 16 GiB por proceso, FreeType y las herramientas de
Windows GNU 1.101.0. En cada par se lanzó primero
`wine64 language-test.exe -platform windows:fontengine=freetype --invalid-workspace`
y luego la misma orden sin la última opción. Se esperó a `wineserver64 -w`
después de cada ejecución. Los seis ensayos y sus cierres devolvieron
código cero. No hubo excepciones en sus registros. Persisten avisos de
Wine sobre NTLM, Bluetooth y el menú de aplicaciones, además de los
avisos del servidor sobre rutas temporales. No se atribuye el cambio
de resultado a una causa concreta.

| Duración del proceso de prueba en Wine | 1 | 2 | 3 |
|---|---:|---:|---:|
| Proyecto rechazado | 15,31 s | 14,18 s | 13,68 s |
| Proyecto válido | 27,98 s | 40,27 s | 39,11 s |

Las duraciones incluyen el arranque de Wine y las herramientas. Queda
pendiente ejecutar en Windows 11 con MSVC, ambos macOS y escritorios
Linux físicos. Estos ensayos de servicio no acreditan la paridad visual
de P01 a P06.
