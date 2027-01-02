# Memoria con el mismo tamaño de ventana

El [piloto de guardado](../NATIVOS.md) observó picos de RSS de Qt más
altos que los de egui en los dos Mac. Este control contrasta el consumo
al mostrar el mismo archivo sin editarlo, primero con las dimensiones
iniciales y luego con un marco de 960 × 640. Reducir la ventana puede
dejar memoria reservada durante el arranque. El segundo tramo no mide
un arranque directo en 960 × 640.

Se abren ocho procesos nuevos con el documento de 100 KiB, filas de 128
bytes y perfiles vacíos. El orden de lanzamiento es egui, Qt, Qt, egui,
Qt, egui, egui, Qt. En cada tamaño se espera un segundo y se realizan
diez lecturas de RSS del árbol a intervalos de unos 100 ms. Se comprueban
el tamaño, el foco, el cierre normal y todos los bytes del archivo.
Se toma la mediana de cada serie de diez y después la mediana de los
cuatro procesos por editor. Las dimensiones son las del marco según
System Events en Mac o la ventana sin decoraciones del gestor en Xvfb.
Se comparan los editores dentro de cada entorno. La prueba no acredita
el pico de edición, la geometría del área de texto ni la memoria privada.

## Control local

[Xvfb](xcb.json) con los binarios de recuperación Linux x64, Qt 6.8.2,
96 ppp y renderizado por software. No se detectaron procesos hijos al
medir. Las medianas del RSS en MiB fueron las siguientes.

| Editor | Tamaño inicial | Inicial | A 960 × 640 | Intervalo de las cuatro medianas a 960 × 640 |
|---|---|---:|---:|---:|
| egui | 1040 × 720 | 97,20 | 96,56 | 96,38–96,64 |
| Qt | 1280 × 800 | 36,76 | 36,77 | 36,71–36,81 |

Con los [requisitos de Linux](../../../README.md#captura-y-medida-en-linux-x11)
y dbus-run-session, ejecutar desde la raíz sobre binarios Release.

```sh
python3 parity/memory_trial.py target/release/vrs-desktop target/qt/vrs-qt target/memoria.json
python3 -S parity/memory_report.py target/memoria.json
```

## macOS

Para cada arquitectura se reutilizan los paquetes verificados en el
mismo trabajo de entrada y recuperación. El selector es manual, requiere
un solo destino de macOS y excluye el piloto de VS Code. La anotación
`VRS memory` conserva las 160 lecturas, los tamaños y las huellas.

```sh
gh workflow run ci.yml --ref main -f retry_package=macos-15 -f mac_memory=true
gh workflow run ci.yml --ref main -f retry_package=macos-15-intel -f mac_memory=true
```
