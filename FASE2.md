# Primer editor de escritorio

## Elección de biblioteca

Se probaron dos prototipos de ventana con un área de edición multilínea en
Linux X11. Se hizo clic, se escribió `vrs`, se seleccionó todo y se copió y
pegó al final. Se comprobó visualmente `vrsvrs` en ambos. La comparación es una
muestra de desarrollo sin símbolos, en el mismo escritorio de 1180 × 812
puntos de ventana. El tiempo mide desde main hasta la primera llamada de vista,
sin medir la presentación en pantalla. RSS se leyó a los tres segundos.
Los motores de dibujo son distintos. Estas cifras no predicen la latencia de
tecleo en equipos reales.

| Prototipo | Primera vista | RSS | Integración |
|---|---:|---:|---|
| Iced 0.13.1, tiny-skia | 59 ms | 23016 KiB | Texto con cosmic-text y buen consumo. El adaptador iced_winit 0.13 probado carece de ruta explícita para la composición de winit. |
| egui/eframe 0.31.1, Glow | 93 ms | 98856 KiB | Eventos IME de composición y confirmación, AccessKit y dibujo por fila sin duplicar el documento. |

Se eligió egui para esta etapa por su acceso a los eventos IME y la posibilidad
de controlar directamente la región visible. El coste de memoria de Glow es
un riesgo que conviene volver a medir con aceleración física. Slint requeriría
integrar el documento con otra capa declarativa. Usar winit y wgpu directamente
añadiría la responsabilidad de construir controles y accesibilidad. Esas dos
opciones se valoraron sin mediciones. No se probó un IME físico en los prototipos.

## Editor integrado

`vrs-desktop` usa comandos para editar, seleccionar y navegar. La vista pide
el comienzo de la primera fila visible al núcleo y recorre las siguientes
hasta completar la ventana. En cada fotograma adelanta ocho bloques y deja de
pedir repintados de indexación al llegar al final. Un salto lejano aún puede
exigir que se complete el prefijo pendiente de forma síncrona.

Para la navegación se consultaron [cursorMoveCommands.ts](https://github.com/microsoft/vscode/blob/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb/src/vs/editor/common/cursor/cursorMoveCommands.ts)
y los casos [move down y move down with selection](https://github.com/microsoft/vscode/blob/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb/src/vs/editor/test/browser/controller/cursor.test.ts#L236).
Al bajar se conserva la columna preferida incluso al atravesar una línea
corta. Mayús mantiene el ancla. En vrs se cuentan grafemas, incluidos tabuladores
como una sola posición lógica. No se implementan aún cursores múltiples.

La primera prueba de egui dibujaba por separado los componentes del emoji
👩🏽‍💻. Se incorporó cosmic-text para componer las filas con fuentes del sistema.
La caché de texturas retiene las filas recientes con un presupuesto de cuatro
millones de píxeles. El dibujo básico de egui se usa para líneas de más de
8192 bytes, texturas demasiado anchas o cuando se agota ese presupuesto.
En esos casos pueden faltar glifos o composición avanzada. La selección
bidireccional compleja y la navegación con lectores de pantalla requieren
más pruebas. La entrada IME se comprobó con eventos simulados.

## Verificación

En X11 se abrió un archivo temporal con un acento combinado, un emoji y CRLF.
Se sustituyeron dos grafemas, se deshizo, se guardó y se compararon los bytes.
Tras rehacer y guardar se comprobó el resultado en disco. Se verificaron
también el aviso al cerrar, la cancelación, el selector de archivo, la rueda,
el arrastre y el pegado en la línea 350001 de un archivo de 12250000 bytes.
Al cambiar de archivo la vista vuelve al principio.

La matriz de GitHub Actions compila y ejecuta las pruebas en Linux, Windows y
macOS Intel y Apple Silicon. En este entorno Linux se ejecutaron las pruebas
y se hizo `cargo check --workspace --all-targets --locked` para los destinos
`x86_64-pc-windows-msvc`, `aarch64-apple-darwin` y `x86_64-apple-darwin`.
Quedan por validar las ventanas en Windows 11, ambas arquitecturas de macOS
y Wayland, incluido el escalado y un método de entrada nativo.

## Medición de la interfaz

Para repetir en Linux con el mismo contenido sintético:

```sh
archivo=$(mktemp)
python3 -c 'import sys,pathlib; pathlib.Path(sys.argv[1]).write_bytes(("prueba 👩🏽‍💻 abcdefghij\r\n"*350000).encode())' "$archivo"
VRS_TIMINGS=1 cargo run --locked --release -p vrs-desktop -- "$archivo"
```

Esperar a que termine el índice, pulsar Ctrl+Fin y escribir veinte letras
individuales. La instrumentación solo imprime tiempos. En la máquina de la
fase 1, una ejecución de la versión con cosmic-text dio 78,354 ms desde main
hasta el primer callback de pintura y 99556 KiB residentes a los cuatro segundos.
El p95 de las 20 entradas fue 1,439 ms desde la recepción en eframe hasta el
callback de pintura de Glow. No incluye la espera previa del SO ni el tiempo
de presentación del monitor. [Muestras en microsegundos](benchmarks/desktop.csv).
