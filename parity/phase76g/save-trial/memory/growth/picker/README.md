# Coste de crear Acceso rápido al primer uso

Se conserva la construcción actual. En Xvfb el prototipo redujo la RSS
inicial en 1,17 MiB. Tras el primer uso quedaron 0,06 MiB de diferencia
con intervalos solapados y la primera apertura tardó más en los ocho pares.
El ensayo no mide el tiempo de arranque ni explica la diferencia en Cocoa.

## Prototipo de laboratorio

Base `0ff7181`, Linux x64, Release, Qt 6.8.2, xcb, Xvfb a 1440 × 960
y 96 ppp. Se enlazaron dos binarios con el mismo código Rust. En copias
locales de window.cpp, dialogs.cpp y drop.cpp se inicializó el puntero
picker a nullptr, se comprobó que existiera antes de consultar isVisible
y se construyó con los mismos argumentos justo antes del primer start.
El objeto se conservó hasta destruir la ventana. No se integró esa variante.

## [Memoria del árbol](memory.json)

Se usó el [ensayo con filtro verificado](../README.md#verificación-del-filtro)
solo con los dos archivos vacíos, cuatro procesos por versión alternando
el orden. Se muestran las medianas por versión en MiB. Cada proceso
aporta la mediana de diez lecturas por columna. Las huellas de las dos
otras cargas del generador se incluyen como metadatos, sin abrirlas.

| Construcción | a.txt | Tras abrir z.txt | Intervalo final |
|---|---:|---:|---:|
| Actual | 34,42 | 34,90 | 34,87–34,91 |
| Diferida | 33,25 | 34,84 | 34,80–34,93 |

## [Tiempo hasta ver la fila](latency.json)

Otra serie con los mismos ejecutables, un solo archivo a.txt vacío por
carpeta y el tamaño de ventana inicial. Ocho procesos nuevos por versión
en el orden del JSON. Tras enfocar y esperar 600 ms se envió Ctrl+P por
XTest. Se midió con reloj monotónico desde el envío hasta el primer
cambio de píxeles de la fila del resultado (x=470, y=53, 90 × 10).
Se comprobó que el cambio persistiera tras 180 ms y que Escape restaurase
la región tras otros 170 ms. Se repitió dos veces en el mismo proceso.
Las cifras son medianas en ms. La lectura de pantalla incluye el coste
del sondeo y no mide la presentación en un monitor físico.

| Construcción | Primera | Intervalo de la primera | Segunda | Tercera |
|---|---:|---:|---:|---:|
| Actual | 15,91 | 11,91–23,58 | 7,41 | 6,82 |
| Diferida | 30,54 | 26,19–42,91 | 7,62 | 7,55 |
