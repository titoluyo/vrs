# Serie de escritorio con muestreo del árbol

La [prueba de Qt](../README.md#qué-se-mide) abre seis archivos Unicode con
el tema base y con Aurora en tres rondas. Cada serie válida suma 36 procesos
y 1272 repintados. El reloj de la primera edición empieza antes de lanzar
el proceso. Los tiempos de tecla y de página terminan cuando Qt entrega el
repintado al área de texto. Se comprueba la integridad del documento en
memoria y en disco. Cada archivo conserva los doce escenarios.

## Linux

[Xvfb](xcb.json) y [Weston anidado](wayland.json) usaron la misma sonda
Release con Qt 6.8.2 x64, 1280 × 800 a escala 1 y renderizado por software.
La compilación de la sonda se conservó desde `1d14e1b`. Se usó el lanzador
de `e91ee99`. El primer intento de X11 perdió la conexión con Xvfb al abrir
el proceso 35. Se descartó toda la serie. La repetición con un bus temporal
y `-noreset` completó los 36 procesos. Para repetir en X11

```sh
xvfb-run -a -s "-screen 0 1440x960x24 -dpi 96 -noreset" dbus-run-session -- \
    python3 -X utf8 parity/steady_ci.py target/qt x86_64 xcb target/serie-xcb.json
```

En el escritorio de Wayland ya iniciado usar el mismo comando de Python
con `wayland` y otra ruta de salida. Para recalcular los resultados guardados

```sh
python3 -S parity/steady_report.py parity/phase76g/steady/native/xcb.json
python3 -S parity/steady_report.py parity/phase76g/steady/native/wayland.json
```

## Actions

La [primera matriz](https://github.com/titoluyo/vrs/actions/runs/53271284284)
de `e91ee99` pasó nueve de diez trabajos. El ensayo de Apple Silicon
detectó un cambio de plataforma, escala o geometría y no produjo resultados
válidos. Los demás controles de ese trabajo, incluido CTest, pasaron.
La ventana de [Windows Server](windows-latest.json) midió 1028 × 749 y la
del [Mac Intel](macos-15-intel.json) 1280 × 800. Esas diferencias de
geometría afectan a la cantidad de texto por página.

Los registros de Actions conservan las anotaciones de los trabajos, con
las doce filas de resultados, el SHA-256 del ejecutable y el del JSON.
La red de Cloud no permite descargar los ZIP del almacenamiento de Actions.
El ciclo de vida del artefacto es un día. Para confirmar un JSON original
o el ZIP que lo contiene, usar el archivo del trabajo correspondiente.
El [verificador](../../../steady_receipt.py) exige una huella idéntica
antes de recalcular y contrastar cada fila del resumen.

```sh
python3 -S parity/steady_receipt.py parity/phase76g/steady/native/windows-latest.json steady-windows-latest-1.zip
```

Los tiempos de Qt con entrada interna se analizan por destino. La
comparación frente a los otros dos editores requiere medirlos en la
misma máquina, alternar el orden y observar el mismo punto de respuesta.
La CPU indica el porcentaje de un núcleo durante el intervalo de reposo.
El RSS recoge la mediana de los máximos observados del árbol. Un intervalo
grande entre lecturas puede ocultar picos. Un cero de CPU significa que
no se observó incremento durante el intervalo.

La [ejecución del cliente Windows 11](https://github.com/titoluyo/vrs/actions/runs/53271286725)
de `e91ee99` verificó el escritorio ARM64, la instalación MSVC x64 emulada,
los dos pares idénticos y los cinco casos con entrada del sistema antes de
medir. El [registro](windows-11-arm.json) conserva también esas anotaciones.

La [repetición de los dos Mac](https://github.com/titoluyo/vrs/actions/runs/53272470534)
de `c6ee59a` pasó en ambas arquitecturas con ventana fija de 960 × 640.
La repetición excluyó el trabajo de Rust independiente y conservó las
pruebas nativas de Qt. El resultado no identifica qué campo varió en
la primera serie de Apple Silicon. Se conserva el registro anterior
del Mac Intel por separado, con otra geometría.

## Archivo de 10 MiB con líneas de 64 KiB y tema base

La primera edición y el pico de RSS usan la mediana de tres procesos.
Los percentiles reúnen 60 eventos. El intervalo indica la separación
máxima entre dos lecturas de memoria en los tres procesos.

| Perfil | Ventana | Primera edición ms | Tecla p50 ms | Tecla p95 ms | Página p95 ms | RSS MiB | Intervalo ms |
|---|---|---:|---:|---:|---:|---:|---:|
| [Xvfb](xcb.json) | 1280 × 800 | 384,326 | 3,44 | 6,582 | 16,995 | 52,09 | 111,998 |
| [Weston](wayland.json) | 1280 × 800 | 327,172 | 4,604 | 14,396 | 23,522 | 67,85 | 84,474 |
| [Windows Server](windows-latest.json) | 1028 × 749 | 153,485 | 3,263 | 3,622 | 11,355 | 66,15 | 62,574 |
| [Windows 11 ARM64 con x64 emulado](windows-11-arm.json) | 1028 × 749 | 328,0 | 6,455 | 6,58 | 24,194 | 78,31 | 79,0 |
| [macOS Apple Silicon](macos-15-compact.json) | 960 × 640 | 519,283 | 3,837 | 9,509 | 13,608 | 138,91 | 216,14 |
| [macOS Intel](macos-15-intel-compact.json) | 960 × 640 | 1027,17 | 7,57 | 8,72 | 10,858 | 97,17 | 206,823 |
