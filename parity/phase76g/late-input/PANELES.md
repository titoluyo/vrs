# Foco del Explorador, Extensiones y Problemas

## Reproducción y resultado

En `57217b5` fallaron los tres controles con eventos de Qt dirigidos
al receptor anterior después de volver al editor. Los eventos se
inyectaron en el proceso. Falta comprobar si se producen de forma
espontánea con un teclado o método de entrada de cada destino.

| Prueba | Entrada tardía | Resultado que exige el control |
|---|---|---|
| [Navegación](../../../qt/navigation_test.cpp) | Ctrl+Alt+B al árbol de archivos visible y después oculto, o al panel inferior | Mantener la barra secundaria y el foco del editor |
| [Extensiones](../../../qt/extensions_test.cpp) | Confirmación del IME con `東京` y después con `🌍` al campo de filtro | Rechazar la composición, conservar `testfn`, su fila y el foco tras ocultar y mostrar la barra |
| [Lenguaje](../../../qt/language_test.cpp) | Intro en una fila de Problemas tras volver al editor | Conservar el cursor. Con la lista enfocada, Intro debe saltar al diagnóstico |

La [ventana](../../../qt/input.cpp) y los [controles de lenguaje](../../../qt/language.cpp)
aplican la [misma comprobación de foco](../../../qt/input_focus.h) antes
de despachar teclas o aceptar texto. Las decisiones de comandos y de
edición siguen en Rust. La lista enfocada puede dejar que Ctrl+Alt+B
llegue al panel que la contiene. También se envía Tab a una lista de
sugerencias ya cerrada y se comprueban el foco, la revisión y la ausencia
de mensajes de error, antes de navegar con F12.

## Entornos

En Linux x64 se ejecutaron los tres casos con Qt 6.8.2 en Xvfb y en
Weston anidado, sin DISPLAY en el cliente Wayland. Se repitió el caso
de lenguaje con foco explícito en Xvfb. Pasaron los 19 casos CTest con
Qt 6.8.2 y 6.10.3, 267 pruebas del workspace con rust-analyzer, una del
laboratorio Rust y 504 de Python. Se verificaron formato, Clippy, grafos
y actionlint. Se observaron avisos de vigilancia de rutas ausentes en
rust-analyzer y un ciclo de unos 100 ms al preparar sus cachés.

Se compilaron los tres casos para Windows x64 con MinGW. Navegación y
Extensiones pasaron en Wine con FreeType. Wine informó de incidencias
con el menú de inicio y Bluetooth. Queda pendiente ejecutar esta revisión
en Windows 11 con MSVC y en los dos Mac, además de los teclados físicos
de los cinco perfiles.

## Repetición en Omarchy

Desde la raíz con las [dependencias de Arch](../../../packaging/arch/README.md#preparar-el-equipo),
Cargo, rust-analyzer y rust-src disponibles, ejecutar en la sesión Wayland.

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt --target navigation-test extensions-test language-test --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/navigation-test
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/extensions-test examples/aurora
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/language-test
```

Cada ejecutable debe salir con código cero. Conservar la versión de Qt,
la distribución del teclado y el método de entrada para cotejar el
resultado con el [recorrido guiado](../guided/README.md).

La [prueba de publicaciones repetidas](DIAGNOSTICOS.md) cubre la
selección del diagnóstico mientras el servidor sigue enviando respuestas.

## Comparación de los recorridos

Se verificaron los 46 pasos P01 a P06 contra las tres referencias de
cada perfil en Xvfb y Sway anidado con XWayland desactivado. Las 92
capturas RGB y las 12 trazas son idénticas a las de la
[prueba del selector](SELECTOR.md). El [registro por paso](selector.csv)
también coincide byte por byte al repetir la comparación con el nuevo
ejecutable. Persisten las diferencias con VS Code, entre ellas las de P01
a 820 píxeles de ancho, con un 20,74939 % de píxeles distintos en Xvfb.

| Artefacto | SHA-256 |
|---|---|
| VRS Qt Linux del ensayo | `2e989b6e3cb37dc255b951ab3c5d901cb711ec039bb0db4009c592bf45662ed1` |
| Registro por paso | `1f6d2a7a4b175c98146d31dbed6cf9c75ae123605908fff5f6686ab8f1574865` |
