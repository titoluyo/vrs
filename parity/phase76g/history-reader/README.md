# 7.6G · Retirar recientes con Orca

En [f779819](before.json) la × retiraba la ruta. El lector indicaba
que la selección ya no estaba disponible y guardaba silencio al quitar
la última entrada. [Qt](qt.json) ahora identifica la ruta y comunica
qué queda en la lista. El texto del botón incluye la carpeta para poder
distinguir dos archivos llamados `nota.txt`.

## Selección, foco y datos

La [sonda](../../atspi_history.py) abre `a/nota.txt` y `b/nota.txt` con
Ctrl+P en el mismo grupo. Escribe una x al inicio del segundo archivo
sin guardar. Usa la acción `Press` de AT-SPI para pulsar la × en dos
ocasiones y consulta el foco del filtro y la selección de la lista en
cada paso. Entre las dos acciones usa la flecha abajo.

| Acción | Selección | Texto que prepara Orca |
|---|---|---|
| Ctrl+P | b/nota.txt | 1 of 2, b/nota.txt |
| Quitar la primera ruta | Ninguna | Removed b/nota.txt from Recently Opened. Choose a file with the arrow keys. |
| ↓ | a/nota.txt | 1 of 1, a/nota.txt |
| Quitar la última | Ninguna | Removed a/nota.txt from Recently Opened. No recent files. |

Al pulsar Escape, el editor del grupo original recupera el foco con
`xdos`. Los archivos en disco conservan `uno` y `dos`. La × solo está
disponible en la consulta vacía. El [selector](../../../qt/picker.cpp)
conserva la etiqueta antes de reutilizar o destruir la fila. El
[adaptador de accesibilidad](../../../qt/picker_feedback.cpp) agrupa
el aviso de retirada con el estado nuevo en un solo anuncio. El mismo
temporizador de 160 ms cancela mensajes pendientes al cerrar el selector
o cambiar de modo. Los pasos de la prueba tienen pausas para escuchar
cada cambio.

## Evidencia y límites

Los [doce recorridos](runs.json) sin servidor de voz corresponden a
tres repeticiones por versión y perfil en Debian 13 x64. Se usaron Qt
6.8.2, AT-SPI 2.56.2 y Orca 48.1 en Xvfb. En el segundo perfil solo la
aplicación usa Wayland en Weston anidado. El título y los eventos de
teclado del protocolo se guardan para cada ejecución. En ambos perfiles
las trazas de cada versión coincidieron byte a byte.

El recuento `missing_paths` solo abarca la consulta de recientes y las
dos acciones antes de Escape. Fue cero en todas las repeticiones. La
sesión completa registró 75 avisos de rutas accesibles caducadas por
recorrido en ambas versiones. El registro de Wayland los sitúa al abrir
los archivos, antes de la edición de prueba. Falta aislar su origen.
El [análisis posterior de la caché de Qt](../tab-reader/README.md) identifica
el editor retirado y su área visible en el control de esta versión.

La [captura de voz](voice.json) añade un recorrido con Speech Dispatcher
0.12.0 y eSpeak NG 1.52.0 por perfil. El [analizador](../../orca_voice.py)
contabiliza el audio completo y comprueba la secuencia a partir de la
primera selección del historial, después de preparar las dos pestañas.
Las ocho frases completaron la reproducción con señal independiente en PCM
mono de 16 bits a 22 050 Hz. La salida es un archivo ALSA privado.
Quedan pendientes la escucha en equipos reales, la descripción alternativa
para Qt anterior a 6.8, VoiceOver y Narrador.

## Regresión

Los 18 pasos de [retirada con el ratón](../history-action/qt.json)
conservaron su traza en Xvfb y Sway anidado. Los 46 pasos habituales
superaron las comprobaciones de estado frente a los tres controles de
cada perfil. Los informes coinciden con los de [X11](../palette/x11-flows.csv)
y [Wayland](../palette/wayland-flows.csv) de la entrega de la paleta.
La variación de 0,00108 puntos de `P04/query-open` observada en X11 en
la entrega anterior quedó dentro del margen entre controles.

Pasaron 197 pruebas del workspace Rust, 213 de Python y 16 de CTest en Linux.
Se comprobó Rust para macOS Intel y arm64 y Windows MSVC sin el puente.
La instalación cruzada con Qt y MinGW x64 superó la validación de archivos
y las pruebas de entrada y navegación en Wine con avisos de inicio.
Quedan pendientes las ejecuciones nativas en Windows 11 y ambos macOS.

## Reproducción

Usar la [sesión aislada de Orca](../orca/README.md#reproducción) con
directorios nuevos y las [dependencias de síntesis](../quick-reader/VOZ.md#reproducción)
para el último recorrido. Ejecutar en serie. Orca rechazó arranques
simultáneos durante la preparación de la prueba.

```bash
export VRS_FILES=history
for n in 1 2 3; do
    sh parity/orca.sh target/qt/vrs-qt "target/historia-x11-$n"
    VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/historia-wl-$n"
done
VRS_VOICE=1 sh parity/orca.sh target/qt/vrs-qt target/voz-historia-x11
VRS_VOICE=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt target/voz-historia-wl
```

La sonda escribe `files.json` antes de validar. Con el ejecutable anterior
falla la comprobación de las frases. La [guía para Omarchy](../../../packaging/arch/README.md#escuchar-la-retirada-de-rutas-con-orca)
incluye la comprobación manual con el lector de la sesión.
