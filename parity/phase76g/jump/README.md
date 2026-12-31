# P05 · Vista previa de Ir a la línea

En [VS Code 1.151.1](../../reference.json), Ctrl+G y 150 desplazan el
editor y resaltan la línea 150. La selección original permanece activa.
Escape devuelve la vista a su posición inicial. Al copiar se obtiene
`01`, los dos caracteres seleccionados de la primera línea. Antes,
VRS esperaba a Enter para cambiar de línea y rechazaba las columnas.

[Referencia](reference.png) · [Qt anterior](before.png) ·
[Qt actual](preview.png) · [Tras cancelar](cancel.png)

Las tres ejecuciones de referencia en Xvfb ([1](ref1.json),
[2](ref2.json), [3](ref3.json)) dieron los mismos resultados.
De las 18 observaciones coincidieron 5 [antes](before.json) y
18 [después](after.json). Algunos fallos posteriores al primer salto
incorrecto son consecuencia de la posición anterior. Son observaciones
encadenadas y no 13 fallos independientes. Los tres archivos conservaron
sus hashes y el título no indicó cambios.

| Consulta | Resultado | Texto copiado desde el cursor hasta fin de línea |
|---|---|---|
| 150:5 | Línea 150, columna 5 | `texto` |
| 153 | Línea 153 | `153 texto` |
| -1 | Última línea | `200 texto` |
| 300 | Se limita al final | `200 texto` |
| 0 | Se limita a la primera línea | `001 café é 🌍` |
| 8,4 | Línea 8, columna 4 | ` texto` |
| a | Tras Escape sigue en la columna 4 | ` texto` |

La [prueba](../../goto_line.py) usa el foco de la ventana, el documento
del título y el portapapeles. Para detectar el resaltado de la fila 150
mide también la columna de píxeles 622 entre y=434 e y=446 en la vista
previa, al cancelar y antes de confirmar 150:5. El muestreo se limita al
perfil oscuro de 1280 × 800. La ejecución adicional del script en ambas
aplicaciones reprodujo los informes. En VS Code apareció un aviso de Git
sobre la carpeta contenedora, fuera de la zona muestreada.

## Reproducción

Desde la raíz, con el [entorno de paridad](../../README.md), CODE apuntando
al ejecutable de la referencia y salidas nuevas. Añadir `--container`
solo a VS Code dentro del contenedor aislado.

```sh
for n in 1 2 3
do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/goto_line.py code "$CODE" "target/jump/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/goto_line.py qt target/qt/vrs-qt target/jump/qt
```

## Selección, índice y regresión

El [modelo de edición](../../../crates/editor/src/jump.rs) interpreta la
fila y la columna desde uno y ajusta una columna interior al comienzo del
grafema. La [prueba de Qt](../../../qt/editing_test.cpp) comprueba que
el cursor accesible y la selección se conservan durante la vista previa,
que Escape restaura ambos ejes y que el otro grupo conserva su posición.
En un archivo de 160 000 líneas con CRLF y una línea final vacía se cancela
un salto pendiente a -1 y se confirma -2,3 durante el indexado. El cursor
termina en la línea 160 000, columna 3.

Los 46 pasos de P01 a P06 pasaron las comprobaciones de estado frente a
tres referencias de cada perfil. Los recorridos ampliados de X11 de P02
y P03 también se repitieron. En P05 se ve la línea 132 al principio del
segundo grupo, igual que en la referencia. En X11 el resaltado provisional
comienza en y=433 frente a y=429. Qt desplaza por filas completas.
Persisten diferencias en el texto, el minimapa y las barras. Los seis
casos siguen parciales.

Porcentaje de píxeles distintos en la región del editor al confirmar el
salto respecto de los [resultados anteriores](../explorer/keys/README.md).
Los metadatos indican la base `b97b48c` y el hash del ejecutable ensayado.

| Perfil | Antes | Ahora | Variación máxima de las referencias | Evidencia |
|---|---:|---:|---:|---|
| X11 en Xvfb | 13,607 % | 13,690 % | 0,334 % | [Imagen](x11/jump.png), [diferencia](x11/diff-jump.png), [traza](x11/trace.json), [regiones](x11/regions.csv), [46 pasos](x11/results.csv) |
| Wayland en Sway anidado | 14,774 % | 14,856 % | 0,329 % | [Imagen](wayland/jump.png), [diferencia](wayland/diff-jump.png), [traza](wayland/trace.json), [regiones](wayland/regions.csv), [46 pasos](wayland/results.csv) |

Pasaron formato, Clippy, arquitectura, actionlint, 133 pruebas de Rust con
rust-analyzer, una del laboratorio, 92 de Python y 15 de CTest. En Linux
pasaron diez pruebas Qt y cuatro escalas en Xvfb y en Weston anidado.
Se comprobó Rust sin CXX para macOS Intel, Apple Silicon y Windows MSVC.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.

La compilación cruzada GNU de Windows x64 incluye Qt y CXX. Bajo
[Wine 10](wine.json) pasaron 19 pruebas del puente y 14 de Qt, con
nueve cierres normales en tres recuperaciones. Aparecieron avisos de
vigilancia de rutas temporales y de servicios de Wine. Sigue pendiente la
validación nativa de Windows 11 y ambos macOS, junto con las sesiones
gráficas de los escritorios físicos.
