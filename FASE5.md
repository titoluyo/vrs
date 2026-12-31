# Migración de extensiones de VS Code

## Decisión

Conviene importar directamente los datos declarativos y ofrecer un informe
de lo que queda fuera. Un conversor general de JavaScript a Rust no resuelve
la dependencia de las API del editor, los eventos, el entorno de Node.js o el
estado compartido. Solo invertiría en generación de código para tareas
repetibles tras probar varios complementos con la misma dependencia.

El [ejemplo Aurora](examples/aurora/package.json) es propio. Combina un tema y
dos fragmentos de Rust en una extensión sin código. Las referencias siguientes
corresponden a [VS Code cf7f2fc](https://github.com/microsoft/vscode/tree/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb).
Se inspeccionaron los manifiestos, el código y las pruebas. Las acciones de
referencia se dedujeron de esos archivos, sin ejecutar la interfaz de VS Code.

## Compatibilidad y casos de prueba

| Entrada y acción | Qué aporta el manifiesto | Qué se puede automatizar | Qué requiere adaptación |
|---|---|---|---|
| Seleccionar Abyss (`extensions/theme-abyss`) | Tema oscuro, ID y ruta | Leer el fondo #000c18, texto #6688cc, selección #770811 y colores de ámbitos simples | Herencia, reglas TextMate completas, estilos semánticos y colores del resto de la ventana |
| Insertar `log` de `extensions/javascript` | El mismo recurso para JavaScript y JSX | Leer prefijos y líneas, formar `console.log();` con salto final y situar el cursor entre paréntesis | Sesiones interactivas con varios campos, transformaciones, variables y portapapeles |
| Elegir `merge-conflict.accept.current` de `extensions/merge-conflict` | ID, título, menús y puntos de entrada `main` y `browser` | Inventariar declaraciones y avisar que no se activan | Portar detección de conflictos, edición transaccional, registro de callbacks y llamadas a otros comandos |
| Scripts, módulos nativos o dependencias de Node.js | Metadatos de instalación y ejecución | Identificar puntos de entrada sin cargarlos | Reescribir operaciones de archivos, procesos y red con permisos de la aplicación |

En `src/vs/workbench` se contrastaron las siguientes referencias.

- `services/themes/common/colorThemeData.ts` admite reglas en línea o externas.
  El caso de actualización de cachés en `services/themes/test/common/colorThemeData.test.ts`
  motiva verificar el cambio de color sin modificar el texto.
- `contrib/snippets/browser/snippetsFile.ts` une líneas, expande prefijos y
  prioriza el lenguaje declarado. Los casos `SnippetFile#select` de
  `contrib/snippets/test/browser/snippetFile.test.ts` distinguen ámbitos y fragmentos globales.
- `api/common/extHostCommands.ts` registra y libera callbacks, como verifica
  `dispose calls unregister` en `api/test/browser/extHostCommands.test.ts`.
  `extensions/merge-conflict/src/commandHandler.ts` registra el comando de edición
  y delega comparaciones en `vscode.diff`. La API de VS Code es necesaria
  incluso para la variante web, que no depende del Node.js de escritorio.

## Código ejecutable, propuesta futura

| Alternativa | Ventajas | Costes y límites |
|---|---|---|
| Proceso separado con mensajes versionados | Admite Rust nativo o un adaptador Node.js y permite reiniciar tras un fallo | Arranque y memoria por proceso. Separar procesos por sí solo no restringe archivos ni red. Requiere políticas distintas en Linux, macOS y Windows y distribución por arquitectura |
| WebAssembly con interfaces del anfitrión | Un módulo portable y límites de memoria y ejecución. Rust puede compilar a Wasm | Requiere runtime, límites de CPU y memoria y adaptar dependencias nativas. No ofrece automáticamente Node.js ni la API de VS Code |

Probaría primero Rust y WebAssembly para nuevos comandos. La interfaz v1
debería negociar versión y capacidades antes de activar el módulo, sin acceso
ambiental a WASI. Separar lectura de la selección, propuesta de cambios con
revisión del documento y acceso a rutas autorizadas. Denegar por defecto red,
procesos y secretos. Revocar permisos y cancelar al descargar. Un proceso
aislado sería una alternativa para herramientas nativas de confianza.
Esta fase no ejecuta extensiones ni instala un runtime.

## Inspección desde Cargo

Desde la raíz, sustituye el último argumento por la carpeta descomprimida
que contiene `package.json`. En un VSIX extraído suele llamarse `extension`.

```sh
cargo run --locked -p vrs-extensions --example inspect -- examples/aurora
```

El lector admite UTF-8 con BOM opcional, comentarios y comas finales. Requiere
`publisher` y `name`. Acepta rutas relativas con barras normales, comprueba los
componentes y el destino canónico, y rechaza enlaces y archivos especiales.
No extrae VSIX ni descarga, instala o ejecuta código. Usa una carpeta local
estable durante la lectura. Las comprobaciones no aíslan cambios concurrentes
del sistema de archivos. Límites de 2 MiB por archivo, 8 MiB por importación,
256 entradas por lista del manifiesto y 64 KiB por cuerpo de fragmento.

### Resultados del inspector

Se descargaron para la prueba los manifiestos y recursos referenciados de
la revisión indicada arriba. No se redistribuyen en este repositorio.

| Muestra | Resultado observado |
|---|---|
| Aurora | 1 tema y 2 fragmentos, sin avisos |
| Abyss | 1 tema con 6 colores de editor y 4 ámbitos. El fondo leído fue RGB (0, 12, 24) |
| JavaScript | 12 fragmentos en cada uno de los dos lenguajes, incluidos `log` y `ctor`. Se omitieron 16 por lenguaje con sintaxis no admitida |
| Merge Conflict | 10 comandos inventariados e inactivos, sin cargar los puntos de entrada |

Las pruebas de la biblioteca usan ejemplos locales reproducibles sin red.
Incluyen la expansión de campos, Unicode, recursos malformados, rutas absolutas,
rutas de escape, tamaños excesivos y enlaces simbólicos en Unix.

## Uso en vrs

Abre un archivo Rust y carga Aurora al iniciar el editor.

```sh
cargo run --locked -p vrs-desktop -- --extension examples/aurora crates/desktop/src/main.rs
```

1. Abre **Extensiones** con Ctrl+Mayús+E o desde la paleta. Usa **Importar carpeta…**
   o Ctrl+Mayús+I para elegir la carpeta con `package.json`. En macOS sustituye
   Ctrl por ⌘. La importación es local y dura la sesión. Puedes repetir
   `--extension` y usar `--` antes de rutas que coincidan con una opción.
2. Se activa el primer tema del paquete. Cambia de tema desde el panel o
   pulsa **Tema de vrs** para restaurar los colores iniciales. La importación
   aplica colores #RGB y #RRGGBB al editor, los números de línea, la línea
   activa, la selección y el cursor. En Rust se aplican también los ámbitos
   `keyword`, `comment`, `string` y `constant.numeric`.
3. En una línea nueva escribe `prueba` y pulsa Tab. Se inserta una prueba y
   se selecciona `nombre`. Deshacer recupera el prefijo. También puedes filtrar
   por nombre o prefijo y pulsar un fragmento para sustituir la selección.
   Escribe `hola` y pulsa Tab para probar el ejemplo con emoji.
4. Reimportar el mismo identificador sustituye sus recursos tras validar
   los archivos. Si la lectura falla se mantienen los anteriores. El panel
   enumera comandos inactivos y avisos.

Los fragmentos admiten cuerpo de texto o líneas, varios prefijos, lenguaje
del manifiesto o ámbitos separados por comas. Se infiere el lenguaje por
extensión del archivo. Se conservan los finales de línea del documento y
la sangría literal del fragmento. Solo se activa el primer campo numérico
positivo o, si falta, `$0`. Se admiten `$1`, `${1}` y `${1:nombre}`.
Se omiten fragmentos con campos repetidos, variables, opciones, expresiones
anidadas o transformaciones. Al pulsar Tab gana el prefijo exacto más largo
tras un límite de palabra. Sin coincidencia se mantiene la tabulación normal.

Se comprobó en una ventana Linux X11 el tema Aurora, el gestor, la expansión
de `hola` y deshacer. El escritorio remoto necesitó el controlador de software
Mesa `softpipe` para volver a abrir la ventana durante las pruebas.
