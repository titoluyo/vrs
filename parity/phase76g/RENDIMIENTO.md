# Rendimiento de edición en Xvfb

La [matriz de Xvfb y Sway con los binarios de P04](compare-groups/MATRIZ.md)
completó las 24 condiciones con los dos temas y las tres rondas.

La [repetición piloto tras los cambios de grupos](compare-groups/README.md)
incluye los máximos de tecla por proceso en Xvfb y Sway.

Ensayo de Linux x64 con renderizado por software. Las tres aplicaciones
usan la misma máquina, el mismo tamaño de ventana (1280 × 800) y una
pantalla privada de 1440 × 960 a 96 ppp. La prueba mide la respuesta
observable del servidor X. Quedan fuera la presentación del monitor,
el compositor de un escritorio real y la GPU física.

Para repetir la serie de documentos con Qt en los cinco destinos,
usar [steady-bench](steady/README.md). Las dos pruebas comparten
los documentos y la medición del árbol de procesos. Se diferencian
en las teclas y en el punto de observación de la respuesta.

El [ensayo posterior con la rueda de Qt](scroll/RUEDA.md) compara
el desplazamiento por líneas con la nueva geometría de P05 en Linux.
El punto de medida es la llegada a la fila de destino. La prueba de
AvPág de esta página mide el primer cambio en pantalla.

El [ensayo posterior de la caché de glifos](glyphs/README.md) repite la
contraprueba de líneas largas en Xvfb y Sway. La retención de segmentos
por las filas visibles que se describe más abajo corresponde al control.

El [ensayo del texto visible](rows/README.md) mide después el coste de
calcular las posiciones de todas las filas durante el repintado. Ambos
ejecutables incorporan la caché limitada de glifos.

## Diseño previo a la comparación

- Tres rondas por condición. El orden pasa de egui, VS Code y Qt a
  VS Code, Qt y egui y después a Qt, egui y VS Code. Cada turno consta
  de un proceso con perfil nuevo y otro con perfil reutilizado. Se vuelve
  a escribir la entrada original antes de cada arranque. Las cachés del
  sistema operativo permanecen activas. El arranque con perfil nuevo
  solo aproxima el arranque en frío de la aplicación.
- Compilaciones release de egui con Glow y de Qt Widgets 6.8.2, junto
  a [VS Code 1.151.1](../reference.json). El perfil base conserva las
  extensiones integradas de Code. Se repite con [Aurora](../../examples/aurora)
  en los tres. Se comprueba el fondo del editor antes de inyectar texto.
  El documento es de texto plano, por lo que se mide la carga declarativa
  y el tema. El ensayo excluye extensiones ejecutables y servidores.
- Seis archivos Unicode con CRLF. El número de fila usa seis dígitos y
  cada línea repite `café é 東京 🌍`. Se completa con puntos para lograr
  el tamaño exacto. Con 100 KiB y líneas de 65 536 bytes queda una segunda
  línea parcial. Los archivos largos de 100 KiB y 1 MiB caben en vertical.
  Se omite AvPág en ambos.
- Primera edición desde el lanzamiento hasta que el título indica
  cambios tras Ctrl+Inicio y Z. Incluye detección, foco y ajuste de la
  ventana. Para el tiempo de tecla se esperan 800 ms y se alternan X
  y Retroceso diez veces con 60 ms de pausa tras cada respuesta.
  Se observa la primera fila entre x = 520 y 819, y = 94 y 105, lejos
  del cursor. Se exige un cambio de al menos 32 niveles de gris en 100
  de los 3600 píxeles, con pausas de 2 ms entre lecturas. Se mide AvPág
  hasta el primer cambio visible de la fila. Esto no mide el final de
  una animación. Se exige que Ctrl+S guarde exactamente una `z` seguida
  de todos los bytes originales.
- CPU del árbol durante un segundo a partir de 400 ms sin entradas.
  Un núcleo ocupado equivale a 100 %. Puede incluir tareas de inicio o
  indexación aún pendientes y omitir hijos que terminen dentro del
  intervalo. Pico de la suma de RSS del árbol con muestreo cada 50 ms
  hasta el guardado. Puede contar páginas compartidas varias veces.
- Por condición se calculan las medianas de tres primeras ediciones,
  desplazamientos, porcentajes de CPU y picos de RSS. Cada p50 y p95
  usa las 60 teclas juntas, con mediana y rango más próximo para p95.
  Para determinar la variación de egui primero se resume cada proceso
  por separado y se toma el intervalo mínimo–máximo entre sus tres
  repeticiones. Se señalan los casos en que las tres repeticiones de
  Qt superan el máximo del control. Es una señal para investigar, sin
  equivalencia estadística ni garantía de cumplimiento de un presupuesto.

## Reproducción

Usar los [requisitos de X11](../README.md) más python-xlib y las
[compilaciones nativas](../../qt/README.md#construcción-nativa).
Ejecutar en una cuenta aislada, sin trabajo ni credenciales personales.
Solo en un contenedor desechable que lo requiera se puede añadir
`--container` para Code. Usar rutas de salida nuevas. El programa
permite retomar parejas pendientes en el mismo equipo si coinciden
los binarios, configuración y sonda. Para una serie nueva, usar otra ruta.

```sh
python3 parity/transition.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/serie
python3 parity/transition_report.py target/muestras.json --collect target/serie > target/tabla.md
python3 parity/varied.py target/qt/vrs-qt target/variado.json
```

El informe rechaza series incompletas, fuera de orden, con métricas
inválidas o que mezclen una prueba piloto con la matriz. Para reconstruir
la tabla a partir de las muestras basta con pasar el JSON a
`transition_report.py` sin la opción de recogida.

## Investigación de líneas largas

En el piloto de 10 MiB con Aurora, la indexación progresiva iba añadiendo
filas visibles. La versión inicial descartaba toda su geometría al editar.
El tiempo de una tecla alcanzó 4,98 s. En una ejecución instrumentada la
composición de una sola fila costó unos 190 ms y dibujarla unos 3 ms.
Se conservan las [muestras exploratorias](piloto.json) de dos procesos
por variante. En ese piloto se esperaban 400 ms y se comparaba la imagen
exacta tras cada retroceso. Los datos quedan separados de la serie principal.

1. Se reutilizan las filas de texto plano que conservan su contenido.
   Se vuelve a calcular el ancho horizontal incluyendo las filas reutilizadas.
   Si cambia la fuente o la pantalla se descarta la geometría. Los cambios
   de tema, lenguaje o sintaxis invalidan los formatos afectados.
2. [LineLayout](../../qt/line_layout.cpp) compone segmentos independientes
   para líneas largas sin formatos con dirección compatible. Se separan
   después de espacios antes de ASCII visible, desde el final. La vista
   puede reutilizar sufijos al editar al principio. Qt mantiene el cálculo
   de los glifos, las selecciones y las posiciones de cursor. En este
   ensayo se componía la línea entera si tenía controles bidireccionales,
   tabuladores, caracteres de derecha a izquierda o carecía de cortes
   adecuados. Un [ensayo posterior](row-widths/TABLAS.md) amplía los
   cortes a las paradas de tabulación.
3. El límite de la caché por vista es de 65 536 unidades UTF-16 de texto
   como claves. Las filas visibles mantienen vivos sus segmentos hasta
   salir de pantalla. Este límite excluye los costes de las estructuras,
   los glifos y la memoria de las filas en uso.
4. [La prueba de geometría](../../qt/layout_test.cpp) compara el resultado
   con un QTextLayout de línea completa, incluso tras vaciar la caché.
   Comprueba el ancho, las coordenadas, los puntos de inserción, el
   siguiente carácter, los píxeles con selección y el cursor. También
   comprueba que los casos que requieren contexto se mantienen completos.
   [La prueba de edición](../../qt/editing_test.cpp) verifica que al
   cambiar otra fila se conserva el ancho y que deshacer restaura la imagen.

## Resultados de la serie

La [tabla por condición](TABLA.md) resume [216 arranques y 4320 teclas](muestras.json).
Los 216 guardados conservaron los bytes esperados. Para los escenarios de
10 MiB con Aurora, perfil nuevo y líneas de 65 536 bytes se obtuvieron las
siguientes medianas y percentiles.

| Aplicación | Primera edición (ms) | p50 (ms) | p95 (ms) | AvPág (ms) | CPU (%) | RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| egui | 214,57 | 117,57 | 238,56 | 146,91 | 105,34 | 572,61 |
| VS Code | 3597,35 | 32,27 | 63,58 | 39,39 | 111,96 | 2277,61 |
| Qt | 130,65 | 15,54 | 24,82 | 43,37 | 0,00 | 51,59 |

El valor de CPU cero indica que el muestreo del proceso no detectó
actividad durante ese segundo. Los valores elevados de egui incluyen
el trabajo de Glow por software. La suma de RSS de Electron incluye
bibliotecas compartidas entre procesos y no representa memoria exclusiva.

La mediana del tiempo de tecla y del pico de RSS de Qt quedó por debajo
de egui en las 24 condiciones. En el caso de 1 MiB con líneas cortas,
Aurora y perfil nuevo se observó un p95 de 32,35 ms en Qt frente a
29,68 ms en egui, con intervalo del control entre 19,96 y 44,33 ms.
Ninguna de las métricas superó el máximo del control en las tres
repeticiones de una misma condición. Hay diferencias frente a VS Code,
entre ellas el desplazamiento y algunos p95 con perfil reutilizado.

### Límite de la mejora

El piloto de Qt con texto repetitivo y Aurora pasó de una mediana de
3249,98 ms a 436,20 ms al reutilizar filas y a 15,16 ms con segmentos.
El resultado depende mucho de la repetición. Para comprobar esa dependencia
se ejecutó una [contraprueba](../varied.py) de 10 MiB, con 160 filas de
65 536 bytes y números de fila y palabra en cada fragmento. En [tres
procesos nuevos de Qt](variado.json) con Aurora, la primera edición tomó
648,30 ms, el p50 fue 239,13 ms, el p95 350,52 ms y AvPág 1249,34 ms.
El pico mediano fue de 121,22 MiB. La composición de segmentos únicos de
cada fila visible sigue ocupando el hilo de interfaz, incluso para las
columnas fuera de pantalla. Esta serie adicional solo mide Qt y no permite
comparar esos resultados con egui o Code. Queda abierta la optimización
para textos con baja repetición.

La medición corresponde a la imagen de Qt identificada en las muestras.
Los [paquetes del primer ensayo de recuperación](packages.json) preceden
a estos cambios. Falta repetir la distribución y la recuperación con el
candidato final, ejecutar el resto de destinos y medir en GPU física.

## Comprobaciones locales

Pasaron las ocho pruebas de CTest con Qt 6.8.2, también con xcb en
Xvfb y con el cliente Wayland en Weston anidado. La prueba de geometría
usa una imagen en memoria, sin ventana física. En Weston, comparar la
vista completa durante un cambio de foco daba una diferencia transitoria.
La prueba de deshacer ahora compara los glifos de la fila editada fuera
del cursor. La prueba específica de composición sigue comparando el
cursor y la selección con Qt en la imagen completa.

Se ejecutaron las 106 pruebas del workspace, incluidas las de
rust-analyzer, una del laboratorio y 49 de Python. Pasaron formato,
Clippy, verificación de arquitectura, actionlint y las comprobaciones de
Cargo para Linux y, sin puente CXX, para ambos destinos de macOS y
Windows MSVC. Falta la compilación nativa del cambio en esos destinos.

## Composición progresiva de columnas

Se repitió la contraprueba después de cambiar el alcance de la composición
tipográfica. La comparación por parejas usa el ejecutable de `ddb01b5` como
control y la versión con cálculo progresivo como candidata. Difiere de la
matriz anterior en que compara dos ejecutables de Qt con Aurora y perfiles
nuevos. Hay cuatro rondas por variante, alternando cuál se ejecuta
primero. La [serie completa](columnas.json) contiene 16 arranques, 320
teclas y dos observaciones de 35 segundos.

La vista prepara el primer fragmento de cada fila que permite cortes
independientes. El dibujo, los clics, el cursor y las consultas de
accesibilidad piden más fragmentos cuando los necesitan. Un temporizador
continúa midiendo la parte que queda a la derecha para ampliar la barra de
desplazamiento. Espera 8 ms entre turnos y comprueba un presupuesto de
2 ms entre segmentos. Un segmento individual puede superar ese tiempo.
El cálculo permanece en el hilo gráfico y se detiene al ocultar la vista.
La anchura total tarda en estabilizarse. Fin y la restauración de columnas
lejanas pueden forzar trabajo síncrono. Las líneas que requieren contexto
completo conservan la ruta anterior.

Valores en orden control / candidato para archivos de 10 MiB y líneas de
65 536 bytes. Se aplica el mismo método que en la primera tabla, con
80 teclas por par de corpus y ejecutable.

| Texto | Primera edición (ms) | p50 (ms) | p95 (ms) | AvPág (ms) | CPU (%) | RSS hasta guardar (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Fragmentos distintos | 689,47 / 142,91 | 240,22 / 15,54 | 286,24 / 22,78 | 1101,14 / 41,61 | 40,58 / 26,61 | 121,46 / 56,98 |
| Repetitivo | 135,02 / 121,53 | 15,73 / 15,52 | 24,47 / 22,46 | 40,11 / 44,23 | 0,00 / 0,00 | 51,47 / 51,31 |

Con fragmentos distintos, el p95 por proceso del control fue de 246,66 a
318,21 ms. El candidato quedó entre 17,91 y 22,78 ms. En el texto
repetitivo subió la mediana de AvPág. Dos de cuatro mediciones superaron
el máximo anterior de 42,41 ms, con valores de 49,99 y 47,85 ms.
El recorrido ahora puede medir segmentos durante el propio desplazamiento.
Queda pendiente contrastar esta diferencia en hardware físico.

### Coste después del arranque

Al abrir el archivo variado en otro proceso sin enviar teclas, el pico de
RSS a los 35 s fue 120,41 MiB en el control y 118,51 MiB en el candidato.
La diferencia hasta guardar refleja sobre todo cuánto trabajo quedaba
pendiente. En esta observación la CPU media fue de 15,89 % y 17,55 % de un
núcleo. El control llegó a lecturas continuadas por debajo del 1 % después
de unos 7 s y el candidato después de unos 20 s. Es una observación por
ejecutable. Queda abierta la reducción del trabajo en columnas fuera de la
ventana y la validación de sesiones más largas.

Para repetir con dos ejecutables release de Qt, guardar el de la revisión
de control en otra ruta antes de compilar el candidato.

```sh
python3 parity/varied.py target/qt/vrs-qt target/columnas.json --control target/qt-anterior
```

[La prueba de geometría](../../qt/layout_test.cpp) exige que medir una
posición cercana deje trabajo pendiente, que el avance parcial aumente el
ancho y que los saltos lejanos reproduzcan las posiciones y los píxeles
de la línea completa. [La prueba de edición](../../qt/editing_test.cpp)
comprueba Fin, la recuperación de un desplazamiento horizontal en una
vista nueva y que el cálculo diferido amplíe la barra sin mover el texto.

Se repitieron las ocho pruebas de Qt en offscreen, xcb y Weston anidado
y la [prueba de selección entre ventanas](SELECCION.md) en Xvfb. Pasaron
las 107 pruebas del workspace con rust-analyzer, una del laboratorio,
52 de Python, formato, Clippy, actionlint y las comprobaciones del grafo.
Se comprobó Cargo de forma cruzada sin CXX en macOS y Windows. Persiste
la advertencia de compatibilidad futura de `block 0.1.6` en macOS.

## Medición en Wayland anidado

Se repitió el diseño de la serie de Xvfb con Sway 1.10.1, wlroots 0.18.2
y Pixman en Debian 13 x64. Se usaron los ejecutables release de los
[paquetes de recuperación](runtime/packages.json) junto a la misma
referencia de VS Code. El identificador de cada binario, la configuración
del compositor, las preferencias de Code y los hashes de la sonda figuran
en las [muestras](wayland.json).

- Se inicia una [sesión privada](../sway_session.py) por pareja de perfil
  nuevo y reutilizado. Los tres editores funcionan como clientes Wayland.
  Se desactiva XWayland y se retiran DISPLAY y XAUTHORITY del entorno
  de la aplicación. Code recibe `--ozone-platform=wayland`. La salida
  del compositor ocupa 1280 × 800 píxeles a escala 1 sobre Xvfb. Se exige
  un único cliente xdg_shell enfocado al abrir el archivo.
- La primera edición incluye la consulta del título mediante swaymsg.
  La entrada se inyecta en el servidor X del compositor anidado y la lectura
  de píxeles se hace en ese servidor con la misma región y umbral que en X11.
  El tiempo incluye las colas de entrada, presentación y captura. Los
  procesos de Sway y Xvfb quedan fuera del árbol al medir CPU y RSS.
- Se mantienen el orden rotatorio y los criterios de variación de la
  [primera comparación](#diseño-previo-a-la-comparación). El compositor,
  los binarios y la carga de la máquina difieren de aquella medición.
  Comparar los tres editores dentro de esta serie. Falta la prueba
  con GPU y una sesión de escritorio Wayland en hardware físico.

Para repetir, añadir los [requisitos de Sway](sway/README.md#repetición)
y seguir los pasos de compilación de la prueba X11. En el contenedor
aislado se usó también `--container`. Mantener el equipo libre de otras
pruebas y usar una carpeta de salida nueva.

```sh
python3 parity/transition.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/serie-wl --wayland
python3 parity/transition_report.py target/wayland.json --collect target/serie-wl > target/tabla-wl.md
```

### Resultados de Wayland

Se validaron los 216 guardados y se midieron 4320 pulsaciones y 144
desplazamientos. La [tabla completa](TABLA-WAYLAND.md) compara las 24
condiciones. En el caso de 10 MiB con líneas de 65 536 bytes, Aurora y
perfil nuevo se obtuvieron las siguientes cifras.

| Aplicación | Primera edición (ms) | p50 (ms) | p95 (ms) | AvPág (ms) | CPU (%) | RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| egui | 260,30 | 154,86 | 302,03 | 152,84 | 96,70 | 588,40 |
| VS Code | 3867,83 | 53,67 | 86,61 | 56,27 | 122,53 | 2289,39 |
| Qt | 137,03 | 39,73 | 73,64 | 55,44 | 0,00 | 58,55 |

El p50 de tecla, la mediana del pico de RSS y la CPU observada en Qt
fueron menores que en egui y Code en las 24 condiciones. La CPU cero
indica actividad inferior a la resolución de la sonda en ese segundo.
Al sumar RSS entre procesos se pueden contar páginas compartidas varias
veces. Se observaron estas excepciones en las otras métricas.

- En 23 condiciones la primera edición de Qt fue más rápida que en egui.
  Con 100 KiB, líneas largas, Aurora y perfil reutilizado, tardó 173,20 ms
  frente a 165,34 ms. En las 24 fue más rápida que en Code.
- En 21 condiciones Qt obtuvo menor p95 de tecla que egui y en 15 menor
  que Code. Las tres diferencias desfavorables frente a egui correspondieron
  al perfil nuevo con Aurora y líneas de 128 bytes. Al separar las rondas,
  los p95 más altos de Qt en esos casos fueron los de la tercera.
- Qt tuvo menor mediana de AvPág que egui en 14 de 16 condiciones y menor
  que Code en 13. Con 100 KiB, líneas cortas y tema base, Qt tardó 105,59,
  232,03 y 23,93 ms con perfil nuevo. Al reutilizarlo tardó 79,53, 104,66
  y 23,78 ms. Dos de tres mediciones superaron el máximo de egui en cada
  perfil. El tercer intento quedó por debajo del mínimo del control.

Ninguna métrica de Qt superó el máximo de egui en las tres repeticiones
de una misma condición. El origen de los picos aislados sigue abierto.
El ensayo no permite separar por sí solo el coste del cliente, el del
compositor y la planificación del anfitrión.

Tras compartir la sesión de Sway entre los dos arneses se repitieron
los 46 pasos de Qt con las tres referencias en X11 y las tres en Wayland.
Las capturas, las tablas de diferencias y las regiones coincidieron con
la [comparación anterior](header/README.md). Se repitió el piloto X11
de las tres aplicaciones y se regeneró la tabla histórica sin cambios.
Pasaron 118 pruebas de Rust con rust-analyzer, una del laboratorio y
77 de Python, además del formato, Clippy y la verificación de dependencias.
La comprobación cruzada de Rust para macOS y Windows excluyó el puente.
