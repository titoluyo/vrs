# 7.6G · Elegir la sangría en P06

Al pulsar **Spaces** o **Tab Size**, Qt abre el selector encima del
editor. La primera lista ofrece siete acciones. Las tres primeras abren
una segunda lista con anchos de 1 a 8. Se admite búsqueda, selección con
flechas o ratón y cancelación con Esc. Fin mueve el cursor del campo y
conserva la opción elegida. Al confirmar, el foco vuelve al editor.

El [puente](../../../crates/qt-bridge/src/picker/indent.rs) asocia cada
opción a una vista y una generación de resultados. El [editor](../../../crates/editor/src/indent.rs)
aplica preferencias por documento. Cambiar solo el ancho conserva el
modo de inserción. Las preferencias manuales duran hasta cerrar la última
vista. El ancho configurado es cuatro. La detección automática conserva
el muestreo y los candidatos 2, 4 y 8 de la [prueba anterior](../spaces/README.md).
Quedan pendientes los ajustes por lenguaje y el resto de las reglas de
detección y búsqueda de VS Code.

El recorte de espacios y tabuladores finales usa un lote de edición para
el archivo completo. Respeta los grafemas y deja intactos los espacios
que forman parte de un grafema mayor. Si hay una línea de espacios entre
un CR y un LF aislados, conserva dos saltos como CR seguido de CRLF.
Ctrl+Z restaura los bytes originales en un paso si el lote cabe en el
historial. El recorte y la conversión son síncronos.

## Reproducción en Linux

Preparar el [perfil de paridad](../../README.md). Ejecutar en Bash desde
la raíz con el [binario de Qt](../../../qt/README.md#construcción-nativa).
Para obtener tres referencias, repetir en directorios nuevos con
`code "$CODE"` en lugar de `qt target/qt/vrs-qt`. Añadir `--container`
solo cuando sea necesario para la referencia en un entorno aislado.

```bash
out=$(mktemp -d)
export VRS_PRIVATE_XVFB=1
for mode in x11 wayland; do
    args=()
    if [[ $mode == wayland ]]; then args+=(--wayland); fi
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py qt target/qt/vrs-qt "$out/$mode" --status "${args[@]}" &&
        cmp parity/phase76g/indent-width/code.json "$out/$mode/states.json" || exit 1
done
```

El [recorrido](../../indent.py) abre un archivo UTF-8 con CRLF, acento,
emoji y blancos finales. Comprueba la lista antes de enviar las teclas.
En la primera selección se pulsa Fin e Intro, en las demás se filtra por
número. Tras cada elección se pulsa Tab al principio, se guarda, se deshace
y se vuelve a guardar. Se repite con tabuladores de ancho 3. La última
acción recorta los blancos y comprueba la recuperación. Se comparan
[diez guardados](code.json) y diez restauraciones byte a byte.

El ensayo con carga simultánea produjo un inicio tardío del proyecto
y teclas enviadas antes de que la referencia cambiara de lista. Se
descartaron las ejecuciones incompletas. La prueba comprueba la fila
seleccionada, la aparición de la octava opción y, en VS Code, la carga
del tema del perfil antes de enviar la primera tecla.

## Resultado del selector

En Xvfb y en Sway anidado, las tres repeticiones completas de VS Code
1.151.1 y cada una de las dos versiones de Qt guardaron los mismos
bytes en los diez casos y restauraron el original en los diez Ctrl+Z.
El ejecutable de `8d76a29` abría un menú nativo. La prueba se detuvo
al no encontrar la primera lista y no envió las teclas del selector.

La [comparación RGB](pixels.csv) usa ventanas de 1280 × 800. En cada
perfil se toma la primera referencia completa y se cuenta con
[`changed_pixels`](../../compare.py) cada píxel distinto en cualquier
canal. Se incluyen el cuadro completo y la región del selector, desde
(340, 6) hasta (942, 209) para las acciones y (942, 231) para los anchos,
con esquina inferior derecha excluida. La columna `max_ref` es el máximo
de las tres diferencias por pares de la referencia.

| Lista | Píxeles | Antes | Qt 6.8.2 y 6.10.3 | Diferencia |
|---|---:|---:|---:|---:|
| Acciones | 122 206 | 122 194 | 10 137 | 8,30 % |
| Anchos | 135 450 | Sin lista | 4 196 | 3,10 % |

Los conteos del selector coincidieron en ambos perfiles. En X11, al
comparar directamente las versiones de Qt, variaron 14 píxeles de la
barra del cursor de texto en la lista de acciones. Las demás regiones
del selector coincidieron entre versiones. La referencia varió hasta
18 píxeles en la primera lista y hasta 121 293 en la segunda. Se
capturaron cuadros de la transición de apertura con distinta intensidad.
Persisten diferencias de tipografía, contorno y sombra. La segunda
medición sirve para diagnóstico y no acredita paridad visual.

Huellas SHA-256 de los binarios en Linux x64.

| Programa | SHA-256 |
|---|---|
| Code | `1211cf04b2b83bd76856e971817272d6a2da79458b8eb6702261762e656b2bae` |
| Qt anterior | `1964cd05d6e25f3a4d9abbb5b7e00005495e8df220ff0617a8564011277b0848` |
| Qt probado con ambas bibliotecas | `35df5df897e9fe0a48007609efddf3547d932d3f1967b107fa76c0304f0e6174` |

## Coste del índice

En x64, el [resumen de columnas](../../../crates/core/src/columns.rs)
pasa de 32 a 80 bytes por bloque. Se comparten el prefijo y el sufijo
sin tabuladores. Solo se acumula por ancho el avance hasta la última
parada. Un bloque apunta a 4096 bytes de texto y termina en un límite
de grafema. Para 2560 bloques, los 48 bytes adicionales representan
120 KiB de datos, sin incluir capacidad libre del vector. El cambio de
ancho no reconstruye el índice. La [prueba progresiva](../../../crates/core/tests/progressive.rs)
comprueba la columna para los ocho anchos antes y después de editar y
deshacer, sin avanzar el prefijo indexado.

En Linux x64 con Rust 1.101.0 se comparó `8d76a29` con esta entrega.
En cada revisión compilar `cargo build --locked --release -p vrs-core --example measure`
y ejecutar `taskset -c 2 target/release/examples/measure archivo advance`.
Para cada archivo UTF-8 se repite el patrón completo tantas veces como
quepa en 10 MiB y se completa con puntos ASCII.

- `ascii` usa `let x = 123;\n`.
- `rows` usa `a\té\t👩🏽‍💻\t東京\t🌍\r\n`.
- `long` usa el mismo patrón Unicode sin CRLF.

Se descarta un par de calentamiento y se alterna el orden de los procesos,
empezando por la versión nueva en el primer par medido. Cada proceso
completa el índice en tandas de ocho bloques y deshace 40 inserciones
verificando el original. Medianas de [diez pares](measure.csv), con
p50 y p95 por proceso en microsegundos y pico VmHWM en KiB.

| Archivo | Índice ms | Inserción p50 µs | Inserción p95 µs | Pico KiB |
|---|---:|---:|---:|---:|
| ASCII | 11,22 → 10,97 | 227 → 242 | 642,5 → 812,5 | 11 698 → 11 868 |
| Unicode con CRLF | 123,08 → 116,24 | 273 → 275,5 | 1001,5 → 852 | 11 698 → 11 868 |
| Unicode en una línea | 115,78 → 112,80 | 254,5 → 260 | 906,5 → 700 | 11 698 → 11 874 |

En una [repetición de 30 pares ASCII](ascii.csv), el p95 pasó de 521,5
a 443,5 µs y el p50 de 233,5 a 235 µs. La subida inicial del p95 no se
repitió. Hay dispersión en la máquina compartida, con un máximo de
101,67 ms al indexar ASCII en la revisión nueva y 15,73 ms en el control.
Los picos de memoria sí subieron en ambas series. Este ensayo del núcleo
no mide la latencia de la interfaz, el recorte ni el rendimiento en GPU.

## Comprobaciones adicionales

Pasaron formato, Clippy con características opcionales, las 261 pruebas
del workspace con rust-analyzer, la prueba de lab75, la arquitectura,
actionlint y 420 pruebas Python. En Linux pasaron los 19 casos de CTest
con Qt 6.8.2 y 6.10.3. Se repitieron navegación y entrada con xcb en Xvfb
y Wayland en Weston. Con ambas bibliotecas, los 46 pasos generales
coincidieron en estado con las tres referencias de cada perfil de Xvfb y
Sway. Cada captura RGB y cada informe de regiones coincidieron con los
de `8d76a29`. Siguen abiertas las diferencias visuales de P01 a P06.

La compilación cruzada MinGW x64 pasó la inspección de instalación.
Las pruebas de ventana, entrada, navegación y edición pasaron bajo Wine
en una ruta Unicode. Faltan las pruebas físicas del selector, los
lectores de pantalla y la validación de los [cinco destinos](../README.md).

## Foco y lectura de las listas

Con `dcf16f3` se observó que Orca decía «Select Action» después de
«Select Tab Size for Current File» y viceversa al reabrir las acciones.
Las nueve consultas de AT-SPI conservaban la selección y el botón
correctos. La [prueba de navegación](../../../qt/navigation_test.cpp)
reprodujo el problema al consultar el nombre del campo en el momento
exacto en que recibía el foco. El [selector](../../../qt/picker.cpp)
prepara el nombre y el texto de ayuda antes de mostrar el campo. Al
cerrar una lista se evita vaciar una descripción que ya está vacía.
Qt 6.8.2 podía emitir el texto de ayuda de la lista anterior al hacerlo.

En la [sesión privada de Sway](../orca/sway/README.md#repetición)
con Qt 6.8.2, Orca 51.2 y eSpeak NG ejecutar en serie, con una carpeta
nueva por muestra.

```sh
VRS_INDENT=1 sh parity/orca_wayland.sh target/qt/vrs-qt target/lector-sangria-1
```

La [sonda](../../atspi_indent.py) activa el botón mediante la acción
Press de AT-SPI. Cambia de cuatro espacios a tabuladores de ancho tres,
vuelve a elegir espacios y cancela antes de confirmar. Comprueba el
indicador y el foco al abrir ambas listas, la selección de `one`, el
cursor en 3 y los bytes del archivo. Coteja los anuncios de Orca con
la finalización y la señal PCM del sintetizador. La salida se captura
sin altavoces. Falta la escucha con lectores de pantalla en equipos reales.

En el control de `dcf16f3` se oyeron en la señal sintetizada tres
nombres de la lista anterior. En dos ensayos iniciales del binario
corregido se eliminaron los tres anuncios obsoletos. En uno la selección
inicial interrumpió el saludo del editor. Se añadió una espera de dos
segundos tras ese anuncio en el guion de prueba. En las tres repeticiones
siguientes coincidieron los [nueve estados y los trece mensajes](reader.json),
con voz completa en los 39 casos. Se repitió también el
[recorrido de la paleta](../command-reader/README.md) con resultado correcto.

Con Qt 6.8.2 y 6.10.3 pasaron los 19 casos de CTest y las pruebas de
ventana, navegación y entrada en Xvfb y Weston anidado. Las mismas tres
pruebas pasaron con MinGW bajo Wine. En Xvfb y Sway anidado las cuatro
series de 46 pasos conservaron estado, capturas e informes de regiones
frente a `dcf16f3`. Pasaron arquitectura, actionlint y 425 pruebas Python.
El código Rust se mantuvo en la revisión validada en la primera matriz.

## Recuperación en Debian 13.8

Se [empaquetó](../README.md#repetición-en-debian-13-x64) dos veces la
revisión `cb539b7` a partir de los mismos binarios de Linux x64. Los dos
directorios coincidieron byte a byte, incluido el [índice de los paquetes](packages.json)
con SHA-256 `96d4670ae55ef84d25451e460fdc446cd39f266a260305601959d2a78877e4d5`.
Se verificó la instalación y la reubicación de Qt 6.8.2 en contenedores
Debian sin SDK, sin red externa y con sistema raíz de solo lectura.
El primer intento se interrumpió antes de arrancar el contenedor por
falta de espacio en el anfitrión. Se liberó caché de los perfiles de
prueba y se repitió el ensayo.

En Xvfb y Weston anidado, Qt abrió y guardó el archivo, egui lo editó y
Qt volvió a abrirlo y recuperó el primer guardado. Se probó el egui de
la misma revisión y el paquete conservado de `c6fa4dc`. Los [cuatro
recorridos](recovery.json) produjeron 6786, 6787 y 6786 bytes. En cada
uno coincidieron los hashes del primer y el último guardado y los tres
procesos se cerraron con código cero. Esta prueba cubre los documentos
guardados y deja fuera las ediciones pendientes en memoria.

Para repetir, seguir la [preparación de Debian](../debian13/README.md#repetición)
y conservar los dos directorios de candidatos con sus índices originales.

```bash
bash packaging/debian13/check.sh target/candidatos
bash packaging/debian13/check.sh target/candidatos --fallback target/anteriores
```

Tras los cambios de accesibilidad se repitieron las cuatro series de
`--status` con idénticos bytes. También pasaron los doce gestos de
[cierre de pestañas](../middle-close/CLIP.md) con Qt 6.8.2 y 6.10.3
en Xvfb y Sway. La serie de 6.10.3 se reinició tras liberar espacio.
