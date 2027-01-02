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

## Apple Silicon

[Trabajo de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53297125776)
con `3e674f5`. Pasaron la recuperación y la entrada del sistema y se
cotejaron las [480 lecturas](macos-15.json) con las cuatro anotaciones
y el índice de paquetes. Fueron 16 minutos redondeados, 0 USD estimados
de cómputo público. Las mediciones de la tabla están en MiB.

| KiB abiertos | Editor | Inicial | Final | Incremento por proceso |
|---:|---|---:|---:|---:|
| 0 | egui | 80,21 | 88,52 | 8,30 |
| 0 | Qt | 104,28 | 108,08 | 3,81 |
| 100 | egui | 81,12 | 96,30 | 16,11 |
| 100 | Qt | 104,26 | 119,84 | 15,66 |
| 10240 | egui | 81,82 | 106,54 | 25,41 |
| 10240 | Qt | 104,18 | 127,99 | 23,75 |

En el grupo de 10 MiB, la diferencia inicial de 22,36 MiB a favor de
egui ya existía antes de abrir z.txt. El incremento de Qt al abrirlo
quedó entre 23,52 y 23,93 MiB, frente a 24,55–26,23 MiB de egui. Por
tanto, cargar el documento grande no explica el exceso inicial. El
ensayo incluye una carpeta, un documento vacío y la ventana ya mostrada.
No permite atribuir ese coste a un componente concreto.

```sh
python3 -S parity/save_receipt.py parity/phase76g/save-trial/memory/growth/macos-15.json
```

## Verificación del filtro

El [segundo intento en Intel](https://github.com/titoluyo/vrs/actions/runs/53297128370)
con `3e674f5` falló en el primer proceso de egui con el segundo archivo
vacío. El título no confirmó la apertura dentro del plazo. Se consumieron
20 minutos redondeados, 0 USD estimados de cómputo público.

La variante con `query_verified` envía Inicio de documento antes de
la primera serie y comprueba el filtro en el portapapeles desechable
antes de aceptar. Sustituye el contenido del portapapeles por una marca
y exige que la copia de la selección devuelva z, con a.txt aún activo y
sin editar. Requiere xclip en Xvfb. No se vuelve a escribir la consulta
si falla. La segunda serie puede incluir el coste de esa copia. Mantener
separados los resultados de cada variante.

La [variante verificada de Xvfb](xcb-checked.json) completó los 24
procesos. Con 10 MiB se midieron incrementos de 13,67 MiB en Qt y
19,22 MiB en egui.

El [prototipo de Acceso rápido diferido](picker/README.md) se descartó
en Linux por el coste de primera apertura y el escaso ahorro posterior.

## Tercer intento en Intel

En [`0ff7181`](https://github.com/titoluyo/vrs/actions/runs/53299697965)
pasaron el empaquetado y los cinco controles de entrada y recuperación.
System Events devolvió un error al fijar el marco de una de las ventanas
a 960 × 640 antes de su primera serie. Las anotaciones disponibles no
identifican el editor, el número de proceso ni el motivo de ese error.
No se recuperaron las 480 lecturas. El trabajo sumó 15 minutos redondeados.

La sonda ahora identifica la etapa, el proceso, el editor y el tamaño
del documento en estos fallos. Si falla el ajuste en Cocoa, espera medio
segundo y comprueba el foco del proceso original y el tamaño actual.
Solo vuelve a solicitar el tamaño una vez si aún difiere. No reintenta
ante los errores de permisos -1743 y -25211, cambios de foco o tiempos
agotados. Sigue exigiendo el tamaño correcto antes y después de las
lecturas. Se comprobaron estas ramas con dobles de prueba en Linux.
Falta probar el ajuste en Intel. No sustituir los resultados de la
[prueba de un solo documento](../README.md#intel) por esta serie incompleta.

## Linux x64 con Sway anidado

La [serie Wayland](wayland.json) usa los mismos binarios y documentos
que [Xvfb con filtro comprobado](xcb-checked.json). Se usó Sway 1.10.1
anidado sobre Xvfb, sin XWayland, con renderizado por software. El único
cliente ocupa la salida inicial de 1280 × 800. Se redimensiona la salida
a 960 × 640 y se comprueba el rectángulo del cliente antes de medir.
Se restablece la salida entre procesos. El portapapeles de la sesión
anidada se controla con wl-copy y wl-paste.

| KiB abiertos | Editor | RSS inicial MiB | RSS final MiB | Incremento MiB |
|---:|---|---:|---:|---:|
| 0 | egui | 95,03 | 95,13 | 0,10 |
| 0 | Qt | 36,95 | 38,08 | 1,19 |
| 100 | egui | 95,29 | 104,65 | 9,40 |
| 100 | Qt | 36,87 | 40,89 | 4,00 |
| 10240 | egui | 95,03 | 114,37 | 19,36 |
| 10240 | Qt | 36,89 | 51,08 | 14,24 |

Se completaron 24 procesos y 480 lecturas de RSS. Para 10 MiB las
cuatro diferencias por proceso estuvieron entre 14,06 y 14,30 MiB en
Qt y entre 19,31 y 19,37 MiB en egui. Con el archivo vacío el incremento
de Qt fue mayor en las cuatro rondas. La mayor parte de la diferencia
de memoria final ya estaba presente antes de abrir la segunda pestaña.
Las lecturas no incluyen el compositor y no acreditan Hyprland físico.

Usar las [dependencias de Sway](../../../sway/README.md) además de las
de Xvfb y psutil 7.2.2. Indicar una salida nueva.

```sh
python3 parity/growth_wayland.py target/release/vrs-desktop target/qt/vrs-qt target/growth-wayland.json
python3 -S parity/growth_report.py target/growth-wayland.json
```

## Protocolo de Windows 11

El [trabajo manual](../../../../../.github/workflows/windows11.yml) usa
los paquetes de MSVC x64 en Windows 11 ARM64 con emulación. Ejecuta los
cinco recorridos de entrada del sistema antes de la medición. Mantiene
la copia de egui con OpenGL por software y abre un escritorio temporal
para la serie. El control de tamaño usa SetWindowPos sin cambiar la
activación ni el orden de ventanas. Se comprueba el PID y el identificador
de ventana en cada lectura de geometría. GetWindowRect incluye el marco.
Las muestras proceden del conjunto residente del árbol según psutil 7.2.2.
El coste de las bibliotecas gráficas y la emulación forma parte de la
medición. No extrapolar a un equipo x64 con GPU.

La prueba requiere confirmar la marca VRS en el portapapeles antes de
copiar el filtro y comprobar que devuelve z. Se envían las teclas por
SendInput, con comprobación de foco antes de cada acción. Las lecturas
se publican en cuatro anotaciones y se verifican contra el índice de
los paquetes y la arquitectura del trabajo. Para repetir, comprobar el
SHA de main y el presupuesto. Usar el identificador del trabajo client
en JOB y un archivo de salida nuevo.

```sh
gh workflow run windows11.yml --ref main -f growth=true
python3 -S parity/save_receipt.py target/growth-win.json --memory-job "$JOB"
python3 -S parity/growth_report.py target/growth-win.json
```
