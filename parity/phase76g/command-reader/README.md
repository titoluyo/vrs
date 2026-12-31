# P04 · Foco y voz de la paleta

En `47687f5`, tras seleccionar `one` en el editor y buscar `one` en la
barra principal, se ocultó la barra y se eligió la tercera acción de la
paleta. AT-SPI seguía indicando foco en la fila oculta al volver tanto
a la búsqueda como al editor. Orca omitió las tres filas al navegar y
leyó una vez la posición del cursor al pulsar Intro.

El [selector](../../../qt/picker.cpp) conserva el índice antes de ejecutar
la acción, retira la fila actual y libera el foco antes de ocultarse.
Así Qt evita el paso por el siguiente botón de la ventana. La
[prueba de navegación](../../../qt/navigation_test.cpp) comprueba también
la cancelación con Escape. Los [avisos de fila](../../../qt/picker_feedback.cpp)
comparten el temporizador de 160 ms con la apertura rápida. Desde Qt 6.8
usan un anuncio accesible. En versiones anteriores se actualiza la
descripción del campo, una vía pendiente de validación con lector.

## Recorrido reproducible

En la [sesión de Sway y Orca](../orca/sway/README.md#repetición), añadir
`wl-copy` de wl-clipboard. Usar una cuenta aislada sin otro lector activo.
Los registros contienen rutas locales. El [informe](report.json) incluye
solo el ejemplo sintético y la huella del ejecutable.

```sh
VRS_COMMANDS=1 sh parity/orca_wayland.sh target/qt/vrs-qt target/lector-paleta-1
```

La [sonda](../../atspi_commands.py) coteja nueve estados de AT-SPI en otra
instancia de Python, incluidos los objetos con nombre que indican foco.
Ctrl+B oculta la búsqueda y Ctrl+0 la recupera. Tras ocultarla de nuevo,
F1 abre la paleta y se pega `Toggle Primary Side Bar Visibility`. Hay
cuatro acciones porque cerrar la barra ya oculta queda fuera de contexto.
Se pulsa ↓ dos veces con pausas, Intro, Ctrl+0 y Ctrl+B.

| Fila | Texto de Orca | Muestras de voz |
|---|---|---:|
| 1 | 1 of 4, View: Toggle Primary Side Bar Visibility, Ctrl+B | 122839 |
| 2 | similar commands. 2 of 4, View: Toggle Secondary Side Bar Visibility, Ctrl+Alt+B | 170113 |
| 3 | 3 of 4, View: Toggle Primary Side Bar Position | 90172 |

Qt 6.8.2 y Orca 51.2 usaron Wayland en Sway virtual con XWayland
desactivado. Las tres repeticiones produjeron informes idénticos.
El archivo, el cursor en 3, la selección y la búsqueda se
conservaron. Al salir desapareció el foco de la fila y no se anunció el
botón de posición. La traza de Speech Dispatcher y las muestras de ALSA
privado permiten comprobar que eSpeak NG terminó cada frase. En una prueba
exploratoria con escritura rápida el eco de caracteres interrumpió la
primera frase. La prueba con pegado separa ese efecto del cambio de fila.
Quedan pendientes la escucha humana, la escritura a velocidad habitual,
Hyprland físico, VoiceOver y Narrador.

## Regresiones

Se repitieron los 46 pasos frente a tres referencias de VS Code por
perfil. Los CSV de Xvfb coinciden con los de la [barra principal](../primary/README.md).
En Sway solo cambió P06 `chord`. La diferencia de la barra pasó de
22,66865 % a 22,66192 % y la de la ventana de 22,08418 % a 22,08271 %.
La variación de la barra supera el ruido entre referencias de 0,00135
puntos y vuelve al valor observado antes de `47687f5`. Estos recorridos
no acreditan paridad visual completa.

Pasaron 16 pruebas de CTest, 235 de Rust con rust-analyzer, una del
laboratorio y 310 de Python. Se verificaron formato, Clippy, arquitectura
y actionlint. Búsqueda, edición, ventana, entrada y navegación se
ejecutaron con xcb en Xvfb, Wayland en Weston anidado y MinGW x64 en
Wine. La comprobación cruzada de Rust para los dos Mac y MSVC excluyó
el puente. Persiste el aviso futuro de `block 0.1.6` en macOS.

Se repitió la [apertura lateral desde Ctrl+P](../quick-reader/CONTROLES.md)
con el teclado y con la acción del botón en AT-SPI. Las cuatro ejecuciones
en Xvfb y Weston mantuvieron los cinco anuncios y el destino correcto.
Se ejecutaron en serie porque Orca rechazó iniciarse con otra prueba activa.

## Recuperación después de la corrección de foco

Se empaquetaron dos veces los mismos ejecutables de `531e080` con
[linux_candidate.py](../../../scripts/linux_candidate.py). Los dos pares
coincidieron byte a byte. Se comprobó la instalación reubicada con
Qt 6.8.2 y se ejecutó el [ensayo de Debian](../../../packaging/debian13/check.sh)
sin SDK, sin red externa y con la raíz de solo lectura, primero con el
par actual y después con `--fallback` y el [par de 2ba6c65](../rollback/README.md).
El primer intento de crear el contenedor falló por espacio antes de
arrancar los editores. Tras liberar copias de prueba de Wine se repitieron
los dos recorridos completos.

| Debian 13.8 x64 | Qt | egui | Secuencia de tamaños en bytes | Cierres con código 0 |
|---|---|---|---|---:|
| Xvfb | 531e080 | 531e080 | 6786 → 6787 → 6786 | 3/3 |
| Weston anidado | 531e080 | 531e080 | 6786 → 6787 → 6786 | 3/3 |
| Xvfb | 531e080 | 2ba6c65 | 6786 → 6787 → 6786 | 3/3 |
| Weston anidado | 531e080 | 2ba6c65 | 6786 → 6787 → 6786 | 3/3 |

Las cuatro secuencias Qt → egui → Qt coincidieron en los SHA-256 del
archivo antes y después de cada edición. Se comprobaron los bytes tras
cada guardado y la vuelta al contenido del primer guardado. La prueba
cubre archivos guardados, con las limitaciones de los escritorios virtuales.

| Objeto | SHA-256 |
|---|---|
| Índice actual | `56b5fff608d7226fdeb18b195be163ce8191d3ace7fce63e9ecb44b67069836f` |
| Índice con egui anterior | `1e84db2211150da5b18026f4e10a78ef86498ba36d3c406e333a66db62c8f11f` |
| Primer y último guardado de Qt | `16833858976892892291e0bf4df1a5443e421e89534f9928105cba9b3868d5f2` |
| Guardado de egui | `7598cd74248bd9311ff2c2fc341d9cec1a5914c40c6dcf8768e2958e4881f8ac` |
