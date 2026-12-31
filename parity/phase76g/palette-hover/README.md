# P04 · Consultar un atajo sin mover el puntero

**Estado parcial.** En Linux, al filtrar la paleta bajo el ratón, faltaba
el engranaje de la fila bajo el puntero. El clic en su ubicación ejecutaba
el comando. Este fallo afecta a un control que debe permitir consultar
una acción sin ejecutarla.

La [sonda](../../palette_shortcut.py) abre `alpha.txt` con el contenido
`inicio`. Deja el puntero en (921, 146) antes de pulsar F1 y pega
`Toggle Primary Side Bar Visibility`. La primera fila queda seleccionada
y la quinta está debajo del puntero. Sin moverlo se pulsa el botón
izquierdo. Se copia la asignación, se pulsa Ctrl+W y se comprueba el
texto original con Ctrl+A y Ctrl+C. La sonda revisa también el foco, el
título y los hashes de los archivos.

| Ejecución | Paleta | Resultado |
|---|---|---|
| [VS Code 1.151.1](reference.json) | [Engranaje visible](reference.png) | `workbench.action.focusSideBar`, `ctrl+0`, `inicio` |
| [Qt anterior](before.json) | [Falta el botón](before.png) | Se copia `alpha.txt` y no se obtiene la asignación |
| [Qt corregido](qt.json) | [Engranaje visible](qt.png) | [Atajos](keys.png) con el ID, combinación y retorno esperados |

Se usaron Xvfb y Sway anidado sin XWayland. En cada perfil se registró
un fallo con el ejecutable anterior, tres recorridos válidos de referencia
y tres del candidato. Los JSON de cada versión coinciden entre perfiles.
En un intento adicional con VS Code en Xvfb y otras pruebas concurrentes
la captura tras 1,4 s todavía mostraba la paleta y Ctrl+C devolvió otra
asignación. Se amplió la espera a 3 s para Code y se repitieron los tres
controles de Xvfb. Las respuestas conservan la diferencia de contexto
`when` y formato JSON entre Qt y la referencia.

## Cambios y cobertura

El [delegado de filas](../../../qt/picker_rows.cpp) consulta la posición
del puntero al abrir la lista y al cambiar los resultados. La ventana
puede haber recibido la entrada del ratón aunque el área de la lista
todavía no la haya recibido. El resaltado de los comandos y de los
archivos sigue al mismo índice persistente que la acción visible.
La [prueba de entrada](../../../qt/input_test.cpp) comprueba el nombre
accesible, la independencia de la selección de teclado y la cancelación
de una pulsación pendiente cuando cambian las filas.

Las [teclas de la paleta](../../../qt/keybindings.cpp) mantienen el fondo
de la fila seleccionada o bajo el puntero. Se ajustaron la alineación
del título y la línea entre secciones. Un ensayo con el filtro a 13 px
aumentó en 0,20 puntos la diferencia de la franja superior al filtrar.
Se conservó la tipografía previa.

## Repetición

Con el [entorno de Linux](../../README.md) y los
[requisitos de Sway](../sway/README.md#repetición), ejecutar desde la raíz.
Añadir `--container` solo para Code dentro del contenedor aislado que lo
requiera. Para comprobar la primera fila con movimiento usar `--palette`.
Para la apertura lateral de archivos usar `--side`.

```bash
set -eu
out=$(mktemp -d)
for profile in x11 wayland; do
  flags=()
  if [[ $profile == wayland ]]; then flags+=(--wayland); fi
  for n in 1 2 3; do
    for app in code qt; do
      binary="$CODE"
      if [[ $app == qt ]]; then binary=target/qt/vrs-qt; fi
      VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --palette-hover "$app" "$binary" \
        "$out/$profile-$app-$n" "${flags[@]}"
    done
  done
done
```

## Mediciones con los 46 pasos

Se comparó el [recorrido P04](../primary/README.md) de la ventana de
1280 × 800, con el puntero en el título de la quinta fila. En la prueba
de clic anterior el puntero se sitúa sobre el engranaje de esa fila.
La [comparación RGB](../../compare.py) usa la primera de tres referencias
por protocolo y la variación máxima entre pares de controles.

| [Área](regions.csv) | Antes | Después | Variación X11 | Variación Wayland |
|---|---:|---:|---:|---:|
| Ctrl+P, 602 × 71 | 5,45131 % | 5,45131 % | 0 % | 0 % |
| F1, 602 × 363 | 24,10102 % | 18,83346 % | 0 % | 0 % |
| F1 con filtro, 602 × 159 | 28,17756 % | 14,63883 % | 0,03343 % | 0,55267 % |

En cada perfil mejoraron seis de las 324 mediciones por región
([Xvfb](x11-regions.csv), [Sway](wayland-regions.csv)). Las demás se
mantuvieron respecto al ejecutable de [531e080](../command-reader/README.md).
En la ventana completa con la paleta filtrada se pasó de 13,18174 % a
11,91621 % en [X11](x11-results.csv) y de 13,24258 % a 11,97705 % en
[Wayland](wayland-results.csv). Persisten diferencias de tipografía, catálogo,
teclas y espaciado. Los 46 pasos superaron las comprobaciones de estado
en ambos perfiles. Quedan pendientes las pruebas de escritorio físico y
la comparación con los perfiles nativos de macOS y Windows 11.

Se repitieron la consulta de la primera fila con movimiento y la apertura
lateral en ambos perfiles. Se verificó también el [recorrido con Orca](../command-reader/README.md)
en Sway virtual, con las tres frases sintetizadas y la selección conservada.
Pasaron 235 pruebas del workspace con rust-analyzer, una del laboratorio,
311 de Python y 16 de CTest. Se verificaron formato, Clippy, arquitectura y
actionlint. Los chequeos cruzados de Rust para ambos Mac y MSVC excluyeron
el puente. Persiste el aviso de compatibilidad futura de `block 0.1.6`.
Las pruebas de búsqueda, edición, ventana, entrada y navegación pasaron en
Xvfb y Weston anidado y, con Qt y el puente compilados con MinGW x64, en
Wine. Wine emitió avisos de winebth y winemenubuilder.

| Binario Linux | SHA-256 |
|---|---|
| VS Code 1.151.1 | `1211cf04b2b83bd76856e971817272d6a2da79458b8eb6702261762e656b2bae` |
| Qt anterior | `6c892e28c7a2d2a0791f4948753ebebc1272fe38ffe1502a061c6df3e116753b` |
| Qt con la corrección | `904c874cf78c43b5030f5d81e515397d30d12f1ea274d3e997e643a6e766aef4` |

## Comprobación adicional de escala

Con el mismo ejecutable Qt de `ca45c44`, se mantuvo la ventana de 1280 ×
800 y se repitió el recorrido con el puntero quieto en cada perfil a tres
escalas forzadas. Para reproducirlo en una copia de la sonda, fijar
`QT_SCALE_FACTOR` en el entorno del proceso Qt y sustituir (921, 146)
en `palette_shortcut.py` por las coordenadas de la tabla. Se conserva el
centro horizontal de la ventana y se escalan el desplazamiento de 281
respecto al centro y la distancia de 146 al borde superior.

| Factor de Qt | Puntero (x, y) | Xvfb | Sway anidado |
|---:|---|---|---|
| 1,25 | (991, 182) | Ctrl+0, inicio | Ctrl+0, inicio |
| 1,50 | (1062, 219) | Ctrl+0, inicio | Ctrl+0, inicio |
| 2 | (1202, 292) | Ctrl+0, inicio | Ctrl+0, inicio |

Los seis informes coinciden byte a byte con [el del 100 %](qt.json).
El escalado forzado solo comprueba la correspondencia entre el puntero
y la fila del cliente Qt. Queda pendiente mover la ventana entre monitores
reales con escalas diferentes.

## Comparación de las dos interfaces de VRS

Se repitió el mismo [ensayo de seis casos](../sway/README.md#repetición)
con egui en la revisión `ca45c44` y las tres referencias de Linux por
protocolo. En X11 se usa `parity/x11.py` con los mismos argumentos. El
control de estado de egui conserva los ajustes históricos de P02 (doble
clic en x=382), P04 (consulta `explorador`) y P06 (Escape). Qt usó los
gestos de referencia, incluida la consulta en inglés. Ambos superaron
las comprobaciones de estado de sus perfiles.

Mediana del porcentaje de píxeles RGB distintos en la ventana completa
frente al primer control, sin realineación ni máscaras.

| Caso | egui X11 | Qt X11 | egui Wayland | Qt Wayland |
|---|---:|---:|---:|---:|
| P01 · Ventana | 32,391 | 10,616 | 31,718 | 12,010 |
| P02 · Vista previa | 30,110 | 8,476 | 28,866 | 10,817 |
| P03 · Recientes | 31,340 | 9,740 | 29,723 | 11,044 |
| P04 · Comandos | 34,654 | 11,267 | 33,554 | 12,352 |
| P05 · Grupos | 35,280 | 12,648 | 32,959 | 12,709 |
| P06 · Entrada | 33,121 | 11,504 | 33,175 | 11,577 |
| 46 capturas | 32,415 | 10,636 | 32,443 | 11,564 |

Qt está más cerca de la referencia en los 46 pasos de cada perfil. Todas
las diferencias de Qt superan la variación máxima entre los tres controles
del paso correspondiente. Ningún caso se da por aprobado por esta medida.
El SHA-256 del ejecutable de egui fue
`44ab4f41a78fe9838d9f5afc661955b70e946431a80ccf79a977432b51dd4d28`.
