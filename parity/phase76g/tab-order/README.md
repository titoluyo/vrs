# 7.6G · Apertura junto a la pestaña activa

En `40e3b29`, después de abrir A, B y D como permanentes, volver a A
y abrir E con un clic, VRS añadía E al final. Al sustituir una vista
previa desde otra pestaña, VRS reutilizaba el hueco de la vista anterior.
Esto cambiaba el destino del siguiente clic por posición.

El [grupo de Rust](../../../crates/workspace/src/group.rs) inserta la
nueva vista a la derecha de la activa del grupo de destino y después retira
la vista previa si corresponde. Si la vista sustituida estaba activa, la
nueva queda en el mismo hueco. Enfocar o fijar una vista existente conserva
su posición. El orden de Ctrl+Tab sigue siendo el de activación del grupo.

## Comprobación

La [sonda](../../tab_order.py) registra 16 pasos con título, foco y
captura. En cinco pasos copia la primera línea para comprobar el destino.
Verifica las huellas de todos los archivos antes de aceptar la sesión.
Las [trazas y huellas](sessions.json) incluyen tres repeticiones de
VS Code 1.151.1 por perfil, Qt y egui antes y después. La etiqueta de
la ventana conserva el nombre de cada producto.

| Acción en el explorador salvo indicación | Qt anterior | VS Code y Qt corregido |
|---|---|---|
| A, B y D con doble clic | A B D | A B D |
| A y E con clic simple | A B D E | A E B D |
| B y F con clic simple | A B D F | A B F D |
| A y G con clic simple | A B D G | A G B D |
| Pulsar la tercera pestaña | D | B |
| Ctrl+Tab | G | G |
| Fijar la segunda por doble clic | B | G |
| Seleccionar B y abrir E con doble clic | A B D E | A G B E D |
| Pulsar la quinta posición | Sigue E | D |

Al fallar el clic anterior, los pasos posteriores se ejecutan sobre estados
distintos. En los seis controles, Qt y egui corregidos se copiaron en orden
`b`, `g`, `g`, `e` y `d`. Con el egui anterior, el primer ensayo en
Xvfb ya había perdido A al abrir B bajo carga. Se registra como
`first_egui_x11`. Al repetir se mantuvieron las tres pestañas iniciales
y se reprodujo la misma diferencia que en Qt y egui en Wayland.
Queda por aislar el fallo intermitente del doble clic en egui.

Las dos [pruebas de Rust](../../../crates/workspace/tests/workspace.rs)
fallaron en el control y pasaron con el cambio. Cubren sustitución a
ambos lados, referencias caducadas, apertura lateral y documentos sin
ruta. La [prueba de Qt](../../../qt/tests.cpp) conserva la referencia
accesible y el botón de cierre de una pestaña desplazada por Ctrl+N.
Verifica el identificador al activarla y que solo se retire esa pestaña.

## Diferencias de imagen

Porcentaje de píxeles RGB distintos en la barra de 628 × 32 desde
(352, 35), frente al primer control de cada perfil. Los CSV de
[Xvfb](x11.csv) y [Sway anidado](wayland.csv) incluyen la mayor diferencia
entre pares de controles por paso. Los valores de la tabla coinciden
en los dos perfiles, con redondeo a dos decimales.

| Paso | Qt anterior | Qt corregido |
|---|---:|---:|
| Insertar E | 32,87 % | 9,94 % |
| Sustituir por F | 32,52 % | 10,33 % |
| Sustituir por G | 33,20 % | 10,19 % |
| Ctrl+Tab | 44,48 % | 21,57 % |
| Abrir E otra vez y pulsar la cuarta pestaña, cada captura | 12,20 % | 12,60 % |
| Quinta posición | 34,67 % | 12,89 % |
| Mediana de los 16 pasos | 12,20 % | 10,26 % |

Comparar la inserción de E en Xvfb ([Code](x11-code.png), [anterior](x11-old.png),
[Qt](x11-qt.png)) y Sway ([Code](wayland-code.png), [anterior](wayland-old.png),
[Qt](wayland-qt.png)). Persisten diferencias de texto, botones y fondo bajo
el puntero, en particular al regresar con Ctrl+Tab. En `new` y `fourth`
la barra corregida tiene una pestaña más que el control anterior y sube
0,40 puntos, por encima de la variación de las referencias. La coincidencia
del destino no acredita la paridad visual.

## Pruebas locales y límites

Los 46 pasos generales de Qt pasaron frente a las tres referencias por
perfil. En Xvfb y Sway anidado, los CSV de ventana y las 324 observaciones
por región de cada perfil coincidieron byte por byte con los de
[40e3b29](../tab-focus/runs.json). Las huellas figuran en `sessions.json`.

Pasaron 246 pruebas Rust del workspace con rust-analyzer, una del laboratorio,
347 de Python y 16 de CTest, formato, Clippy, arquitectura y actionlint.
Se repitieron arrastre, ciclo de vida, navegación y edición en Xvfb y
Weston anidado, y en Wine con FreeType tras compilar con MinGW y CXX e
inspeccionar la instalación. El chequeo para MSVC y ambos Mac cubrió
Rust sin el puente. Se observaron avisos de vigilancia de rust-analyzer,
compatibilidad futura de `block 0.1.6` y servicios winebth y winemenubuilder.
Siguen pendientes los cinco escritorios físicos y las ejecuciones nativas
de esta revisión en Windows 11 y ambos Mac. Se reservó Actions para
comprobaciones agrupadas.

## Reproducción

Usar el [entorno de Linux](../../README.md) y los binarios de ambas
versiones en release. Ejecutar en Bash con `perfil=()` para X11 y luego
con `perfil=(--wayland)` para Sway, cada vez con un directorio nuevo.
Añadir `--container` a Code solo si se necesita en un contenedor aislado.

```bash
perfil=()
out=$(mktemp -d)
probar_orden() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --tab-order "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_orden code "$CODE" "$out/ref$n" || break
done
probar_orden qt "$QT_ANTERIOR" "$out/old"
probar_orden vrs "$EGUI_ANTERIOR" "$out/egui"
probar_orden qt target/qt/vrs-qt "$out/qt"
probar_orden vrs target/release/vrs-desktop "$out/rescue"
python3 parity/quick_regions.py --tab-order "$out/old" "$out/qt" "$out"/ref{1,2,3}
```

Los dos controles anteriores deben fallar en `third` después de escribir
la traza. En [Omarchy](../../../packaging/arch/README.md#abrir-junto-a-la-pestaña-activa)
se puede repetir la secuencia desde el paquete extraído.
