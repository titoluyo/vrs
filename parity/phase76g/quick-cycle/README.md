# 7.6G · Recorrer archivos recientes con Ctrl+P

La [versión 0a5a41c](before.json) recortaba la búsqueda a cien archivos
antes de ordenar los recientes. En el proyecto de 141 archivos, al
confirmar la consulta vacía con Intro abría `a.txt` en lugar de
`zz-ash.txt`. Repetir Ctrl+P tampoco cambiaba la selección.

Con [Qt](qt.json) los nueve pasos coinciden con las tres repeticiones de
[VS Code 1.151.1](reference.json) en cada perfil. Se comprobaron la fila
resaltada, el nombre del archivo activo, el foco de la ventana, el texto
copiado y las huellas de los archivos. Las trazas de cada versión fueron
iguales entre Xvfb y Sway anidado. Los nueve pasos están encadenados.

Cada fila empieza con Ctrl+P y la liberación de ambas teclas. Para recorrer,
mantener Control de nuevo y pulsar P el número de veces indicado. Al soltar
Control se abre el resultado salvo que se haya cancelado con Escape.

| Consulta | Acción | Fila antes de soltar o confirmar | Texto final |
|---|---|---|---|
| `zz-oak` | Intro | 1 | oak |
| `zz-pine` | Intro | 1 | pine |
| `zz-ash` | Intro | 1 | ash |
| Vacía | Intro | 1 | ash |
| Vacía | P una vez | 2 | pine |
| Vacía | P dos veces | 3 | oak |
| Vacía | P dos veces y Escape | 3 | oak |
| `zz-` | P una vez | 2 | oak |
| Vacía | P tres veces | 1 | oak |

## Orden e identidad

El [historial de la ventana](../../../crates/workspace/src/recent.rs) conserva
hasta cien rutas distintas, incluidas las de pestañas cerradas. Es local
a la sesión. Los grupos mantienen su propio orden para Ctrl+Tab. Si hay
historial, consultar los recientes evita iniciar un recorrido de disco.
Sin historial, esta revisión aún mostraba el listado del proyecto. Con texto en el
filtro se aplica la búsqueda habitual por nombre y ruta.

El índice estable del [servicio](../../../crates/services/src/files.rs)
identifica cada resultado mientras llegan lotes de la misma consulta.
En [Qt](../../../qt/file_rows.cpp), si dos rutas tienen la misma etiqueta
visible, la selección sigue la ruta elegida. Si deja de estar entre los
cien primeros resultados, se requiere una nueva selección. La generación
del puente sigue invalidando activaciones de una lista anterior.
La [prueba de navegación](../../../qt/navigation_test.cpp) simula las
colisiones y comprueba la cancelación al editar la consulta.

## Diferencias visuales y límites

| X11 | Control | Antes | Ahora |
|---|---|---|---|
| Consulta vacía | [Code](reference-query3.png) | [Qt](before-query3.png) | [Qt](qt-query3.png) |
| Tercera fila | [Code](reference-held5.png) | [Qt](before-held5.png) | [Qt](qt-held5.png) |

Al recorrer dos filas, la diferencia en el rectángulo de 602 × 115 píxeles
en (340, 6) bajó de 44,30 % a 8,55 % tanto en [X11](x11.csv) como en
[Wayland](wayland.csv). La variación máxima entre referencias fue 0,026 %.
La [sonda](../../quick_cycle.py) lee el color de selección en x=611 e
y=58, 80 y 102. Solo se aplica al perfil oscuro de Linux de 1280 × 800.
P04 sigue parcial. Difieren el texto de ayuda, el rótulo de recientes,
los botones de fila y la tipografía. La [entrega siguiente](../history-action/README.md)
permite quitar entradas individuales y conserva la lista vacía.

Los 46 pasos ordinarios pasaron las comprobaciones de estado con cada
uno de los tres controles de cada perfil. Los informes de diferencias
coinciden byte a byte con los de la entrega de la paleta en
[X11](../palette/x11-flows.csv) y [Wayland](../palette/wayland-flows.csv).

La [prueba de apertura lateral con Orca](../quick-reader/CONTROLES.md)
repitió el [mismo informe](../quick-reader/button.json) en Xvfb y Weston
anidado, incluidos los cinco anuncios. Las pruebas de entrada y navegación
de Qt pasaron también bajo Wine con los binarios Windows GNU x64. Faltan
teclados físicos en los cinco destinos y validación nativa en macOS y
Windows 11 con MSVC.

## Reproducción

Usar el [entorno de paridad](../../README.md), el editor de referencia en
`CODE` y el ejecutable anterior en `BEFORE` con nombre `vrs-qt`. El
validador detecta la divergencia de la versión anterior tras guardar las
capturas y la traza. En un contenedor aislado se puede añadir
`--container` únicamente a la ejecución de Code.

```bash
export VRS_PRIVATE_XVFB=1
probar_recientes() {
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --cycle "$@"
}
for perfil in x11 wayland; do
    salida="target/recientes-$perfil"
    opciones=()
    if [ "$perfil" = wayland ]; then opciones+=(--wayland); fi
    for n in 1 2 3; do
        probar_recientes code "$CODE" "$salida/ref$n" "${opciones[@]}"
    done
    probar_recientes qt "$BEFORE" "$salida/antes" "${opciones[@]}"
    probar_recientes qt target/qt/vrs-qt "$salida/qt" "${opciones[@]}"
    python3 parity/quick_regions.py --cycle "$salida/antes" "$salida/qt" "$salida"/ref{1,2,3}
done
```
