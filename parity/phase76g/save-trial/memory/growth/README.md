# RSS al abrir una segunda pestaña

El [control de marco](../README.md) observó más memoria residente de
Qt en ambos Mac. Este ensayo separa la diferencia ya presente con un
archivo vacío del coste de abrir otro en la misma ventana. El arranque
sigue usando el tamaño predeterminado de cada editor. Se iguala el
marco a 960 × 640 **antes de ambas mediciones**, sin asumir que se
liberen las reservas de la ventana original.

Cada proceso arranca con perfil nuevo, una carpeta con dos archivos y
a.txt vacío como documento activo. Se comprueban el foco y el título.
Se espera un segundo tras igualar la ventana y se toman diez muestras
de RSS del árbol a intervalos de unos 100 ms. Se abre z.txt desde
Acceso rápido por teclado y se repite la medición, sin cambiar el marco.
Al cerrar se verifican la salida y todos los archivos de la carpeta.
El segundo archivo está vacío o contiene 100 KiB o 10 MiB de Unicode
con líneas de 128 bytes. El título identifica el documento abierto.
El ensayo no espera una señal de índice completo ni acredita el pico.

Se hacen cuatro rondas rotando el primer tamaño. Dentro de cada tamaño
se alterna el orden de los editores como en la prueba anterior. Son
24 procesos y 480 lecturas por destino. Se calcula la mediana de cada
serie de diez y la diferencia entre las dos medianas del mismo proceso.
El incremento publicado es la mediana de esas cuatro diferencias.
El control de cero KiB incluye el coste de Acceso rápido y la pestaña.
Comparar solo dentro de un mismo equipo y sesión.

## Reproducción

Usar los [requisitos de X11](../../../../README.md#captura-y-medida-en-linux-x11)
con psutil 7.2.2, dbus-run-session y binarios Release. Desde la raíz

```sh
python3 parity/memory_growth.py target/release/vrs-desktop target/qt/vrs-qt target/growth.json
python3 -S parity/growth_report.py target/growth.json
```

Para macOS se usa un trabajo manual por arquitectura, sin otros ensayos
opcionales. Se ejecutan primero los cinco casos de entrada y recuperación.
Cada comando inicia un trabajo independiente en Actions.

```sh
gh workflow run ci.yml --ref main -f retry_package=macos-15 -f mac_growth=true
gh workflow run ci.yml --ref main -f retry_package=macos-15-intel -f mac_growth=true
```

## Linux x64 con Xvfb

[Mediciones](xcb.json) con Qt 6.8.2, xcb y renderizado por software.
Las tres columnas de memoria están en MiB.

| KiB abiertos | Editor | Inicial | Final | Incremento por proceso |
|---:|---|---:|---:|---:|
| 0 | egui | 86,27 | 86,40 | 0,13 |
| 0 | Qt | 34,12 | 34,82 | 0,72 |
| 100 | egui | 86,50 | 95,78 | 9,27 |
| 100 | Qt | 34,16 | 37,80 | 3,65 |
| 10240 | egui | 86,44 | 105,66 | 19,23 |
| 10240 | Qt | 34,09 | 48,09 | 14,00 |

En las cuatro repeticiones de 10 MiB el incremento de Qt quedó entre
13,83 y 14,16 MiB y el de egui entre 19,17 y 19,28 MiB. La mayor parte
de la diferencia de RSS total entre interfaces ya se observa con el
documento vacío. Este resultado no estima la memoria de Cocoa.
