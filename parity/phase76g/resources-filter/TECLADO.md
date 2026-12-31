# P06 · Regresar al editor con Extensiones abierta

En `293e21a`, con el paquete Aurora en un archivo Rust, se escribió
`testfn` y se pulsó ↓. Se devolvió el foco al editor con `setFocus` y
se envió Intro directamente a la lista que acababa de perderlo. La fila
seguía visible y habilitada. Falló la comprobación del texto original y
su revisión. Es un envío tardío simulado con Qt. Al repetir el regreso
con Ctrl+1 apareció además una recarga que dejaba vacía la selección de
la lista en el primer cambio de foco.

El [adaptador de teclado](../../../qt/input.cpp) identifica el contexto
por pertenencia al panel de Extensiones. Sus cuatro controles pasan por
la misma resolución de Rust. Anteriormente Installed recibía el contexto
del campo de búsqueda y el botón + carecía de ese filtro de teclas. Qt
descarta las pulsaciones tardías antes de interpretar las flechas o Intro.
La [prueba complementaria](../late-input/README.md) cubre el sentido
contrario, del editor a la barra lateral.

El [panel](../../../qt/extensions.cpp) registra los cambios de lenguaje
y de versión del catálogo también cuando está oculto. Difiere la recarga
hasta que se muestre. Mientras sigan vigentes, conserva las filas aunque
cambie el foco. El servicio de Rust sigue determinando los recursos
disponibles para cada editor.

## Repetir y comprobar

Ejecutar la [prueba con Aurora](README.md#repetir-en-omarchy). El
[control de Qt](../../../qt/extensions_test.cpp) comprueba además
estos pasos sobre archivos temporales.

| Paso | Resultado |
|---|---|
| Ctrl+1 desde «Prueba unitaria» y alternar dos veces la barra | El editor tiene el foco y se conservan el índice y la fila |
| Enviar Intro a la lista y ↓ al filtro sin devolverles el foco | Se conservan el texto, la revisión y el foco del editor |
| Ctrl+1 o Escape desde + e Installed | El foco vuelve al editor y se conserva `testfn` |
| ↓ desde el filtro e Intro numérico en la lista | Se inserta una sola vez y se selecciona `nombre` |
| Ocultar la barra, abrir un archivo de texto plano y mostrarla | El paquete sigue instalado y el filtro no devuelve fragmentos |
| Repetir con el archivo Rust | Reaparece el resultado con la misma consulta |

Con dos grupos se comprobó también que Escape vuelve al
grupo activo y Ctrl+1 al primero. En macOS el modificador primario es ⌘.

## Evidencia en Linux x64

Pasaron los controles de Extensiones, Entrada y Navegación en Xvfb y
en Weston anidado. Extensiones pasó también con `offscreen` a 100 %,
125 %, 150 % y 200 %. En Xvfb y Sway anidado se reprodujo la misma
[traza de foco](../selection-focus/states.json) de cinco pasos con el
ejecutable Qt `4c087b119458d63c12e920f75d19802ff824d24dec611b7a24b29265fb260646`.

Pasaron los controles de estado de los 46 pasos de P01–P06 frente a
tres referencias por perfil. Las 92 capturas coinciden en RGB con las
de `293e21a`. Esta comprobación de regresión conserva las diferencias
visuales y de catálogo [documentadas en P06](README.md).

Pasaron 19 pruebas de CTest, 267 del workspace con rust-analyzer, una
del laboratorio Rust y 494 de Python. Pasaron formato, Clippy, actionlint
y los cuatro grafos de arquitectura. rust-analyzer informó de rutas
ausentes durante la vigilancia de archivos. Entrega intermedia con
`[skip ci]`. Quedan pendientes la ejecución nativa de esta revisión en
macOS Intel, Apple Silicon y Windows 11, y la prueba en los cinco
escritorios físicos.
