# P01 · Anchos tras arrastrar el separador

En la [versión anterior](before.json) de Qt, al reducir la ventana por debajo
de 868 píxeles se podía perder el ancho elegido para la barra secundaria.
En la [candidata](after.json), [Shell](../../../qt/shell.cpp) conserva los
anchos por ventana y distribuye el espacio entre las columnas visibles.
La posición de la barra principal puede cambiar de izquierda a derecha.
El [explorador](../../../qt/explorer.cpp) abrevia el nombre largo del
proyecto al dibujar. El lector puede consultar el nombre completo.

## Prueba de escritorio virtual

La [sonda](../../column_widths.py) abre el proyecto de P01 y selecciona
`001` al principio de `a.txt`. Arrastra el separador derecho de x=982 a
x=932 y redimensiona hasta 625 × 600. Por último vuelve a 1280 × 600 y
copia la selección. En cada paso comprueba el foco de ventana, el título
y los límites de la franja de color `#1f1f1f` bajo las pestañas en y=70.
Se comprueban también los bytes de los tres archivos al finalizar.

Los intervalos indican píxeles lógicos de la franja, sin incluir el
extremo derecho. Con Qt 6.8.2 en Linux x64, a escala 1, se obtuvo la misma
secuencia en Xvfb y Sway anidado sin XWayland. El control usa `59847d1`.

| Paso | Ventana | Antes | Ahora y [VS Code 1.151.1](ref.json) |
|---|---|---|---|
| Abrir | 1280 × 800 | [353, 979) | [353, 979) |
| Arrastrar | 1280 × 800 | [353, 929) | [353, 929) |
| Reducir | 900 × 600 | [353, 549) | [335, 549) |
| Mantener la barra de 342 px | 820 × 600 | [305, 519) | [255, 469) |
| Reducir el explorador a 170 px | 760 × 600 | [245, 459) | [223, 437) |
| Reducir la barra secundaria | 625 × 600 | [217, 396) | [223, 437) |
| Ampliar | 1280 × 600 | [217, 979) | [223, 1092) |

La [prueba de navegación Qt](../../../qt/navigation_test.cpp) envía
eventos de ratón al separador con el explorador en ambos lados. Verifica
los tres anchos, el foco, el nombre accesible del proyecto y la revisión.
Los mínimos de los controles y de los grupos pueden ocupar más espacio
que en VS Code. En una exploración a 550 píxeles con una versión intermedia
de Qt, la franja medía 179 píxeles frente a 156 de la referencia.

## Comparación a 820 × 600

Los [resultados](results.csv) muestran el porcentaje de píxeles RGB
distintos frente a la primera referencia, sin máscaras ni alineación.
La región central abarca el grupo de pestañas y el editor desde y=35
hasta la barra de estado, con un píxel de borde a cada lado de la franja
medida en la referencia.

| Pantalla | Ventana antes → ahora | Región central antes → ahora | Capturas |
|---|---:|---:|---|
| Xvfb | 32,94 → 22,40 % | 44,85 → 17,09 % | [Antes](x11/before.png) · [Ahora](x11/after.png) · [Referencia](x11/ref.png) · [Diferencia](x11/diff.png) |
| Sway | 33,18 → 24,22 % | 46,78 → 19,70 % | [Antes](wayland/before.png) · [Ahora](wayland/after.png) · [Referencia](wayland/ref.png) · [Diferencia](wayland/diff.png) |

Las tres repeticiones de referencia en cada perfil dieron los mismos
límites, foco, título y copia. En un intento adicional, X11 devolvió
el fotograma de 1280 recortado a 900 antes del repintado. Se repitió
la secuencia completa tras añadir una espera acotada que comprueba que
la franja termina antes del borde de la ventana.

La variación máxima de la región central entre controles a 820 fue del
5,58 % en Xvfb y del 5,59 % en Sway. En la ventana completa alcanzó
16,18 % y 11,07 %, respectivamente. La mejora del grupo central supera
esa variación local. La comparación global queda afectada por avisos
temporales.

P01 sigue parcial. La referencia muestra un aviso de Git en la captura
de Sway. Quedan diferencias en el minimapa, las pestañas, el marco,
el texto y el contenido de la barra secundaria. El chat sigue sin servicio.

## Verificación

- En el recorrido habitual P01 a P06, sin este arrastre, se comprobaron
  los 46 pasos contra tres referencias de cada perfil. Las 46 capturas
  de cada perfil coincidieron píxel por píxel con Qt en `59847d1`. En
  particular, P01 a 820 mantiene su diferencia global frente a VS Code
  en 20,78 % para Xvfb y 20,85 % para Sway.
- Pasaron 256 pruebas de Rust con rust-analyzer, una del laboratorio,
  405 de Python, formato, Clippy, arquitectura y actionlint. Pasaron 17 pruebas CTest
  en Linux y las de ventana, entrada y navegación en Xvfb y Weston anidado.
- La compilación cruzada con MinGW para Windows x64 incluyó Qt, CXX y
  la verificación de la instalación. Navegación pasó en Wine con avisos
  del menú y de Bluetooth. Faltan la ejecución nativa en Windows 11 y
  ambos macOS, y las sesiones físicas en los cinco destinos.
  Esta entrega intermedia omite Actions.

## Repetición

Usar el [entorno de Linux](../../README.md) y una ruta nueva por ejecución.

```sh
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/quick_files.py --columns qt target/qt/vrs-qt target/columnas-x11
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/quick_files.py --columns qt target/qt/vrs-qt target/columnas-sway --wayland
```

Sustituir `qt target/qt/vrs-qt` por `code "$CODE"` para la referencia.
La sonda guarda las imágenes y `states.json` antes de validar la secuencia.
El ejecutable anterior debe fallar al comprobar el ancho de 900.
El SHA-256 del ejecutable Linux medido es
`d68c8d1c7c8d96291184a5d58af6aadc84d666e585df38324f249b0373ca3c82`.

## Mínimo del explorador en Windows

El [trabajo MSVC de d99dfb6](https://github.com/titoluyo/vrs/actions/runs/52911046055/job/163808437209)
falló al abrir a 1280. El control cruzado de MinGW con el complemento
`windows` sobre Wine había pasado. Se compiló además el complemento
`offscreen` del mismo Qt 6.8.2 con MinGW. Con él falló en la misma
comprobación de [navegación](../../../qt/navigation_test.cpp).

El mínimo de la pila incluye la vista de extensiones oculta. En Wine
con `offscreen`, el aviso de catálogo vacío medía 312 píxeles en una
línea, más 24 de márgenes. El explorador ocupaba 336, el centro 592 y
la barra secundaria 292. Tras permitir varias líneas al aviso apareció
un segundo límite al reducir a 820. Las tres columnas medían 218, 216 y
326. La sangría de Timeline se calculaba con espacios cuyo ancho variaba
con la fuente. Ahora se reservan 12 píxeles lógicos para la sangría de
Outline y Timeline. Las cifras de diagnóstico proceden de Wine.

La misma prueba pasó en Wine con `offscreen` sin modificar los anchos
exigidos ni la dirección del arrastre. También pasó la geometría. Se
mantienen avisos de menú y Bluetooth de Wine. En Xvfb y Weston anidado
pasaron navegación y extensiones. Pasaron los 17 casos de CTest en Linux,
las 256 pruebas del workspace con rust-analyzer, una del laboratorio y
408 de Python. Se verificaron formato, Clippy, arquitectura y actionlint.

## Contraste de la corrección con el control anterior

Con el ejecutable de `20cba19` se repitieron los siete estados de
[la sonda](after.json). Coincidieron los anchos y el foco en Xvfb y Sway
anidado. El SHA-256 del editor Linux usado en ambos perfiles fue
`7f8127904dd2a5b156305cb51e8ca7b96427fa24ce1d7babd1b9881e0a7a12ef`.
El ensayo se inició antes del commit. La revisión base registrada por el
arnés era `d99dfb6`.

Se probaron márgenes de 9 y 12 píxeles. Con 9 aumentó ligeramente la
diferencia en 38 de los 46 pasos de Xvfb. Se eligió 12 y se repitieron
los dos perfiles. Pasaron las comprobaciones de estado de los 46 pasos
contra tres referencias de VS Code por perfil. En cada uno de los dos
perfiles, la [diferencia de imagen](capturas.csv) disminuyó en 38 pasos y
se mantuvo en los otros ocho. La reducción máxima fue de 0,00082 puntos
porcentuales en Xvfb y de 0,00081 en Sway. En las 324 regiones de cada
perfil solo cambió la barra lateral, entre 0,00175 y 0,00293 puntos de
mejora en las regiones afectadas. Los seis casos siguen parciales. Todas
las capturas superan la variación observada entre las referencias.

En Wine también pasó navegación con el complemento `windows` y FreeType.
Las cuatro escalas de geometría pasaron en la pantalla virtual de
1600 × 1000. El primer intento de forzar las escalas desde el anfitrión
produjo cuatro lecturas de 1. Se repitió con `set QT_SCALE_FACTOR` en el
intérprete de Windows y se verificaron 1, 1,25, 1,5 y 2 en los resultados.

## Repetición nativa en Windows

La [repetición específica](https://github.com/titoluyo/vrs/actions/runs/52912732420)
de `20cba19da863015de232df0d134f16ac481308e9` pasó con
`retry_package=windows-latest`. En [MSVC x64](https://github.com/titoluyo/vrs/actions/runs/52912732420/job/163814100572)
pasaron la compilación, CTest con la misma comprobación de anchos, la
instalación, la inspección, la reubicación y el arranque desde los ZIP.
Dos empaquetados de los mismos ejecutables Qt y egui dieron el mismo
índice, con SHA-256
`5da8dd91b2c65bf2328d556b9c9eca5a448281d3d347b63c1063773ac568dfc2`.
Falta probar Windows 11 físico, en particular el escalado por monitor,
el IME y Narrador.

La repetición se limitó al trabajo Qt de Windows, la preparación y el
resumen. Los cuatro trabajos generales de Rust y los de Qt de Linux y
ambos Mac pasaron en [la matriz previa](../ime-scroll/README.md#primera-matriz-nativa)
de `d99dfb6`. El cambio posterior afecta al dibujo de dos vistas y al
arnés de geometría. No se ha ejecutado de nuevo en macOS.

| Ejecución | Alcance | Minutos redondeados |
|---|---|---:|
| 52911046055 | Matriz completa con el fallo de navegación | 34 |
| 52912732420 | Repetición de Windows con los ZIP | 9 |

El total de `scripts/ci_usage.py` tras finalizar cada ejecución es
43 minutos y 0 USD de cómputo en runners públicos estándar. Se omite
el trabajo general de Rust marcado como saltado en la repetición. No hubo
artefactos publicados ni variación en la consulta de caché del repositorio
(13 entradas, 3 157 503 083 bytes). El cálculo excluye otros cargos de
la cuenta. La publicación de los resultados usa `[skip ci]`.

## Recuperación de archivos guardados en Linux

Los [dos paquetes de 20cba19](packages.json) se prepararon dos veces a
partir de los mismos binarios. Coincidieron los archivos comprimidos
y el SHA-256 del índice
`7d19a884bdf154c28f279eaeac9be432fdaf942b46f52ef69b483dda815895e5`.
Se repitió [la prueba en Debian](../debian13/README.md) con la imagen
13.8 x64 sin SDK ni red externa y la raíz en modo de solo lectura.

En Xvfb y Weston anidado se verificó el arranque reubicado de Qt.
En cada perfil, se [cotejaron los guardados](recovery.json) con el egui
actual y con el de [fce6752](../command-reader/README.md#recuperación-después-de-la-corrección-de-foco).
Los cuatro recorridos de Qt → egui → Qt produjeron 6 786, 6 787 y 6 786
bytes. El último archivo coincidió con el primer guardado en cada caso.
Los doce procesos de edición terminaron con código cero. Quedan fuera de
este ensayo las ediciones sin guardar y las sesiones físicas independientes.

## Dos grupos y búsqueda a 640 en Windows

La [matriz de 0db6420](https://github.com/titoluyo/vrs/actions/runs/53003897551)
pasó en Linux y en los dos macOS. En Windows falló `narrowSplit` porque el
mínimo de la ventana superaba 640. Con el complemento `offscreen` de MinGW
sobre Wine se reprodujo el fallo, con un mínimo de 676. Con `windows` y
FreeType medía 563, por lo que el ensayo habitual de Wine no lo detecta.

Los rótulos de Explorer, Outline, Timeline, Extensions y Chat fijaban el
ancho con su texto, también desde las vistas ocultas. Ahora pueden
recortarse. El mínimo en ese mismo ensayo bajó a 520. `wideFont` repite la
prueba con más espacio entre letras y falla sin el cambio también en Linux.

Las 46 capturas de Xvfb son idénticas píxel a píxel a las del ejecutable
anterior. Pasaron los 19 casos de CTest con Qt 6.8.2 y con 6.12.1. En
[Windows MSVC](https://github.com/titoluyo/vrs/actions/runs/53017796174)
pasaron después los 15 casos con `eae247b`, incluidos `narrowSplit` y
`wideFont`. Es un runner de Actions y no una sesión física de Windows 11.
