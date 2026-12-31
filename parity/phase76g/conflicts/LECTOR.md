# 7.6G · Conflicto al guardar con el lector de pantalla

## Situación y evidencia

En `92e566b`, cuando otro programa cambiaba un archivo abierto, el
editor impedía sobrescribirlo y mostraba el motivo en la barra de estado.
Orca leía la pregunta al intentar cerrar la pestaña, pero omitía el error
de guardado y el resultado del reintento. La ruta de recuperación quedaba
fuera del anuncio.

La [sonda](../../atspi_conflict.py) abre `a/nota.txt` con el contenido
`uno` y escribe una `x` al principio. El proceso de prueba cambia el
archivo por `otra versión 🌐` con CRLF. Se guardan el texto observado
desde AT-SPI con foco en el editor y los bytes del archivo tras cada paso.

| Operación | Editor | Archivo | Salida de Orca esperada tras la corrección |
|---|---|---|---|
| Ctrl+S | xuno | Versión externa con CRLF | Error con la indicación de Guardar como en otra ruta |
| Ctrl+W y confirmar con Intro | xuno | Versión externa con CRLF | Pregunta y el mismo error |
| Restaurar los bytes originales desde el proceso de prueba y pulsar Ctrl+S | xuno | xuno | Guardado |

El último paso simula que el otro programa revierte su escritura. En un
conflicto real se pueden [conservar ambas versiones](README.md) mediante
Guardar como en otra ruta.

### Resultados en Debian x64 con Orca 48.1

| Variante | Perfil | Mensajes de resultado | Eventos de texto inválidos | Consultas a objetos eliminados |
|---|---|---:|---:|---:|
| Control con Qt 6.8.2 | X11 | 0 | 9 | 864 |
| Control con Qt 6.8.2 | Wayland | 0 | 10 | 934 |
| Anuncios y texto estático con Qt 6.8.2 | X11 | 3 | 0 | 851 |
| Anuncios y texto estático con Qt 6.8.2 | Wayland | 3 | 0 | 933 |
| Corrección completa con Qt 6.8.2 | X11 y Wayland, por sesión | 3 | 0 | 0 |
| Corrección completa con Qt 6.10.3 | X11 y Wayland, por sesión | 3 | 0 | 0 |

Los [registros resumidos](reader.json) incluyen las huellas de los
ejecutables. Los mensajes de resultado cuentan dos errores y un guardado.
La pregunta se comprueba aparte y se sustituye por `confirm` para excluir
la ruta de la sesión. Se lee el registro completo de Orca tras su salida
porque la escritura de las últimas frases puede retrasarse. Los conteos de
consultas dependen de la planificación de procesos. Se usaron Xvfb y Weston
anidado. Xvfb sin gestor de ventanas necesita reactivar la ventana principal
al cerrar la pregunta. Quedan pendientes el retorno del foco en el escritorio
real y la confirmación auditiva con sintetizador.

## Decisión

- El [adaptador de estado](../../../qt/status_feedback.h) presenta el mensaje
  de error o guardado y, desde Qt 6.8, lo anuncia si hay accesibilidad activa.
  El texto procede de la misma operación que actualiza la barra. Qt 6.5 a
  6.7 conserva la presentación anterior.
- El [diálogo](../../../qt/dialogs.cpp) sigue mostrando la ruta como texto
  plano. En Linux con accesibilidad activa se evita que una etiqueta
  seleccionable emita cambios de texto sin interfaz compatible. Se puede
  copiar la ruta completa con Ctrl+C o desde el menú contextual. En ese
  modo no se seleccionan fragmentos de la pregunta con el ratón.
- Cada pregunta recibe sus propios botones. Tras responder se deshabilita
  la alerta y, con accesibilidad activa, se mantiene hasta resolver la
  siguiente o destruir la ventana. La [prueba de edición](../../../qt/editing_test.cpp)
  intenta pulsar Guardar desde la alerta anterior, comprueba dos rutas
  homónimas y verifica la liberación de las alertas retiradas. Un lector
  que lleve varias preguntas de retraso podría perder referencias antiguas.

## Repetición

En la [sesión aislada de Orca](../orca/README.md#reproducción) y con
un ejecutable local de confianza, usar una carpeta nueva por perfil.

```bash
set -e
out=$(mktemp -d)
VRS_FILES=conflict sh parity/orca.sh target/qt/vrs-qt "$out/x11"
VRS_FILES=conflict VRS_WESTON=$(command -v weston) \
    sh parity/orca.sh target/qt/vrs-qt "$out/wayland"
python3 -m unittest discover -s parity -p test_atspi_conflict.py
```

En un equipo físico utilizar un archivo temporal y activar el lector.
Antes de confirmar la pregunta en Linux, pulsar Ctrl+C y comprobar que
el portapapeles contiene la ruta exacta. Para compartir la evidencia
usar solo `conflict.json`, ya que el registro de Orca contiene rutas.

## Validación de la entrega

En Xvfb se comprobó también Ctrl+C dentro de la pregunta usando
`xdotool` y leyendo la selección `clipboard` con `xclip` antes de
confirmar. Con ambas versiones de Qt la ruta coincidió exactamente
con la del archivo temporal. El ensayo de CTest con AT-SPI activo
ejecutó la acción en los dos archivos homónimos.

Pasaron formato, Clippy, actionlint, arquitectura, 261 pruebas del
workspace con rust-analyzer, una del laboratorio, 452 de Python y
19 de CTest por versión de Qt. En Xvfb y Sway se verificaron los 46
pasos de estado contra tres referencias por perfil. Las 184 capturas
RGB y los informes de regiones coinciden con VRS en `92e566b`.
Persisten diferencias visuales con VS Code.

Se comprobó la instalación cruzada de Windows x64 con MinGW. Pasaron
ventana, arrastre, entrada, navegación y edición con Wine, que registró
avisos de Bluetooth y del generador de menús al arrancar. Se reservó CI
para la siguiente validación nativa agrupada. Falta comprobar Windows
11 con MSVC, macOS Intel y Apple Silicon y los lectores en los cinco
escritorios físicos.
