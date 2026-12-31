# 7.6G · Volver desde Atajos en Wayland sin X11

Al cerrar Atajos con Ctrl+W, Qt trasladaba el foco al siguiente control
de la ventana al ocultar la tabla. Orca anunciaba el botón de posición
antes de volver al editor. El [selector](../../../../qt/picker.cpp) ahora
devuelve el foco antes de ocultar la tabla. El mismo filtro de cambio
de foco que se usa con el ratón cierra la tabla. Se conserva el cierre
explícito si la ventana está inactiva. La [prueba Qt](../../../../qt/input_test.cpp)
observa todos los destinos del foco durante el cierre. Falló con el
control de `4e4926a` y pasó tras el cambio.

## Mediciones

En Debian 13 x64, Qt 6.8.2 y Orca 51.2 se conectaron al mismo Sway
1.10.1 con una salida virtual de 1280 × 800, Pixman y XWayland desactivado.
Se usaron wtype 0.4, AT-SPI 2.62.2, Speech Dispatcher 0.12.0 y eSpeak NG
1.52. La salida fue PCM en un dispositivo ALSA privado sin altavoces.

| Intervalo entre dividir y pulsar ↓ | Foco directo antes | Foco directo después | Nueve anuncios completos antes | Nueve anuncios completos después |
|---|---:|---:|---:|---:|
| 300 ms | 0/3 | 3/3 | 2/3 | 1/3 |
| 2300 ms | 0/3 | 3/3 | 3/3 | 3/3 |

Cada control registró dos eventos de foco de Orca sobre el botón de
posición. Los seis recorridos finales volvieron directamente al grupo
0. Tras recuperar el foco siempre se completó el anuncio del grupo 0.
Se conservaron la [selección de `one` y los cursores en 3 y 8](../views.json),
[la fila de Guardar](../keyboard.json), el archivo y la correspondencia
de 200 puntos con el texto [antes](views-geometry.json) y
[después](restored-geometry.json) de la consulta en cada recorrido.

La voz sigue siendo sensible a la sucesión de eventos. En un control
y en un recorrido final de 300 ms, la lectura del grupo 3 fue interrumpida
antes de anunciar la pestaña. En otro recorrido final quedó incompleta la
lectura al volver de Extensiones, antes de abrir Atajos. Estas interrupciones
preceden al cierre corregido. El número de muestras y la carga variable
del equipo impiden atribuir la diferencia al cambio. Se conserva también
un intento previo en paralelo con otras pruebas (`qt-300-1`) con dos
interrupciones, fuera de las series de tres. La pausa de 2300 ms es un
control del experimento. El editor no añade esperas.

Los [resultados](runs.json) agrupan los informes por ejecutable y guardan
las huellas de los cinco JSON comunes. En `voice`, cada par indica muestras
y amplitud máxima en el orden de `messages`. Un valor nulo identifica una
lectura interrumpida. Se cuentan nueve mensajes concretos, excluyendo el
eco del filtro y la lectura de rutas, entre otros. La [sonda](../../../orca_wayland.py)
comprueba el orden, la señal y el final de cada intervención usando
[los registros del sintetizador](../../../orca_voice.py). Solo se omite
el salto final de una frase hablada. No se normaliza el archivo editado.

## Repetición

En una cuenta de pruebas aislada, sin otro lector activo, preparar las
versiones anteriores, PyGObject con Atspi, D-Bus y Qt Wayland.
Desde la raíz, elegir una ruta corta y nueva para cada prueba.

```sh
sh parity/orca_wayland.sh target/qt/vrs-qt target/sway-lector-1
VRS_SPLIT_DELAY=2300 sh parity/orca_wayland.sh target/qt/vrs-qt target/sway-pausa-1
```

El [lanzador](../../../orca_wayland.sh) usa un bus privado y mantiene
un teclado virtual mientras consulta AT-SPI. Al desconectar el único
teclado entre pasos, Sway retiraba el foco. El informe queda en
`report.json`. El comando falla si el foco se desvía o falta un anuncio
completo. Los registros de depuración locales contienen rutas y no se
deben publicar sin revisar.

Orca 48.1 abortó al consultar DISPLAY sin servidor X. Se usaron los
paquetes de Debian para Orca 51.2 y AT-SPI 2.62.2 extraídos localmente,
con rutas de activación D-Bus ajustadas al directorio de prueba y
pgrep limitado a procesos vivos para excluir instancias ya terminadas.
Persisten los avisos de suscripción Window:Destroy de Qt, de objetos
sin padre durante consultas de Orca y de braille sin BrlAPI. No se
detectaron eventos de texto con una interfaz inválida. Quedan pendientes
la escucha humana, el teclado físico, el uso con Hyprland, VoiceOver
y Narrador.

## Otros controles

En Xvfb con Orca 48.1, sin síntesis, se repitió una vez el
[recorrido anterior](../README.md) por ejecutable. El lector volvió
directamente en ambos y los cinco JSON fueron idénticos entre versiones.
La prueba de Qt detecta el desvío incluso cuando Orca omite el evento.

Pasaron los 16 casos de CTest en Linux y las pruebas de entrada, edición
y navegación en Xvfb y Weston anidado. Los 46 pasos de cada perfil
coincidieron en estado con las tres referencias. Las mediciones de ventana
y regiones coinciden con las del [control de conversión](../../convert/README.md#paridad-visual-y-límites),
incluidas sus diferencias visuales. MinGW compiló el puente y superó la
inspección de instalación. En Wine con FreeType pasaron entrada, edición
y navegación, con avisos de winemenubuilder y winebth. La comprobación
cruzada de Rust para Windows MSVC y macOS Intel y Apple Silicon excluye
el puente CXX. Persiste el aviso de compatibilidad futura de block 0.1.6.
