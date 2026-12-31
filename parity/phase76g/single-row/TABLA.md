# Líneas de 65 536 bytes en documentos de 10 MiB

Control / candidato. Tiempos en ms, CPU en porcentaje de un núcleo y RSS en MiB.
La última columna indica si las cuatro rondas superan el máximo del control.
Ver [método y límites](README.md).

| Perfil | Texto | Primera edición | p50 | p95 | AvPág | CPU | Pico RSS | Sobre el máximo |
|---|---|---:|---:|---:|---:|---:|---:|---|
| X11 | Variado | 333,85 / 379,83 | 28,13 / 19,94 | 48,55 / 34,07 | 87,00 / 103,03 | 19,62 / 26,27 | 53,95 / 52,51 | Ninguna |
| X11 | Repetitivo | 304,60 / 300,84 | 20,87 / 14,02 | 39,08 / 26,11 | 80,00 / 86,50 | 0,00 / 0,00 | 52,22 / 50,88 | Ninguna |
| Sway | Variado | 331,38 / 372,12 | 55,25 / 53,33 | 123,38 / 70,60 | 108,16 / 105,23 | 16,57 / 19,62 | 63,14 / 61,65 | Ninguna |
| Sway | Repetitivo | 368,83 / 311,37 | 54,51 / 39,71 | 75,72 / 60,21 | 87,97 / 112,13 | 0,00 / 0,00 | 60,13 / 62,43 | Ninguna |

## Archivo variado sin entrada durante 35 segundos

| Perfil | Pico RSS | Reducción | CPU media | CPU media de los últimos 5 s |
|---|---:|---:|---:|---:|
| X11 | 51,14 / 51,25 | -0,22 % | 6,41 / 4,98 | 0,00 / 0,00 |
| Sway | 62,61 / 62,42 | 0,31 % | 5,87 / 6,15 | 0,00 / 0,00 |
