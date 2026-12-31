# 7.6G · Cerrar con el botón central

La [fase 3](../../../FASE3.md) ya contemplaba este gesto en egui. En Qt,
`QTabBar` emitía `tabBarClicked` al presionar el botón central. La pestaña
se activaba y seguía abierta al soltar. El [adaptador](../../../qt/tabs.cpp)
comprueba ahora que la vista bajo el puntero conserva la misma identidad.
Si se suelta sobre otra pestaña o se cierra la original por otra vía, se
cancela el gesto. El doble clic central no se interpreta como fijar una
vista previa.

La solicitud llega al mismo flujo de Rust que el botón ×. El
[registro de vistas](../../../crates/workspace/src/lib.rs) retira la vista
sin visitarla primero. El grupo activo y los archivos recientes se conservan
al cerrar una vista en segundo plano. Para cerrar la última vista de un
documento modificado, el registro la enfoca y el coordinador pide confirmación.
Cancelar conserva el texto. Se comprueban el [cierre y los cambios de
grupo](../../../crates/app/tests/documents.rs), los
[eventos de ratón](../../../qt/tests.cpp) y el
[diálogo por el puente](../../../crates/qt-bridge/src/tests.rs).

## Recorrido

Se abrieron con doble clic A, B y C en el proyecto de P02 y P03. Se añadió
`tercero` a C para identificar el contenido copiado. Las [trazas](sessions.json)
registran título, foco de ventana y, desde el primer cierre, la línea que
recibió el portapapeles tras Ctrl+Inicio, Mayús+Fin y Ctrl+C. Se comprobó
que los tres archivos conservaron sus huellas iniciales.

| Acción | Qt anterior de 5ae0d39 | VS Code 1.151.1, egui y Qt corregido |
|---|---|---|
| Presionar el botón central en B | B | C |
| Soltar en B | B | C |
| Ctrl+Tab | C | A |
| Clic central en A | A | C |
| Ctrl+Tab | C | C |

Los ocho pasos comprueban el comportamiento y el foco de la ventana.
La [prueba de Qt](../../../qt/tests.cpp) comprueba además el foco interno
y la identidad del editor. La tabla no acredita paridad visual de P02 o P03.

## Reproducción

Preparar el [entorno de Linux](../../README.md). Conservar el ejecutable
anterior con el nombre `vrs-qt` y pasar su ruta en `QT_ANTERIOR`. Ejecutar
en Bash una vez por perfil, con una carpeta de salida nueva. Para Wayland
usar `perfil=(--wayland)`. Solo en un contenedor aislado que lo necesite
añadir `--container` al final de cada invocación de Code.

```bash
perfil=()
out=$(mktemp -d)
probar_cierre() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/middle_close.py "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_cierre code "$CODE" "$out/ref$n" || break
done
probar_cierre vrs target/release/vrs-desktop "$out/egui"
probar_cierre qt "$QT_ANTERIOR" "$out/before"
probar_cierre qt target/qt/vrs-qt "$out/after"
python3 parity/quick_regions.py --middle "$out/before" "$out/after" "$out"/ref{1,2,3}
```

El control anterior debe fallar en `pressed` después de guardar la traza.
La comparación exige tres controles de Code y la versión corregida con
el mismo proyecto. Usa la región de pestañas de 628 × 32 píxeles desde
(352, 35). Los CSV indican el porcentaje de píxeles RGB distintos respecto
al primer control y la máxima variación entre controles.

## Resultados

[VS Code](code.png) · [Qt antes](before.png) · [Qt después](qt.png)
al soltar el botón en B en Xvfb.

En [X11 virtual](x11.csv) y [Sway anidado](wayland.csv) el último paso
pasó de 31,429 % a 6,006 % de diferencia en la región. El primer control
se comparó con otros dos por perfil. Los tres coincidieron en los estados
observados. Los píxeles variaron, sobre todo al cambiar con Ctrl+Tab en
Sway (18,641 % entre controles). El resultado de ese paso aislado no
permite concluir que las barras se vean iguales.

En las pruebas preliminares el título de Code podía llegar después del
texto, tanto al abrir A como tras Ctrl+Tab. El lanzador ahora espera hasta
cinco segundos en los cambios de documento previstos. También se observó
que egui conservó B en X11 al mantener el botón durante una captura lenta.
Se acortó la pausa de 550 a 100 ms antes de capturar la pulsación. En
otra ejecución con carga, egui solo tenía dos pestañas tras el doble clic
en el explorador de Wayland. Al repetir por separado se abrieron las tres
y pasó la prueba. Las trazas corresponden al recorrido completo con tres
pestañas. Queda por caracterizar el doble clic de egui bajo carga.

Pasaron 226 pruebas Rust del workspace con rust-analyzer, una del laboratorio,
292 de Python, 16 de CTest, formato, Clippy, arquitectura y actionlint.
Se repitieron ventana, entrada, edición y navegación en Xvfb y Weston anidado.
La compilación cruzada MinGW pasó la inspección de instalación y los
cuatro ensayos en Wine con FreeType, con avisos de winebth y winemenubuilder.
Los chequeos de Rust para MSVC y ambos Mac excluyeron el puente CXX.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.
Faltan pruebas en los cinco escritorios físicos, incluida la
[prueba de Omarchy](../../../packaging/arch/README.md#cerrar-pestañas-con-el-botón-central).
