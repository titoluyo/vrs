# Archivos arrastrados desde otra aplicación

En Debian 13 x64 con Qt Widgets 6.8.2 se usó el mismo [emisor de
URL](../../qt/drop_source.cpp) en todos los ensayos. Solo ofrece copiar
y nunca escribe ni elimina los archivos. La ventana recibe el gesto desde
otro proceso. Las pruebas de eventos dentro de Qt se ejecutan por separado.

## Protocolo

1. Abrir `start.txt` con el contenido `123` y CRLF. Escribir `z` al inicio
   sin guardar. Soltar un archivo con espacios, acento y caracteres japoneses.
2. Soltar dos archivos juntos. Comprobar que el primero queda seleccionado.
3. Volver a soltar el archivo inicial. Comprobar el indicador de cambios.
   Devolver el foco a la ventana y guardar con Ctrl+S.

En cada paso se verifican el título y los hashes de los siete archivos
del proyecto. Antes del guardado deben permanecer intactos. La única
escritura esperada es `z123` y CRLF en el documento inicial. El SHA-256
resultante es `1d977de1ab8c9a61300e00668bd5a118a16d167192f3a6c94832e8f0118b2d18`.

## X11

Tres perfiles nuevos por aplicación en Xvfb a 96 ppp. Los títulos de
[VS Code 1.151.1](drag/code-1/result.json) y [VRS](drag/qt-1/result.json)
indican el mismo archivo activo y el mismo estado de modificación en los
tres pasos. Los hashes de partida y llegada coinciden. Las tres franjas
por paso son idénticas dentro de cada aplicación. Se midieron los píxeles
RGB distintos en el rectángulo de 980 × 32 desde (0, 35) sin realinear.

| Pestaña seleccionada | VS Code | Qt | Píxeles distintos de 31 360 |
|---|---|---|---:|
| á Uno 東京.txt | [Paso 1](drag/code-1/1.png) | [Paso 1](drag/qt-1/1.png) | 16 057 |
| segundo.txt | [Paso 2](drag/code-1/2.png) | [Paso 2](drag/qt-1/2.png) | 19 064 |
| ● start.txt | [Paso 3](drag/code-1/3.png) | [Paso 3](drag/qt-1/3.png) | 16 139 |

El orden visible de las cuatro pestañas coincide. Al abrir un archivo
suelto Qt muestra el explorador y desplaza la primera pestaña. También
difieren el ancho, los iconos y la separación del indicador de cambios.
La comparación se limita a la franja medida.

## Wayland

[El emisor y el editor](drag/wayland-1/result.json) usan el complemento
Wayland sin DISPLAY ni XAUTHORITY. Weston anidado con desktop-shell y
Pixman recibe la entrada del Xvfb privado. La sonda localiza los interiores
de las ventanas según sus colores en Fusion y el tema oscuro. Comprueba la
acción de copia, la solicitud de text/uri-list, la recepción de cada
wl_data_device.drop y el final de la transferencia en las trazas del
protocolo. Los registros temporales se descartan. Se comprueba el título
publicado por xdg_toplevel. El recorrido devolvió los mismos resultados en
tres ejecuciones de Qt.

Durante la preparación, la búsqueda del compositor por título y un segundo
gesto antes de estabilizarse el emisor agotaron sus esperas. También falló
un guardado tras cerrar el emisor sin devolver el foco explícitamente.
La sonda final hace clic en la zona de edición para reactivar la ventana.
Queda por comprobar el foco automático con gestores reales. Faltan la
referencia Wayland de VS Code, las pruebas con gestores de archivos y
portales de escritorio, macOS y Windows 11.

## Casos locales y límites

La [prueba de Qt](../../qt/drop_test.cpp) cubre dos grupos, carpeta, ruta
ausente, composición IME simulada, URL remota, operación de movimiento y
conservación de cambios en otra vista. Se ejecutó junto con las otras ocho
pruebas en offscreen, X11 sobre Xvfb y Wayland sobre Weston. Las pruebas
de Rust cubren lotes mixtos, vistas obsoletas, paleta, cierre y atajos
pendientes. Una carpeta sustituye el proyecto y conserva las pestañas.
Si llegan varias carpetas gana la última válida. Falta contrastar esta
decisión con la gestión de espacios multirraíz de VS Code. No se implementó
el traslado de pestañas entre ventanas.

## Archivos sueltos

Tras las mediciones de `be17c6a` se ocultó el explorador al iniciar con
archivos sin carpeta. Al abrir un proyecto vuelve a mostrarse. Una vez
visible la ventana, abrir otro archivo respeta la elección del usuario.
Se reservó más espacio para el cierre de cada pestaña. El botón identifica
el archivo y expone una descripción accesible si tiene cambios pendientes.

Se repitieron los tres ensayos X11 con el [nuevo binario](standalone/flow/meta.json)
sobre la misma revisión base. Se conservaron los títulos y los hashes de
los siete archivos. Se reutilizaron las mismas tres referencias del cuadro
anterior. Las tres repeticiones de cada paso coinciden píxel a píxel.

| Paso | Antes | Tras ocultar el explorador y ajustar pestañas | Diferencia final |
|---|---:|---:|---:|
| Archivo Unicode | 16 057 | [3 481](standalone/qt-1/1.png) | 11,10 % |
| Dos archivos | 19 064 | [4 555](standalone/qt-1/2.png) | 14,52 % |
| Regreso al documento modificado | 16 139 | [4 411](standalone/qt-1/3.png) | 14,07 % |

Se conservan diferencias de tipografía, iconos de actividad y controles a
la derecha de las pestañas. Se repitió una vez el recorrido de
[Wayland](standalone/wayland-1/result.json) y la [selección entre ventanas
X11](standalone/selection.json). En las pruebas nativas de Qt se repitió el
arranque del caso de extensiones tras un fallo de conexión de xcb a Xvfb.

### Control con proyecto abierto

Los [46 pasos con proyecto](standalone/flow) coinciden con las tres
referencias en los campos de `check_state.py --qt-input`. La mediana de
píxeles distintos de [ventana completa](standalone/results.csv) queda en
11,14 % como en 7.6F. De las [324 medidas regionales](standalone/regions.csv),
46 corresponden a la franja de pestañas y ruta, que aquí incluye los 22 px
de navegación. Su mediana pasó del 8,73 % al 8,67 %. La diferencia bajó
en 13 pasos, se mantuvo en 7 y subió en 26. La mayor subida, 0,26 puntos,
se observó en [P03 al abrir C](standalone/flow/P03/C.png). Siguen pendientes
el ajuste de las pestañas cortas y la tabla de atajos de P06. Los seis
casos conservan la clasificación parcial.

Pasaron 109 pruebas del workspace con rust-analyzer, una de laboratorio
Rust y 55 de Python, formato, Clippy, arquitectura y actionlint. Las nueve
pruebas Qt pasaron en offscreen, X11 sobre Xvfb y Wayland anidado.
Las comprobaciones cruzadas de macOS y Windows excluyen el puente nativo.
Se mantienen los avisos de notify por una ruta ausente durante las pruebas
del servidor y de compatibilidad futura de block 0.1.6 en macOS.

## Repetición

Preparar el [perfil X11](../README.md) y compilar Qt en release con
BUILD_TESTING activo. Instalar también Weston con desktop-shell y el
complemento Wayland de Qt. Si un contenedor aislado lo requiere añadir
`--container` solo al comando de Code. Usar directorios nuevos. Para el control con proyecto repetir las órdenes de
[7.6F](../phase76f/README.md#repetición) desde `parity/x11.py` en una
carpeta nueva. Los mapas de diferencias se regeneran con `parity/compare.py`
a partir de las capturas almacenadas.

```sh
for n in 1 2 3; do
    python3 parity/drop.py code "$CODE" target/qt/drop-source "target/drag/code-$n"
    python3 parity/drop.py qt target/qt/vrs-qt target/qt/drop-source "target/drag/qt-$n"
    python3 parity/drop.py qt target/qt/vrs-qt target/qt/drop-source "target/drag/wayland-$n" --weston "$(command -v weston)"
done
```
