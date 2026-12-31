# 7.6G · Síntesis de los resultados de Ctrl+P

La [prueba del botón](CONTROLES.md) comprueba el texto preparado por
Orca. Este ensayo opcional lo sigue hasta la salida de audio de Speech
Dispatcher. Se usó el mismo binario de VRS Qt de `75a1888`, sin cambios
de producto ni dependencias nuevas en el editor.

## Qué se midió

En una cuenta de prueba de Debian 13 x64 se usaron Qt 6.8.2, Orca 48.1,
AT-SPI 2.56.2, Speech Dispatcher 0.12.0 y eSpeak NG 1.52.0. El
[lanzador](../../orca_voice.sh) inicia un servidor privado y dirige ALSA
a un archivo PCM y un dispositivo nulo. La prueba usa el proyecto
desechable con `a/nota.txt` y `b/nota.txt`. No usa el micrófono.

El [analizador](../../orca_voice.py) lee el registro de nivel 5 de esa
versión de Speech Dispatcher. Suma los bytes aceptados por ALSA para cada
intervención, incluido el eco de las teclas, y compara el total con el
archivo. Para cada resultado exige el texto enviado al módulo, en orden,
el fin de reproducción sin interrupción, el formato S16_LE mono a 22 050 Hz
y al menos 100 muestras positivas y 100 negativas en su propio fragmento.
Un eco fuerte no compensa un anuncio silencioso. Un cambio del formato del
registro puede requerir adaptar el analizador.

En un control se empezó a escribir 500 ms después de Ctrl+P. El primer
anuncio apareció completo en el registro de Orca, pero Speech Dispatcher
recibió una cancelación tras 13 934 bytes de ese anuncio. El analizador
rechazó la ejecución. Con `VRS_VOICE=1` se esperan 1250 ms antes de la
primera letra para aislar la lectura. El retardo del editor no cambió.

## Resultados

Se repitió el [recorrido](README.md#prueba-de-selección-y-apertura-lateral)
tres veces por modalidad de apertura (Ctrl+Intro o acción AT-SPI `Press`)
y por plataforma (xcb en Xvfb o cliente Wayland en Weston anidado).
Las [mediciones](voice.json) registran para cada anuncio el número de
muestras y el máximo absoluto. Las huellas SHA-256 de `files.json`
permiten comparar el foco, la selección, las frases y el editor de
destino con el [control sin servidor](controls.json).

Los 12 recorridos conservaron la traza de su control. De los 60
anuncios del selector, los 60 completaron la síntesis con señal.

| Frase | Lecturas | Muestras por lectura | Duración del PCM |
|---|---:|---:|---:|
| `1 of 2, a/nota.txt` | 24 | 57 764–57 786 | 2,620–2,621 s |
| `2 of 2, b/nota.txt` | 24 | 59 770–59 964 | 2,711–2,719 s |
| `No matching files` | 12 | 31 494–31 505 | 1,428–1,429 s |

En Xvfb se repitió además el control sin síntesis. Conservó el JSON de
teclado y no creó audio. Sigue el aviso de API obsoleta de AT-SPI al
consultar el nombre de la acción del botón. Pasaron las 185 pruebas Rust
del workspace con las opcionales, 193 de Python y 15 de CTest en Linux.
Los controles cruzados de Rust para ambos macOS y Windows MSVC excluyen
el puente. Persiste el aviso de compatibilidad futura de `block 0.1.6`.

La salida nula permite sintetizar más rápido que un altavoz. La duración
del PCM no mide latencia. Quedan pendientes la inteligibilidad, la
respuesta al escribir a ritmo normal, el braille y las pruebas en equipos
reales. Orca y el teclado se ejecutaron en X11 también para el cliente
Wayland. Falta comparar con VS Code, VoiceOver y Narrador.

## Reproducción

Usar el [entorno aislado](../orca/README.md#reproducción) con los
paquetes `speech-dispatcher`, `speech-dispatcher-espeak-ng`,
`speech-dispatcher-audio-plugins` y `python3-speechd`. Ejecutar en serie
sin otro lector activo y con directorios nuevos. En un SDK extraído se
puede indicar el directorio de módulos con `VRS_SPEECH_MODULES`.
Los registros y `voice.raw` quedan en el directorio privado de cada caso.

```sh
set -e
export VRS_VOICE=1
for mode in 1 button; do
  for n in 1 2 3; do
    VRS_FILES=$mode sh parity/orca.sh target/qt/vrs-qt "target/voz-x11-$mode-$n"
    VRS_FILES=$mode VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/voz-wl-$mode-$n"
  done
done
python3 -m unittest discover -s parity -p test_orca_voice.py
```

La [guía para Omarchy](../../../packaging/arch/README.md#comprobar-ctrlp-con-orca)
describe la prueba de escucha en Hyprland con el lector de la sesión.
