# P01 · Mostrar y ocultar la barra lateral secundaria

VS Code 1.151.1 reconoce `workbench.action.toggleAuxiliaryBar` con el
título `View: Toggle Secondary Side Bar Visibility`. En Linux se comprobó
con Ctrl+Alt+B y F1. En VRS Qt de `b179e01`, la barra se podía cerrar
con el ratón, pero la combinación no la ocultaba y el comando faltaba
en la paleta.

El [registro de Rust](../../../crates/commands/src/registry.rs) define la
acción y sus contextos. El atajo es Ctrl+Alt+B en Linux y Windows, y
⌘+Opción+B en macOS. Ctrl+B o ⌘+B sigue controlando la barra principal.
Cuando se está componiendo texto, recorriendo pestañas o esperando la
segunda tecla de una secuencia, la combinación no alterna la barra.

El [adaptador Qt](../../../qt/input.cpp) conserva el foco de los controles
que reciben el atajo sin pasar por el refresco del editor. La misma
[operación de presentación](../../../qt/shell.cpp) sirve para el teclado,
la paleta, View → Secondary Side Bar, el tercer botón de distribución y
la X de la barra. En Qt 6.8 o superior se anuncia el cambio de visibilidad.
La interfaz de recuperación egui carece de esa barra y omite el comando.

La [prueba de navegación](../../../qt/navigation_test.cpp) comprueba el foco
en el editor, el árbol, la búsqueda y el panel, las marcas de los botones y
la revisión del documento. La [tabla de atajos](../../../qt/input_test.cpp)
incluye ahora tres coincidencias de `toggle panel` porque el contexto de
la acción nueva contiene `panelFocus`. Se comprobó el orden de los
comandos con y sin precedencia. La paleta busca por nombre o identificador.

## Prueba externa

La [sonda](../../secondary.py) abre `a.txt`, selecciona `001` y copia la
selección al inicio y después de cada una de las cuatro acciones. Primero
oculta y muestra con el teclado, luego repite con F1. Los
[estados y huellas](sessions.json) registran el foco de ventana, el título,
el portapapeles y la muestra del fondo en (1010, 228). En este perfil el
fondo del editor es #1f1f1f y el de la barra es #181818. Se comprueban las
huellas de los tres archivos del proyecto al finalizar.

En Xvfb y en Sway anidado se usó Qt 6.8.2 en Linux x64, renderizado por
software y ventanas de 1280 × 800. Se comparó la región de 300 × 733 desde
(980, 35) contra el primer control de cada perfil, sin alinear ni ocultar
elementos. Las cifras indican el porcentaje de píxeles RGB diferentes.

| Perfil y gesto | Referencia | Qt anterior | Qt actual | Máxima variación entre controles |
|---|---|---:|---:|---:|
| [X11](x11.csv) al ocultar con teclado | [VS Code](x11-code.png) | [95,80 %](x11-old.png) | [7,37 %](x11-qt.png) | 4,99 % |
| [Wayland](wayland.csv) al ocultar con teclado | [VS Code](wayland-code.png) | [95,80 %](wayland-old.png) | [7,37 %](wayland-qt.png) | 0,65 % |
| X11 al ocultar con la paleta | VS Code | 95,59 % | 3,32 % | 0,65 % |
| Wayland al ocultar con la paleta | VS Code | 95,59 % | 3,32 % | 0,65 % |

La mejora corresponde a ocupar la zona liberada con el editor. Cuando la
barra está visible se mantiene la diferencia. El servicio de chat sigue
pendiente. Los avisos de Git en la referencia y la ausencia del minimapa
en Qt también afectan a la medición.

Las tres referencias X11 y las ejecuciones 1, 2 y 4 de Wayland devolvieron
`001` en los cinco pasos, igual que Qt en los dos perfiles. En el
[tercer control Wayland](wayland-ref3.json) quedó el testigo `BASE` al
usar la paleta y la barra no volvió a aparecer. Se registró aparte.
Para la repetición se amplió la espera tras la consulta y la activación
y se esperó hasta tres segundos por la copia, sin repetir el gesto.
Se desconoce la causa del fallo.

Se repitieron los 46 pasos frente a las tres referencias habituales de
cada sistema. Coincidieron las entradas, el documento y su indicador, el
foco de ventana, los archivos y el portapapeles. La mediana de diferencias
de la ventana fue 10,64 % en [X11](x11-results.csv) y 11,56 % en
[Wayland](wayland-results.csv). Solo varió el porcentaje del paso
`P06/chord` frente a [la entrega anterior](../tab-labels/README.md).
Se conservan las mediciones por región de [X11](x11-regions.csv) y
[Wayland](wayland-regions.csv). Los seis casos siguen parciales.

## Reproducción

Preparar el [entorno de Linux](../../README.md) y conservar el ejecutable
anterior en `QT_ANTERIOR` con el nombre `vrs-qt`. Ejecutar una vez por
perfil usando `perfil=(--wayland)` para Sway. Solo en un contenedor aislado
que lo requiera añadir `--container` a las invocaciones de Code.

```bash
perfil=()
out=$(mktemp -d)
probar_barra() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --secondary "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_barra code "$CODE" "$out/ref$n" || break
done
probar_barra qt "$QT_ANTERIOR" "$out/old"
probar_barra qt target/qt/vrs-qt "$out/qt"
python3 parity/quick_regions.py --secondary "$out/old" "$out/qt" "$out"/ref{1,2,3}
```

El control anterior debe fallar en `hide` después de guardar la traza.
Para Orca preparar [Sway sin X11](../orca/sway/README.md#repetición)
y ejecutar en serie en una cuenta de pruebas.

```bash
out=$(mktemp -d)
for n in 1 2 3; do
  VRS_SECONDARY=1 VRS_PANELS=1 VRS_TABS=1 \
    sh parity/orca_wayland.sh target/qt/vrs-qt "$out/$n" || break
done
```

Los [tres registros](orca.json) coinciden en los anuncios de ocultación y
apertura enviados a síntesis, las siete mediciones de distribución por
AT-SPI y la prueba posterior de pestañas. Falta verificar la escucha en
un escritorio físico.

## Validación y límites

Pasaron 230 pruebas del workspace con rust-analyzer, una del laboratorio
Rust, 300 de Python y 16 de CTest, formato, Clippy, arquitectura y actionlint.
La primera ejecución de la prueba de lenguaje de egui agotó 40 segundos
durante la compilación. Se repitió la suite completa con el mismo límite
y pasaron ambas integraciones. Hubo avisos de notify en la primera ejecución.

Se repitieron edición, ventana, entrada y navegación en Xvfb y Weston
anidado. MinGW compiló el puente, se inspeccionó la instalación y pasaron
los cuatro casos en Wine con FreeType y avisos de winebth y winemenubuilder.
Los chequeos cruzados de Rust para MSVC y ambos Mac excluyeron CXX.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.
Queda probar el teclado físico en los cinco destinos, en particular
AltGr con MSVC, Opción en macOS y los atajos del compositor en
[Omarchy](../../../packaging/arch/README.md#alternar-la-barra-secundaria-sin-perder-la-selección).
