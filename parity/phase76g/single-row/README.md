# 7.6G · Editar una fila sin volver a copiar sus vecinas

Al escribir en un archivo de texto, el control histórico `b56237c`
pedía de nuevo a Rust todas las filas visibles. Las convertía a UTF-16 y
comparaba su contenido antes de reutilizar las composiciones de Qt.
En una ventana estable de 32 filas de 65 536 bytes con CRLF esto significaba
transferir casi 2 MiB por vista, aunque solo cambiara una letra.

El [núcleo](../../../crates/core/src/lib.rs) consulta la última operación
retenida. Usa los resúmenes del índice de grafemas para ubicar una edición
local sin avanzar la indexación. El [puente](../../../crates/qt-bridge/src/panes.rs)
solo comunica una fila si la vista existe y las revisiones son consecutivas.
Cada [vista](../../../qt/editor.cpp) elimina la composición de esa fila.
Al pintar, solicita los intervalos que faltan entre las filas conservadas.
Con la misma ventana basta transferir una línea de unos 64 KiB si el cambio
está a la vista y ninguna si está fuera. Estos volúmenes se deducen de los
rangos de texto y excluyen el resto del protocolo y las estructuras de Qt.

Se mantiene la lectura de la ventana completa si falta el historial o el
índice, se saltan revisiones, hay varios rangos o se alteran los saltos
de línea. Eliminar la X de `\rX\n` une dos saltos en un CRLF y deshacer
vuelve a separarlos. Ambas operaciones requieren la ruta completa. Un
cambio de tema, tabulación o lenguaje invalida las composiciones. En
archivos Rust se sigue recalculando el resaltado porque un comentario
puede modificar los colores de las filas posteriores.

## Repetición

Usar el [procedimiento de líneas largas](../glyphs/README.md#repetición)
con dos compilaciones release y los perfiles en serie. Se alterna el orden
de los ejecutables durante cuatro rondas en Linux x64 con un Xeon Platinum
8573C, Qt 6.8.2, tema Aurora y renderizado por software. X11 usa Xvfb y
Wayland usa Sway anidado. La sonda observa una región del servidor X.
La latencia incluye el compositor anidado en Wayland y excluye el monitor
físico. Cada proceso edita y guarda un archivo de 10 MiB con 160 filas
Unicode y CRLF. Se verifica el contenido completo después de guardar.

Las [muestras de X11](x11.json) y [Wayland](wayland.json) permiten
regenerar la [tabla](TABLA.md) desde la raíz.

```bash
python3 parity/varied_report.py parity/phase76g/single-row/{x11,wayland}.json
```

La CPU durante la edición se mide durante un segundo a partir de 400 ms
después de AvPág. La prueba de 35 segundos sin entrada hace una sola
apertura por binario y perfil. La optimización requiere una edición y
no debería alterar el trabajo en esa segunda prueba.

## Verificación de la edición

Las [pruebas del núcleo](../../../crates/core/tests/edit.rs) cubren acentos
combinantes, deshacer, rehacer, CRLF e historial desactivado. En los
[lotes](../../../crates/core/tests/batch.rs) se comprueba también que
consultar una edición situada más allá del índice conserva su progreso.
El [puente](../../../crates/qt-bridge/src/tests.rs) distingue las vistas
cerradas y los saltos de revisión.

La [prueba de Qt](../../../qt/editing_test.cpp) divide un archivo en dos
vistas. Escribe japonés y una letra con acento combinante en la tercera
fila del segundo grupo. Los píxeles deben cambiar en las dos vistas y
volver a coincidir con los originales después de deshacer. Se compara
una región fija de cuatro filas. En la primera versión de la prueba,
la barra horizontal se ocultó después de dividir. La primera vista pasó
de 299 × 665 a 299 × 679 y el área común coincidió píxel por píxel.
Hay un [recorrido manual en Omarchy](../../../packaging/arch/README.md#editar-líneas-unicode-largas-en-hyprland)
que incluye la verificación del archivo guardado.

Se comprobaron los 46 pasos contra las tres referencias por perfil.
Las 92 capturas PNG y los CSV por ventana y región de Xvfb y Sway
coincidieron byte a byte con el [control](../secondary/README.md).
Persisten las diferencias gráficas frente a VS Code.

Pasaron formato, Clippy, arquitectura, actionlint, 233 pruebas del
workspace con rust-analyzer, una del laboratorio Rust, 300 de Python
y 16 de CTest en Linux. Se repitieron edición, ventana, entrada y
navegación en Xvfb y Weston anidado. MinGW compiló el puente y Qt para
Windows x64. Se verificó la instalación y los cuatro casos pasaron en
Wine con FreeType, con avisos de winebth y winemenubuilder. Para MSVC
y ambos Mac se comprobó Rust en cruzado sin CXX. Persiste el aviso de
compatibilidad futura de `block 0.1.6` en macOS. Siguen pendientes las
sesiones gráficas en equipos reales de los cinco destinos.

## Resultados

En X11 la mediana y el p95 por tecla mejoraron en las cuatro rondas
de cada archivo. Con texto variado la mediana bajó de 28,13 a 19,94 ms
y el p95 de 48,55 a 34,07 ms. Con texto repetitivo bajaron de 20,87 a
14,02 ms y de 39,08 a 26,11 ms. La mediana del pico de RSS durante la
edición bajó 1,44 MiB en el variado y 1,34 MiB en el repetitivo.

La primera edición del archivo variado en X11 pasó de 333,85 a 379,83 ms.
AvPág subió de 87,00 a 103,03 ms y la CPU después de desplazarse pasó
del 19,62 al 26,27 % de un núcleo. En el repetitivo AvPág también subió,
de 80,00 a 86,50 ms. Los intervalos de las rondas se solapan para esas
métricas. Queda repetir el arranque y el desplazamiento en escritorio real.

En Sway, con texto variado, la mediana por tecla bajó de 55,25 a 53,33 ms
y el p95 de 123,38 a 70,60 ms. Ambas métricas mejoraron en tres de las
cuatro rondas. La primera edición subió de 331,38 a 372,12 ms. Con texto
repetitivo la mediana por tecla cayó de 54,51 a 39,71 ms y el p95 de
75,72 a 60,21 ms. AvPág pasó de 87,97 a 112,13 ms y el pico de RSS
subió de 60,13 a 62,43 MiB en ese archivo.

En los 32 procesos se verificaron 640 pulsaciones y 32 guardados exactos.
Ninguna métrica superó el máximo de las cuatro rondas del control en
todas las del candidato. Es un criterio para detectar regresiones
persistentes en este ensayo. Cuatro rondas no bastan para descartar
regresiones menores. En las aperturas sin entrada, el muestreo no registró
actividad de CPU en los últimos cinco segundos de ninguno de los procesos.
