# Volver a una página con texto Unicode

Con [el control de proceso](../isolated/README.md) la ida y vuelta entre
páginas con líneas de 128 bytes resultó más lenta que con las líneas de
64 KiB. El coste se concentraba en la entrega de la tecla. Durante esa
entrega, las líneas que salen de la vista pierden su composición. Al
volver se calculaban de nuevo la forma y la posición de los glifos.
Las líneas largas ya reutilizaban segmentos.

[LineLayout](../../../../qt/line_layout.cpp) ahora permite reutilizar la
composición completa de una línea de hasta 512 unidades UTF-16 cuando
carece de formatos. Usa la caché de la vista y la misma clave de texto y
ancho de tabulación que los segmentos. La selección se pinta aparte.
La caché se vacía al cambiar las métricas, ajustar las tabulaciones o
retirar la vista. Conserva el presupuesto de 65 536 unidades. Cada nueva
entrada de fila completa consume 512, hasta 128 entradas de este tipo por
vista si no hay segmentos. El presupuesto limita el número y el tamaño
de las entradas. El coste real en bytes depende de las fuentes y de Qt.

La [prueba de composición](../../../../qt/layout_test.cpp) falló en la
primera búsqueda en el control. Comprueba la reutilización con texto
bidireccional, marcas combinadas, emoji y caracteres CJK, el aislamiento
de estilos y tabulaciones y el uso de una línea visible tras la expulsión.

## Repetición

Compilar [steady-bench](../README.md) en Release para `a3521a9` y para el
candidato con el mismo SDK y conservar los dos binarios. En Linux x64,
con Python 3.12, Qt 6.8.2 y una sesión gráfica por perfil, usar por ejemplo

```bash
python3 -S parity/steady_pages.py target/control-bench target/qt/steady-bench xcb target/x11-paginas.json
python3 -S parity/steady_pages.py target/control-bench target/qt/steady-bench wayland target/wayland-paginas.json
```

El [lanzador](../../../steady_pages.py) alterna control, candidato,
candidato y control en dos bloques. En cada bloque repite tres escenarios
de 10 MiB con las mismas líneas Unicode y CRLF. El primer AvPág deja
atrás la pantalla inicial. Los 19 desplazamientos siguientes vuelven
a páginas ya visitadas. Este ensayo mide la ida y vuelta, no la lectura
secuencial de páginas siempre nuevas. El cálculo termina al pintar en
Qt. La memoria corresponde al proceso y excluye la copia de comprobación
por accesibilidad.

## Resultados en Linux x64

Se usaron [Xvfb](xcb.json) y [Weston anidado](wayland.json), ventana
1280 × 800 y escala 1. Se completaron 48 procesos y 2016 repintados.
Los hashes de los archivos coincidieron tanto en memoria como en disco.

Cada celda va del control al candidato. La primera columna de tiempos
resume cuatro primeras visitas por versión. Las siguientes muestran
la mediana y el p95 de las 76 vueltas a páginas conocidas por versión.
El RSS recoge la mediana de los cuatro máximos del proceso.

| Sesión | Línea y tema | Primera visita ms | Vuelta p50 ms | Vuelta p95 ms | RSS MiB |
|---|---|---:|---:|---:|---:|
| Xvfb | 128 B base | 17,605 → 17,144 | 15,370 → 1,909 | 24,124 → 4,509 | 47,54 → 47,36 |
| Xvfb | 128 B Aurora | 16,109 → 18,059 | 15,952 → 1,818 | 24,190 → 4,117 | 47,66 → 47,57 |
| Xvfb | 64 KiB base | 59,246 → 59,579 | 8,534 → 8,761 | 14,171 → 12,107 | 52,43 → 52,16 |
| Weston | 128 B base | 15,640 → 17,212 | 15,462 → 1,875 | 24,554 → 4,219 | 61,67 → 59,35 |
| Weston | 128 B Aurora | 15,125 → 20,429 | 15,816 → 2,016 | 20,723 → 4,180 | 63,73 → 61,56 |
| Weston | 64 KiB base | 57,461 → 62,505 | 9,223 → 9,327 | 12,872 → 14,369 | 66,21 → 64,08 |

La mediana de vuelta con líneas cortas bajó entre el 87 % y el 89 %.
La primera visita aún requiere componer las líneas nuevas y en cinco de
los seis escenarios su mediana subió. En Weston con Aurora el aumento
fue de 5,304 ms. Hay solo cuatro primeras visitas por versión. Las
medianas de RSS no subieron en esta serie. Las entradas se conservan
más tiempo y podrían aumentar el uso en otros documentos o al mantener
abiertas varias vistas.

Al incluir las primeras visitas, el p95 de los 80 desplazamientos con
líneas largas en Weston pasó de 13,926 a 42,331 ms. Los cuatro p95 del
candidato fueron 10,961, 42,331, 14,738 y 11,948 ms. La operación
adicional de 42,331 ms fue la número 15 del segundo proceso. La entrega
consumió 24,7 ms, la espera 14,1 y la pintura 3,5. El hilo de Qt usó
42,2 ms de CPU. No se reprodujo en las otras tres ejecuciones. Es un
perfil de control que ya reutilizaba segmentos antes de este cambio.
Las primeras visitas de las líneas largas siguen por encima de 50 ms
y requieren investigación.

Para la primera visita en Weston con Aurora, la mediana de entrega pasó
de 13,39 a 18,54 ms y la de espera de 0,37 a 0,36 ms. El trabajo del
hilo de Qt subió de 15,11 a 20,42 ms. En los seis escenarios se solapan
los intervalos mínimo y máximo de tiempo total de la primera visita
entre ambas versiones. Hace falta un recorrido de páginas nuevas
consecutivas para comprobar si el coste persiste al llenar la caché.

El [ensayo de avance consecutivo](../forward/README.md) permite
comprobar el coste al seguir bajando por el archivo.

## Comprobaciones

Pasaron 267 pruebas de Rust del workspace con rust-analyzer, una del
laboratorio Rust, 519 de Python y 19 de CTest con Qt 6.8.2 y de nuevo con
6.10.3 en Linux. Se comprobaron formato, Clippy, arquitectura y actionlint.
La [prueba de las series](../../../test_steady_pages.py) coteja el orden,
los binarios y las huellas de los documentos con la serie de referencia.

Se compiló para MinGW x64 y se verificó la instalación cruzada. En Wine
con FreeType pasaron composición, edición y entrada. Persisten avisos de
Wine de menú de inicio y Bluetooth. La [última matriz nativa](https://github.com/titoluyo/vrs/actions/runs/52989653701)
corresponde al control. Esta entrega intermedia usa `[skip ci]`.
Siguen pendientes la ejecución nativa de este cambio en ambos Mac y en
Windows 11, las pantallas físicas y la comparación con egui y VS Code
bajo las mismas condiciones.

### Regresión gráfica

Se comprobaron los 46 pasos de P01 a P06 contra las tres referencias
en Xvfb y en Sway anidado. Las 92 capturas RGB y las 12 trazas de Qt
coincidieron con las de [la revisión anterior de los paneles](../../late-input/PANELES.md).
El [CSV por paso](../../late-input/selector.csv) coincidió byte por byte.
Esto conserva las diferencias existentes respecto de VS Code.
El SHA-256 del editor Qt Linux fue
`5ff6a466fcf0dfa992efeb66adf610ce6a17aecfb7c16b0c08d98e051dfee62e`.
