# Encabezados accesibles en Qt Widgets

En Linux x64 con Qt 6.8.2, Orca 48.1 y AT-SPI 2.56.2 se amplió la
[prueba de P06](../ATAJOS.md) para mostrar también el explorador y
Extensiones antes de abrir la tabla de atajos. Se ejecutó en Xvfb,
con D-Bus privado y salida de voz y braille desactivada. Se mantuvo el
lanzador de [7.6E](../../phase76e/README.md#lector-de-pantalla).

**Diagnóstico.** Las siete [trazas del control](before/qt.txt) que indicaban
una interfaz de texto inválida pasan por QTextDocument::contentsChange y
el cálculo de tamaño o la pintura de QLabel. Las tres etiquetas usaban
HTML para mostrar negrita. El [control compartido](../../../qt/controls.h)
usa texto plano y aplica la negrita mediante estilo. La [prueba de Qt](../../../qt/input_test.cpp)
exige que las tres etiquetas expongan su nombre y el rol de texto estático.

| Ejecución | Eventos de texto con interfaz inválida | Avisos de suscripción Window:Destroy |
|---|---:|---:|
| [Antes](before/qt.txt) | 7 | 4 |
| [Después 1](after/qt.txt) | 0 | 4 |
| [Después 2](after-2/qt.txt) | 0 | 4 |
| [Después 3](after-3/qt.txt) | 0 | 4 |
| [Ventana independiente de Qt](control.txt) | 0 | 1 |

El [programa de control](control.cpp) solo muestra una etiqueta durante
tres segundos. El aviso sobre la suscripción de Orca se reproduce con
Qt Widgets sin enlazar VRS. Se mantiene abierto para repetirlo con la
versión de Qt elegida para distribuir. No se silencian mensajes del
complemento. La sonda falla si detecta de nuevo el aviso de interfaz
de texto inválida.

Los tres ensayos verificaron [la fila de Guardar](after/keyboard.json)
y [el regreso del foco](after/observed.txt). Las vistas [al inicio](after/views.json)
y [al final](after/restored.json) coinciden byte a byte con el control.
Los cursores siguen en 8 y 3, la selección conserva `one`. No se evaluó
la pronunciación ni el comportamiento en una sesión física.

## Control visual y multiplataforma

Ver [binario de partida](../keyboard/meta.json), [nuevo binario](x11/meta.json),
[capturas y trazas](x11), [medidas por paso](x11/results.csv) y
[324 medidas regionales](x11/regions.csv). Los 46 pasos coinciden en los
campos evaluados contra las tres referencias de VS Code. La mediana de
píxeles distintos respecto al primer control pasó del 11,142 % al 11,146 %.
En 44 capturas cambió la rasterización de uno o varios títulos y dos
quedaron idénticas. En [P06](x11/P06/chord.png) la diferencia fue del
22,19 %. Continúan abiertos los seis casos de paridad.

Pasaron las nueve pruebas de Qt en offscreen, X11 sobre Xvfb y Wayland
anidado en Weston. También pasaron las pruebas de Rust y Python y las
comprobaciones de AGENTS.md. La comprobación cruzada de macOS y Windows
excluye CXX y Qt. Faltan las sesiones de accesibilidad reales.

## Reproducción

Seguir los [pasos de P06](../ATAJOS.md#repetición) desde la raíz con
cada binario en un directorio nuevo. Para reproducir el diagnóstico usar
una cuenta de prueba con Qt Widgets, pkg-config, Orca y Xvfb. El formato
de mensajes añade pilas cuando la compilación de Qt lo admite. La sonda
devuelve error con el binario anterior, que emite el aviso diagnosticado.

```sh
QT_MESSAGE_PATTERN='%{time process} %{category}: %{message} %{backtrace depth=16 separator=" > "}' \
    sh parity/orca.sh target/qt/vrs-qt target/lector-titulos
sh parity/phase76g/headers/control.sh target/control-titulos
```
