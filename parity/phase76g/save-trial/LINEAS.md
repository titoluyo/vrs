# Mismo tamaño, distinta longitud de línea

Los dos valores de cada celda corresponden a **128 / 65 536 bytes por
línea**, en este orden. C y L enlazan las muestras de líneas cortas y
largas. Son medianas de tres procesos con el mismo perfil, en ms hasta
el primer guardado y MiB para el pico de RSS del árbol. Se mantuvieron
los binarios, el tema base y la [rotación de lanzamientos](ROTACION.md).
Se varió la forma del archivo entre series, sin alternarla dentro de
cada ronda. Las cachés del sistema se mantuvieron activas.

En 1 MiB el pico mediano de egui creció entre 151 y 164 MiB al alargar
las líneas, mientras que en Qt creció menos de 2 MiB. La ventaja de Qt
en memoria de estos cuatro pares de condiciones no implica que siempre
termine el guardado antes. En Sway con 100 KiB, líneas largas y perfil
reutilizado, egui llegó antes en la mediana. No hubo intervalos de Qt
enteramente por encima del máximo de egui en las seis métricas.

Para repetir los casos largos, añadir `--rotate --width 65536` y
`--kib 100` o `--kib 1024` a los comandos del [piloto](README.md) con
destinos de salida nuevos. Los cuatro ensayos adicionales verificaron
216 guardados y 72 cierres. Para comprobar cada uno, pasar el archivo
JSON a `python3 -S parity/save_report.py`.

## Sway

| KiB | Editor | Guardado nuevo | Reutilizado | RSS nuevo | Reutilizado |
|---:|---|---:|---:|---:|---:|
| 100 ([C](wayland-rotated.json), [L](wayland-100-65536.json)) | egui | 1943,7 / 1704,9 | 1630,9 / 1476,4 | 109,5 / 129,0 | 100,9 / 125,0 |
| 100 | VS Code | 10797,8 / 10048,2 | 5677,1 / 5391,1 | 1572,1 / 1587,2 | 1600,7 / 1636,0 |
| 100 | Qt | 1759,8 / 1507,6 | 1517,1 / 1572,3 | 45,1 / 50,3 | 44,8 / 50,0 |
| 1024 ([C](wayland-medium.json), [L](wayland-1024-65536.json)) | egui | 1940,8 / 1673,4 | 1727,2 / 1502,9 | 110,2 / 261,2 | 101,6 / 253,6 |
| 1024 | VS Code | 10254,3 / 9917,7 | 5606,2 / 6278,0 | 1596,8 / 1632,1 | 1626,2 / 1724,0 |
| 1024 | Qt | 1515,3 / 1456,5 | 1454,1 / 1409,2 | 49,7 / 51,3 | 49,6 / 51,0 |

## Xvfb

| KiB | Editor | Guardado nuevo | Reutilizado | RSS nuevo | Reutilizado |
|---:|---|---:|---:|---:|---:|
| 100 ([C](xcb-rotated.json), [L](xcb-100-65536.json)) | egui | 1725,2 / 1782,8 | 1471,3 / 1495,2 | 99,6 / 121,0 | 89,3 / 110,6 |
| 100 | VS Code | 10173,9 / 9573,9 | 5569,2 / 5496,9 | 1593,5 / 1552,8 | 1607,5 / 1616,8 |
| 100 | Qt | 1451,4 / 1500,0 | 1436,7 / 1415,6 | 37,2 / 38,5 | 37,3 / 38,5 |
| 1024 ([C](xcb-medium.json), [L](xcb-1024-65536.json)) | egui | 1748,2 / 1779,0 | 1531,4 / 1513,8 | 100,4 / 249,6 | 90,1 / 253,7 |
| 1024 | VS Code | 10533,9 / 10585,4 | 5925,2 / 6120,8 | 1583,5 / 1621,5 | 1633,2 / 1695,6 |
| 1024 | Qt | 1433,0 / 1432,5 | 1416,9 / 1498,2 | 38,1 / 39,6 | 38,0 / 39,5 |

## Líneas de 128 bytes en 10 MiB

En ambas pantallas se interrumpió la segunda ronda del primer intento
en Code con perfil nuevo. Tras insertar X minúscula y guardar, el archivo
seguía idéntico al original al vencer los 30 segundos. En la repetición
volvió a ocurrir con perfil reutilizado en Sway y nuevo en Xvfb. Al exigir
el indicador de edición antes del atajo de guardado, en los dos entornos
hubo un arranque de Code con perfil nuevo que nunca lo mostró.
La comprobación no identifica si se perdió la tecla o si se procesó en
otro control. Los intentos incompletos quedan fuera de la tabla.

### Repetición con selección y título

Se añadió `--confirm` para los tres editores en una pantalla privada.
Se exige copiar el primer carácter antes de escribir, ver la señal de
edición en el título y comprobar los bytes tras cada guardado. El piloto
no repite una tecla que modifique el documento. Estos tiempos incluyen
la selección y las consultas adicionales y se comparan **solo entre filas
de la misma pantalla en esta tabla**.

Para repetir, añadir `--rotate --confirm --kib 10240 --width 128` al
[comando de Linux](README.md#linux-con-pantalla-privada). Cada fila de
las muestras incluye el número de intentos de selección y tres lecturas
de tiempo hasta la señal del título. En Sway, Code necesitó dos intentos
de selección en los perfiles nuevos de la primera y la tercera ronda.
En los otros 16 procesos de Sway bastó el primero.

| Sesión | Editor | Guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Sway](wayland-10240-128-selected.json) | egui | 2911,14 | 2853,81 | 119,26 | 110,85 |
| Sway | VS Code | 17406,08 | 11739,48 | 1953,88 | 1844,70 |
| Sway | Qt | 2295,57 | 2542,30 | 59,43 | 59,19 |
| [Xvfb](xcb-10240-128-selected.json) | egui | 2635,45 | 2449,32 | 108,40 | 99,21 |
| Xvfb | VS Code | 16829,66 | 10859,84 | 1971,16 | 1860,04 |
| Xvfb | Qt | 2083,71 | 2209,72 | 47,77 | 47,77 |

En Xvfb Code necesitó dos intentos de selección en los perfiles nuevos
de las rondas segunda y tercera. En los otros 16 arranques bastó el
primero. Se completaron 108 guardados y 36 cierres con el protocolo
adicional. No se superó el umbral de aviso de egui en estas condiciones.
