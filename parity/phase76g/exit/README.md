# Cierre de ventana y confirmación de cambios

El registro de Rust distingue `workbench.action.closeActiveEditor`
(Ctrl+W) de `workbench.action.closeWindow` (Ctrl+Mayús+W). En macOS la
tecla principal es ⌘. En Qt el menú File, la paleta y el editor envían
el mismo comando. Tanto este comando como el cierre del sistema usan la
confirmación por documento del modelo. El atajo se resuelve con el foco
en el editor, fuera de una composición o diálogo. Queda pendiente cubrir
otros contextos del escritorio y validar el menú nativo de macOS.

La [prueba de edición](../../../qt/editing_test.cpp) detectó que cancelar
la confirmación de un archivo abierto en dos grupos podía mover el foco
al primer grupo. La [selección de vista](../../../crates/workspace/src/lib.rs)
ahora conserva la vista activa si muestra el documento por confirmar.
Se mantiene el orden de los documentos pendientes. El ensayo cancela,
comprueba que las dos vistas siguen abiertas y que el disco no cambió,
repite el atajo desde la misma vista y guarda antes de salir. También
cubre cierre sin cambios, fallo de escritura y edición durante la indexación.
La [prueba con egui](../../../crates/desktop/src/tests.rs) fuerza un error
al guardar desde el atajo y recupera los cambios.

## Comparación con VS Code en X11

En Debian 13 x64, Xvfb de 1280 × 800 a 96 ppp, tres perfiles nuevos de
VS Code 1.151.1 y tres del candidato Qt 6.8.2. Usar el archivo `a.txt`
de [fixture.py](../../fixture.py) y la configuración base de
[transition.py](../../transition.py). Abrir el archivo suelto, enfocar la
ventana y pulsar Ctrl+Inicio, x y Ctrl+S. Verificar que los bytes son el
prefijo `x` seguido del archivo original completo, pulsar Ctrl+Mayús+W,
esperar hasta 15 segundos y leer de nuevo el archivo.
Las [seis ejecuciones](x11.json) salieron con código cero y el mismo
SHA-256 final. Este recorrido compara el cierre tras guardar. Las
pruebas de confirmación anteriores validan las protecciones de VRS.

## Regresión

Los [46 pasos](flow/results.csv) coinciden con los tres controles de X11
en los campos comprobados. El [metadato](flow/meta.json) registra la
revisión de partida y el hash del binario con los cambios. Frente a la
[serie anterior](../contrast/flow/results.csv) coinciden 44 imágenes.
Cambió una zona de 14 × 5 píxeles en [P04](flow/P04/palette.png) sin
cambio en el porcentaje frente a VS Code. Al añadir la fila de cierre a
[P06](flow/P06/chord.png) la diferencia visual pasó de 22,18525 % a
22,25479 %. La mediana se mantuvo en 10,9791 %. Persisten diferencias
visuales y de cobertura de comandos.

Pasaron 115 pruebas Rust con las integraciones de rust-analyzer, una de
lab75 en Rust, 64 de Python y 14 de Qt en cada configuración de Linux
(offscreen, Xvfb y Weston anidado). Se repitió la serie de X11 desde la
prueba de entrada tras un fallo de conexión a Xvfb. Se verificaron el
formato, Clippy, arquitectura e instalación local. En macOS Intel y ARM y
Windows MSVC solo se comprobó Rust de forma cruzada sin el puente CXX.
Se mantiene el aviso de compatibilidad futura de block 0.1.6 en macOS.
Faltan las pruebas nativas y gráficas de esos destinos.

## Recuperación con cierre normal

Se instalaron los [paquetes de ca6473b](packages.json) en directorios
privados. El empaquetado repetido produjo los mismos archivos comprimidos.
Qt ocupa 2 642 780 bytes y egui 6 939 974 bytes. Se mantienen los avisos y
las [limitaciones de distribución](../README.md#paquetes-y-licencias).

Se repitió el [recorrido de recuperación](../README.md#recorrido-de-recuperación)
en [X11 con Xvfb](x11-recovery.json) y en [Wayland con Weston anidado](wayland-recovery.json).
La [sonda](../../../scripts/check_recovery.py) envía Ctrl+Mayús+W tras
confirmar la escritura. Las seis ventanas de las dos cadenas Qt → egui → Qt
salieron con código cero dentro de 15 segundos. Se leyeron los archivos
antes y después del cierre. Los bytes se conservaron en cada transición,
incluidos los saltos CRLF y las secuencias Unicode. La primera y la última
edición en Qt coinciden con el hash del ensayo anterior en ambos perfiles.
El arnés solo fuerza la salida del editor para limpiar una prueba fallida.
La prueba unitaria rechaza tanto una terminación por señal como un archivo
alterado durante el cierre.

Usar los [comandos de repetición](../README.md#repetición-en-debian-13-x64)
con binarios que incluyan el atajo de ventana. Para reproducir la prueba
original con los paquetes anteriores se necesita el arnés de `ca49690`.
