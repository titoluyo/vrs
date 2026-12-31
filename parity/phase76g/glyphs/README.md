# 7.6G · Memoria de las columnas fuera de pantalla

El control histórico `2775540`
conservaba un `QTextLayout` por cada segmento medido de cada fila visible.
Al eliminar una entrada de la caché, la fila mantenía viva la composición
completa hasta que desaparecía de la pantalla. En un archivo con muchos
fragmentos distintos, el pico de memoria podía seguir creciendo bastante
después de la primera edición.

[LineLayout](../../../qt/line_layout.cpp) mantiene el primer segmento de la
fila y registra los límites UTF-16 y la posición horizontal de cada
fragmento medido. Para dibujar, busca el primer segmento que puede tocar el
área visible mediante búsqueda binaria. El resto de los glifos se obtiene
de la caché compartida de la vista o se recompone cuando hace falta.
Al medir, dibujar o consultar una posición se conserva una referencia
durante la operación.

La caché admite 65 536 unidades UTF-16 de claves por vista. El tamaño de
los objetos de Qt y el texto de las filas se contabilizan aparte. El
primer fragmento puede ser grande si no hay un punto de corte válido.
En este ensayo las líneas sin divisiones seguras, las de dirección mixta,
las que tienen tabuladores y las que contienen formatos se componían
completas. La [medición de tablas](../row-widths/TABLAS.md) amplía los
cortes a las tabulaciones.
Se sigue calculando el ancho total por turnos. Volver a una columna
expulsada puede requerir trabajo en el hilo de la interfaz.

## Resultados

Durante los primeros 35 segundos tras abrir el archivo variado sin editarlo,
el pico de RSS bajó de 112,29 a 52,80 MiB en X11 (52,98 %) y de 122,39
a 63,78 MiB en Wayland (47,89 %). Se hizo una apertura por binario y
perfil. En los últimos cinco segundos ambos binarios aún consumían entre
el 27 % y el 34 % de un núcleo. Falta determinar el tiempo necesario para
completar la medición de todas las columnas.

![Evolución del pico de memoria en X11 y Wayland](memoria.svg)

En las pruebas de edición, más breves, los picos de RSS cambiaron menos de
2 MiB. Se verificaron 32 guardados y se cronometraron 640 pulsaciones.
En el archivo variado, el p95 de una tecla bajó de 79,38 a 63,93 ms en
X11 y de 173,84 a 104,46 ms en Wayland. En este último perfil, la primera
edición pasó de 364,70 a 455,35 ms. Con texto repetitivo en Wayland,
el p95 subió de 91,86 a 103,25 ms y AvPág pasó de 119,34 a 131,57 ms.
La [tabla completa](TABLA.md) muestra la variación entre perfiles.
Ninguna métrica superó el máximo del control en las cuatro rondas.

## Método

Dos ejecutables release de Qt Widgets 6.8.2 con Aurora en Linux x64,
CPU Intel Xeon Platinum 8573C y renderizado por software. La sonda
[de líneas largas](../../varied.py) usa los mismos documentos, tiempos
de espera y lecturas de la [comparación anterior](../RENDIMIENTO.md#composición-progresiva-de-columnas).
Se usó Xvfb a 96 ppp y, en otra serie, Sway anidado con XWayland desactivado.
Cada serie compara los dos ejecutables dentro de la misma sesión de nube.
Las muestras antiguas provienen de otro entorno.

- Cada archivo ocupa 10 MiB, con 160 líneas de 65 536 bytes, texto
  Unicode y CRLF. El variado incorpora un identificador distinto por
  palabra. El repetitivo reutiliza fragmentos.
- Cuatro rondas de perfiles nuevos por combinación. Se alternó el orden
  de los binarios. Cada proceso comprueba la edición inicial, 20 teclas,
  AvPág, CPU y memoria hasta guardar. Se exige que el archivo guardado
  contenga una `z` y todos los bytes originales.
- Se resume por mediana de cuatro procesos, salvo p50 y p95, que agrupan
  80 teclas. Los tiempos miden cambios observables en el servidor X, con
  el compositor anidado en la serie Wayland. La CPU usa un núcleo como
  100 %. El pico de RSS suma el árbol de procesos cada 50 ms.
- Cada perfil incluye además una apertura por ejecutable sin editar el
  archivo variado. Se registra CPU y pico de RSS acumulado cada segundo
  durante 35 segundos. Esta observación mide la evolución tras abrir el
  archivo. No garantiza que se hayan medido todas las columnas.

## Repetición

Desde la raíz, preparar el [entorno de paridad](../../README.md) y dos
[compilaciones release](../../../qt/README.md#construcción-nativa).
Guardar la anterior en `QT_ANTERIOR`. Ejecutar los perfiles en serie.

```bash
out=$(mktemp -d)
python3 parity/varied.py target/qt/vrs-qt "$out/x11.json" --control "$QT_ANTERIOR"
python3 parity/varied.py target/qt/vrs-qt "$out/wayland.json" --control "$QT_ANTERIOR" --wayland
```

Para recalcular la [tabla completa](TABLA.md) a partir de las [muestras de
X11](x11.json) y [Wayland](wayland.json) guardadas en el repositorio,
ejecutar el siguiente comando.

```bash
python3 parity/varied_report.py parity/phase76g/glyphs/{x11,wayland}.json
```

El informe verifica que se compararon los mismos dos binarios con las
mismas sondas y que las rondas están completas y en el orden previsto.
También comprueba que el RSS acumulado nunca disminuya dentro del proceso.
La marca de una métrica sobre el máximo requiere que el menor valor
de los cuatro procesos del candidato supere el mayor del control.
Es una señal para investigar. Cuatro rondas no bastan para atribuir al
cambio las diferencias pequeñas de latencia.

## Corrección y límites

La [prueba de geometría](../../../qt/layout_test.cpp) mantiene viva una
fila, vacía la caché y exige que caduque la referencia débil a la última
composición. Comprueba que el ancho se conserva, que ni el inicio ni una
región posterior al final recuperan glifos ocultos y que al pintar el final
solo se recupera el último fragmento. Comprueba también el carácter
accesible bajo el cursor, la selección y los píxeles frente a Qt sin
segmentar. En una primera compilación simultánea con la última edición
se observó una carga del fragmento final al dibujar más allá del ancho.
Se forzó la recompilación de la unidad con el límite de dibujo y se
repitió CTest completo sin quitar la aserción.

Los 46 pasos de estado se comprobaron en ambos perfiles con las tres
referencias de cada uno. Los resultados por ventana y región coinciden
con los del [último cambio visual](../priority/README.md#regresión).
Siguen abiertas las diferencias respecto a VS Code.

Pasaron las 16 pruebas de Qt en Linux y se repitieron composición de
líneas, edición y entrada con xcb y Weston anidado. La copia para Windows
se compiló con MinGW, pasó la inspección de instalación y ejecutó las
pruebas de composición, ventana, entrada y navegación con FreeType en
Wine. Persisten avisos de menús y Bluetooth de Wine. Las comprobaciones
cruzadas de Cargo para MSVC y para las dos arquitecturas de macOS
excluyeron CXX. Persiste el aviso de compatibilidad futura de
`block 0.1.6`. Quedan pendientes las pruebas en hardware gráfico y en Windows 11
y macOS nativos, incluidas las fuentes, los lectores de pantalla y el
coste de desplazarse repetidamente a columnas expulsadas.
