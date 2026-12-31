# Líneas de 65 536 bytes en documentos de 10 MiB

Control / candidato. Tiempos en ms, CPU en porcentaje de un núcleo y RSS en MiB.
La última columna indica si las cuatro rondas superan el máximo del control.
Ver [método y límites](README.md).

| Perfil | Texto | Primera edición | p50 | p95 | AvPág | CPU | Pico RSS | Sobre el máximo |
|---|---|---:|---:|---:|---:|---:|---:|---|
| X11 | Variado | 472,09 / 390,20 | 48,03 / 45,47 | 79,38 / 63,93 | 123,77 / 118,72 | 68,59 / 44,12 | 55,23 / 55,07 | Ninguna |
| X11 | Repetitivo | 382,54 / 332,84 | 45,02 / 47,17 | 74,31 / 61,64 | 107,43 / 91,22 | 0,00 / 0,00 | 52,07 / 51,75 | Ninguna |
| Sway | Variado | 364,70 / 455,35 | 86,07 / 73,82 | 173,84 / 104,46 | 144,97 / 132,88 | 44,49 / 32,52 | 63,50 / 62,51 | Ninguna |
| Sway | Repetitivo | 406,29 / 335,09 | 68,19 / 72,75 | 91,86 / 103,25 | 119,34 / 131,57 | 0,00 / 0,00 | 61,84 / 63,34 | Ninguna |

## Archivo variado sin entrada durante 35 segundos

| Perfil | Pico RSS | Reducción | CPU media | CPU media de los últimos 5 s |
|---|---:|---:|---:|---:|
| X11 | 112,29 / 52,80 | 52,98 % | 38,59 / 36,02 | 33,82 / 27,09 |
| Sway | 122,39 / 63,78 | 47,89 % | 37,08 / 38,36 | 29,35 / 31,67 |
