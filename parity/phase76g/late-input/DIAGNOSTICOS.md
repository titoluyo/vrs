# Mantener la fila de Problemas al repetir un diagnóstico

Durante la [prueba de líneas largas](../steady/first-span/README.md)
falló por separado la navegación del panel Problemas. En el archivo Rust
de dos líneas que usa [language-test](../../../qt/language_test.cpp),
se seleccionó el primer error, se alternó la barra secundaria y se pulsó
Intro. Se esperaba la primera línea, pero el cursor permaneció al inicio
de la segunda. Se reprodujo con Qt 6.8.2 y 6.10.3 en Linux.

## Diagnóstico

Con `6f59b08`, una de tres repeticiones de CTest aislando `language`
falló en la comprobación del cursor. Una copia local de la prueba
registró los reinicios del modelo de la lista y dejó procesar eventos
durante unos 900 ms adicionales antes de Intro. En una de tres
ejecuciones había dos filas con las mismas etiquetas antes y después
de recibir otro lote. La lista seguía enfocada, pero el índice actual
pasó de 0 a −1 y se perdió la navegación. Tras la corrección las tres
trazas mantuvieron la fila 0 y terminaron en la línea 0, columna UTF-16
35. La espera adicional se limitó a esa prueba de diagnóstico.

La causa era el contador global de publicaciones. Cada lote lo
incrementaba y Qt vaciaba la lista aunque el contenido fuera idéntico
o correspondiera a otro documento. La [prueba de Rust](../../../crates/services/src/lsp/tests.rs)
lo reprodujo sin temporizadores. El identificador de un mismo lote
pasaba de 2 a 3 al publicarlo dos veces.

## Cambio y límites

El [cliente LSP](../../../crates/services/src/lsp/mod.rs) asigna
ahora un identificador a cada versión sincronizada de cada archivo.
Solo lo sustituye al cambiar alguno de los primeros 500 diagnósticos
admitidos. Se compara el contenido completo, incluido el orden, los
rangos y los metadatos. Dos etiquetas iguales pueden representar destinos
distintos. Una edición, una respuesta con otro rango o el vaciado de la
lista siguen invalidando las filas. Una respuesta de versión antigua
sigue descartándose.

El [puente de Qt](../../../crates/qt-bridge/src/language.rs) consulta
`diagnostics_epoch(&tabs)` para el documento activo. Conserva las
comprobaciones de vista y revisión y el rechazo de acciones obsoletas.
La firma del método Rust ahora requiere el workspace. La interfaz CXX
se conserva. El widget no intenta adivinar el destino por la etiqueta.

## Verificación

En Linux pasaron 269 pruebas del workspace con rust-analyzer, una del
laboratorio Rust, 524 de Python, formato, Clippy, arquitectura y actionlint.
Se ejecutaron seis repeticiones consecutivas de `language` y las dos
suites de 19 casos CTest con Qt 6.8.2 y 6.10.3. Se observaron avisos de
rust-analyzer sobre vigilancia de rutas ausentes.

La navegación pasó también en Xvfb y con el cliente de Wayland sin
DISPLAY en Weston anidado. En el primer intento el directorio personal
temporal impedía que rustup localizara el servidor. Se repitió con
`RUSTUP_HOME` y `CARGO_HOME` del entorno de compilación.

Para repetir con [las dependencias de Qt](../../../qt/README.md#construcción-nativa),
rust-analyzer y rust-src en una sesión Wayland de Omarchy

```bash
cargo test --locked -p vrs-services lsp::
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt --target language-test --parallel 2
ctest --test-dir target/qt -C Release -R '^language$' --repeat until-fail:6 --output-on-failure
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/language-test
```

La comprobación cruzada de Rust incluyó el servicio y sus pruebas para
los tres destinos siguientes.

```bash
cargo check --locked -p vrs-services --tests --target x86_64-pc-windows-msvc --target x86_64-apple-darwin --target aarch64-apple-darwin
```

Esta comprobación no ejecuta los binarios ni las sesiones gráficas.
Entrega intermedia verificada localmente con `[skip ci]`. Siguen
pendientes la ejecución nativa de la corrección en los dos Mac y en
Windows 11 y las pruebas de escritorio con los lectores de pantalla.
