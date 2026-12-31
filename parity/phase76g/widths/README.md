# 7.6G · Medición de columnas con fuentes de reserva

El control histórico `c2f5979`
componía cada segmento de unas 512 unidades UTF-16 para medir la barra
horizontal. En un registro con identificadores distintos y un mismo
mensaje Unicode, cada identificador invalidaba la reutilización de todo
el segmento. La [medición anterior](../rows/README.md) todavía registraba
actividad de CPU tras 35 segundos sin editar.

[LineLayout](../../../qt/line_layout.cpp) consulta primero la caché de la
vista. Si falta un segmento y la fuente es monoespaciada, agrupa el
texto según contenga o no caracteres fuera del plano multilingüe
básico, por ejemplo 🌍. Solo separa después de
un espacio y antes de un carácter ASCII visible, con al menos seis unidades
a cada lado para evitar composiciones diminutas. Qt calcula los avances de
cada grupo. La vista puede reutilizar el grupo con emoji incluso cuando
cambian las palabras anteriores. La caché conserva el presupuesto de 65 536
unidades por vista. Cada entrada cuesta como mínimo 128, lo que limita la
cantidad de composiciones en la caché a 512. El texto de las filas y las
referencias vivas al primer segmento se contabilizan aparte.

## Geometría y selección

Un prototipo que dibujaba también por grupos cambiaba la altura de la
selección al alternar fuentes. Por eso solo se agrupan las mediciones de
ancho. El dibujo, la selección, las consultas de posición y el cursor usan
los segmentos originales. Se conserva el cálculo progresivo hasta el final
de cada fila visible. Las líneas con formatos, tabulaciones o dirección
mixta siguen usando la composición completa.

La [prueba de Qt](../../../qt/layout_test.cpp) intercala 200 identificadores
con acentos, una marca combinante, japonés y emoji. Comprueba la entrada
reutilizable, el coste de la caché y el ancho total. Vacía la caché y
contrasta las posiciones de cada grafema, la conversión inversa y los píxeles
de una selección y su cursor con un único `QTextLayout`.

En Wine, Qt devolvió C059 al solicitar una fuente de ancho fijo. Sin
la lista adicional de fuentes del editor, agrupar palabras en esa fuente
proporcional sumó 24 píxeles de más en un segmento de 513 unidades. El
control ya difería en tres píxeles de la fila completa en esa configuración
de laboratorio. Se conserva la medición por segmento en fuentes
proporcionales. La prueba comprueba que se omite la agrupación en ellas.
Con las [fuentes del editor](../../../qt/editor_font.h), compartidas
por la aplicación y la referencia del ensayo, se exige igualdad de ancho,
posiciones y píxeles en ambos casos.

## Repetición

Seguir el [procedimiento de líneas largas](../glyphs/README.md#repetición)
con los dos ejecutables release. Se usa Qt 6.8.2, Aurora y renderizado
por software en Linux x64 con Intel Xeon Platinum 8573C. En cada perfil
se alterna el orden de los binarios durante cuatro rondas en Xvfb o
Sway anidado sobre Xvfb. El archivo variado contiene pares de fila y
palabra distintos y el repetitivo reutiliza el mismo sufijo. Ambos
tienen 160 filas de 65 536 bytes con CRLF. La latencia de teclado mide
el cambio de imagen observable. La CPU durante la edición se muestrea
durante un segundo, 400 ms después de desplazarse. Un ensayo separado
observa la apertura sin entrada durante 35 segundos, una vez por binario
y perfil. Un cero
indica que el muestreo no registró actividad en ese intervalo.

Para recalcular la [tabla](TABLA.md) a partir de los registros de
[X11](x11.json) y [Wayland](wayland.json), ejecutar desde la raíz.

```bash
python3 parity/varied_report.py parity/phase76g/widths/{x11,wayland}.json
```

## Regresión gráfica

En Sway anidado se repitió el [recorrido de Omarchy](../../../packaging/arch/README.md#editar-líneas-unicode-largas-en-hyprland)
con el archivo variado y el ejecutable de compilación. Se pulsó Inicio
después de escribir la `z`. Al tomar la primera imagen a los 1,7 segundos
con otras pruebas en curso, una franja de 16 píxeles cambió al volver al
inicio. Se repitió esperando cinco segundos adicionales antes de la
primera captura. Las imágenes completas coincidieron al volver tres veces
con Inicio y al volver con Ctrl+Inicio después de AvPág. Las tres de Fin
fueron idénticas entre sí y distintas del inicio. Tras guardar y cerrar
se verificaron los 10 485 761 bytes. Este recorrido comprueba el estado
estable de la vista y deja pendiente el transitorio de la primera captura.

En X11 y Sway se comprobaron los 46 pasos contra tres referencias por
perfil. Los CSV por ventana y región coinciden byte a byte con los
del [ensayo anterior](../palette-order/README.md). Se conservan las
diferencias visuales frente a VS Code.

Pasaron las 215 pruebas del workspace con integración, una del laboratorio,
258 de Python y 16 de CTest en Linux. También se comprobaron formato,
Clippy, arquitectura y actionlint. Las pruebas de composición, edición,
entrada y navegación pasaron en Xvfb, Weston anidado y Wine con FreeType.
MinGW compiló el editor de Windows y se verificaron las dependencias de
su instalación. Wine emitió avisos de winemenubuilder y winebth. En
Windows MSVC y macOS Intel y ARM se comprobó Rust sin el puente CXX.
Persiste el aviso de compatibilidad futura de `block 0.1.6`. Faltan
pruebas en hardware real de los cinco destinos.

## Resultados

En X11 la CPU media de la apertura sin entrada bajó del 39,00 al 7,36 %
de un núcleo. En los últimos cinco segundos pasó del 34,41 al 0 %. El
pico de RSS pasó de 52,57 a 50,98 MiB. Con texto variado, la CPU tras
AvPág pasó del 46,02 al 34,23 % y la mediana del pico de RSS bajó
2,04 MiB. La primera edición tardó 41,12 ms más.

La latencia de X11 requiere seguimiento. Con texto variado la mediana de
tecla pasó de 25,34 a 28,41 ms y el p95 de 43,81 a 50,89 ms. En el texto
repetitivo el p95 subió de 41,49 a 56,45 ms. En las dos primeras rondas
de ese archivo superó el máximo del control y en las otras dos quedó por
debajo. La mediana por tecla cambió menos de 0,1 ms.

La primera versión del cambio, antes de la protección para fuentes
proporcionales, también se midió en [X11](initial-x11.json) y
[Sway](initial-wayland.json). Usar esos archivos como argumentos del
mismo generador de tablas para consultar el ensayo preliminar. En él, el
p95 con texto variado en X11 bajó de 62,44 a 56,45 ms. Las dos series
usan el mismo ejecutable de control y distintos candidatos. Se conservan
por separado dada la variabilidad observada incluso en el control.

En Sway, con texto variado, la mediana de tecla pasó de 56,75 a 57,58 ms
y el p95 de 88,22 a 88,37 ms. AvPág bajó de 121,19 a 110,02 ms. La CPU
tras desplazarse pasó del 30,60 al 22,98 % de un núcleo y la mediana
del pico de RSS bajó 1,92 MiB. En el repetitivo, el p95 bajó de 74,25 a
61,06 ms y AvPág pasó de 100,09 a 106,98 ms.

Al abrir sin editar en Sway la CPU media bajó del 36,76 al 6,08 % y la
de los últimos cinco segundos pasó del 26,76 al 0 %. El pico de RSS
subió de 60,32 a 62,20 MiB. Estos ensayos de apertura observan una sola
ejecución por binario y perfil. No permiten establecer una mejora general
de memoria ni el instante exacto en que se completó la medición.

La serie final verificó 32 guardados y midió 640 teclas. Ninguna métrica
superó el máximo del control en las cuatro rondas. Se mantiene pendiente
la revisión de latencia con GPU y teclado físicos.
