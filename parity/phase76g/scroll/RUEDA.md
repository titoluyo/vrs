# Respuesta al desplazar texto Unicode con la rueda

Se comparó el editor instalado antes y después del cambio de coordenadas
de [P05](README.md). El control es `2a3743e` y el candidato `46d26c4`.
Ambos son compilaciones release con Qt Widgets 6.8.2 en Linux x64.
Los SHA-256 corresponden a los ejecutables de los ensayos de recuperación.
Se usó el mismo entorno de nube con CPU AMD EPYC 9V45, cuota de cuatro
núcleos y 32 GiB de RAM. El renderizado es por software.

## Método

- Se ejecutó la [sonda](../../scroll_wheel.py) en un Xvfb privado a
  96 ppp y en otra sesión con Sway 1.10.1 anidado y XWayland desactivado.
  Cada cliente usó una ventana de 1280 × 800 y un perfil nuevo sin Aurora.
  Se alternó el orden de los dos binarios en cuatro rondas por documento.
  Las sesiones se midieron por separado. Se excluyen los tiempos de arranque.
- Las entradas de 128 bytes por línea y la de 65 536 bytes por línea
  proceden de la [comparación de los tres editores](../RENDIMIENTO.md).
  Las entradas largas de 100 KiB y 1 MiB caben en pantalla y se excluyeron.
  El quinto archivo también mide 10 MiB y contiene líneas de 65 536 bytes
  con [segmentos diferentes](../../varied.py). Todos incluyen CRLF,
  acentos combinados, caracteres japoneses y emoji.
- Se esperó un segundo después de enfocar la ventana. Se registraron
  31 muestras distintas de los comienzos de las filas 2 a 32. Cada
  rectángulo mide 120 × 14, con origen en x = 120 e y = 111 + 19 × i.
  La primera línea del archivo queda fuera para evitar el cursor. Los
  comienzos de línea incluyen números de fila, lo que permite distinguir
  posiciones aunque se repita el resto del texto.
- XTest envió diez giros hacia abajo y diez hacia arriba, con el puntero
  sobre el editor. Cada giro debe desplazar tres filas. La sonda esperó
  hasta que los píxeles en la segunda fila visible coincidieran exactamente
  con los de la fila esperada. Volvió a verificarlos tras 60 ms. Se exigió
  regresar al origen, cerrar normalmente y conservar el archivo byte a byte.
- El intervalo medido comienza al enviar el giro y termina al detectar el
  destino, con pausas de 2 ms entre consultas. En Wayland incluye el paso
  por el compositor anidado. Se mide la zona de observación del servidor,
  sin acreditar la presentación de una pantalla física ni la finalización
  de todo el repintado.
- El [informe](../../scroll_report.py) calcula la mediana y el p95 por
  rango más próximo de 80 giros por versión y caso. El RSS es la mediana
  de cuatro picos de la suma del árbol, consultado cada 50 ms. Se pueden
  contar páginas compartidas más de una vez. Se publican los intervalos
  mínimo–máximo de cada métrica por proceso. El criterio de investigación
  de la fase G se activa si todos los valores individuales del candidato
  superan el máximo del control en la misma condición.

La primera serie X11 se descartó completa. En el cierre del proceso 24 la
lectura de memoria competía con la salida del editor. El monitor ahora
espera la lectura pendiente antes de cerrar la aplicación y propaga los
fallos del hilo de muestreo. Se volvió a ejecutar la serie completa.

## Identidad de los paquetes y recuperación

Los informes de la [instalación anterior](before.json) y de la
[actual](after.json) en Debian 13.8 identifican los binarios de cada
medición. Por versión se hicieron dos recorridos de recuperación, uno
en Xvfb y otro en Weston anidado. Cada recorrido abre el mismo documento
tres veces en el orden Qt → egui → Qt. Los seis cierres por versión
fueron normales. El [test de integridad](../../../scripts/test_native_recovery.py)
recalcula los hashes a partir de la secuencia Unicode esperada y verifica
el binario Qt que se usó en cada perfil. La medición de rueda se ejecutó
en el anfitrión, fuera del contenedor de recuperación.

## Resultados

Las tablas de intervalos se pueden regenerar a partir de las muestras.
La primera serie cubrió 1600 giros en 80 procesos. Se hizo una segunda
serie de igual tamaño al observar que el p95 de las líneas largas repetidas
aumentaba en tres de las cuatro parejas de cada perfil. Se conservaron
las dos series por separado.

| Perfil | Muestras iniciales | Intervalos iniciales | Segunda serie | Intervalos de la segunda serie |
|---|---|---|---|---|
| Xvfb | [JSON](x11/wheel.json) | [CSV](x11/wheel.csv) | [JSON](x11/repeat.json) | [CSV](x11/repeat.csv) |
| Wayland | [JSON](wayland/wheel.json) | [CSV](wayland/wheel.csv) | [JSON](wayland/repeat.json) | [CSV](wayland/repeat.csv) |

Los 3200 giros mostraron la fila esperada y los 160 procesos cerraron
normalmente sin alterar el documento. Cada celda compara control → candidato.
Las columnas 1 y 2 corresponden a las dos series. Las líneas variables
también miden 64 KiB.

| Perfil | Archivo y línea | p50 ms 1 | p50 ms 2 | p95 ms 1 | p95 ms 2 | RSS MiB 1 | RSS MiB 2 |
|---|---|---:|---:|---:|---:|---:|---:|
| Xvfb | 100 KiB · 128 B | 4,49 → 4,53 | 4,56 → 4,47 | 11,15 → 7,97 | 10,02 → 7,17 | 35,32 → 35,30 | 35,31 → 35,27 |
| Xvfb | 1 MiB · 128 B | 4,50 → 4,47 | 4,44 → 4,55 | 6,54 → 6,85 | 5,36 → 13,89 | 36,19 → 36,18 | 36,13 → 36,19 |
| Xvfb | 10 MiB · 128 B | 4,51 → 4,49 | 4,49 → 4,46 | 6,81 → 4,69 | 7,05 → 5,71 | 45,40 → 45,41 | 45,43 → 45,37 |
| Xvfb | 10 MiB · 64 KiB | 17,21 → 17,22 | 17,16 → 17,34 | 22,03 → 30,30 | 26,03 → 25,66 | 52,37 → 52,52 | 52,51 → 52,42 |
| Xvfb | 10 MiB · variable | 18,53 → 17,58 | 17,72 → 17,79 | 23,03 → 23,84 | 24,23 → 27,84 | 55,77 → 55,83 | 55,82 → 55,68 |
| Sway | 100 KiB · 128 B | 23,46 → 23,57 | 23,19 → 23,22 | 37,20 → 30,67 | 27,65 → 31,05 | 42,66 → 42,74 | 42,66 → 42,70 |
| Sway | 1 MiB · 128 B | 23,00 → 23,11 | 23,30 → 23,59 | 24,74 → 35,31 | 24,48 → 24,42 | 43,59 → 43,58 | 43,58 → 43,60 |
| Sway | 10 MiB · 128 B | 23,41 → 23,62 | 23,43 → 23,48 | 24,93 → 27,76 | 35,59 → 28,76 | 56,62 → 52,67 | 54,69 → 54,66 |
| Sway | 10 MiB · 64 KiB | 38,76 → 38,01 | 38,05 → 37,64 | 41,01 → 45,13 | 41,41 → 44,52 | 63,75 → 59,68 | 61,78 → 65,59 |
| Sway | 10 MiB · variable | 39,70 → 39,57 | 39,57 → 39,70 | 44,19 → 42,30 | 56,64 → 54,27 | 67,54 → 65,62 | 71,41 → 67,50 |

### Diferencias que requieren seguimiento

- En las líneas largas repetidas de Xvfb el aumento del p95 se invirtió
  en la segunda serie. En Sway el p95 aumentó en ambas, 4,12 y 3,11 ms,
  mientras que el p50 bajó. En los dos ensayos de Sway se solapan los
  intervalos por proceso. Los resultados de memoria de este caso también
  cambiaron de dirección entre series.
- Con 1 MiB y líneas de 128 bytes se activó el criterio de investigación
  en la segunda serie de cada perfil. En Xvfb el p95 mínimo del candidato
  fue 6,60 ms frente al máximo anterior de 6,59 ms. Los siete giros de
  más de 10 ms del candidato en esa serie se concentraron en dos procesos.
  En la tercera ronda se midieron 53,92 y 46,55 ms en sentidos opuestos.
  En Sway fue el p50 el que cruzó el límite, 23,480 frente a 23,450 ms.
  Esas separaciones son inferiores a la pausa de sondeo de 2 ms. En
  ninguna de las dos sesiones se había activado el criterio en la primera
  serie. Los picos siguen abiertos.
- Para aislarlos hay que separar el trabajo de componer las filas,
  la espera en la cola de eventos y la presentación del compositor.
  La observación externa mide el conjunto. Queda pendiente esa atribución
  y la repetición en escritorios físicos antes de decidir la transición.


Se comprobaron las dos series con los tests del monitor, los controles
de integridad y los informes regenerados. Pasaron 148 pruebas de Python,
170 de Rust con integración y 15 de CTest. Se comprobó el grafo de los
cuatro destinos y el formato y Clippy del workspace y del laboratorio.
El análisis cruzado de macOS y Windows MSVC excluye el puente y Qt.

En la [prueba posterior de pintura](PINTURA.md) se midieron esos tramos
en Qt y se evitó volver a solicitar a Rust el texto de las filas conservadas.

## Reproducción

Usar los [requisitos de paridad](../../README.md), python-xlib, psutil,
Sway, los plugins xcb y Wayland de Qt y los dos ejecutables compilados
por separado. Las variables de los ejecutables deben apuntar a rutas
absolutas. Ejecutar una sesión a la vez con rutas de salida nuevas.

```bash
set -e
mkdir -p target/wheel
for profile in x11 wayland; do
  flags=()
  if [ "$profile" = wayland ]; then flags+=(--wayland); fi
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/scroll_wheel.py "$BEFORE" "$AFTER" "target/wheel/$profile.json" "${flags[@]}"
  python3 parity/scroll_report.py "target/wheel/$profile.json"
done
```
