# P05 · Saltar y arrastrar en la barra del editor

Al hacer clic en la pista vertical del [control de Qt](before.json)
se avanzaba o retrocedía una página. Tras pulsar en el centro de la
barra de un documento de 200 filas, se leía la línea 44 en y=240.
En [VS Code 1.151.1](ref.json) se leía la 108.

El [editor](../../../../qt/editor.cpp) activa el salto al punto pulsado
en sus dos barras. Qt mantiene el arrastre al dejar pulsado el botón
izquierdo. El resto del escritorio conserva su comportamiento. En una
[versión intermedia](margin.json) persistió un desplazamiento de dos o
tres filas al arrastrar. La pista usada para calcular el movimiento
reservaba espacio para las flechas ocultas. Al fijar explícitamente el
margen a cero se usa toda la extensión dibujada.

## Comparación de gestos

La [sonda](../../../scroll_track.py) abre `a.txt`, selecciona `001` y
aplica los gestos en x=971 en una ventana de 1280 × 800. Tras cada
gesto copia la selección anterior, hace clic en el editor a la altura
indicada y copia esa línea. Las tres primeras lecturas se hacen lejos del
borde para evitar que la revelación del cursor desplace una fila recortada.
Se comprueban el foco de ventana, el título y las huellas de los archivos.

| Acción | y del puntero | y de lectura | Antes | Solo salto | [Ahora](after.json) y VS Code |
|---|---|---:|---:|---:|---:|
| Centro de la pista | 429 | 240 | 44 | 108 | 108 |
| Arrastrar el control hacia arriba | 429 → 298 | 240 | 80 | 61 | 63 |
| Pulsar debajo y seguir arrastrando | 565 → 625 | 240 | 115 | 179 | 176 |
| Extremo inferior | 757 | 104 | 144 | 200 | 200 |
| Extremo superior | 97 | 104 | 108 | 1 | 1 |

En Xvfb y Sway anidado se hicieron tres recorridos por perfil con la
referencia y tres con la candidata. Se conserva un informe por versión
porque coincidieron los seis JSON de cada una. El control y la versión
intermedia se probaron una vez por perfil. El último texto recuperado
incluye el acento combinado y el emoji de la primera fila.

En las capturas del centro, el arrastre hacia arriba y la pulsación
seguida de arrastre, el control empieza en y=378, 247 y 574 tanto en
la referencia como en Qt. Se midió la franja de gris uniforme de al
menos 70 píxeles en x=971. En esos tres pasos mide 102 píxeles en ambas aplicaciones.
Al arrastrar, ambos controles bajo el puntero usan `#4f4f4f`. Tras un
salto sin movimiento adicional, Qt conserva `#424242` hasta mover el
puntero. Sigue pendiente la equivalencia visual completa.

La [prueba Qt](../../../../qt/editing_test.cpp) cubre ambos ejes. Comprueba
que la pulsación salta al centro, que el control sigue al ratón con una
tolerancia de un píxel y que la operación conserva el foco, la revisión,
el cursor del segundo grupo y la posición del primero. La versión anterior
falló en el salto vertical. La comparación directa con VS Code cubre
el eje vertical.

## Repetición

Preparar el [entorno de Linux](../../../README.md) y utilizar un directorio
nuevo por intento fuera de cualquier repositorio. Así se evita el aviso de
Git de la carpeta superior. Repetir con `code "$CODE"` en lugar de
`qt target/qt/vrs-qt` para la referencia. La opción `--container` de Code
queda restringida al entorno aislado descrito en esa guía.

```sh
out=$(mktemp -d)
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --track qt target/qt/vrs-qt "$out/x11"
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --track qt target/qt/vrs-qt "$out/sway" --wayland
```

## Límites de la pista y pruebas

Con los extremos redondeados y la pista a toda altura, la diferencia
global de P01 al reducir la ventana a 820 aumentó en 0,00143 puntos
porcentuales en Xvfb. El control empezaba un píxel por encima de la zona
de edición y acababa sobre el borde inferior. Reservar ambos bordes en el
estilo de la barra vertical conservó el gesto y corrigió su altura. En los
extremos de los cinco gestos quedan diferencias con el indicador de la
posición del cursor de VS Code.

Se usó Qt 6.8.2 y la referencia de Linux de VS Code 1.151.1. El control
de VRS es `92f7393`. Las huellas SHA-256 de los editores Linux son las
siguientes.

| Ejecutable | SHA-256 |
|---|---|
| Referencia | `1211cf04b2b83bd76856e971817272d6a2da79458b8eb6702261762e656b2bae` |
| Control | `7f8127904dd2a5b156305cb51e8ca7b96427fa24ce1d7babd1b9881e0a7a12ef` |
| Candidata | `2d0be7908ebdebdc3856d6ae6ab6ebe14a687456362943071f05c530eb1c2343` |

Pasaron 256 pruebas del workspace con rust-analyzer, una del laboratorio,
411 de Python y 17 de CTest. También pasaron formato, Clippy, arquitectura
y actionlint. Se ejecutó la prueba de edición con xcb en Xvfb y Wayland en
Weston anidado. La compilación cruzada de Windows GNU x64 incluyó Qt y
CXX. La prueba de edición pasó bajo Wine con los complementos `windows` y
`offscreen`, con avisos del menú, Bluetooth y el entorno de ejecución de
Wine. La entrega intermedia omite Actions mediante `[skip ci]`. Quedan
pendientes la ejecución nativa en Windows y ambos Mac y la comprobación
en las cinco sesiones físicas.

La [comparación de las 92 capturas](comparison.csv) registra el porcentaje
de píxeles distintos frente a VS Code antes y después del cambio. En cada
perfil mejoraron 32 capturas completas y 14 quedaron iguales. La mayor
mejora fue de 0,00508 puntos porcentuales en P01 a 820 píxeles. Las 46
comprobaciones de estado pasaron frente a cada una de las tres referencias
por perfil, pero las diferencias visuales superan el ruido de referencia
en los 46 pasos de ambos perfiles. Los seis casos siguen parciales.

Al medir solo la región del editor, una captura empeoró en X11 y diez
en Wayland. En ambos perfiles, el mayor aumento se dio con el panel
abierto en P01, del 5,63181 % al 5,63641 %. En las otras nueve capturas
de Wayland el aumento fue como máximo de 0,00024 puntos porcentuales.

## Prueba en Omarchy

Con las [dependencias de Arch](../../../../packaging/arch/README.md#preparar-el-equipo),
usar una terminal de Hyprland desde la raíz del repositorio. El ejemplo
abre un archivo temporal. Si ya se dispone de la compilación nativa de la
misma revisión, se pueden omitir las dos primeras órdenes.

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target vrs-qt editing-test --parallel 2
QT_QPA_PLATFORM=wayland target/qt/editing-test
out=$(mktemp -d)
python3 parity/fixture.py "$out/prueba"
QT_QPA_PLATFORM=wayland target/qt/vrs-qt "$out/prueba/project/a.txt"
```

Selecciona `001`. Pulsa el centro de la barra vertical y, sin soltar,
arrastra hacia arriba. Repite hacia abajo. Pulsa los extremos inferior
y superior. Comprueba que puedes alcanzar las líneas 200 y 1 y que la
selección original sigue activa. Al cambiar la altura de la ventana y la
escala del escritorio, las coordenadas de la tabla dejan de ser aplicables.
Registra el resultado de `editing-test`, el tipo de puntero y la escala.
Esta comprobación complementa el [recorrido de recuperación](../../paired-keys/README.md).

## Dividir con la selección fuera de pantalla

En P05, seleccionar `001` en la primera línea y hacer clic en la pista
vertical en (971, 429). La selección queda fuera de pantalla. Al pulsar
el botón de división en (938, 50), la nueva vista de `df86272` mostraba
el principio del archivo. En VS Code conservaba la posición de lectura.

La [prueba de escritorio](../../../scroll_track.py) hace clic en y = 240
en el grupo derecho, luego en el izquierdo y vuelve al derecho. En cada
paso reemplaza el portapapeles con un marcador, selecciona la línea
desde Inicio hasta Fin y comprueba el texto copiado, el título y el foco.
También verifica las huellas de los archivos. Se usa una pantalla privada.

| Versión | Derecha | Izquierda | Vuelta a la derecha |
|---|---|---|---|
| [VS Code 1.151.1](split-ref.json) | 108 texto | 108 texto | 108 texto |
| [Qt anterior](split-before.json) | 008 texto | 108 texto | 008 texto |
| [Qt actual](split-after.json) | 108 texto | 108 texto | 108 texto |

El [puente de Rust](../../../../crates/qt-bridge/src/navigation.rs)
recibe el identificador de vista del grupo pulsado, valida su vigencia y
despacha la misma acción que el atajo y la paleta. Así evita una entrega
intermedia de foco a Qt entre elegir el origen y dividir. La respuesta
identifica el origen de la división. [Qt](../../../../qt/window.cpp)
lee la primera fila visible, su recorte y el desplazamiento horizontal
antes de cambiar los anchos. Los restaura una sola vez en el grupo nuevo.
Los demás comandos que abren archivos en otro grupo conservan su propio
comportamiento. El modelo Rust sigue gestionando la selección y el texto.

La [prueba de ventana](../../../../qt/tests.cpp) usa un archivo con CRLF,
desplazamiento horizontal de 121 píxeles y siete píxeles de recorte
vertical. Divide con el teclado, desplaza la nueva vista y pulsa el botón
de la original sin devolverle antes el foco. Comprueba los tres grupos,
la independencia de sus selecciones y la igualdad de los bytes al cerrar.
La [prueba del puente](../../../../crates/qt-bridge/src/tests.rs) cubre
también un segundo documento y una solicitud para una vista cerrada.

Para repetir en Linux con las dependencias del recorrido anterior

```sh
out=$(mktemp -d)
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --split-scroll qt target/qt/vrs-qt "$out/x11"
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --split-scroll qt target/qt/vrs-qt "$out/sway" --wayland
```

### Evidencia de la división

En Xvfb y Sway anidado, tres recorridos completos de VS Code y tres
de Qt por perfil produjeron los JSON de la tabla. Se probó el binario
anterior una vez por perfil. En un intento adicional con VS Code en
Sway, la captura anterior a la división seguía en la primera fila y
las tres lecturas dieron 008. El verificador exige que la izquierda
alcance la fila de control y rechaza ese intento. Se repitió la prueba
con un perfil nuevo.

Huellas SHA-256 de los ejecutables de Linux x64

| Aplicación | SHA-256 |
|---|---|
| VS Code | `1211cf04b2b83bd76856e971817272d6a2da79458b8eb6702261762e656b2bae` |
| Qt anterior | `4113dd6700d464883553fd03720cb4c78d74c2f7b948ed33e83fff601e15797c` |
| Qt actual | `6a9992eb463c4a28ab57bf21905c7a447c607e85a1385b76feb0809fe30f1e9a` |

Por perfil, el recorrido general P01–P06 mantuvo idénticas las 46
capturas, las seis trazas y los CSV de regiones y diferencias frente
a `df86272`. Se mantienen las diferencias previas con VS Code.

En Linux pasaron las 19 pruebas de CTest con Qt 6.8.2 y 6.10.3.
La prueba de ventana pasó también con xcb, Wayland sobre Weston y
`offscreen` a 100, 125, 150 y 200 %. Pasaron formato, Clippy, la
verificación de arquitectura, 266 pruebas del workspace con las
integraciones activadas y 472 de Python. Se compiló el producto con
MinGW desde Linux y se ejecutaron las pruebas de ventana, entrada,
navegación y edición en Wine. Se comprobó el núcleo y el modelo de
edición con `cargo check` para ambas arquitecturas de macOS y Windows
MSVC. Sigue pendiente la validación gráfica en los cinco destinos.

También se ejecutó la [secuencia de Omarchy](../../../../packaging/arch/README.md#dividir-el-editor-sin-perder-la-posición-de-lectura)
con el ejecutable de Linux en Weston anidado a 1280 × 800. Tanto con
`Ctrl+\` como con el botón, la primera fila completa era la 101 en ambos
grupos y seguían seleccionados tres caracteres. Tras cuatro pasos de
rueda en el grupo derecho se veían la 101 y la 113 respectivamente.
Los dos archivos quedaron intactos. Falta repetirlo en Hyprland físico.

### Instalación y retorno a egui

Para `9dcced9` se generaron dos veces los [paquetes internos](split-packages.json)
a partir de los mismos ejecutables release. Coincidieron los comprimidos
y el índice. Se verificó por separado el arranque tras copiar la
instalación a una ruta nueva. En el anfitrión, el complemento Wayland
solo estaba en una ruta auxiliar. La recuperación con esa ruta explícita
pasó, pero el diagnóstico de reubicación elimina las variables de Qt y
no encontró el complemento. Se mantuvo ese aislamiento.

La [prueba en Debian 13.8 sin SDK](../../../../packaging/debian13/check.sh)
usa el paquete de sistema `qt6-wayland`. Tras liberar espacio de compilación
para iniciar el contenedor, el arranque reubicado pasó en Xvfb y Weston
anidado con raíz de solo lectura, sin red externa y sin privilegios.

Se ensayó el regreso a [egui del mismo commit](split-current.json)
y a [egui de 17f3617](split-rollback.json). Los doce guardados de los
cuatro recorridos conservaron los bytes previstos. Qt sustituyó el
primer grafema, egui añadió una letra al principio y Qt la eliminó.
Las huellas del primer y tercer guardado coincidieron en cada recorrido.
Para repetir, [preparar los dos pares por separado](../../README.md#repetición-en-debian-13-x64)
y ejecutar desde la raíz del repositorio

```sh
bash packaging/debian13/check.sh target/candidatos
bash packaging/debian13/check.sh target/candidatos --fallback target/anteriores
```

### CI nativa

La [ejecución de 9dcced9](https://github.com/titoluyo/vrs/actions/runs/52957649862)
pasó los diez trabajos al primer intento. Las pruebas de Rust y de
Qt con CTest se ejecutaron en Linux x64, Windows MSVC x64 y macOS
Intel y Apple Silicon. Los cuatro trabajos Qt comprobaron la instalación.
Windows y ambos Mac comprobaron además el arranque reubicado.
Los runners de CI no acreditan sesiones gráficas físicas ni Windows 11.

Tras el cierre, `python3 scripts/ci_usage.py 52957649862` contabilizó
27 minutos redondeados por trabajo en total, sin exclusiones. El cómputo
de los runners estándar en este repositorio público cuesta 0 USD.
La estimación excluye el almacenamiento.
