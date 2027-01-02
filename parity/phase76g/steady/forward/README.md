# Avance consecutivo por un archivo Unicode de 10 MiB

La [prueba de ida y vuelta](../pages/README.md) volvía a las dos
primeras pantallas. Para medir páginas nuevas, el [lanzador](../../../steady_pages.py)
también admite `--forward`. La [sonda](../../../../qt/steady_bench.cpp)
termina la indexación, verifica veinte ediciones y envía AvPág sin
retroceder. Tras cada repintado comprueba que el cursor avance una página
en la columna cero y registra la primera fila visible. Se rechazan saltos
que dejan el cursor fuera de la vista y diferencias de recorrido entre
versiones. El límite de avances deja espacio suficiente al final del
documento para que la última página siga completa.

## Repetir en Omarchy

Desde la raíz con [Qt y Rust](../../../../packaging/arch/README.md#preparar-el-equipo),
en una sesión Wayland con espacio para una ventana de 1280 × 800 y sin
interactuar con ella, ejecutar

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target steady-bench --parallel 2
python3 -S parity/steady_pages.py --forward target/qt/steady-bench wayland target/omarchy-avance.json
```

Se abren y cierran doce procesos sin instalar nada ni modificar archivos
personales. El lanzador genera texto sintético, comprueba los bytes en
disco y en memoria y escribe un JSON nuevo. Para repetir, elegir otro
nombre. Se puede compartir el JSON junto con la revisión de Git, el
procesador, la GPU, el compositor y la escala de la pantalla. Para X11
nativo usar `xcb`. En Hyprland ese complemento normalmente usa XWayland.

En los demás sistemas sustituir la ruta del ejecutable y la plataforma
como en la [guía de escritorio](../README.md#repetición-en-un-equipo-de-prueba).
La medición usa los [contadores del proceso](../isolated/README.md) y
funciona con la biblioteca estándar de Python.

## Verificar una serie guardada

El [informe de avance](../../../forward_report.py) acepta tanto el JSON de
un solo ejecutable como una comparación por pares. Requiere únicamente
Python 3.12 y el repositorio. Puede ejecutarse en otro sistema operativo
sin tener Qt instalado.

```bash
python3 -S parity/forward_report.py parity/phase76g/omarchy/avance.json
python3 -S parity/forward_report.py parity/phase76g/steady/first-span/xcb.json
```

El informe verifica las huellas declaradas, el orden de los procesos, el
contenido sintético, las dimensiones, la escala, el tema, los contadores
y las posiciones de cada salto. Las series emparejadas tienen que usar el
mismo entorno y dos ejecutables distintos. Los datos de una sesión no
demuestran por sí solos que el equipo o el ejecutable tengan la procedencia
declarada.

En cada escenario muestra la mediana de los primeros avances, el número
de avances posteriores y su p50 y p95, en milisegundos. El RSS es la mediana
de los máximos del proceso. El lanzador también conserva el resumen
histórico que agrupa todos los avances. Para comparar pantallas completas
usa las columnas `siguientes_p50_ms` y `siguientes_p95_ms`.

## Comparación

Para contrastar dos compilaciones, indicar antes del ejecutable actual
otro `steady-bench` con soporte para `--forward`. Se ejecutan 24 procesos
por plataforma, en dos bloques de orden control, candidato, candidato y
control, con tres escenarios por bloque. La versión del editor en esta
prueba fue `7894789`. El control enlazó la misma sonda con
`qt/line_layout.cpp` de `a3521a9`, el único archivo de producción que
cambió entre ambas revisiones. En una copia desechable se puede obtener
esa variante con `git show a3521a9:qt/line_layout.cpp` en lugar del
contenido de ese archivo y compilar el mismo destino.

```bash
python3 -S parity/steady_pages.py --forward target/control-bench target/qt/steady-bench xcb target/avance-x11.json
python3 -S parity/steady_pages.py --forward target/control-bench target/qt/steady-bench wayland target/avance-wayland.json
```

## Resultados de Linux x64 con Qt 6.8.2 Release

Se completaron 48 procesos y 1744 repintados en [Xvfb](xcb.json) y
[Weston anidado](wayland.json), escala 1, ventana de 1280 × 800. En ambas
sesiones los recorridos de cada documento coincidieron entre versiones.
La comprobación de bytes abarcó tanto la memoria como el disco.

Con líneas cortas de 128 bytes, la altura de página era de 35 filas. La
primera fila visible avanzó de 0 a 17 en el primer salto y llegó a 682
tras 20 saltos. Con líneas de 64 KiB, la barra horizontal redujo la altura
de página a 34 filas. Las primeras filas visibles fueron 17, 51 y 85.
El primer salto desplaza solo media pantalla porque se centra el cursor.
Se separa del resto para poder evaluar pantallas completas.

Valores del control → candidato. La primera visita y los máximos de RSS
del proceso se resumen por su mediana en cuatro ejecuciones de cada versión.
Para las páginas siguientes se toman 76 tiempos por versión con líneas
cortas y ocho con largas. Con ocho tiempos el p95 es el máximo.

| Entorno | Línea y tema | Primera ms | Siguientes p50 ms | Siguientes p95 ms | RSS MiB |
|---|---|---:|---:|---:|---:|
| Xvfb | 128 B base | 17,095 → 17,659 | 29,629 → 28,926 | 39,972 → 35,574 | 47,31 → 47,69 |
| Xvfb | 128 B Aurora | 15,790 → 18,268 | 29,811 → 30,782 | 38,221 → 48,248 | 47,46 → 47,90 |
| Xvfb | 64 KiB base | 58,730 → 58,664 | 114,840 → 111,805 | 127,909 → 152,366 | 54,36 → 54,28 |
| Weston | 128 B base | 14,397 → 16,968 | 27,433 → 27,904 | 33,546 → 32,617 | 63,21 → 61,69 |
| Weston | 128 B Aurora | 16,281 → 18,157 | 29,039 → 28,544 | 40,604 → 35,750 | 61,52 → 61,90 |
| Weston | 64 KiB base | 60,700 → 59,498 | 114,699 → 115,455 | 157,831 → 134,257 | 70,21 → 68,31 |

Con líneas cortas el efecto sobre la mediana de las páginas siguientes
varió entre −0,703 y +0,971 ms. Los intervalos de medianas por proceso
de ambas versiones se solapan en los seis escenarios. La mejora medida
al volver a páginas conocidas no se reproduce al recorrer líneas
nuevas. El p95 con Aurora en Xvfb y el máximo con líneas largas en ese
mismo perfil aumentaron. En Weston variaron en sentido contrario.

Con líneas largas en el candidato, la mediana de entrega de AvPág para
una pantalla completa fue de 107,66 ms en Xvfb y 111,22 ms en Weston.
La mediana de pintura fue de 2,81 y 2,34 ms respectivamente. El tramo
síncrono de la tecla incluye la preparación de las filas nuevas.
Conviene medir la composición inicial de los caracteres fuera de la
zona visible. Estos ensayos usan pantallas virtuales y terminan en el
evento de pintura de Qt.

La [comparación de tramos iniciales](../first-span/README.md)
repite esta medición con una composición más corta al mostrar una fila
por primera vez.

## Verificación

Pasaron formato, Clippy, arquitectura y actionlint, 267 pruebas del
workspace con rust-analyzer, una del laboratorio Rust, 523 de Python
y 19 de CTest con cada versión de Qt en Linux, 6.8.2 y 6.10.3. Se
observó el aviso de rust-analyzer sobre vigilancia de una ruta ausente.
La [prueba del recorrido](../../../test_steady_pages.py) rechaza páginas
incompletas, repetidas y desplazadas, y verifica el modo de una sola
compilación con las muestras guardadas.

La sonda también se compiló con MinGW x64. En Wine con FreeType se
comprobaron los mismos 20 y 3 avances y ambas huellas de los documentos
de 10 MiB. Persisten avisos de Wine del menú de inicio y Bluetooth.
Se descartan sus tiempos. El cambio de instrumentación se entrega con
`[skip ci]`. Quedan pendientes el avance en ambos Mac y en Windows 11
nativos y las pruebas en escritorios físicos.
