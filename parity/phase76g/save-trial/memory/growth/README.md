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

## Sincronización y recogida de resultados

En `0fd4395` el [trabajo de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53295098298)
terminó correctamente, pero GitHub truncó a 4096 caracteres el informe.
El [trabajo Intel](https://github.com/titoluyo/vrs/actions/runs/53295100817)
agotó la espera del título de z.txt. Cada intento usó 15 minutos redondeados,
0 USD estimados de cómputo público. Se excluyen ambos de la comparación.

El listado de archivos se consulta en segundo plano. La repetición espera
un segundo tras abrir Acceso rápido y otro tras escribir z, frente a 350 ms
antes. No repite las teclas. El título de z.txt sigue siendo obligatorio.
La [repetición en Xvfb](xcb-repeat.json) dio incrementos de 13,93 MiB
para Qt y 19,24 MiB para egui con 10 MiB. En cada editor los intervalos de las cuatro
mediciones se solapan con los de la primera ejecución.

El informe se divide en cuatro anotaciones de seis procesos cada una,
con las mismas huellas de documentos, binarios e índice de paquetes.
Se comprueba el límite antes de emitirlas. La descarga comprueba la
integridad, el orden de los 24 procesos y las 480 lecturas antes de
crear el archivo. Para recuperar desde el identificador del trabajo
y comparar después sin sobrescribir

```sh
python3 -S parity/save_receipt.py --memory-job "$JOB_ID" target/growth-mac.json
python3 -S parity/save_receipt.py target/growth-mac.json
python3 -S parity/growth_report.py target/growth-mac.json
```
