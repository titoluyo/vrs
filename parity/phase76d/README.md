# 7.6D · Ventana y navegación

**Estado parcial en Linux x64, X11, 96 ppp.** Se compararon 30 pasos
del ejecutable Qt 6.8.2 con las tres referencias de VS Code 1.151.1.
El [metadato](x11/meta.json) identifica el binario por SHA-256 y la
revisión base de C sobre la que se construyó D. Se conservan los
[proyectos iniciales y trazas](x11), [diferencias RGB](diff),
[porcentajes por paso](results.csv) y [212 medidas por región](regions.csv).

| Caso | Pasos | Resultado observado | Diferencia de píxeles |
|---|---:|---|---:|
| [P01](x11/P01/trace.json) | 9 | Abrir proyecto y A, ocultar y recuperar explorador y panel, redimensionar y restaurar | 8,67–21,34 % |
| [P02](x11/P02/trace.json) | 6 | C sustituye a B y se fija por doble clic en la pestaña. Editar A conserva C y marca A | 5,93–11,19 % |
| [P03](x11/P03/trace.json) | 8 | Orden A, B, C. Desde B el selector señala A. Soltar activa A y Escape conserva A | 8,84–11,99 % |
| [P05](x11/P05/trace.json) | 7 | Dos vistas, salto a 150, edición y deshacer compartidos, cierre y guardado | 10,46–14,71 % |

El verificador compara título normalizado, indicador de cambios, foco de
la ventana, entradas y archivos. Los cuatro casos no ejercitan el
portapapeles. Coincidieron los estados con las tres referencias. Se mantuvo
el clic inicial del explorador y el doble clic de P02 en x=403. La única
adaptación de entradas fue dividir Ctrl+G y el número en P05 para dar
foco al diálogo nativo en Xvfb. El CSV conserva la diferencia.
El SHA-256 final de a.txt en P05 fue
`c8de9083115cc51a0a1e7c87a9620d907515140743d82dabae463533e6478119`.

[La prueba de Qt](../../qt/navigation_test.cpp) comprueba también el
orden de pestañas y el candidato durante la pulsación, el foco perdido,
el cierre y los dos ejes de desplazamiento al volver. Las [pruebas de
Rust](../../crates/qt-bridge/src/tests.rs) cubren orden de recientes
por grupo, recorrido inverso, Escape, edición, descartes cancelados y
eventos de un árbol anterior.

## Geometría y color

[Referencia de A](../linux/ref1/P01/A.png) · [Qt](x11/P01/A.png) ·
[Diferencia](diff/P01/A.png) · [Selector](x11/P03/held.png) ·
[Pestaña editada](x11/P02/edited.png)

En las capturas de 1280 × 800 el título ocupa 35 px y la barra de estado
32 px. En ambas aplicaciones el área del grupo va de x=352 a 980
(extremo derecho excluido), y llega a x=52 al ocultar el explorador.
Se recuperan 300 px. El panel empieza en y=510 y ocupa 258 px, además
de un separador de 4 px. Al reducir a 820 × 600 y restaurar a 1280 × 800
el inicio del editor se mantiene en x=304. Persisten diferencias de bordes
de un píxel. Coincidieron los fondos de editor #1f1f1f, barra lateral
#181818, pestañas #2b2b2b y fila seleccionada #37373d.

En P01/A, DejaVu Sans Mono a 14 px, las filas ordinarias tienen un paso
de 19 px. El texto de la segunda fila ocupa de x=424 a 497 y de y=113 a
122, inclusive, en ambas capturas. Se midió la tinta con los tres canales
por encima de 90 entre x=420 y 549. La última fila visible comienza en
y=759 en ambas. La base de la tinta sirve de aproximación a la línea
base. Difieren el rasterizado, los glifos de respaldo y el cursor.

Sin máscaras ni realineación, P01/A difiere en un 2,55 % del explorador,
5,24 % del cuerpo del editor, 8,56 % de las pestañas y 31,92 % de la barra
secundaria. En P03 el rectángulo adicional del selector se superpone al
título y al editor. No sumar las regiones. Los 30 porcentajes globales
superan el ruido máximo de sus respectivas referencias.

**Diferencias abiertas.** VRS mantiene identidad propia, decoración de
ventana nativa y un menú reducido. Faltan el minimapa, las vistas de
esquema e historial, servicios de actividad, contenido del panel y la
integración de chat. No se conectaron servicios externos. El foco interno,
la accesibilidad y las secuencias de entrada de P04 y P06 requieren la
siguiente etapa. Las pruebas de ciclo de vida, edición y navegación
pasaron en offscreen, xcb con Xvfb y Wayland sin DISPLAY con Weston
anidado. Las capturas publicadas solo corresponden a X11. Quedan las
sesiones de Wayland real, macOS Intel, Apple Silicon y Windows 11.

## Reproducción

En la revisión `f61ed5b`, desde la raíz con el [SDK](../../qt/README.md) y los
[requisitos de X11](../README.md), usar destinos nuevos.

```sh
python3 parity/x11.py qt target/qt/vrs-qt target/ventana --cases P01 P02 P03 P05
for n in 1 2 3; do
  python3 parity/check_state.py target/ventana parity/linux/ref$n --qt-workbench
done
for c in P01 P02 P03 P05; do
  python3 parity/compare.py target/diff-$c target/ventana parity/linux/ref1 parity/linux/ref2 parity/linux/ref3 --case "$c"
done
python3 parity/regions.py target/regions.csv target/ventana parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
```

Para comprobar la evidencia guardada, sustituir `target/ventana` por
`parity/phase76d/x11` después del primer comando.
