# Trabajo de Qt al desplazar el editor

[La medición anterior](RUEDA.md) dejaba abierta la causa de los picos
de latencia con Unicode. En el control `7419e49` el editor conservaba las
filas comunes a las dos posiciones de la vista. Sin embargo, al aparecer
una fila pedía todo el intervalo visible al [puente](../../../crates/qt-bridge/src/panes.rs).
La consulta recorre grafemas y copia las cadenas UTF-8 antes de descartar
las que Qt ya tiene. Con 35 filas de 64 KiB y un desplazamiento de tres,
por ejemplo, eso supone transferir cerca de 2,19 MiB en lugar de 192 KiB.

[Editor::prepare](../../../qt/editor.cpp) ahora quita las filas que salen
de la vista y solicita solo los extremos que faltan. El texto y los colores
se piden para el mismo intervalo. Si cambia la revisión, falta continuidad
en la caché o el salto no deja filas en común, se consulta la vista completa.
Se mantiene la geometría propia de cada grupo y la validación del contenido
tras una edición. El cambio se limita al adaptador Qt.

## Separación de los tiempos

La [sonda](../../../qt/scroll_bench.cpp) enlaza la misma biblioteca de
ventana del editor. Se compila bajo demanda y queda fuera de la instalación.
Registra en memoria los tiempos de la superficie de edición y escribe el
resultado al salir. Usa el mismo reloj monotónico de Qt para tres tramos.

1. **Evento.** Tiempo de entrega y manejo de la rueda en la superficie.
2. **Espera.** Desde el retorno del manejo de la rueda hasta el inicio de
   la siguiente entrega de pintura. Puede incluir otros eventos y trabajo
   de la ventana.
3. **Pintura.** Duración de esa entrega, incluida la preparación de las
   filas y el dibujo. Se exige que la posición de Qt coincida con la fila
   de destino y que no se solapen dos giros.

La [sonda externa](../../scroll_wheel.py) mantiene el protocolo de
[RUEDA.md](RUEDA.md). Comprueba por píxeles la fila obtenida y su
estabilidad. El resto se calcula por giro restando esos tres tramos al
tiempo externo. Incluye la inyección inicial, la presentación posterior y
el sondeo con pausas de 2 ms. No se puede atribuir todo el resto al
compositor. Se comparan versiones instrumentadas en la misma serie,
sin mezclar sus tiempos con los del producto sin instrumentar.

## Resultados

Los 1600 giros en 80 procesos coincidieron en destino, recorte superior
y píxeles. Los documentos quedaron intactos y las vistas volvieron al
origen. Cuatro rondas por versión, 20 giros por proceso y 80 giros por
celda de tiempo para cada versión. Cada flecha va del control al candidato.
Se calculó el p95 sobre los 80 tiempos, y la mediana sobre los cuatro
picos de RSS. Las líneas variables tienen 64 KiB.

| Sesión | Archivo y línea | p95 pintura en ms | p95 externo en ms | RSS en MiB |
|---|---|---:|---:|---:|
| Xvfb | 100 KiB · 128 B | 3,47 → 4,38 | 9,47 → 21,35 | 35,48 → 35,51 |
| Xvfb | 1 MiB · 128 B | 3,73 → 3,52 | 8,75 → 7,10 | 36,43 → 36,48 |
| Xvfb | 10 MiB · 128 B | 3,78 → 2,52 | 18,31 → 4,87 | 45,62 → 45,55 |
| Xvfb | 10 MiB · 64 KiB | 26,07 → 7,71 | 29,99 → 11,34 | 52,68 → 49,98 |
| Xvfb | 10 MiB · variable | 25,85 → 9,80 | 29,15 → 16,41 | 55,91 → 53,37 |
| Sway | 100 KiB · 128 B | 3,69 → 3,57 | 39,15 → 44,24 | 42,91 → 42,86 |
| Sway | 1 MiB · 128 B | 2,83 → 3,34 | 24,46 → 25,78 | 43,85 → 43,84 |
| Sway | 10 MiB · 128 B | 3,32 → 3,22 | 24,20 → 26,90 | 52,88 → 54,80 |
| Sway | 10 MiB · 64 KiB | 19,01 → 9,58 | 41,43 → 41,16 | 60,10 → 61,29 |
| Sway | 10 MiB · variable | 21,44 → 9,12 | 52,42 → 41,77 | 65,85 → 68,89 |

En Xvfb, el p95 de pintura de las líneas repetidas de 64 KiB bajó de
26,07 a 7,71 ms. Los cuatro p95 externos de la nueva versión quedaron
por debajo del menor del control en ese caso. Para 100 KiB con líneas de
128 bytes el p95 externo subió de 9,47 a 21,35 ms. El giro más lento del
candidato tardó 42,32 ms. De ese intervalo 1,36 ms correspondieron al
evento, 11,36 ms a la espera, 6,71 ms a la pintura y 22,89 ms al resto.
Una pintura más rápida por sí sola no resuelve todos los picos.

Con Sway, la mediana externa para las líneas repetidas de 64 KiB pasó de
37,73 a 24,04 ms. El p95 externo apenas varió aunque el p95 de pintura
bajó de 19,01 a 9,58 ms. En el giro 13 de la tercera ronda del candidato
se registraron 120,42 ms. El evento consumió 1,55 ms, la espera 57,54 ms,
la pintura 10,68 ms y el resto 50,65 ms. Para las líneas variables el p95
externo también bajó, con un aumento de 3,03 MiB en la mediana de RSS.

Para líneas cortas los p95 externos de Sway aumentaron en las tres
entradas. En ninguna combinación de perfil y archivo los cuatro valores
individuales de p50, p95 o RSS superaron el máximo del control respectivo.
Los picos y la variación de memoria siguen abiertos. El ensayo atribuye
tiempo al dibujo y a la espera, pero no distingue entre planificación del
anfitrión, actividad del compositor y otras tareas del bucle de eventos.
Queda pendiente la validación sobre escritorios y GPU físicos.

| Perfil | Muestras | Desglose por tramo | Comparación y dispersión por proceso |
|---|---|---|---|
| Xvfb | [JSON](x11/stages.json) | [CSV](x11/stages.csv) | [CSV](x11/overall.csv) |
| Sway anidado | [JSON](wayland/stages.json) | [CSV](wayland/stages.csv) | [CSV](wayland/overall.csv) |

## Comprobaciones del producto

Se ejecutaron los 46 pasos en Xvfb y Sway con el producto sin instrumentar
frente a las tres referencias por perfil. Las señales verificadas se
conservaron y los [92 PNG y las tablas de diferencias](frames.json)
coincidieron byte a byte con el control de [P05](README.md). En la traza
de P01 de X11 solo cambió el identificador que X asignó a la ventana al
redimensionarla. Los seis casos de paridad siguen parciales.

Pasaron 170 pruebas de Rust con integración, 150 de Python, 15 de CTest,
diez de Qt por sesión en Xvfb y Weston y la geometría a cuatro escalas.
La [prueba de Rust resaltado](../../../qt/extensions_test.cpp) exige el
mismo dibujo tras desplazarse por comentarios multilínea en ambos sentidos
y tras regresar desde otra zona del archivo. La compilación cruzada con
MinGW incluyó Qt, CXX y la sonda. Bajo [Wine](wine-stages.json) pasaron
las 29 pruebas del puente, 14 de Qt y tres recorridos de recuperación.
La comprobación de Rust sin puente para Windows MSVC y macOS Intel y
Apple Silicon deja pendientes sus ejecuciones nativas.

## Reproducción

Preparar dos árboles de fuentes, el primero en `7419e49` y el segundo
en la revisión de este informe. En el primero usar únicamente
`qt/CMakeLists.txt` y `qt/scroll_bench.cpp` del segundo para poder compilar
la misma sonda. Desde la raíz de cada árbol configurar Qt Widgets 6.8.2,
con pruebas habilitadas y en modo Release.

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --config Release --target scroll-bench --parallel 3
```

Usar las rutas absolutas de ambas sondas en BEFORE y AFTER. Desde la
raíz del candidato, con los requisitos del [ensayo de rueda](RUEDA.md),
ejecutar las sesiones por separado sin otras cargas del proyecto.

```bash
set -e
mkdir -p target/stages
for profile in x11 wayland; do
  flags=()
  if [ "$profile" = wayland ]; then flags+=(--wayland); fi
  file=target/stages/$profile.json
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/scroll_wheel.py "$BEFORE" "$AFTER" "$file" --stages "${flags[@]}"
  python3 parity/scroll_report.py "$file" --stages
  python3 parity/scroll_report.py "$file"
done
```
