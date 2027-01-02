# Rendimiento de los binarios de P04 y P05

La [repetición con contadores](pauses/README.md#repetición-de-los-máximos-de-la-matriz-integrada)
no reprodujo los máximos de tecla. Conservar los resultados de ambas series.

## Xvfb

Linux x64 con cuatro CPU de cuota, renderizado por software y Qt 6.8.2.
Las [muestras](serie-xcb.json) registran las mismas huellas de los tres
ejecutables que [P04](../quick/README.md). Se siguió el [método de G](../RENDIMIENTO.md#diseño-previo-a-la-comparación)
con el orden rotado tres veces, 216 arranques válidos, verificación exacta
del guardado y 4320 teclas. Los perfiles nuevos y reutilizados no aíslan
las cachés del sistema.

[Tabla por escenario](../GRUPOS-X11.md). Se resume cada columna con la
mediana de sus 24 condiciones, salvo AvPág con 16. El p95 se calcula primero
sobre las 60 teclas de cada condición. No representa un percentil global.

| Medida | egui | VS Code 1.151.1 | Qt |
|---|---:|---:|---:|
| Primera edición en ms | 483,21 | 6116,12 | 305,71 |
| Tecla p50 en ms | 50,19 | 67,13 | 6,41 |
| Tecla p95 en ms | 114,11 | 185,44 | 30,61 |
| AvPág en ms | 72,91 | 64,73 | 26,16 |
| CPU del árbol en % de un núcleo | 136,16 | 225,41 | 0,00 |
| Pico de RSS del árbol en MiB | 112,66 | 1840,72 | 39,19 |

Cada medida agregada de Qt quedó por debajo de las otras dos en
cada condición válida. Un segundo sin CPU medible no prueba consumo
nulo en reposo prolongado. La suma de RSS puede contar páginas compartidas
varias veces, en particular en el árbol de Code. Estos números no
predicen el comportamiento de Cocoa ni de una GPU física.

De 1440 teclas por editor, superaron 100 ms un total de 43 en Qt, 525
en egui y 414 en Code. Los máximos fueron 284,94, 1023,20 y 905,63 ms,
respectivamente. Los tres ocurrieron en la primera ronda con 10 MiB y
líneas de 64 KiB. En Qt fue con Aurora y perfil nuevo. Sigue abierta
la investigación de pausas durante el arranque.

### Intentos descartados

Hubo siete intentos incompletos en Code, todos al reutilizar el perfil
base. La prueba no observó a tiempo el cambio de píxeles de AvPág o
los bytes exactos tras guardar. Se descartó también el proceso de perfil
nuevo de la pareja y se retomó el mismo directorio con el manifiesto
intacto. La tabla solo contiene parejas completas y puede subestimar
los problemas de Code. Hubo 28 avisos BadWindow al buscar ventanas en
X11. No se estableció una relación causal con los tiempos agotados.

| Ronda | KiB | Bytes por línea | Esperas agotadas en orden |
|---:|---:|---:|---|
| 1 | 1024 | 128 | AvPág, guardado |
| 2 | 100 | 128 | Guardado, AvPág |
| 3 | 1024 | 128 | AvPág |
| 3 | 100 | 65536 | Guardado |
| 3 | 10240 | 65536 | Guardado |

Para repetir, seguir las [instrucciones de la matriz](../RENDIMIENTO.md#reproducción)
con un directorio nuevo. Para recalcular la tabla publicada desde la raíz

```sh
python3 parity/transition_report.py parity/phase76g/compare-groups/serie-xcb.json
```

## Wayland con Sway anidado

Se repitió la matriz con Sway 1.10.1, sin XWayland, sobre Xvfb.
Las [muestras](serie-wayland.json) conservan los binarios, temas y
sondas del control X11. El [desglose por escenario](../GRUPOS-WAYLAND.md)
incluye 216 arranques válidos y otras 4320 teclas. Se usa el mismo
resumen por condición.

| Medida | egui | VS Code 1.151.1 | Qt |
|---|---:|---:|---:|
| Primera edición en ms | 500,59 | 6178,48 | 328,75 |
| Tecla p50 en ms | 73,84 | 90,77 | 23,11 |
| Tecla p95 en ms | 157,67 | 216,97 | 57,95 |
| AvPág en ms | 93,22 | 88,41 | 40,22 |
| CPU del árbol en % de un núcleo | 143,86 | 237,19 | 0,00 |
| Pico de RSS del árbol en MiB | 122,67 | 1890,80 | 50,29 |

Qt superó el tiempo de egui en dos resultados agregados. En ninguno
quedaron las tres rondas de Qt por encima del máximo del control.

- Con 1 MiB, líneas de 128 bytes, tema base y perfil nuevo, el p95
  de Qt fue 82,61 ms frente a 76,01 ms de egui. Los p95 por ronda
  de Qt fueron 35,77, 82,61 y 28,63 ms. Conviene repetir esta carga
  en Hyprland antes de extrapolar la diferencia a Wayland físico.
- Con 100 KiB, líneas de 64 KiB, Aurora y perfil reutilizado, la mediana
  hasta editar fue 367,65 ms en Qt frente a 365,25 ms en egui. Los
  intervalos se solapan (293,74–575,50 y 346,54–585,06 ms).

De 1440 teclas por editor, superaron 100 ms un total de 51 en Qt,
582 en egui y 729 en Code. Los máximos fueron 352,62, 909,64 y
1126,50 ms respectivamente, los tres con perfil nuevo, 10 MiB,
líneas de 64 KiB y tema base. El de Qt ocurrió en la tercera ronda.

Se descartaron cinco parejas incompletas de Code al agotarse el plazo
del guardado exacto en el segundo proceso. El perfil reutilizado también
fue común a los siete fallos de Xvfb. Se desconoce la causa. Cada
repetición partió de un perfil nuevo y verificó los dos guardados.

| Ronda | KiB | Bytes por línea | Tema | Intentos descartados |
|---:|---:|---:|---|---:|
| 1 | 10240 | 128 | Base | 2 |
| 1 | 10240 | 65536 | Base | 1 |
| 2 | 1024 | 128 | Aurora | 1 |
| 3 | 1024 | 65536 | Base | 1 |

Para repetir, añadir `--wayland` al comando de la matriz y usar otro
directorio. Para regenerar la tabla, pasar `serie-wayland.json` en el
mismo directorio de muestras a `parity/transition_report.py`.
