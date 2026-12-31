# 7.6G · Quitar archivos recientes de Ctrl+P

En [4f0a371](before.json) pulsar el extremo derecho de la segunda fila
abría el archivo en otro grupo. En [Qt](qt.json) y en las tres repeticiones
de [VS Code 1.151.1](reference.json) de cada perfil, el clic quita la
ruta del historial y mantiene abierto el selector. Las trazas de cada
versión coincidieron entre Xvfb y Sway anidado.

| Estado en X11 | VS Code | 4f0a371 | Qt |
|---|---|---|---|
| Tres rutas, cambios en la primera | [Control](reference-initial.png) | [Antes](before-initial.png) | [Ahora](qt-initial.png) |
| Tras pulsar en (921, 80) | [Control](reference-inactive.png) | [Antes](before-inactive.png) | [Ahora](qt-inactive.png) |

## Qué se comprobó

La [sonda](../../quick_forget.py) encadena 18 pasos. Abre un proyecto
sin historial y busca por nombre tres archivos. Escribe una x en
`zz-ash.txt` y quita, en orden, la segunda fila, la seleccionada y la
última. Entre clics cierra el selector y lo vuelve a abrir.

- Quitar otra ruta conserva la selección por identidad. Quitar la
  seleccionada deja la lista sin selección hasta otro gesto.
- Tras vaciar el historial, la consulta vacía permanece abierta sin
  resultados. Buscar `pine` permite volver a abrirlo y recuperar una ruta.
- El título conserva el indicador de cambios hasta cambiar de archivo.
  El texto copiado es `xash` y después `pine`. Se comprueban el foco de
  la ventana y las huellas del proyecto en disco.
- [Rust](../../../crates/qt-bridge/src/tests.rs) comprueba además las
  vistas, el orden de Ctrl+Tab, la selección y el rechazo de acciones
  caducadas. [Qt](../../../qt/navigation_test.cpp) prueba la acción
  accesible, la cancelación de una pulsación y la liberación de Control.

La lista vive en memoria y se limita a cien rutas por ventana. La ×
aparece con la consulta vacía. Falta distinguir recientes en resultados
filtrados y conservar el historial entre sesiones.

## Medición y límites

En el perfil oscuro de 1280 × 800, se muestrea el fondo en (611, 8)
y las filas en x=611 desde y=58 con paso de 22 píxeles. La comparación
usa un rectángulo desde (340, 6) de 602 píxeles de ancho y 49 de alto
más 22 por fila esperada. En [X11](x11.csv) y [Wayland](wayland.csv)
la diferencia tras el primer clic bajó de 99,95 % a 9,68 %. La cifra
anterior incluye el cierre del selector. Con tres filas antes del clic,
la diferencia aumentó alrededor de 0,06 puntos en ambos perfiles.
Aún difieren la ayuda, los iconos, la marca de cambios y las fuentes.

En tres intentos preliminares de Wayland el título de Code correspondía
al archivo anterior y otro intento agotó el tiempo de carga. La sonda
espera hasta ocho segundos por el título tras abrir cada archivo inicial.
Los informes usan tres controles completos por perfil. La mayor diferencia
entre controles en las regiones medidas fue inferior al 0,09 %.

## Regresión

Los 46 pasos habituales superaron las comprobaciones de estado contra los
tres controles de cada perfil. En [X11](x11-flows.csv) solo cambió
`P04/query-open` frente al [informe anterior](../palette/x11-flows.csv),
de 12,27656 % a 12,27764 % con una variación entre controles de 2,90645 %.
En [Wayland](../palette/wayland-flows.csv) el informe fue idéntico.
Los [nueve pasos de Ctrl+P](../quick-cycle/qt.json) conservaron su traza.

Tras un intento con tiempo de espera agotado en AT-SPI, la prueba de
[apertura lateral con Orca](../quick-reader/button.json) reprodujo los
cinco anuncios y la acción en Xvfb y Weston anidado. Esa prueba cubre el
botón lateral. La [prueba posterior de la ×](../history-reader/README.md)
comprueba la retirada con AT-SPI. Falta escuchar la acción en equipos reales.

Pasaron 197 pruebas del workspace Rust, 209 de Python y 16 de Qt en
Linux. Se comprobó Rust sin el puente para ambos destinos de macOS y
Windows MSVC. La compilación cruzada de Qt con MinGW x64 pasó entrada
y navegación bajo Wine, con avisos de inicio de Wine. Faltan ejecuciones
nativas de macOS y Windows 11. P04 sigue parcial.

## Reproducción

Con el [entorno de paridad](../../README.md), indicar en `CODE` el
ejecutable de referencia y en `BEFORE` el de 4f0a371. Ejecutar desde
la raíz en directorios de salida nuevos. La versión anterior guarda su
traza antes de fallar la validación. Revisar que el fallo corresponda
al comportamiento anterior. Solo en contenedor aislado se puede añadir
`--container` a la ejecución de Code.

```bash
export VRS_PRIVATE_XVFB=1
probar_historial() {
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --forget "$@"
}
for perfil in x11 wayland; do
    salida="target/quitar-$perfil"
    opciones=()
    if [ "$perfil" = wayland ]; then opciones+=(--wayland); fi
    for n in 1 2 3; do
        probar_historial code "$CODE" "$salida/ref$n" "${opciones[@]}"
    done
    probar_historial qt "$BEFORE" "$salida/antes" "${opciones[@]}"
    probar_historial qt target/qt/vrs-qt "$salida/qt" "${opciones[@]}"
    python3 parity/quick_regions.py --forget "$salida/antes" "$salida/qt" "$salida"/ref{1,2,3}
done
```
