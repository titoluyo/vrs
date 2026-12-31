# 7.6G · Abrir a la derecha desde Ctrl+P

El [proyecto temporal](initial.json) distingue tres archivos por nombre
y contenido. Cada paso comprueba el título, el foco de la ventana y la
primera línea copiada desde el editor. Al terminar se verifican los
hashes de todos los archivos.

| Paso | Acción | Archivo activo | Texto |
|---|---|---|---|
| initial | Ctrl+P, `alpha.txt`, Intro | alpha.txt | origen |
| shortcut | Ctrl+P, `bravo.txt`, Ctrl+Intro | bravo.txt | teclado |
| left | Ctrl+1 | alpha.txt | origen |
| button | Ctrl+P, `charlie.txt`, clic en el botón de la fila | charlie.txt | boton |
| close | Ctrl+W | bravo.txt | teclado |
| back | Ctrl+1 | alpha.txt | origen |
| right | Ctrl+2 | bravo.txt | teclado |

En [e18729c](before.json), ambas aperturas se realizaban en un solo
grupo. Cinco de los siete estados coincidían por archivo activo, pero
las dos vueltas con Ctrl+1 mostraban `bravo.txt`. [Qt](qt.json) coincide
ahora en los siete pasos con las tres repeticiones de [VS Code
1.151.1](code.json) por perfil. Las trazas de cada programa son idénticas
en Xvfb y Sway anidado sin XWayland. El texto copiado cambia en cada paso, lo que permite detectar si el
portapapeles conserva el valor anterior.

| Vista en Xvfb | e18729c | Qt | Code |
|---|---|---|---|
| Selector | [Antes](before-filter.png) | [Ahora](qt-filter.png) | [Control](code-filter.png) |
| Tras el clic | [Antes](before.png) | [Ahora](qt.png) | [Control](code.png) |

## Responsabilidades

El registro Rust abre el archivo antes de cambiar el foco. Reutiliza el
grupo inmediato de la derecha o lo crea si falta y fija la pestaña. Las
vistas del mismo documento comparten el texto sin guardar y mantienen
selecciones independientes. El puente comprueba la generación del
resultado, el tipo y la fila. Qt conserva dos botones por lista para
la selección y el puntero. La tecla y el clic usan el mismo caso de uso.

El ensayo de navegación simula cambiar de consulta entre pulsar y
soltar el ratón. También comprueba el foco del editor, la posición del
botón y su nombre accesible. La primera ejecución encontró un fallo al
destruir la ventana. El modelo emitía una señal después de destruir los
botones. El delegado se destruye ahora junto con la superficie de la
lista. Pasaron tres repeticiones del cierre con libasan precargada en el
proceso de prueba, sin recompilar con instrumentación.

## Reproducción

Preparar el [entorno de Linux](../../README.md) y dos binarios independientes
de Qt. Usar el ejecutable de e18729c en `QT_ANTERIOR`. Para Wayland, repetir
con un directorio nuevo y añadir `--wayland` a la invocación de
`quick_files.py`. En un contenedor aislado que lo requiera, añadir
`--container` solo en los controles de Code.

```bash
sonda() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --side "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
  sonda code "$CODE" "$out/ref$n" || break
done
sonda qt "$QT_ANTERIOR" "$out/before"
sonda qt target/qt/vrs-qt "$out/after"
python3 parity/quick_regions.py --side "$out/before" "$out/after" "$out"/ref{1,2,3}
```

Se espera un error en `left` tras guardar la traza anterior. La comparación
exige proyectos iniciales idénticos y valida las cuatro trazas nuevas.
Para el [ensayo manual en Omarchy](../../../packaging/arch/README.md#abrir-en-otro-grupo)
se usan archivos desechables en el proyecto de la prueba de abreviaturas.

## Resultados

Los CSV de [X11](x11.csv) y [Wayland](wayland.csv) miden diferencias RGB
respecto al primer control y la máxima diferencia entre controles. El
selector ocupa 602 × 71 píxeles y el área de pestañas y editor 628 × 733.
En ambos perfiles, la diferencia en el editor tras pulsar el botón pasó
del 4,63217 % al 2,26319 %. El primer intento dibujaba el icono demasiado
pequeño. Con el dibujo a escala de la fila, el selector previo al clic
pasa del 6,46203 % al 6,40120 % en X11 y del 6,44331 % al 6,40120 % en
Wayland. En `shortcut` la variación de Code en X11 alcanza el 8,19770 %,
por lo que esa captura aislada es poco concluyente. Persisten diferencias
en la etiqueta de categoría, los iconos, la tipografía y los controles
de las pestañas.

Los 46 pasos de P01 a P06 se comprobaron frente a cada uno de los tres
controles de cada perfil. Respecto a [e18729c](../path-rows/README.md)
solo cambiaron las dos capturas de ventana completa con el filtro de P04
visible. En `query-open` la diferencia pasó del 12,27832 % al 12,27656 %
en Xvfb y del 12,34023 % al 12,33848 % en Sway. Se conservaron las trazas
de las seis consultas originales y las cinco que combinan carpeta y nombre.

| Perfil | Estados de P04 | Captura | 46 pasos | Regiones |
|---|---|---|---|---|
| Xvfb | [Traza](x11/trace.json) | [Consulta](x11/query-open.png) | [CSV](x11/results.csv) | [CSV](x11/regions.csv) |
| Sway | [Traza](wayland/trace.json) | [Consulta](wayland/query-open.png) | [CSV](wayland/results.csv) | [CSV](wayland/regions.csv) |

## Plataformas

En Linux x64 pasaron 185 pruebas Rust del workspace con las opcionales,
182 de Python y las 15 de CTest con Qt 6.8.2. Se verificaron la instalación
temporal, el arranque y la navegación con xcb en Xvfb y Wayland en Weston
anidado. Las comprobaciones cruzadas de Rust para macOS Intel y Apple
Silicon y Windows MSVC x64 excluyen el puente. Cargo mantiene el aviso
de incompatibilidad futura de `block 0.1.6`.

La instalación de Windows GNU x64 se verificó tras compilar con MinGW.
La navegación pasó en Wine con FreeType, con avisos del creador de menús
y Bluetooth. Quedan pendientes las pruebas nativas en macOS y Windows 11,
incluida la combinación ⌘+Intro en macOS, los escritorios reales y los
lectores de pantalla en los cinco destinos. Se mantiene egui para
recuperación.
