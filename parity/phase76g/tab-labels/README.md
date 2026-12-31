# 7.6G · Pestañas del mismo nombre en un grupo

El [recorrido de P02 y P04](../../tab_labels.py) abre tres archivos llamados
`readme.txt` con Ctrl+P. Están en `one`, `two` y `three/one`. Al abrir el
tercero, VS Code 1.151.1 muestra las etiquetas de carpeta `one`, `two` y
`three/…`. En VRS Qt de `6e18736` las pestañas y los botones de cierre
tenían nombres iguales. Tras cerrar dos veces con Ctrl+W, la pestaña que
queda vuelve a mostrar solo el nombre del archivo.

El [puente Rust](../../../crates/qt-bridge/src/tab_labels.rs) agrupa las
etiquetas siguiendo la grafía exacta dentro de cada grupo de editores.
Para cada nombre repetido busca el componente de carpeta distintivo más
próximo al archivo. Si omite carpetas posteriores añade el separador nativo
y puntos suspensivos. Si no hay un componente único usa la carpeta completa
o `.` en la raíz del proyecto. Conserva el nombre de los archivos sin ruta.
Las etiquetas se calculan sobre las rutas de presentación. Para operar
sobre el documento se sigue usando el identificador de la vista.

[Qt](../../../qt/tabs.cpp) reserva espacio para la carpeta, con texto
secundario y sin convertir un `&` del nombre en un atajo de teclado.
El nombre accesible de la pestaña, el botón de cierre y el editor incluyen
la carpeta aunque se recorte en pantalla. La [prueba de edición](../../../qt/editing_test.cpp)
fallaba inicialmente al consultar la primera pestaña con QAccessible.
Comprueba también las preguntas de guardado y los bytes guardados al salir.
La sonda de Orca verifica el foco del editor.

La abreviatura no cubre todas las reglas de VS Code. Rutas distintas
que resultan idénticas al convertirlas a texto con sustitución pueden
permanecer ambiguas. Los nombres muy largos pueden truncarse visualmente.

## Comparación en Linux x64

Xvfb y Sway anidado con renderizado por software a 1280 × 800. En los dos
perfiles se hicieron tres ejecuciones de VS Code y una de cada versión de
VRS Qt 6.8.2. Los [estados y huellas](sessions.json) registran el foco,
el título y el texto copiado en cada paso. En los diez recorridos se obtuvo
`primero`, `segundo`, `tercero`, `segundo`, `primero`, sin cambios en disco.
En el tercer control X11 apareció un aviso `BadWindow` de X_QueryTree.
El recorrido terminó y su traza coincidió con las otras dos.

Porcentaje de píxeles RGB diferentes del primer control en la barra de
628 × 32 desde (352, 35), sin realineación, con tres archivos abiertos.

| Perfil | VS Code | Qt inicial | Qt actual | Variación máxima entre controles |
|---|---|---:|---:|---:|
| [X11](x11.csv) | [Captura](x11-code.png) | [39,43 %](x11-old.png) | [19,87 %](x11-qt.png) | 2,40 % |
| [Wayland](wayland.csv) | [Captura](wayland-code.png) | [39,43 %](wayland-old.png) | [19,87 %](wayland-qt.png) | 0,00 % |

Con dos pestañas, la diferencia bajó del 24,73 % al 14,50 % en X11 y
del 24,75 % al 14,52 % en Wayland. Con una pestaña se mantuvo sin cambios.
Persisten diferencias de ancho, tipografía, iconos y controles laterales.

En el recorrido general de 46 pasos se comprobaron entradas, foco de
ventana, documento, indicador, portapapeles y huellas finales contra las
tres referencias de cada perfil. La mediana de píxeles distintos en la
ventana completa fue del 10,64 % en [X11](x11-results.csv) y 11,56 % en
[Wayland](wayland-results.csv). Se conservan las 324 mediciones por
perfil en [X11](x11-regions.csv) y [Wayland](wayland-regions.csv).
Los seis casos siguen parciales.

## Orca en Wayland

La [sonda de AT-SPI](../../atspi_confirm.py) amplía la
[prueba de cancelación](../save-target/README.md#prueba-de-orca-en-wayland).
Al cancelar en la segunda pregunta comprueba las dos pestañas, sus botones
de cierre, la selección y el editor con foco. Después de Ctrl+Tab exige
el cambio de selección y de texto. Se verifica el anuncio de cada editor
en el registro de Orca después de la alerta y en el orden de navegación.

En la primera ejecución durante la compilación se agotó la espera de la
segunda alerta. En las tres siguientes se verificaron las etiquetas
de AT-SPI. Orca no siempre repitió el nombre en un anuncio adicional de
pestaña. Al exigir también el anuncio del editor, los tres
[informes finales](orca.json) coincidieron. Las dos ediciones se conservaron
en memoria y los archivos en disco mantuvieron `base` con CRLF. Se midió el
texto enviado a síntesis. Falta comprobar la escucha en un equipo real.

## Repetición

Preparar el [entorno de paridad](../../README.md) y conservar el ejecutable
anterior en `QT_ANTERIOR` con nombre `vrs-qt`. Ejecutar una vez por perfil
con un directorio nuevo. Usar `perfil=(--wayland)` para Sway. Añadir
`--container` a las invocaciones de Code solo en un contenedor aislado que
lo requiera.

```bash
perfil=()
out=$(mktemp -d)
probar_nombres() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --tabs "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_nombres code "$CODE" "$out/ref$n" || break
done
probar_nombres qt "$QT_ANTERIOR" "$out/old"
probar_nombres qt target/qt/vrs-qt "$out/qt"
python3 parity/quick_regions.py --tabs "$out/old" "$out/qt" "$out"/ref{1,2,3}
```

Para la prueba manual ver la [guía de Omarchy](../../../packaging/arch/README.md#distinguir-archivos-con-el-mismo-nombre).

## Validación técnica

Pasaron formato, Clippy, actionlint, arquitectura, 228 pruebas del workspace
con rust-analyzer, una del laboratorio Rust, 297 de Python y 16 de CTest.
Se repitieron edición, ventana, entrada y navegación en Xvfb y en Weston
anidado. Se comprobó la instalación cruzada de Windows con MinGW y pasaron
los mismos cuatro casos en Wine con FreeType. Persisten los avisos de
winebth y winemenubuilder, los de notify durante las pruebas de lenguaje y
el de compatibilidad futura de block 0.1.6 en los dos destinos Mac.

Los chequeos cruzados de Rust para macOS y MSVC excluyeron el puente.
Faltan las pruebas físicas de X11, Wayland, VoiceOver en Mac Intel y Apple
Silicon y Narrador en Windows 11. Se mantiene egui para recuperación.
