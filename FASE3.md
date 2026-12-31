# Trabajo con proyectos

Desde la raíz, ejecuta `cargo run --locked -p vrs-desktop -- . README.md PLAN.md`.
El panel muestra una raíz por ventana. Usa **Carpeta…** para cambiarla sin
cerrar archivos y **Panel** para ocultar el árbol. Los directorios se cargan
al desplegarlos. El botón de actualización vuelve a leer los directorios
abiertos. El árbol omite enlaces simbólicos y archivos especiales.

Un clic abre un archivo o activa su pestaña existente. El botón + crea un
documento. Cada pestaña conserva cursor, selección, desplazamiento e historial.
La ruta completa se muestra al pasar el puntero. El botón × o el botón central
cierran una pestaña. Al cerrar la ventana se pregunta por cada documento
modificado. Cancelar conserva incluso las pestañas cuyo descarte se había
confirmado. Guardar como impide sobrescribir otro archivo abierto.

## Referencias de comportamiento

Se consultó [VS Code cf7f2fc](https://github.com/microsoft/vscode/tree/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb/src/vs)
para diseñar pruebas independientes. En `explorerView.ts` y
`multiEditorTabsControl.ts` la apertura se delega al editor. Como en el caso
`Multiple Editors - closing picks next to the right` de `editorGroupModel.test.ts`,
cerrar la pestaña activa selecciona su vecina derecha si existe. En vrs todas
las pestañas son persistentes durante la sesión, sin modo de vista previa.

## Paleta y atajos

Abre **Comandos** con F1 o Ctrl+Mayús+P. Escribe palabras en cualquier orden,
usa ↑ y ↓ para elegir, Intro para ejecutar y Esc para cancelar. Puedes pulsar
también una opción con el ratón. Los atajos y la paleta comparten un registro.
En macOS sustituye Ctrl por ⌘ salvo en los cambios de pestaña.

| Acción | Teclas |
|---|---|
| Nuevo archivo, abrir archivo, abrir carpeta | Ctrl+N, Ctrl+O, Ctrl+Mayús+O |
| Guardar, guardar como | Ctrl+S, Ctrl+Mayús+S |
| Pestaña siguiente, anterior | Ctrl+Tab, Ctrl+Mayús+Tab |
| Cerrar pestaña, alternar explorador | Ctrl+W, Ctrl+B |
| Deshacer, rehacer | Ctrl+Z, Ctrl+Mayús+Z o Ctrl+Y |
| Seleccionar todo, principio, final | Ctrl+A, Ctrl+Inicio, Ctrl+Fin |

Se revisaron el filtro de `commandsQuickAccess.ts` y la resolución de atajos de
`keybindingResolver.test.ts`. El filtro local compara palabras del título sin
distinguir mayúsculas. Los atajos son combinaciones fijas de una pulsación.
Las pruebas ejercitan el filtro, la precedencia de modificadores, la navegación
circular entre pestañas y la ejecución desde una paleta de egui.

## Búsqueda en segundo plano

Usa Ctrl+F para el archivo activo o Ctrl+Mayús+F para la carpeta (⌘ en macOS).
También puedes cambiar el ámbito en **Buscar**. Escribe texto literal de una
línea y pulsa Intro para iniciar la búsqueda y volver a escribir en el editor.
Se distinguen mayúsculas. Pulsa un resultado para abrir el archivo y seleccionar
la coincidencia, respetando los límites de grafemas. Si el texto ya no coincide
en esa posición, repite la búsqueda.

Esc cancela la consulta en curso y conserva los resultados recibidos. Pulsa
Esc de nuevo para cerrar el panel. Cada consulta usa un hilo con un canal de
64 mensajes. Cancelar desconecta el receptor y avisa al hilo. La interfaz
procesa hasta 128 mensajes por fotograma y muestra hasta 2000 resultados.
Como referencia se revisaron la comprobación de cancelación antes de notificar
progreso en `searchService.ts` y los casos de cancelación en `searchModel.test.ts`
de la revisión indicada arriba.

La consulta local copia el texto de la pestaña activa al empezar. En una
carpeta se copian los documentos modificados con ruta bajo esa raíz para
incluir los cambios sin guardar y evitar duplicados. Estas copias temporales
pueden costar memoria y tiempo de inicio en documentos grandes. El recorrido
en disco omite enlaces, archivos especiales y directorios `.git`, `target` y
`node_modules`. Cuenta como omitidos los errores de lectura, los archivos de
más de 32 MiB y los que contienen NUL o UTF-8 inválido.

Las pruebas del workspace simulan la escritura durante una búsqueda, la
cancelación con resultados pendientes y una nueva consulta independiente.
También cubren el límite de resultados, cambios sin guardar, saltos de línea
mixtos y selección Unicode. En Linux se comprobó en la ventana de vrs la
búsqueda por atajo en dos archivos, la apertura de una coincidencia en otra
pestaña y el regreso al explorador con Esc.
