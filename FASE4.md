# Herramientas de lenguaje

## Resaltado de Rust

Abre un archivo `.rs`. El resaltado local funciona sin servidor. Reconoce
palabras clave, números, nombres que empiezan por mayúscula, cadenas, cadenas
crudas y comentarios anidados. Es un análisis léxico parcial, sin resolución de
tipos, macros ni gramáticas de extensiones.

Se consultaron `textModelTokens.ts` y los casos de cambio de intervalo de
`textModelTokens.test.ts` en [VS Code cf7f2fc](https://github.com/microsoft/vscode/tree/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb/src/vs/editor).
Al convertir el inicio de un comentario de bloque en comentario de línea,
la siguiente línea vuelve a mostrar palabras clave. La prueba
`incremental_comments` verifica esa transición y deshacer con CRLF y emoji.

vrs guarda el estado al final de cada línea, invalida a partir de la edición
y calcula hasta la ventana visible por lotes de 512 líneas o 64 KiB, terminando
la línea en curso. Deshacer y rehacer reinician la caché. Las texturas distinguen
el mismo texto dentro y fuera de un comentario. Las líneas que exceden el
tamaño de textura usan el mismo análisis con el dibujado de egui.

## Servidor y diagnósticos

Instala los componentes del toolchain y abre la raíz de un proyecto Cargo.

```sh
rustup component add rust-analyzer rust-src
cargo run --locked -p vrs-desktop -- . crates/desktop/src/main.rs
```

En un proyecto de confianza pulsa **Rust · iniciar** o Ctrl+Mayús+R (⌘+Mayús+R
en macOS). El ejecutable se busca en PATH o en la variable de entorno
`VRS_RUST_ANALYZER`, que admite una ruta sin argumentos. El servidor puede
invocar Cargo. La configuración inicial desactiva los scripts de compilación,
macros de procedimiento y la comprobación externa al guardar. Los diagnósticos
nativos de rust-analyzer se muestran debajo de la pestaña activa. Pulsa uno
para seleccionar el intervalo indicado.

Se sincronizan al abrir, editar y cerrar los archivos Rust bajo la raíz elegida.
Sin carpeta se toma el directorio del archivo. Los cambios envían texto completo
por versión y el coste de la copia crece con el archivo. La lectura y la
escritura del protocolo se ejecutan en hilos independientes. Se ignoran los
diagnósticos con versión desactualizada. Como límite local se conservan los
primeros 500 por archivo (véanse los casos de límites de
`markerDecorationsService.test.ts` y el servicio del mismo nombre de la
revisión anterior). Cambiar de carpeta detiene el servidor. Tras una interrupción
pulsa **Rust · iniciar** para sincronizar de nuevo las pestañas sin perder cambios.

### Prueba de integración

```sh
cargo test --locked -p vrs-desktop real_server -- --ignored --nocapture
```

Requiere Cargo y rust-analyzer. Un proyecto temporal con un error de sintaxis
después de 🌍 comprueba la columna UTF-16 y la conversión a grafemas. Se termina
el proceso, se recupera el diagnóstico tras reiniciar y se verifica que el
archivo original sigue intacto y que deshacer conserva su historial.

## Completar nombres e ir a definición

Con el servidor activo, pulsa Ctrl+Espacio (también en macOS). Selecciona con
↑ o ↓ y acepta con Intro, Tab o un clic. Esc descarta la lista. F12 salta
a la definición. Ambas acciones están en la paleta si el sistema reserva una
combinación. Las respuestas se descartan al cambiar la selección, la versión
del documento o la pestaña antes de recibirlas.

El menú ofrece hasta 100 coincidencias por prefijo sin distinguir mayúsculas.
Se aceptan ediciones simples de texto, sin fragmentos con variables ni cambios
adicionales como importaciones automáticas. F12 usa el primer destino local
devuelto como `Location` o `LocationLink`. No se muestran destinos virtuales
ni un selector entre varias definiciones.

Se revisaron el ciclo de cancelación de `suggestModel.ts` y las pruebas
`events - cancel/trigger` y `events - suggest/empty`, junto con la recopilación
de destinos de `goToSymbol.ts` y el caso `nearestReference` de
`referencesModel.test.ts` en la revisión indicada. Se usaron el código y las
pruebas como referencia sin ejecutar la interfaz de VS Code.

En la prueba real se escribe `salu` tras un emoji, se solicita la lista, se
acepta `saludo` por teclado en egui y se comprueba que F12 selecciona el nombre
en la declaración. Deshacer recupera el prefijo. Otra prueba abre una definición
en un archivo distinto. Una columna dentro de un par sustituto o grafema
combinado se rechaza para evitar una edición parcial.
