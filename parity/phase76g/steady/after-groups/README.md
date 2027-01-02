# Avance por páginas tras los cambios de grupos y accesibilidad

Se alternaron dos compilaciones Release en Linux x64 con Qt 6.8.2,
ventana de 1280 × 800 y escala 1. El control es el ejecutable conservado
de la [medición de la primera composición](../first-span/README.md) de
`6f59b08`. El candidato se recompiló desde `1d14e1b`. La comparación incluye
todos los cambios entre ambas revisiones. No aísla el coste de una sola
función.

Se sigue el [protocolo de avance](../forward/README.md#comparación)
de cuatro procesos por versión y escenario. Hay 76 avances de pantalla
completa por versión con líneas de 128 bytes y ocho con líneas de 64 KiB.
En el segundo caso el p95 es el máximo de ocho observaciones. El primer
salto, de aproximadamente media pantalla, se mide por separado.

Para verificar las muestras y recalcular las cifras desde la raíz

```bash
python3 -S parity/forward_report.py parity/phase76g/steady/after-groups/xcb.json
python3 -S parity/forward_report.py parity/phase76g/steady/after-groups/wayland.json
python3 -S parity/forward_report.py parity/phase76g/steady/after-groups/wayland-repeat.json
```

Las [pruebas de las series](../../../test_steady_pages.py) cotejan la
huella del control y el recorrido de cada página con la medición anterior.
En la tabla, cada celda compara control → candidato. Las latencias se
expresan en ms y la memoria es la mediana de los máximos del proceso.

| Perfil | Línea y tema | Primer salto | Siguientes p50 | Siguientes p95 | RSS MiB |
|---|---|---:|---:|---:|---:|
| [Xvfb](xcb.json) | 128 B base | 18,837 → 17,144 | 33,339 → 34,749 | 42,697 → 45,135 | 47,92 → 47,86 |
| Xvfb | 128 B Aurora | 16,902 → 21,307 | 36,198 → 37,529 | 66,498 → 51,129 | 48,10 → 47,94 |
| Xvfb | 64 KiB base | 39,341 → 37,667 | 81,801 → 77,414 | 114,607 → 87,161 | 54,22 → 53,71 |
| [Weston](wayland.json) | 128 B base | 22,753 → 20,316 | 37,170 → 35,170 | 48,359 → 81,693 | 61,90 → 61,72 |
| Weston | 128 B Aurora | 16,359 → 16,541 | 37,476 → 37,415 | 64,183 → 50,891 | 60,08 → 62,05 |
| Weston | 64 KiB base | 42,505 → 46,343 | 83,993 → 83,520 | 89,766 → 94,854 | 65,85 → 69,62 |

Los intervalos mínimo–máximo de las cuatro medianas por proceso se
solapan entre versiones en los seis escenarios. Para los saltos de
pantalla completa en Xvfb con líneas de 64 KiB, por ejemplo, el control
cubrió 75,502–101,241 ms y el candidato 71,552–83,381 ms. En la primera
serie de Weston con líneas cortas y tema base, el p95 agregado subió
a 81,693 ms. Los cinco saltos del candidato por encima de 60 ms se
concentraron en sus dos primeras ejecuciones. El control también tuvo un
salto de 113,670 ms en la primera ejecución. Durante esa serie se consultó
el informe de Xvfb en la misma máquina.

Se [repitió la serie de Weston](wayland-repeat.json) completa sin lanzar
otras tareas del proyecto en paralelo. Se conservaron las dos series.
El pico de los saltos con líneas cortas y tema base no se reprodujo.

| Línea y tema | Primer salto | Siguientes p50 | Siguientes p95 | RSS MiB |
|---|---:|---:|---:|---:|
| 128 B base | 21,178 → 18,668 | 35,778 → 36,163 | 46,686 → 45,564 | 61,90 → 63,64 |
| 128 B Aurora | 16,700 → 17,528 | 37,093 → 36,540 | 50,141 → 44,324 | 62,06 → 59,99 |
| 64 KiB base | 40,421 → 43,275 | 84,086 → 84,865 | 97,112 → 89,950 | 67,77 → 67,66 |

Conviene vigilar la escritura con líneas largas. El p95 por proceso de
las veinte pulsaciones previas al recorrido (muestras 2 a 21 contando
desde cero) pasó de 4,410–6,610 a 6,670–8,808 ms en la repetición.
Los intervalos sí se solaparon en la primera serie de Weston
(5,189–13,097 frente a 4,378–8,333 ms) y en Xvfb (4,607–7,521 frente
a 5,917–7,626 ms). Estos ensayos no permiten atribuir una regresión
estable a los cambios de grupos.

Las mediciones describen dos versiones de Qt en escritorios virtuales
de Linux. Quedan pendientes la comparación con egui y VS Code en los
destinos exigidos y la medición del árbol de procesos para el presupuesto
de G.
