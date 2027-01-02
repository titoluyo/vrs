# Guardado de archivos Unicode de 1 y 10 MiB

Se repitieron las [tres rotaciones](ROTACION.md) con los mismos
ejecutables, tema base y perfiles. Para 1 MiB se añadió
`--kib 1024 --width 128` y para 10 MiB, `--kib 10240 --width 65536`.
En el segundo caso cambian tanto el tamaño como la longitud de las
líneas. La diferencia entre ambos ensayos no aísla ninguno de los dos
efectos. La lectura de vuelta incluye comparar todos los bytes del
documento. Se miden guardados completos, no solo la latencia de edición.

## Incidencias

En el primer intento de Xvfb con 10 MiB, al ejecutar VS Code en la segunda
ronda, pasaron 30 segundos sin observar el contenido esperado. Se descartó
la serie incompleta. No se registraba el perfil ni cuál de las tres teclas
precedía al fallo. Se añadió ese diagnóstico y una clasificación del archivo
por comparación con la entrada y el primer cambio, sin registrar el texto.
La repetición mantiene el plazo y empieza de nuevo en el primer proceso.

## Lectura de las muestras

Ejecutar desde la raíz. Tras las filas por proceso, el informe muestra
mínimo, mediana y máximo de duración hasta el primer guardado y RSS.
Según la [regla de variación de egui](../RENDIMIENTO.md#diseño-previo-a-la-comparación),
avisa si las tres mediciones de Qt superan el máximo de egui en el
mismo perfil. Se comprueban también el uso de CPU y cada intervalo de
guardado por separado. Tres rondas permiten detectar señales que merecen
investigación. No bastan para declarar equivalencia.

```sh
for display in xcb wayland; do
    for size in rotated medium long; do
        python3 -S parity/save_report.py "parity/phase76g/save-trial/${display}-${size}.json"
    done
done
```

## Resultados con líneas de 64 KiB y archivos de 10 MiB

Las tablas muestran las medianas de tres procesos por perfil. Con Xvfb
no se repitió el fallo del primer intento. Se verificaron 108 guardados en
los 36 procesos de las dos series completas. En Sway con perfil reutilizado
la mediana de Qt superó la de egui en 50,26 ms, pero el mínimo de Qt
(1535,39 ms) quedó dentro del intervalo de egui (1492,36–1615,71 ms).
Ninguna de las seis métricas pasó el umbral de aviso en los dos escritorios.

| Sesión | Editor | Primer guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Sway](wayland-long.json) | egui | 1923,30 | 1547,32 | 256,01 | 261,15 |
| Sway | VS Code | 16863,30 | 13304,13 | 2109,66 | 2036,36 |
| Sway | Qt | 1550,30 | 1597,58 | 62,64 | 62,46 |
| [Xvfb](xcb-long.json) | egui | 2093,27 | 1765,90 | 278,05 | 266,88 |
| Xvfb | VS Code | 17016,72 | 12203,67 | 2087,22 | 2041,15 |
| Xvfb | Qt | 1503,61 | 1514,70 | 50,99 | 50,84 |

## Resultados con líneas de 128 bytes y archivos de 1 MiB

Se verificaron otros 108 guardados y sus 36 cierres. Ninguna métrica
superó el umbral de aviso en Xvfb ni en Sway. En estas condiciones
la mediana de tiempo hasta el primer guardado de Qt fue menor que la
de egui con ambos perfiles.

| Sesión | Editor | Primer guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Sway](wayland-medium.json) | egui | 1940,79 | 1727,19 | 110,17 | 101,59 |
| Sway | VS Code | 10254,34 | 5606,25 | 1596,83 | 1626,16 |
| Sway | Qt | 1515,30 | 1454,12 | 49,71 | 49,59 |
| [Xvfb](xcb-medium.json) | egui | 1748,23 | 1531,39 | 100,43 | 90,14 |
| Xvfb | VS Code | 10533,89 | 5925,24 | 1583,54 | 1633,20 |
| Xvfb | Qt | 1432,99 | 1416,95 | 38,06 | 38,05 |

La [comparación de líneas cortas y largas](LINEAS.md) mantiene el tamaño
de archivo y documenta el fallo de la primera edición en 10 MiB.
