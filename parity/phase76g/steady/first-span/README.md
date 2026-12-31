# Primera composición de líneas Unicode largas

El [recorrido de páginas nuevas](../forward/README.md) mostró que al
avanzar por líneas de 64 KiB, procesar AvPág llevaba más de 100 ms
por pantalla completa. Una fracción importante de ese trabajo se
realizaba antes del repintado. Al entrar en la vista, cada fila
necesita que Qt elija las fuentes y sitúe los glifos del primer tramo.
Parte del texto compuesto ya quedaba a la derecha del borde visible.

[LineLayout](../../../../qt/line_layout.cpp) mantiene los cortes
calculados desde el final. Si la fila ya admite segmentos y carece de
tabulaciones se busca un corte adicional entre las posiciones 96 y 160
en UTF-16. Se toma el último espacio seguido de ASCII imprimible dentro
de ese intervalo. De este modo se compone primero alrededor de una
pantalla de texto en la ventana de referencia. Si se necesita más para
pintar, se mide en ese momento. Los cortes del sufijo original permiten
reutilizar las medidas al escribir al comienzo. En la muestra larga,
con 41 710 unidades UTF-16 por línea, el primer corte pasó de 278 a 152.

Se conserva el tratamiento de las líneas cortas, con estilos, con
tabulaciones, con dirección mixta o sin una separación permitida.
El cambio se limita al adaptador de Qt. Se mantiene el presupuesto de
la caché y el modelo de texto de Rust.

## Repetición

Compilar `steady-bench` en Release con el mismo SDK para `6bedb92` y el
candidato. Desde la raíz, con el ejecutable del control guardado aparte,
repetir el [protocolo de avance](../forward/README.md#comparación).

```bash
python3 -S parity/steady_pages.py --forward target/control-bench target/qt/steady-bench xcb target/tramo-x11.json
python3 -S parity/steady_pages.py --forward target/control-bench target/qt/steady-bench wayland target/tramo-wayland.json
```

Para medir la compilación actual en Omarchy basta con el segundo
comando sin `target/control-bench`. El lanzador verifica el contenido y
el recorrido, conserva los datos en un archivo nuevo y muestra un
resumen para cada versión.

## Resultados en Linux x64

Qt 6.8.2 Release, escala 1 y 1280 × 800. La [prueba de las series](../../../test_steady_pages.py)
exige la huella del mismo ejecutable de control que actuó como candidato
en el ensayo anterior. También coteja las filas visibles de ambas
versiones con el recorrido anterior. Se comprueban los documentos en
memoria y en disco y el índice completo en cada avance.

Se muestran control → candidato. La primera visita y el pico residente
del proceso son medianas de cuatro ejecuciones por versión. El primer
avance desplaza media pantalla. Para los siguientes, de pantalla completa,
se agregan 76 acciones con líneas cortas y ocho con largas por versión.
En las líneas largas el p95 coincide con el máximo de esas ocho acciones.

| Sesión | Línea y tema | Primera ms | Siguientes p50 ms | Siguientes p95 ms | RSS MiB |
|---|---|---:|---:|---:|---:|
| [Xvfb](xcb.json) | 128 B base | 16,941 → 15,804 | 29,459 → 30,774 | 32,932 → 38,595 | 47,95 → 47,66 |
| Xvfb | 128 B Aurora | 17,146 → 17,831 | 29,710 → 30,460 | 34,057 → 36,918 | 48,12 → 47,85 |
| Xvfb | 64 KiB base | 61,180 → 38,293 | 104,936 → 71,672 | 113,114 → 90,244 | 54,65 → 53,44 |
| [Weston anidado](wayland.json) | 128 B base | 18,387 → 17,950 | 29,745 → 30,076 | 37,056 → 41,916 | 60,00 → 59,76 |
| Weston | 128 B Aurora | 18,597 → 17,245 | 32,492 → 34,090 | 46,117 → 50,973 | 63,95 → 63,78 |
| Weston | 64 KiB base | 59,698 → 37,659 | 114,096 → 72,551 | 124,664 → 79,596 | 66,54 → 69,32 |

Con líneas largas la mediana al avanzar una pantalla completa bajó un
31,7 % en Xvfb y un 36,4 % en Weston. Las cuatro medianas por proceso del
candidato quedaron por debajo del mínimo del control en ambos entornos.
La mediana del tramo síncrono de AvPág pasó de 101,71 a 68,29 ms en Xvfb
y de 108,61 a 67,69 ms en Weston. Aún hay trabajo perceptible al avanzar.
La medida termina en el evento de pintura de Qt y excluye el tiempo
adicional hasta que el monitor presenta la imagen.

En Xvfb los cuatro picos de RSS con líneas largas quedaron entre 54,57
y 54,77 MiB en el control y entre 53,13 y 54,08 MiB en el candidato. En
Weston los intervalos fueron 66,44–70,48 y 69,29–69,39 MiB. La mediana
de Weston subió 2,78 MiB. El máximo del control en esa sesión superó
los cuatro valores del candidato. Se requiere otra sesión para evaluar
si la subida de la mediana se repite.

Las líneas de 128 bytes quedan fuera de la ruta modificada. En estos
cuatro perfiles la mediana de los avances completos subió entre 0,33 y
1,60 ms y el p95 también subió. Los intervalos de medianas por proceso
se solapan entre versiones en cada perfil. Se mantiene esta comparación
como control de variación. Los resultados se limitan al documento
sintético y a estos dos entornos de renderizado por software.

## Verificación y diferencias

La [prueba de composición](../../../../qt/layout_test.cpp) falló primero
con el tramo anterior y pasó con el nuevo. Se compara la geometría de
cada grafema con un único `QTextLayout` y se comprueban los píxeles de
selección y cursor a ambos lados del corte. Se verifican también palabras
sin separación, marcas combinantes y tabulaciones. Pasó con escala
forzada 1, 1,25 y 2 en Xvfb y Weston anidado.

Se completaron los 48 procesos, 1744 repintados y los 46 pasos de P01 a
P06 frente a las tres referencias de Xvfb y Sway anidado. Las 92 capturas
de Qt y el [CSV de diferencias con VS Code](../../late-input/selector.csv)
coincidieron con los del control anterior. En las doce trazas solo cambió
el identificador de ventana de X11 en los tres redimensionados de P01.
SHA-256 del editor Qt Linux
`9a826cd3d5cf2b52aa9a3fcb34f2670122030a8a0c7d9fa9a432ad2977865c71`.

Pasaron 267 pruebas del workspace con rust-analyzer, una del laboratorio
Rust, 524 de Python, formato, Clippy, arquitectura y actionlint. CTest
pasó los 19 casos en Linux con Qt 6.8.2 y 6.10.3 al repetir las suites.
En las primeras ejecuciones falló la navegación de Problemas en
`language`. El fallo se repitió una de tres veces al aislarlo. En el
documento breve de esa prueba, un segundo lote de diagnósticos con las
mismas etiquetas dejó la lista enfocada sin fila actual. Este hallazgo
se corrigió en el [servicio de diagnósticos](../../late-input/DIAGNOSTICOS.md).

Tras compilar para MinGW x64 pasaron composición, edición, entrada y
ambos avances de página en Wine con FreeType. Wine avisó de problemas
de integración del menú de inicio y Bluetooth. Se descartan sus tiempos.
Entrega intermedia con `[skip ci]`. Faltan las comprobaciones nativas en
los dos Mac y Windows 11 y la validación gráfica en equipos físicos.
