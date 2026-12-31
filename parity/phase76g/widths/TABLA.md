# Líneas de 65 536 bytes en documentos de 10 MiB

Control / candidato. Tiempos en ms, CPU en porcentaje de un núcleo y RSS en MiB.
La última columna indica si las cuatro rondas superan el máximo del control.
Ver [método y límites](README.md).

| Perfil | Texto | Primera edición | p50 | p95 | AvPág | CPU | Pico RSS | Sobre el máximo |
|---|---|---:|---:|---:|---:|---:|---:|---|
| X11 | Variado | 330,47 / 371,59 | 25,34 / 28,41 | 43,81 / 50,89 | 95,00 / 96,75 | 46,02 / 34,23 | 55,53 / 53,49 | Ninguna |
| X11 | Repetitivo | 377,52 / 302,75 | 24,45 / 24,39 | 41,49 / 56,45 | 97,02 / 78,78 | 0,00 / 0,00 | 52,07 / 51,94 | Ninguna |
| Sway | Variado | 346,38 / 327,76 | 56,75 / 57,58 | 88,22 / 88,37 | 121,19 / 110,02 | 30,60 / 22,98 | 64,78 / 62,86 | Ninguna |
| Sway | Repetitivo | 379,73 / 311,21 | 51,84 / 41,14 | 74,25 / 61,06 | 100,09 / 106,98 | 0,00 / 0,00 | 61,65 / 61,44 | Ninguna |

## Archivo variado sin entrada durante 35 segundos

| Perfil | Pico RSS | Reducción | CPU media | CPU media de los últimos 5 s |
|---|---:|---:|---:|---:|
| X11 | 52,57 / 50,98 | 3,02 % | 39,00 / 7,36 | 34,41 / 0,00 |
| Sway | 60,32 / 62,20 | -3,12 % | 36,76 / 6,08 | 26,76 / 0,00 |
