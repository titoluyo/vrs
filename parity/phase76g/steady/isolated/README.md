# CPU y memoria del proceso de Qt

El modo `--isolated` sirve para investigar valores atípicos cuando
enumerar procesos es costoso. Conserva las 36 ejecuciones del
[protocolo de escritorio](../README.md) y deja de recorrer el árbol de
procesos durante la edición. El lanzador espera las señales de la sonda.
Basta Python 3.12 con la biblioteca estándar. En Omarchy, después de
compilar `steady-bench` en Release, ejecutar en una sesión Wayland

```bash
python3 parity/steady.py --isolated target/qt/steady-bench wayland target/omarchy-proceso.json
python3 parity/steady_report.py target/omarchy-proceso.json
```

Para los demás destinos añadir `--isolated` después de `steady.py` en el
[comando del sistema](../README.md#repetición-en-un-equipo-de-prueba)
y elegir una salida nueva. Para comparar productos sigue haciendo falta
la medición completa del árbol con el mismo método en los tres editores.

## Contadores

La [sonda](../../../../qt/steady_bench.cpp) espera unos 400 ms tras
detener las pulsaciones. Consulta los [contadores del proceso](../../../../qt/process_usage.h)
al principio y al final de un segundo de reposo. Registra CPU de usuario
y sistema en microsegundos, tiempo transcurrido en nanosegundos y el
máximo residente en KiB desde el arranque hasta la segunda consulta.
El reloj incluye la espera efectiva del temporizador. El coste de
consultar los contadores puede afectar a la CPU medida. El 100 %
corresponde a un núcleo. La comprobación de integridad ocurre después.

| Sistema | CPU | Memoria |
|---|---|---|
| Linux | `getrusage(RUSAGE_SELF)` | `VmHWM` de `/proc/self/status` |
| macOS | `getrusage(RUSAGE_SELF)` | `ru_maxrss` en bytes dividido entre 1024 |
| Windows | `GetProcessTimes` en unidades de 100 ns | `PeakWorkingSetSize` en bytes dividido entre 1024 |

Los sistemas contabilizan la memoria de formas distintas. Se excluyen
los procesos hijos. Si falla una lectura se rechaza la ejecución. El
[informe](../../../steady_report.py) distingue `scope=process` de
`scope=tree`, admite las series anteriores del árbol y rechaza mezclas.

### Control del lanzador en Linux

Con Python manteniendo un `bytearray` de 128 MiB, el documento corto de
100 KiB y Qt 6.8.2 en modo `offscreen`, `ru_maxrss` dio 140 288 KiB
frente a 34 760 KiB de `VmHWM` leídos desde el lanzador antes de autorizar
la comprobación de integridad. El primer contador puede incluir memoria
anterior a `exec`. Al repetir con la sonda corregida, la lectura interna y
la de `/proc/<pid>/status` coincidieron en 34 864 KiB.

## Resultados de Linux x64

Qt 6.8.2 Release, ventana de 1280 × 800 a escala 1. Se completaron 36
procesos en [Xvfb](xcb.json) y 36 en [Weston anidado](wayland.json).
Se verificaron 1272 repintados por plataforma. Los archivos quedaron
intactos en memoria y en disco. Se muestran los perfiles de 10 MiB.
Cada p50 y p95 resume 60 eventos. El resto de columnas indica medianas
de tres procesos. Los JSON contienen los seis documentos.

| Perfil | Línea en bytes | Tema | Primera edición ms | Edición p50 ms | Edición p95 ms | Páginas p50 ms | Páginas p95 ms | CPU % | Pico RSS MiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| xcb | 128 | base | 337,233 | 4,209 | 9,588 | 15,985 | 20,123 | 0,071 | 47,25 |
| xcb | 128 | Aurora | 279,288 | 3,983 | 6,205 | 14,83 | 23,63 | 0,05 | 47,5 |
| xcb | 65536 | base | 236,79 | 4,551 | 8,001 | 8,84 | 12,516 | 0,075 | 52,08 |
| xcb | 65536 | Aurora | 248,633 | 4,636 | 9,543 | 8,126 | 26,793 | 0,067 | 52,41 |
| wayland | 128 | base | 286,15 | 4,386 | 7,261 | 15,565 | 18,549 | 0,034 | 59,29 |
| wayland | 128 | Aurora | 255,552 | 5,181 | 6,681 | 15,608 | 19,468 | 0,073 | 63,38 |
| wayland | 65536 | base | 225,937 | 5,466 | 12,374 | 10,222 | 43,958 | 0,054 | 68,09 |
| wayland | 65536 | Aurora | 225,911 | 5,229 | 7,309 | 9,585 | 13,264 | 0,029 | 64,56 |

Con líneas cortas, al reunir ambos temas para analizar los 120 cambios de
página por plataforma, la mediana de entrega de la tecla fue de 13,087 ms
en Xvfb y 13,456 ms en Weston. Pintar requirió 1,389 y 1,399 ms de
mediana respectivamente. La primera cifra incluye el procesamiento
síncrono del evento. Es el primer tramo que conviene investigar.

En Weston, con líneas largas y el tema base, el p95 de paginación por
ronda fue de 18,083, 43,958 y 14,137 ms. Ese pico no se repitió en la
tercera ronda. En la [serie con muestreo externo](../README.md) el p95
agregado de ese perfil era de 15,361 ms. Las series se tomaron en momentos
diferentes. Las variaciones de latencia y memoria no se pueden atribuir
únicamente a la presencia del monitor.

## Verificación

La [prueba de CI](../../../steady_smoke.py) ejecuta una apertura de 100 KiB
y 42 repintados con Qt en modo `offscreen`. Exige que la arquitectura
del binario coincida con la del compilador nativo, comprueba los bytes
y valida los contadores. Se incluye en las matrices completas sin añadir
trabajos. Para repetir en Linux x64 con el destino compilado se usa
`python3 -X utf8 -S parity/steady_smoke.py target/qt x86_64`.

La compilación cruzada MinGW x64 pasó dos recorridos en Wine, con el
documento de 100 KiB de líneas cortas y el de 10 MiB de líneas largas
con Aurora. Se comprobaron 42 eventos por documento y el SHA-256.
Wine informó de fallos de integración del menú de inicio y Bluetooth.
Se descartan sus tiempos. La validación de rendimiento con GPU física
y las sesiones de escritorio de los cinco destinos siguen pendientes.

En Linux pasaron 267 pruebas del workspace con rust-analyzer, una del
laboratorio Rust, 518 de Python y los 19 casos de CTest con Qt 6.8.2 y
de nuevo con 6.10.3. También se comprobaron formato, Clippy con todas
las características, arquitectura y actionlint. Se repitió el recorrido
de 100 KiB con Aurora y muestreo externo del árbol.

En la [matriz de `a3521a9`](https://github.com/titoluyo/vrs/actions/runs/52989653701)
pasaron los diez trabajos. La prueba de contadores se ejecutó con Qt
6.8.2 en Linux x64, macOS Intel, macOS Apple Silicon y Windows MSVC.
Se comprobó cada paso de la matriz. Son ejecuciones nativas sin pantalla.
El [cálculo de uso](../../../../scripts/ci_usage.py) dio 29 minutos
redondeados y 0 USD de cómputo en runners estándar públicos. Se excluye
el almacenamiento. Esta matriz es anterior a la [optimización de
páginas](../pages/README.md).
