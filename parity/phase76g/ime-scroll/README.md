# P06 · Cursor de composición al final de una línea larga

En `2694e3a` el editor comunicaba al método de entrada un rectángulo
fuera de la zona de texto. Al componer al final de una línea larga, el
ancho de desplazamiento solo incluía el documento confirmado. En una
vista de 912 píxeles lógicos, el cursor de `東京仮名` quedaba en x=960.

La [vista Qt](../../../qt/ime.cpp) usa la posición del cursor en la línea
provisional y desplaza lo justo para mostrarlo. Al cambiar el candidato
vuelve a calcular la posición desde el desplazamiento original. La vista
conserva ese valor para el grupo y lo recupera al cancelar. El ancho
provisional queda fuera del cálculo permanente del documento. El modelo de
Rust retiene la selección y la revisión hasta que se confirma el cambio.

## Comunicación con el compositor

La [sonda de Wayland](../../wayland_ime.py) mueve el cursor al final de
la segunda fila de 8004 bytes, compone 日 y cancela. En Sway 1.10.1
anidado sobre Xvfb, con XWayland desactivado, la ventana mide 1280 × 800
y la barra secundaria empieza en x=980. Las coordenadas siguientes son
relativas a la ventana. Todas las muestras dieron y=110, altura 19 y
anchos 2, 1 y 2, respectivamente.

| Ejecutable y cliente Wayland | Final | Composición | Cancelación |
|---|---:|---:|---:|
| [Anterior con Qt 6.8.2](before.json) | 970 | 984 | 970 |
| [Actual con Qt 6.8.2](after.json) | 970 | 971 | 970 |
| [Actual con Qt 6.10.3](other.json) | 970 | 971 | 970 |

Se verificaron tres repeticiones por fila. Los [informes](checks.json)
fueron idénticos dentro de cada perfil. El fragmento de 4000 bytes del
IME y sus dos extremos se conservaron al componer y cancelar. El archivo
guardado después de cancelar mantuvo los bytes originales, incluidos los
CRLF. La segunda biblioteca corresponde al [ensayo de sustitución](../runtime/README.md).
Una lectura inicial durante la ejecución llegó antes del repintado.
La sonda final extrae los rectángulos de la traza completa entre los eventos
de composición y cancelación de `text-input-v3`.

## Geometría y entrada

La [prueba de geometría](../../../qt/geometry_test.cpp) mueve el cursor
dentro de la composición de cuatro caracteres y comprueba la cancelación.
En [Xvfb](x11.json) y [Weston anidado](wayland.json) se forzaron las
escalas 1, 1,25, 1,5 y 2. En Sway se movió la misma ventana entre cuatro
salidas virtuales en ambos sentidos en tres recorridos
([1](run1.json), [2](run2.json), [3](run3.json)).
En las 29 muestras el cursor provisional quedó en x=904 dentro de la
vista. El desplazamiento temporal fue de 56 píxeles lógicos.

La [prueba de entrada](../../../qt/input_test.cpp) también selecciona
una línea larga, compone al principio de la selección fuera de pantalla,
cancela con Escape, confirma en el siguiente intento y deshace. IBus
con Cangjie 5 conservó los cinco estados del archivo en Xvfb y Weston.
Los 46 pasos de P01 a P06 pasaron las comprobaciones de estado frente
a tres referencias por perfil en Xvfb y Sway anidado. Las 92 capturas
coincidieron con el control de Qt de `2694e3a`.

## Windows GNU x64 en Wine

La compilación cruzada con MinGW incluyó CXX, Qt y las pruebas de entrada,
composición de líneas y geometría. Bajo Wine 10 con FreeType, Qt resolvía
la fuente fija como C059 proporcional. En `Aé\tBéZ`, al pulsar el primer
píxel de la Z, la posición de inserción fue 7 en lugar de 6. Ocurrió en
dos prefijos de Wine. Una prueba aislada reprodujo el error de posición
en C059 y devolvió 6 con DejaVu Sans Mono y Liberation Mono.

Cuando la familia efectiva es proporcional, la [selección de fuente de
Windows](../../../qt/editor_font.h) busca una alternativa monoespaciada
instalada. Si no la encuentra, conserva la familia del sistema. No se
incluyen fuentes en el paquete.

Pasaron las pruebas de entrada y composición de líneas, y las
[ocho mediciones de geometría](wine.json) con pantallas virtuales de
1600 × 1000 y 2560 × 1600. A 200 % en la menor, un intervalo de lectura
de 368 píxeles no cabía en los 356 disponibles. La prueba comprueba primero
el inicio, como indica la [regla de accesibilidad](../ESCALA.md), y pide
luego los últimos diez caracteres. Si caben los 40 se siguen exigiendo
ambos extremos en la misma vista. Hubo avisos del menú y Bluetooth de Wine.
Esta prueba no acredita la entrada nativa de Windows 11.

## Repetición

Preparar la [sonda de Sway](../textv3/README.md#repetición) y ejecutar
desde la raíz. Usar un directorio nuevo en cada ocasión.

```sh
for n in 1 2 3; do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/wayland_ime.py target/qt/vrs-qt \
        "$CARGO_TARGET_DIR/debug/vrs-ime-probe" "target/borde-$n" --edge
done
python3 parity/scale.py target/qt/geometry-test target/borde-x11.json
python3 parity/scale.py target/qt/geometry-test target/borde-wayland.json --weston weston
python3 parity/output_scale.py target/qt/geometry-test target/borde-sway
```

Para el control anterior añadir `--control` a la sonda de Wayland.
Para probar otra biblioteca usar `--qt` con el directorio de confianza
que contiene `lib` y `plugins`. En Wine utilizar la [configuración
de pruebas](../wine/README.md#repetición) y repetir con ambas resoluciones.

Pasaron las 256 pruebas Rust del workspace con rust-analyzer, una del
laboratorio, 407 de Python y 17 de CTest en Linux. También pasaron formato,
Clippy, arquitectura, actionlint y las pruebas de ventana, edición y entrada
en Xvfb y Weston anidado. P06 sigue parcial. Quedan las sesiones físicas de Linux, macOS
Intel y Apple Silicon y Windows 11, incluidos los métodos de entrada,
los lectores de pantalla y las fuentes reales de cada equipo.

## Primera matriz nativa

La [ejecución 52911046055](https://github.com/titoluyo/vrs/actions/runs/52911046055)
validó en conjunto la tabla de atajos, los separadores y la composición de
`d99dfb6ede9b76792864c75e261caea89723f5ef`. Se solicitaron los paquetes
internos con `packages=true`. Pasaron los cuatro trabajos de Rust,
incluida la integración con rust-analyzer. Qt 6.8.2 pasó CTest, instalación
e inspección en Linux y ambos Mac. En Windows MSVC falló
[navegación](../columns/README.md#mínimo-del-explorador-en-windows).
No se llegó a empaquetar en ese trabajo. Las comprobaciones de geometría
usan `offscreen`. El recorrido entre monitores se añadió posteriormente.

En ambos Mac pasaron las pruebas de AppKit, el arranque reubicado y la
extracción desde los tar.gz en una ruta Unicode. Se verificaron dos pares
por destino con los mismos ejecutables y la misma huella de índice.
El editor Qt guardó el documento temporal. La recuperación interactiva
con egui y la instalación en otra máquina quedan pendientes.

| Trabajo | SHA-256 de packages.json |
|---|---|
| [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52911046055/job/163808437187) | `7f9a041071fcf87a7d25508684806c7283bc5624b37f0863228459620c8898fa` |
| [Intel](https://github.com/titoluyo/vrs/actions/runs/52911046055/job/163808437212) | `e05b5bc757df4fc6a994d95fa92fb8c02f9ab4af0f2c2bb191a49cf8fc58bcf3` |

Tras finalizar, `python3 scripts/ci_usage.py 52911046055` contó 34 minutos
redondeados entre los diez trabajos. El cómputo en runners estándar del
repositorio público es gratuito. No hay artefactos publicados. La caché
consultada antes y después mantuvo 13 entradas y 3 157 503 083 bytes.
