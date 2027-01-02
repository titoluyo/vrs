# Guardado con tres órdenes de lanzamiento en Linux

Se repitió el [piloto](README.md) con los mismos binarios, documento de
100 KiB, líneas de 128 bytes, perfiles y comprobaciones. El primer turno
pasa de egui a VS Code y luego a Qt. Se rotan los otros dos en el mismo
sentido. Cada turno empieza con un directorio temporal nuevo, reutilizado
solo para el segundo proceso. El sistema conserva sus cachés. No se
ejecutaron compilaciones ni la batería de pruebas durante la medición.

Para repetir, añadir `--rotate` a los comandos de Linux y elegir archivos
de salida nuevos. También se puede variar el documento con
`--kib 100|1024|10240` y `--width 128|65536`. El informe comprueba
el orden, las huellas de los ejecutables y el contenido final de cada
documento antes de mostrar las muestras y sus intervalos.

```sh
python3 -S parity/save_report.py parity/phase76g/save-trial/wayland-rotated.json
python3 -S parity/save_report.py parity/phase76g/save-trial/xcb-rotated.json
```

## Resultados

Las columnas muestran medianas de tres procesos. El tiempo incluye
el segundo de estabilización y la lectura del archivo guardado.
El RSS suma los procesos y puede contar varias veces páginas compartidas.

| Sesión | Editor | Primer guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Sway](wayland-rotated.json) | egui | 1943,71 | 1630,90 | 109,47 | 100,86 |
| Sway | VS Code | 10797,77 | 5677,08 | 1572,06 | 1600,71 |
| Sway | Qt | 1759,78 | 1517,09 | 45,09 | 44,83 |
| [Xvfb](xcb-rotated.json) | egui | 1725,18 | 1471,27 | 99,57 | 89,34 |
| Xvfb | VS Code | 10173,93 | 5569,24 | 1593,49 | 1607,48 |
| Xvfb | Qt | 1451,40 | 1436,74 | 37,15 | 37,26 |

Se verificaron 108 guardados y el cierre de los 36 procesos. En Sway con
perfil reutilizado se invirtió el orden del piloto. El máximo de Qt fue
1527,37 ms y el mínimo de egui, 1626,09 ms. En Xvfb con perfil reutilizado
los intervalos se solaparon entre 1430,92 y 1440,03 ms. También hubo
solapamiento con perfil nuevo en Sway. Las medianas de RSS de Qt fueron
menores en las cuatro condiciones. Con tres procesos por condición no
se puede atribuir la variación al orden por sí solo. Mantener separadas
estas medidas de los tiempos de tecla a repintado.

La [repetición con archivos de 1 y 10 MiB](SERIES.md) incluye el criterio
de aviso por métrica y el intento interrumpido durante el guardado en Xvfb.
