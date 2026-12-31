# 7.6G · Desplazamiento y grupos en P05

Al dividir el editor y saltar a la línea 150, Qt desplazaba el segundo
grupo tres píxeles de más hacia abajo. En la captura de 1280 × 800, los
píxeles claros de «texto» en esa línea ocupaban las filas 436 a 445.
En la [referencia](../../linux/ref1/P05/jump.png) y en el nuevo editor
ocupan las filas 433 a 442. Se midió el canal rojo mayor que 110 en
x = 765…820, y = 430…447. El borde izquierdo de esa muestra aún difiere
en un píxel. Esta comprobación local complementa la comparación de las
imágenes completas sin desplazar ni ocultar regiones.

[VerticalGrid](../../../qt/vertical_grid.h) convierte la posición de la
barra a fila y recorte superior. Se conserva esa posición por pestaña y
al cancelar Ctrl+G. La rueda avanza por líneas y la barra admite píxeles.
Si la altura supera el rango de enteros de Qt, la barra usa filas enteras.
En un archivo que no cabe en la vista se puede subir la última línea hasta
el borde superior. Un clic debajo del texto lleva al fin del documento.
En un primer ensayo la barra aparecía incluso en las dos líneas de
`b.txt`. Ahora permanece oculta cuando todo el texto cabe.

El divisor conserva el área de arrastre de Qt con un ancho visual cero.
Los márgenes exteriores y el ancho de la columna de números mantienen el
inicio del texto en el primer grupo y corrigen el segundo. Se ajustaron
también las medidas de las pestañas, sus etiquetas y el icono de texto.

## Comparación con VS Code 1.151.1

Porcentaje de píxeles distintos respecto a la primera referencia de cada
perfil. El [control](../status/README.md) se reprodujo en la base
`2a3743e`. Los metadatos de [X11](x11/meta.json) y [Wayland](wayland/meta.json)
indican esa base y el SHA-256 del ejecutable con los cambios del ensayo.

| Región y acción | Xvfb antes → ahora | Sway anidado antes → ahora |
|---|---:|---:|
| Editor al dividir | 11,524 → 9,719 | 12,724 → 10,960 |
| Editor al saltar | [13,690 → 10,215](x11/jump.png) | [14,856 → 11,456](wayland/jump.png) |
| Editor tras escribir desde el otro grupo | 13,481 → 10,142 | 13,481 → 10,142 |
| Editor tras deshacer | 11,395 → 9,571 | 11,395 → 9,571 |
| Mediana de pestañas | [7,080 → 6,770](x11/regions.csv) | [7,070 → 6,778](wayland/regions.csv) |
| Mediana de la ventana | [10,769 → 10,745](x11/results.csv) | [11,715 → 11,687](wayland/results.csv) |

La región de pestañas mejoró en los 46 pasos por perfil. En la ventana
completa mejoraron 42 en X11 y 41 en Wayland. El mayor aumento fue en
P01 al arrancar, 0,00263 y 0,01231 puntos porcentuales, respectivamente.
En P05 la variación máxima entre las tres referencias al saltar fue
0,334 % en [X11](x11/diff-jump.png) y 0,329 % en [Wayland](wayland/diff-jump.png).
Persisten diferencias en la rasterización de texto, la barra y el minimapa
previsto para la fase 9. Los seis casos siguen parciales.

La [medición con rueda sobre texto Unicode](RUEDA.md) compara los dos
ejecutables instalados y comprueba los destinos y el regreso al origen.
El [ensayo con la barra](track/README.md) contrasta el salto directo,
el arrastre hacia arriba y abajo y el regreso a la primera línea.

## Pruebas y reproducción

Las señales de los 46 pasos coincidieron con las tres referencias de cada
sesión. Se conservan las trazas de [X11](x11/trace.json) y
[Wayland](wayland/trace.json) para P05. En Xvfb también coincidieron las
[18 observaciones de Ctrl+G](states.json) con las [tres referencias](../jump/README.md).
El foco de ventana y los hashes de archivos se verifican en los recorridos.
Las pruebas Qt comprueban el cursor, la selección, el recorte al volver a
una pestaña y el límite entre filas que usa el lector de pantalla.

Pasaron 170 pruebas Rust incluidas las de integración, 138 Python y 15 de
CTest con Qt 6.8.2. Se repitieron diez pruebas Qt por sesión y la geometría
a cuatro escalas en [Xvfb](x11/scale.json) y [Weston anidado](wayland/scale.json).
La compilación cruzada MinGW incluyó Qt y CXX. En [Wine](wine.json) se
ejecutaron 29 pruebas del puente, 14 de Qt y tres recuperaciones. Rust se
comprobó para Windows MSVC y ambos macOS sin el puente. Continúa el aviso
de compatibilidad futura de `block 0.1.6` en macOS. Siguen pendientes
Windows 11 y macOS nativos, sesiones físicas y rendimiento del candidato final.

Desde la raíz, usar el [entorno de paridad](../../README.md) y directorios nuevos.

```bash
set -e
for profile in x11 wayland; do
  out=target/scroll/$profile
  script=x11
  refs=parity/linux
  if [ "$profile" = wayland ]; then
    script=sway_flow
    refs=parity/phase76g/sway
  fi
  python3 parity/$script.py qt target/qt/vrs-qt "$out"
  for n in 1 2 3; do
    python3 parity/check_state.py "$out" "$refs/ref$n" --qt-input
  done
  python3 parity/regions.py "$out/regions.csv" "$out" "$refs"/ref{1,2,3}
  python3 parity/compare.py "$out/diff" "$out" "$refs"/ref{1,2,3}
done
```
