# P06 · Tabla de atajos y retorno al editor

## Cambio observado

Al pulsar Ctrl+K Ctrl+S, la ventana muestra los 29 atajos del registro
de VRS con etiquetas en inglés, las teclas de la plataforma y los contextos
que admiten iniciar cada secuencia. El filtro admite títulos en español,
teclas, condiciones, secuencias exactas entre comillas e identificadores.
La tabla es de consulta. Se conserva la fila al redimensionar. Intro sobre
una coincidencia deja el documento intacto y Ctrl+W devuelve el foco.

Antes, la columna When decía siempre `editorTextFocus`. Ahora la resolución
y la presentación consultan [Binding::enabled](../../crates/commands/src/registry.rs).
Por ejemplo, Buscar en archivos funciona desde el editor o el cuadro de
búsqueda. Los [rótulos de los contextos](../../crates/qt-bridge/src/picker/keyboard.rs)
describen los focos de VRS. La tabla no interpreta expresiones de configuración
de VS Code. La [vista Qt](../../qt/keybindings.cpp) conserva el texto de la
celda cuando pinta cada tecla. El sombreado cubre también la barra de estado.

## Comparación visual en X11

Xvfb, 1280 × 800, 96 ppp, renderizado por software, Linux x64, Qt 6.8.2.
[Revisión base y SHA-256 del ejecutable](keyboard/meta.json).
Se usaron las tres referencias fijadas de VS Code 1.151.1. Ver
[referencia 1](../linux/ref1/P06/chord.png),
[antes](standalone/flow/P06/chord.png) y [después](keyboard/P06/chord.png).

| Región | Píxeles distintos antes | Después | Variación máxima de referencias |
|---|---:|---:|---:|
| Ventana | 78,45 % | 22,18 % | 0,92 % |
| Diálogo | 64,83 % | 21,32 % | 1,49 % |
| Tabla con cabeceras | 66,42 % | 22,46 % | 0,03 % |
| Exterior del diálogo | 99,94 % | 23,53 % | 0,02 % |

Los porcentajes de las dos versiones se calcularon frente a la primera
referencia sin realinear ni excluir píxeles. El diálogo ocupa 1024 × 612
en (128, 94). La tabla ocupa 995 × 525 en (156, 180) dentro del diálogo.
El exterior comprende el resto de la ventana. Los [recuentos completos](keyboard/keyboard.csv)
incluyen los tres controles. La reducción del exterior se explica en gran
parte por la opacidad del sombreado. En la tabla cambiaron también el alto
de cabecera, la posición de las columnas y el color de las filas alternas.

Los [46 pasos](keyboard) coinciden con las tres referencias en gestos,
documento e indicador, foco de ventana, portapapeles y hashes. Las otras
45 capturas son idénticas píxel a píxel a las de la [entrega anterior](standalone/flow).
La mediana global sigue en 11,14 %. Ver [resultados por paso](keyboard/results.csv)
y [324 medidas regionales](keyboard/regions.csv). En una versión intermedia
la tabla oculta restaba espacio a la paleta. Se corrigió el reparto del
espacio y la [prueba de entrada](../../qt/input_test.cpp) comprueba la altura
de la lista al volver a abrirla.

P06 sigue parcial. Difieren el catálogo, la tipografía, el desplazamiento,
los controles de cabecera y la composición con tecla Multi_key. Quedan
pendientes el registro interactivo de una combinación, la edición de
atajos y los comandos externos al registro. Los resultados de Linux no
acreditan la apariencia en otros sistemas.

La [prueba posterior de captura](record/README.md) documenta la consulta
por pulsación y la coincidencia del primer paso de una secuencia.

La [consulta por precedencia](priority/README.md) documenta Alt+P,
el botón de borrado y la primera fila después de vaciar la consulta.

## Accesibilidad y validación

Orca 48.1 y AT-SPI 2.56.2 en un bus privado. Se seleccionó `one` en el
primer grupo y se dejó el cursor del segundo en 8. La consulta
`@command:workbench.action.files.save` produjo [una fila accesible](keyboard/access/keyboard.json)
con las cuatro celdas. [Orca](keyboard/access/observed.txt) registró el foco
del filtro y la vuelta al primer grupo. Los estados de ambas vistas
[antes](keyboard/access/views.json) y [después](keyboard/access/restored.json)
coinciden. Se usó el lanzador de [7.6E](../phase76e/README.md#lector-de-pantalla)
que descarta procesos zombis al comprobar instancias. Voz y braille estaban
desactivados. Se conservan [avisos de Qt](keyboard/access/qt.txt) sobre
Window:Destroy y eventos de texto para interfaces inválidas. La
[prueba ampliada](headers/README.md) identifica su origen y comprueba
la corrección de los eventos de texto.

Pasaron 111 pruebas del workspace con rust-analyzer, una de laboratorio Rust,
56 pruebas de Python, formato, Clippy, grafo y actionlint. Las pruebas
parametrizadas de Rust cubren las teclas de Linux, macOS y Windows. Las
nueve pruebas Qt pasaron en offscreen, X11 sobre Xvfb y clientes Wayland sin
DISPLAY en Weston anidado. La comprobación cruzada de macOS x64 y arm64 y
Windows MSVC excluye el puente. Siguen pendientes las pruebas en esos equipos,
en Wayland real y con salida hablada. Persisten los avisos de notify durante
la prueba del servidor y de compatibilidad futura de block 0.1.6 en macOS.

## Repetición

Usar las [dependencias de X11](../README.md), el SDK de Qt y una cuenta de
pruebas aislada con [Orca](../phase76e/README.md#reproducción). Compilar
en release siguiendo la [guía de Qt](../../qt/README.md#construcción-nativa)
y utilizar destinos vacíos.

```sh
python3 parity/x11.py qt target/qt/vrs-qt target/atajos
for n in 1 2 3; do
    python3 parity/check_state.py target/atajos "parity/linux/ref$n" --qt-input
done
python3 parity/regions.py target/regiones.csv target/atajos parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
python3 parity/compare.py target/diferencias target/atajos parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
python3 parity/keyboard_regions.py parity/phase76g/standalone/flow target/atajos
sh parity/orca.sh target/qt/vrs-qt target/lector
```
