# Líneas de 65 536 bytes en documentos de 10 MiB

Control / candidato. Tiempos en ms, CPU en porcentaje de un núcleo y RSS en MiB.
La última columna indica si las cuatro rondas superan el máximo del control.
Ver [método y límites](README.md).

| Perfil | Texto | Primera edición | p50 | p95 | AvPág | CPU | Pico RSS | Sobre el máximo |
|---|---|---:|---:|---:|---:|---:|---:|---|
| X11 | Variado | 447,69 / 354,24 | 46,34 / 26,10 | 91,83 / 35,85 | 112,32 / 90,42 | 54,36 / 39,80 | 55,24 / 55,13 | Ninguna |
| X11 | Repetitivo | 366,22 / 340,38 | 45,31 / 22,48 | 71,39 / 38,93 | 95,09 / 75,51 | 0,00 / 0,00 | 52,05 / 51,74 | Ninguna |
| Sway | Variado | 368,79 / 420,64 | 77,91 / 58,47 | 154,38 / 104,33 | 156,78 / 138,56 | 35,67 / 58,75 | 66,58 / 62,55 | edición |
| Sway | Repetitivo | 402,60 / 313,51 | 72,16 / 41,45 | 106,25 / 67,09 | 131,10 / 89,50 | 0,00 / 0,00 | 59,68 / 61,41 | Ninguna |

## Archivo variado sin entrada durante 35 segundos

| Perfil | Pico RSS | Reducción | CPU media | CPU media de los últimos 5 s |
|---|---:|---:|---:|---:|
| X11 | 52,55 / 52,55 | 0,00 % | 41,61 / 38,15 | 34,35 / 32,07 |
| Sway | 60,14 / 63,70 | -5,92 % | 38,50 / 36,28 | 34,16 / 35,85 |
