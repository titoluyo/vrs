# Piloto de guardado en los escritorios de Actions

El [protocolo de guardado](README.md) incluye un segundo de margen
antes de editar. Se midió en los runners estándar de GitHub con un
documento Unicode de 100 KiB, líneas de 128 bytes, tema base y una
sola pareja de procesos por editor. El orden fue egui, Code, Qt.
En cada trabajo se ejecutaron también los cinco recorridos de entrada
del sistema de la [ADR 0002](../../../docs/adr/0002-acreditacion-automatizada.md).

El JSON de cada destino conserva las tres anotaciones `VRS save` ordenadas
según la secuencia del piloto, el índice de los pares de paquetes de la
anotación independiente y los datos del trabajo. Verificar con
`python3 -S parity/save_report.py parity/phase76g/save-trial/windows-latest.json`
o sustituir el nombre del archivo por el de la fila correspondiente.
El informe comprueba plataforma, arquitectura, huella del ZIP oficial,
índice compartido, perfiles, tiempos y hash del contenido tras cerrar.
No incluye binarios ni perfiles.

## Resultados

El protocolo de macOS incluye dos comprobaciones de selección y una
espera adicional. Cada verificación del foco pasa por System Events.
Comparar únicamente dentro del mismo trabajo. Los perfiles de Code
en Mac llevan también la sonda de título que se describe más abajo.

| Trabajo | Editor | Primer guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Windows Server](windows-latest.json) | egui | 1502,87 | 1365,80 | 64,08 | 63,30 |
| Windows Server | VS Code | 5702,00 | 2394,37 | 1659,88 | 1687,13 |
| Windows Server | Qt | 1224,72 | 1170,08 | 52,50 | 51,54 |
| [Windows 11](windows-11-arm.json) | egui | 2172 | 2063 | 98,96 | 99,38 |
| Windows 11 | VS Code | 12109 | 7672 | 1866,46 | 2152,32 |
| Windows 11 | Qt | 1562 | 1516 | 73,18 | 72,90 |
| [Apple Silicon](macos-15.json) | egui | 10671,72 | 9805,15 | 98,52 | 97,80 |
| Apple Silicon | VS Code | 19707,63 | 15749,44 | 1655,09 | 1532,53 |
| Apple Silicon | Qt | 8647,40 | 7877,75 | 114,39 | 114,61 |
| [Mac Intel](macos-15-intel.json) | egui | 14236,65 | 13734,03 | 70,19 | 70,15 |
| Mac Intel | VS Code | 22912,16 | 14010,82 | 1511,01 | 1318,81 |
| Mac Intel | Qt | 12736,78 | 12533,31 | 79,86 | 83,14 |

En la [repetición del cliente](https://github.com/titoluyo/vrs/actions/runs/53277002121)
de `ddb2791` se verificaron los 18 guardados y seis cierres. Code conservó
el foco en los dos cierres. No se reprodujo el bloqueo del archivo temporal.
La ejecución sumó 17 minutos redondeados. El binario x64 se ejecutó bajo
emulación en Windows 11 ARM64. No extrapolar a Windows 11 x64 nativo.

Con perfil nuevo el tercer guardado de egui y de Qt cayó en el mismo
tick de `time.monotonic()` de Python 3.12 para Windows. Se preservan
ambos ceros en las muestras. El informe los muestra como `sin_resolver`
y omite las alertas de ese intervalo si faltó resolución. No se usan
como tiempos instantáneos. El piloto pasa a `time.perf_counter()` para
el cronometraje de edición y guardado.

## Comprobación independiente en GitHub

Con GitHub CLI autenticada para lectura, cotejar la revisión, los tiempos
del trabajo, el índice del paquete, los cinco recorridos de entrada y las
tres anotaciones completas. El comando no descarga los ZIP ni lanza CI.

```sh
python3 -S parity/save_receipt.py parity/phase76g/save-trial/windows-latest.json
```

La [matriz de 03fe6ce](https://github.com/titoluyo/vrs/actions/runs/53274075756)
consumió 43 minutos redondeados por trabajo en total. Pasó Windows Server
con MSVC x64. Los dos Mac fallaron al buscar el ejecutable de referencia.
La [repetición en Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53275103702)
sumó 12 minutos y alcanzó la prueba de guardado de Code. Véanse los
[dos fallos](README.md#localización-de-la-aplicación-en-macos).

En [Windows 11 ARM64 con x64 emulado](https://github.com/titoluyo/vrs/actions/runs/53275228016)
en `e70e126` pasaron la instalación, los cinco recorridos y el piloto de
egui. Después del guardado de VS Code se perdió el foco antes de
Ctrl+Mayús+W. No se envió el atajo. La limpieza del temporal dio
WinError 32. El trabajo consumió 15 minutos redondeados y no se cuenta
como comparación completa.

Solo para VS Code en el escritorio temporal de Windows 11 se guarda
el identificador de ventana al detectar el archivo. Tras la medición se
comprueban proceso vivo, propietario y título antes de solicitar el
cierre normal con WM_CLOSE. No se inyectan teclas para cerrar la referencia
en este entorno. `focused_at_close` registra si conservaba el primer plano.
Se espera también la salida de los procesos auxiliares detectados antes del
cierre. Todas las teclas de edición y guardado y los cierres de VRS siguen
exigiendo el foco y usan SendInput.

En [Apple Silicon con la sonda de selección](https://github.com/titoluyo/vrs/actions/runs/53276549356)
en `bc7ab74` pasaron los recorridos de VRS y el guardado de egui.
VS Code no copió el primer carácter del perfil nuevo en tres intentos.
No se llegó a escribir ni a guardar en la referencia. El trabajo sumó
10 minutos redondeados.

Para aislar este caso en el runner sin compilar de nuevo Rust y Qt,
usar la opción manual de [referencias](../../../.github/workflows/references.yml).

```sh
gh workflow run references.yml --ref main -f mac_input=true
```

La prueba usa el mismo ZIP comprobado, los mismos perfiles y las mismas
teclas que el piloto. En el tercer intento se envía Escape antes de ⌘1
para salir de un posible control superpuesto. En caso de fallo se registra
el tipo de control enfocado si está disponible, si el título identifica
el archivo y una categoría del resultado de copiar. No se incluyen
títulos, capturas ni texto del portapapeles. El escritorio es desechable
y la prueba reemplaza el portapapeles. Este trabajo verifica la referencia
aislada, sin medir el rendimiento relativo de los editores.

El [primer diagnóstico aislado](https://github.com/titoluyo/vrs/actions/runs/53277785135)
en `d6a8789` consumió dos minutos redondeados. El paso de Python falló sin
anotaciones de selección y la descarga del registro devolvió Forbidden.
El diagnóstico ahora anota también el número de arranque, la última acción
y los puntos de llamada de la causa original. Una selección correcta se
anota por separado. No se publican el mensaje de la excepción ni los
argumentos del proceso en estas anotaciones.

En [la segunda prueba aislada](https://github.com/titoluyo/vrs/actions/runs/53278244247)
de `9dbc861`, la selección fue correcta en el primer arranque. Se llegó
a ⌘S y venció el plazo al verificar el contenido. Costó dos minutos
redondeados. Para distinguir un cambio pendiente de una escritura en otra
posición, la sonda aislada solicita ahora el indicador de cambios en el
título de Code. Antes de guardar comprueba el foco de nuevo y anota si
detecta el indicador. Al fallar compara el archivo con los tres estados
conocidos y en caso de diferencia registra la variación de tamaño y el
primer desplazamiento distinto. Esta consulta extra solo se usa en el
diagnóstico. Sus tiempos no se mezclan con el piloto.

El [tercer diagnóstico de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53278804548)
en `6e7fe5a` pasó con ambos perfiles. Sumó dos minutos redondeados.
En los dos arranques la marca del portapapeles quedó intacta durante
los dos primeros intentos de selección y la consulta del título no
identificó el archivo en ese momento. La copia fue correcta en el tercer
intento. Esto es compatible con un control superpuesto, sin identificar
cuál. No se atribuye el fallo a una causa confirmada.

A partir de aquí el piloto de macOS usa ese formato de título en Code
y espera el indicador de cambio antes del guardado y su desaparición
después. Se comprueba además el contenido como en los ensayos anteriores.
Las filas de Code incluyen el coste extra de consultar el título con
System Events. No comparar su latencia de guardado con los otros editores
como si se hubieran usado las mismas sondas.

En [el paquete de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53279367554)
en `b027655` pasaron la recuperación y egui. En el perfil nuevo de Code
no se vio la señal de edición. La [prueba aislada](https://github.com/titoluyo/vrs/actions/runs/53280330573)
en `3245743` lo reprodujo tras seleccionar correctamente y pulsar X
minúscula. El archivo seguía idéntico al original. Fueron 11 y 2 minutos
redondeados respectivamente.

Para comprobar la estabilidad del foco se repite la selección al cabo de
un segundo en los tres editores de macOS. En Code se usa Escape y ⌘1 para
volver al primer grupo antes de esa segunda comprobación. Los recuentos
se conservan en `selection_attempts` y `repeat_attempts`. No se repite la
edición ni se envía Guardar en Code sin observar el indicador.

La [prueba de referencia](https://github.com/titoluyo/vrs/actions/runs/53280584222)
de `7126c88` pasó con ambos perfiles en Apple Silicon en dos minutos
redondeados. El [trabajo con paquetes](https://github.com/titoluyo/vrs/actions/runs/53280755634)
de la misma revisión pasó los cinco recorridos y 18 guardados en 12 minutos
redondeados. En Code, la primera selección requirió tres intentos en
ambos perfiles y la segunda, uno. En Qt y egui bastó siempre uno.

El pico de RSS de Qt superó al de egui en 15,87 MiB con perfil nuevo
y 16,81 MiB con el reutilizado. Se anotan los valores mostrados en la tabla.
El primer guardado se completó antes en Qt en los dos procesos. Falta
repetir con el orden rotado y medir el margen del control antes de
atribuir estas diferencias a una regresión reproducible.

El [trabajo Intel](https://github.com/titoluyo/vrs/actions/runs/53280760712)
de `7126c88` también pasó la entrada del sistema y 18 guardados. Sumó
20 minutos redondeados. En ambos perfiles Qt y egui necesitaron dos
intentos para la primera selección y uno para la segunda. En Code bastó
siempre uno. Qt superó el pico de egui en 9,67 y 12,99 MiB. En las dos
arquitecturas el intervalo de CPU tras guardar llegó casi a un núcleo
en egui y se mantuvo por debajo del 1 % en Qt. Esa observación duró un
segundo y puede incluir trabajo de arranque.

Las trece ejecuciones de esta página, incluidos los intentos interrumpidos
y los diagnósticos aislados, suman 150 minutos al redondear cada trabajo
con `scripts/ci_usage.py`. Se usaron runners estándar del repositorio
público. El cálculo de cómputo es de 0 USD y no incluye almacenamiento.
No se cambiaron los presupuestos.

El [control posterior de memoria](memory/README.md) alterna ocho
procesos para comprobar la diferencia de RSS sin editar y a igual marco.
