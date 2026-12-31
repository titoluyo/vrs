# 7.6G · Recorrer pestañas con Orca

Al mantener Control y pulsar Tab, el [selector de recientes](../../../qt/recent.cpp)
reconstruía todas las filas en cada pulsación. Orca recibía eventos para
objetos que Qt ya había destruido. En [d0d262e](before.json), se podía
oír el eco de Tab sin saber si el destino era `a/nota.txt` o `b/nota.txt`
antes de soltar Control.

El selector compara el número, orden e identificadores de las vistas
que entrega Rust. Mientras se conserven, reutiliza las filas de Qt.
Si cambian, invalida los índices anteriores. La [prueba de navegación](../../../qt/navigation_test.cpp)
verifica ambos casos, incluido el cierre de una pestaña desde la lista.
El nombre accesible incluye la ruta y permite distinguir los botones
de cierre. En Qt 6.8 o posterior, tras una pausa de 220 ms se anuncia
la posición, la ruta y si hay cambios sin guardar. La confirmación y
la cancelación detienen el temporizador. El teclado permanece en el editor.

## Recorrido con dos pestañas

La [sonda de AT-SPI](../../atspi_cycle.py) abre dos archivos de prueba
del mismo nombre en carpetas distintas. Añade una x antes de `dos` en
la pestaña b sin guardar. Cada paso comienza con Control pulsado.
Se envía Tab con un intervalo solicitado de 100 ms, se esperan 1,7 s
para consultar la selección y se suelta Control tras confirmar o cancelar.

| Pulsaciones de Tab | Última fila resaltada | Frase de Orca | Texto al terminar |
|---|---|---|---|
| 1 | a/nota.txt | 2 of 2, a/nota.txt | uno |
| 9 | b/nota.txt | 2 of 2, b/nota.txt, unsaved changes | xdos |
| 7 y Escape | a/nota.txt | 2 of 2, a/nota.txt | xdos |

Los archivos en disco conservaron `uno` y `dos`. Se comprobaron el grupo,
el foco y el texto después de cada recorrido. La velocidad de inyección
es una condición de la prueba. No se midió la latencia del teclado físico.

## Resultados

Se hicieron tres repeticiones por versión y perfil en Debian 13 x64,
Qt 6.8.2, Orca 48.1 y AT-SPI 2.56.2. En Xvfb se usó xcb. En Weston
anidado se verificaron el título y los eventos de teclado del cliente
Wayland. El lector y la inyección de teclas permanecieron en X11.
Los [resultados](runs.json) incluyen los avisos de la sesión completa
y las selecciones de objetos caducados procesadas por Orca durante
Ctrl+Tab. La [clasificación de caché](../../atspi_cache.py) identificó
todas las rutas caducadas de la versión anterior como filas de lista.

| Perfil | Avisos antes | Avisos después | Selecciones caducadas antes | Selecciones caducadas después |
|---|---|---|---|---|
| X11 | 1262, 1346, 1054 | 0, 0, 0 | 20, 18, 8 | 0, 0, 0 |
| Wayland | 1313, 1354, 1212 | 0, 0, 0 | 15, 21, 10 | 0, 0, 0 |

Las seis repeticiones y dos [pruebas de síntesis aislada](../quick-reader/VOZ.md)
dieron la misma [traza de Qt](after.json). Se completaron las tres frases
en cada perfil con eSpeak NG y salida ALSA privada. El analizador empieza
a verificar los anuncios de Ctrl+Tab después de preparar las pestañas.
Se contabilizan los bytes de audio de toda la sesión.

Este caso reproduce el fallo al recorrer filas. Sigue sin atribuirse
cada aviso de la [ejecución anterior bajo carga](../tab-reader/README.md)
donde se abrieron archivos con Ctrl+P. Persiste el aviso de suscripción
`Window:Destroy`. Faltan la escucha en escritorio físico, el comportamiento
con Qt 6.5–6.7, VoiceOver y Narrador.

## Reproducción

Seguir la [preparación de Orca](../orca/README.md#reproducción)
en una cuenta de prueba y las [dependencias de voz](../quick-reader/VOZ.md#reproducción).
Usar directorios nuevos y ejecutar un lector por vez. El script escribe
`files.json` antes de validar, también al probar el ejecutable anterior
que falla la comprobación. Los registros de depuración pueden contener
rutas locales y deben permanecer privados.

```sh
export VRS_FILES=cycle
for n in 1 2 3; do
    sh parity/orca.sh target/qt/vrs-qt "target/ciclo-x11-$n"
    VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/ciclo-wl-$n"
done
VRS_VOICE=1 sh parity/orca.sh target/qt/vrs-qt target/ciclo-voz-x11
VRS_VOICE=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt target/ciclo-voz-wl
```

En Omarchy se puede [comprobar la lectura con el teclado físico](../../../packaging/arch/README.md#recorrer-pestañas-con-orca).

## Regresión

En X11 los [16 estados de P03 con teclado y ratón](recent.json)
coincidieron con las [tres referencias](../recent/README.md).
Los informes de 46 pasos frente a tres controles por perfil fueron
idénticos a los de la entrega de la paleta en [X11](../palette/x11-flows.csv)
y [Sway anidado](../palette/wayland-flows.csv).

Pasaron formato, Clippy, arquitectura, 197 pruebas de Rust con las de
integración, 221 de Python y 16 de CTest en Linux. Se comprobó Rust en
cruzado para macOS Intel y Apple Silicon y Windows x64 MSVC sin el puente
CXX. Con MinGW x64 se compiló también Qt y se probaron entrada, navegación
y ciclo de vida en Wine, con mensajes sobre menús y Bluetooth. Queda
pendiente la validación nativa de esos destinos.
