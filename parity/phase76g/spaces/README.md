# 7.6G · Sangría por documento en P06

El archivo de prueba tiene dos niveles de espacios, una línea vacía,
acentos, un emoji y CRLF. En [Qt de c1ceea0](before.json), 11 de los 12
guardados y 8 de las 12 copias divergían de [VS Code 1.151.1](code.json)
en Xvfb. El último deshacer tampoco recuperaba los bytes iniciales.
En el nuevo Qt coincidieron los doce guardados y las doce copias tanto
en Xvfb como en Sway 1.10.1 anidado con XWayland desactivado. El archivo
con [tabuladores](../indent/code.json) conservó sus resultados en los
dos perfiles.

## Qué se mide

El [recorrido](../../indent.py) escribe el JSON de bytes y portapapeles
antes de exigir la restauración final, para poder analizar un fallo.
En Sway dos intentos iniciales de Code fallaron en la comprobación
de foco o título, en `undo_part` y `outdent`. La sonda ahora distingue
ambos datos y admite hasta tres segundos para que desaparezca la marca
de cambios en el mismo documento con foco. Tres ejecuciones de Code en
cada perfil generaron el mismo JSON de referencia.

Para reproducirlo, preparar el [entorno](../../README.md) con un
directorio de salida nuevo por ejecución. Usar el ejecutable real de
Code con `code "$CODE"` en lugar de `qt target/qt/vrs-qt` para los
controles. Añadir `--container` solo a Code si el contenedor aislado lo
requiere. Omitir `--spaces` para el ejemplo con tabuladores.

```sh
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/indent.py qt target/qt/vrs-qt target/spaces-x11 --spaces
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
  python3 parity/indent.py qt target/qt/vrs-qt target/spaces-wayland --spaces --wayland
cmp parity/phase76g/spaces/code.json target/spaces-x11/states.json
cmp parity/phase76g/spaces/code.json target/spaces-wayland/states.json
```

## Límites del modelo

Al abrir, Rust muestrea hasta 64 KiB y mil líneas no vacías. Compara
líneas con tabulador inicial y líneas con al menos dos espacios. Para
los espacios usa los cambios de profundidad de 2, 4 u 8. Sin evidencia
usa cuatro espacios. Se puede cambiar la elección desde la barra de
estado sin editar el texto, perder la selección ni invalidar el índice.
Los grupos que muestran el mismo documento comparten la preferencia.
El resumen de columnas usa dos enteros adicionales por bloque, 16 bytes
en x64 con un objetivo de 4096 bytes de texto por bloque.

P06 sigue parcial. Las sangrías mixtas o poco frecuentes pueden requerir
ajustes manuales. Faltan otros anchos, conversión explícita de espacios y
tabuladores, preferencias persistentes y sangría automática al pulsar
Intro. El menú de Qt aún difiere del selector de la referencia.

## Regresión de escritorio

Los 46 pasos de P01 a P06 pasaron contra los tres controles de cada
perfil. Se conserva la traza de P06 en [X11](x11/trace.json) y
[Wayland](wayland/trace.json). Los metadatos de [X11](x11/meta.json)
y [Wayland](wayland/meta.json) identifican la base del árbol de trabajo
anterior al commit y el SHA-256 real del ejecutable ensayado.
La comparación visual general usa el proyecto habitual de paridad.
El ensayo específico con dos espacios compara texto y portapapeles.

Los CSV de control de c1ceea0 coincidieron byte por byte con los del
[ensayo de desplazamiento](../scroll/README.md). Al cambiar el ancho de
tabulación se descarta el ancho horizontal obsoleto. Sin esa corrección
aparecía una barra de desplazamiento incluso al arrancar sin archivo.
La única región cuyas métricas cambian en la versión final es la barra
de estado, en 45 de 46 pasos por perfil.

| Porcentaje de píxeles diferentes de Code | Xvfb, antes → ahora | Sway, antes → ahora |
|---|---:|---:|
| Mediana de la ventana | [10,745 → 10,738](x11/results.csv) | [11,687 → 11,681](wayland/results.csv) |
| Mediana de la barra de estado | [4,723 → 4,580](x11/regions.csv) | [7,112 → 6,960](wayland/regions.csv) |
| Barra en P06 con selección | 6,531 → 6,563 | 13,621 → 13,469 |

La selección en X11 empeora ligeramente. La composición del indicador
de lenguaje, la tipografía y los controles de la derecha aún difieren.

| Perfil | Referencia | Control | Qt | Diferencias |
|---|---|---|---|---|
| X11 | [Code](../../linux/ref1/P06/selection.png) | [antes](x11/before.png) | [ahora](x11/selection.png) | [mapa](x11/diff.png) |
| Wayland | [Code](../sway/ref1/P06/selection.png) | [antes](wayland/before.png) | [ahora](wayland/selection.png) | [mapa](wayland/diff.png) |

## Coste del índice

En Linux x64 se compiló `cargo build --locked --release -p vrs-core --example measure`
en ambas revisiones y se ejecutó `taskset -c 2 ruta/measure archivo advance`.
Se repitió cada patrón UTF-8 hasta completar 10 MiB, rellenando el resto
con puntos. El patrón Unicode fue `a\tb e\u0301 🌍月🧑‍💻\r\n`, el de
una línea fue `東京🌍e\u0301 🧑‍💻 ` con espacio final y el ASCII fue
`let x = 123;\n`. El ensayo mide el núcleo, sin detección de sangría
del editor ni dibujo de Qt. Verifica también que deshacer las 40
inserciones restaure el archivo.

Medianas de [diez pares alternados](times.csv) por archivo. Cada
proceso informa su p95 de inserción y su pico VmHWM. El índice se
avanza de ocho en ocho bloques hasta completar el documento.

| Archivo | Apertura ms | Índice ms | Inserción p95 ms | Pico KiB |
|---|---:|---:|---:|---:|
| Unicode y tabuladores | 26,37 → 30,54 | 121,76 → 127,24 | 1,381 → 1,084 | 11722 → 11710 |
| Unicode en una línea | 25,80 → 26,94 | 124,96 → 122,62 | 1,179 → 1,177 | 11706 → 11714 |
| ASCII | 16,82 → 16,67 | 12,11 → 13,93 | 0,880 → 0,691 | 11718 → 11714 |

Indexar tardó unos 5,5 ms más con tabuladores y 1,8 ms más con ASCII.
El pico del proceso no permite aislar la reserva del índice. El entorno
es compartido y los resultados fluctúan. En una [primera serie](busy.csv)
de seis pares durante las pruebas de Wine y Qt, el p95 mediano con
tabuladores pasó de 1,76 a 3,15 ms. La tabla usa la segunda serie sin
esa carga de Wine. Estas cifras no acreditan el presupuesto nativo de G.

## Validación por plataforma

Pasaron formato, arquitectura y Clippy con todas las características,
177 pruebas del workspace con las integraciones reales, una de lab75
en Rust, 173 de Python y los 15 casos de CTest en Linux x64. Se conserva
el aviso de compatibilidad futura de la dependencia `block 0.1.6` al
comprobar macOS. Se comprobó Rust sin el puente Qt para macOS Intel,
Apple Silicon y Windows MSVC. Esas comprobaciones no ejecutan los
binarios en sus sistemas de destino.

En Debian 13 x64, Qt 6.8.2, la instalación reubicada en una ruta Unicode
arrancó con entorno limpio en offscreen y Xvfb. En Weston anidado, la
máquina no tenía el complemento Wayland en la ruta de sistema. Falló el
arranque con entorno limpio y pasó `--check-install` al indicar el
directorio de complementos del SDK. Falta repetir la instalación en
[Omarchy](../../../packaging/arch/README.md) y validar el escritorio real.

En Wine, una primera ejecución del puente devolvió 101 sin conservar
la salida de Rust. Se corrigió el diagnóstico de errores del lanzador.
Al repetir, el puente pasó y se detectó una suposición de la prueba de
navegación. Con la fuente proporcional C059, «a» y dos espacios ocupaban
8 píxeles. La posición física después de «a» y un tabulador podía ser
la misma para anchos 2 y 4. Se verifica el movimiento entre 4 y 8 y
la restauración exacta al volver a 4. El modelo y el recorrido específico
de dos espacios verifican por separado las columnas lógicas.

Pasaron las diez pruebas de ventana en cada sesión gráfica de Linux
(Xvfb y Weston anidado). Se probaron contraste, entrada, arrastre,
ventana, edición, navegación, búsqueda, extensiones, lenguaje y composición
de líneas. La ejecución de Wayland usó el complemento del SDK.

En el [ensayo cruzado con MinGW x64 y Wine 10](wine.json) pasaron
33 pruebas del puente con rust-analyzer, las once suites de Qt,
las cuatro escalas de geometría, tres arranques del paquete y tres
recorridos Qt → egui → Qt. Wine usó FreeType. Quedan pendientes la
instalación con MSVC, las sesiones nativas de Windows 11 y macOS y las
pruebas de accesibilidad y rendimiento en los cinco destinos. Se
mantiene egui como vía de recuperación hasta cumplir los criterios de G.
