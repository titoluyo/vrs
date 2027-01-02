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

### Apple Silicon

En [Actions](https://github.com/titoluyo/vrs/actions/runs/53283170459)
sobre `d374eed` se verificaron dos pares, la recuperación y los cinco
casos de entrada. El [registro](macos-15.json) conserva las lecturas y
el trabajo de origen. El coste estimado por ci_usage.py fue de 11 minutos
redondeados y 0 USD de cómputo público, sin almacenamiento.

| Editor | Tamaño inicial | RSS inicial en MiB | A 960 × 640 | Intervalo a 960 × 640 |
|---|---|---:|---:|---:|
| egui | 1024 × 681 una vez, 1024 × 684 tres veces | 90,42 | 89,62 | 88,55–90,56 |
| Qt | 1024 × 684 | 111,11 | 110,05 | 108,56–110,56 |

No se observaron hijos en las muestras. A igual marco, Qt retuvo
20,43 MiB más de RSS según las medianas redondeadas y los intervalos
no se solapan. La diferencia persiste sin editar y al rotar el orden.
Hay que investigarla antes de H. El RSS incluye páginas compartidas.

Para comprobar el registro y cotejar el SHA del trabajo, las muestras
y el índice de los paquetes con las anotaciones públicas, ejecutar

```sh
python3 -S parity/memory_report.py parity/phase76g/save-trial/memory/macos-15.json
python3 -S parity/save_receipt.py parity/phase76g/save-trial/memory/macos-15.json
```

### Control de memoria exclusiva

El control de Linux añade una lectura de USS del árbol por proceso
después de ambas series de RSS, todavía a 960 × 640. Usa psutil 7.2.2 y
comprueba que se mantengan el marco, el foco y los procesos. Si el sistema
deniega la lectura se registra `access_denied` y se omite la mediana.
En el [ensayo de la sonda en Xvfb](xcb-uss.json) funcionaron las ocho
lecturas, con medianas de 73,88 MiB para egui y 12,31 MiB para Qt.
Coincidió con otro ensayo de teclado en una pantalla privada distinta.
No usar esos valores para estimar el consumo en Mac.

### Lectura acotada y páginas compartidas

Para aislar una consulta lenta, la lectura de USS se ejecuta en un
proceso auxiliar con un límite de ocho segundos. Un `timeout`, al igual
que `access_denied`, queda marcado sin convertirlo en cero ni calcular
una mediana parcial. Se conservan las lecturas de RSS ya obtenidas. La
etapa de empaquetado de ci.yml tiene un máximo de 35 minutos y anota
el inicio de P05 y de cada proceso del ensayo de memoria.

En [Xvfb sin otros editores activos](xcb-alone.json) las medianas a
960 × 640 fueron 96,32 MiB de RSS y 74,25 MiB de USS en egui, y
36,76 MiB de RSS y 29,48 MiB de USS en Qt. En una comprobación aparte
se mantuvo un mismo proceso de Qt con el documento de 100 KiB y el
marco compacto. Se abrió y cerró otra instancia tres veces con el mismo
ejecutable y un perfil propio. Tras devolver el foco al primer proceso
se esperó un segundo y se leyó su memoria. Ambos editores cerraron con
normalidad, sin cambios en disco. Las muestras del primer proceso en KiB
fueron las siguientes.

| Instancias abiertas | RSS | USS |
|---|---:|---:|
| 1 | 37624 | 30164 |
| 2 | 37632 | 10564 |
| 1 | 37692 | 30232 |
| 2 | 37692 | 10772 |
| 1 | 37692 | 30232 |
| 2 | 37692 | 10536 |
| 1 | 37692 | 30232 |

Una segunda instancia altera qué páginas se cuentan como exclusivas
del primer proceso. Comparar USS solo con la misma carga de fondo.
La prueba no identifica qué páginas se comparten en macOS.

### Límites del control de macOS

En Cocoa se mantiene el protocolo de RSS de `d374eed`. La lectura
adicional de USS se limita a Linux. Ejecutar `mac_memory` por separado
de `groups` y `compare` para que un fallo de la sonda no deje a P05
sin un trabajo correcto. El diagnóstico de CI incluye ahora también el
archivo y número de línea de la sonda, sin argumentos ni rutas locales.

El 2 de enero de 2027 se probaron ambas opciones juntas. Los tres intentos
siguientes no acreditan memoria ni un trabajo completo de grupos.

| Trabajo | Observación | Minutos redondeados |
|---|---|---:|
| [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53284574384) | Cancelado tras superar 35 minutos en paquetes. Se recuperaron las dos anotaciones de P05 y coincidieron los 14 estados, sin serie de memoria | 39 |
| [Intel](https://github.com/titoluyo/vrs/actions/runs/53285004650) | Cancelado tras superar 35 minutos en paquetes. Solo se recibió la anotación de cancelación | 45 |
| [Apple Silicon con lectura acotada](https://github.com/titoluyo/vrs/actions/runs/53288559953) | Coincidieron otra vez los 14 estados. Venció una espera durante el primer proceso de egui antes de terminar el control de memoria | 14 |

Las anotaciones no localizan la llamada que originó la demora. No se
atribuye al editor ni a la consulta de USS. Los minutos incluyen los
trabajos de planificación. Cómputo estándar público estimado en 0 USD,
sin almacenamiento.

El [primer trabajo independiente de Intel](https://github.com/titoluyo/vrs/actions/runs/53290028098)
terminó con éxito en `0ed073a` (18 minutos redondeados, 0 USD de cómputo
público). GitHub solo conservó diez anotaciones.
Los avisos de progreso ocuparon las posiciones del informe final. No había
artefactos y la API de registros devolvió `Forbidden`. No se infieren
medidas de ese trabajo. Desde la siguiente revisión los mensajes de
inicio solo se escriben en el registro. Las anotaciones se reservan
para los controles y el resultado.

### Intel

La [repetición de Intel](https://github.com/titoluyo/vrs/actions/runs/53291943122)
de `90529ac` conservó las [160 lecturas](macos-15-intel.json) y completó
el arranque, la recuperación y los cinco controles de entrada. No se
observaron procesos hijos durante el muestreo. Se contabilizaron 15 minutos
redondeados, 0 USD de cómputo estándar público sin almacenamiento.

| Editor | Tamaño inicial | RSS inicial en MiB | A 960 × 640 | Intervalo a 960 × 640 |
|---|---|---:|---:|---:|
| egui | 1040 × 748 | 65,05 | 61,81 | 60,75–62,71 |
| Qt | 1280 × 828 | 77,18 | 73,90 | 73,85–74,00 |

```sh
python3 -S parity/memory_report.py parity/phase76g/save-trial/memory/macos-15-intel.json
python3 -S parity/save_receipt.py parity/phase76g/save-trial/memory/macos-15-intel.json
```

En cada Mac las cuatro medianas de Qt superaron a las cuatro de egui
también tras reducir el marco. La diferencia entre medianas fue de
12,09 MiB en Intel (+19,6 %) y 20,43 MiB en Apple Silicon (+22,8 %).
El orden alternado, la ausencia de escritura y el marco final común
no eliminan la diferencia. El resultado de Xvfb con renderizado por
software va en sentido contrario. El RSS no identifica al responsable
ni demuestra una fuga. Sigue abierta la investigación previa a H.
Para separar el coste fijo del entorno gráfico de la memoria del texto,
comparar arranques en blanco, con el archivo de control y con 10 MiB
desde el mismo tamaño inicial, conservando el orden alternado.

El [ensayo de una segunda pestaña](growth/README.md) mantiene el mismo
marco antes y después de abrir el archivo. Incluye un control vacío.
