# Pausas al escribir en Linux

Se repitió el [piloto con Aurora](../README.md) solo con el ejecutable Qt
original de huella `efe1a3ea…`, sin recompilarlo. Cada escritorio ejecutó
tres parejas de perfil nuevo y reutilizado. En cada arranque se alternan X
y Retroceso diez veces tras editar el inicio del documento Unicode de
10 MiB con líneas de 64 KiB. El avance de página se registra por separado.
La prueba exige el mismo guardado exacto que la comparación de tres editores.

| Entorno | Teclas | Máximo (ms) | Ronda y perfil | Tecla | CPU del hilo (ms) | En cola (ms) | Mayor intervalo de lectura (ms) |
|---|---:|---:|---|---:|---:|---:|---:|
| [Xvfb](xcb.json) | 120 | 21,12 | 1 reutilizado | 12 | 15,963 | 0,000 | 3,866 |
| [Sway anidado](wayland.json) | 120 | 84,86 | 2 nuevo | 15 | 55,500 | 1,201 | 18,090 |

En las 240 teclas no se reprodujeron los 340,36 ms de Xvfb. La primera
serie ejecutó otros dos editores antes de Qt. Aquí cambiaron el orden,
el momento y la observación externa. La causa de aquel pico sigue abierta.
Estas cifras tampoco acreditan rendimiento en un escritorio físico.

La [sonda](../../../transition_pauses.py) lee los dos primeros contadores
de `/proc/<pid>/schedstat` del hilo principal de Qt justo antes de enviar
cada tecla y después de observar el cambio de píxeles. Son diferencias
en nanosegundos de ejecución y de espera para recibir CPU. La contabilidad
del planificador puede actualizarse por saltos. El mayor intervalo entre
lecturas de pantalla incluye la primera desde el inicio de la observación,
las esperas de la sonda, el transporte y el análisis. Se solapa con la
ejecución del editor. No sumar estas columnas ni interpretar la diferencia
como tiempo de indexación. Las otras plataformas mantienen la sonda
[interna](../../../../qt/index_latency.h).

## Reproducción

Con los mismos [prerrequisitos de Linux](../README.md#reproducción),
el contador schedstat legible y rutas nuevas, desde la raíz

```sh
python3 parity/transition_pauses.py target/qt/vrs-qt target/pausas-xcb.json
python3 parity/transition_pauses.py target/qt/vrs-qt target/pausas-sway.json --wayland
```

Para analizar los registros guardados con Python estándar en cualquier destino

```sh
python3 -S parity/pause_report.py parity/phase76g/compare-groups/pauses/xcb.json
python3 -S parity/pause_report.py parity/phase76g/compare-groups/pauses/wayland.json
```
