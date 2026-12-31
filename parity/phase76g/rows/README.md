# 7.6G · Obtener el texto visible sin contar todos los grafemas

El control histórico `a871fc9`
recorría cada fila visible para calcular la posición en grafemas de la
siguiente. El puente de Qt solo conservaba el texto. En un archivo Rust,
el resaltado también pagaba este coste, además del análisis léxico y la
conversión de los rangos locales a UTF-16.

El [modelo de edición](../../../crates/editor/src/navigation.rs) consulta
el índice una vez para localizar el inicio de la ventana. Comparte la
separación de filas entre dos consultas.

- `visible_text` entrega el número de fila y el texto prestado. Lo usan
  la preparación del estado léxico, la proyección de colores y la copia
  de las filas de Qt. Se conserva la copia a cadenas propias en el límite
  de CXX para que la vista no dependa de un préstamo del documento.
- `visible_lines` añade las posiciones de inicio en grafemas que requiere
  la interfaz de recuperación. El cursor sigue usando grafemas y los
  rangos de Qt siguen expresados en unidades UTF-16.

El separador reconoce CR, LF y CRLF. Conserva la fila vacía de un salto
final. El puente mantiene el límite de filas descubiertas por la
indexación progresiva. La última fila descubierta puede ser muy larga y
se sigue leyendo completa. Medir su ancho sigue siendo trabajo de Qt.

## Medición del modelo

El [ejemplo de Rust](../../../crates/editor/examples/viewport.rs) compara
las dos consultas dentro del mismo ejecutable release. Copia 32 filas
desde el centro de un documento de 10 MiB ya indexado. Cada fila incluye
texto latino con acentos y marcas combinantes, japonés, emoji y CRLF.
Alterna el orden de las dos rutas, descarta la ronda de calentamiento y
registra seis rondas. Se copian 2 MiB por ronda y ruta contando los
separadores originales. Se comprueba el contenido después de cada copia.
El tiempo excluye la preparación del documento, la comprobación, la
destrucción de las cadenas y el trabajo de CXX y Qt.

Mediana del tiempo por ventana en microsegundos en Linux x64 con un
Intel Xeon Platinum 8573C. Se compara el coste de las dos consultas
en esta versión del modelo. La comparación entre revisiones de la
aplicación se muestra por separado.

| Bytes por fila | Con posiciones (µs) | Solo texto (µs) | Reducción |
|---:|---:|---:|---:|
| 128 | 86,92 | 54,67 | 37,10 % |
| 4 096 | 1 372,89 | 187,25 | 86,36 % |
| 65 536 | 18 980,81 | 2 915,83 | 84,64 % |

Desde la raíz se pueden regenerar las [muestras](model.csv).

```bash
cargo run --locked --release -p vrs-editor --example viewport
```

## Edición en la aplicación

Se repite el [método de la caché de glifos](../glyphs/README.md#método)
con perfiles nuevos en Xvfb y en Sway anidado sin XWayland. Los dos
ejecutables usan la caché limitada, Qt 6.8.2, el tema Aurora y renderizado
por software. Los tiempos reflejan cambios observables dentro del servidor
X, incluido el compositor anidado para Wayland. No incluyen la presentación
en un monitor físico.

Se comprobaron 32 guardados y se midieron 640 pulsaciones. La mediana
por tecla se redujo en las cuatro combinaciones. En texto variado pasó
de 46,34 a 26,10 ms en X11 y de 77,91 a 58,47 ms en Wayland. El p95
pasó de 91,83 a 35,85 ms y de 154,38 a 104,33 ms respectivamente.
También bajó la mediana de AvPág en las cuatro combinaciones.

El pico de memoria tras abrir el archivo variado sin editar durante 35 s
fue de 52,55 MiB en X11 en ambos procesos. En Sway pasó de 60,14 a
63,70 MiB. Solo se realizó una apertura sin entrada por perfil y binario.
La CPU media siguió por encima del 30 % de un núcleo en los últimos
cinco segundos de cada proceso. La consulta nueva no elimina el cálculo
progresivo de anchos.

Para repetir la comparación, seguir las [instrucciones de la sonda](../glyphs/README.md#repetición)
con el control enlazado arriba. Para regenerar la [tabla completa](TABLA.md)
desde las muestras de [X11](x11.json) y [Wayland](wayland.json), ejecutar
desde la raíz del repositorio.

```bash
python3 parity/varied_report.py parity/phase76g/rows/{x11,wayland}.json
```

## Primera edición en Wayland

En la serie inicial de texto variado, las cuatro primeras ediciones
superaron el máximo del control. Los intervalos fueron de 307,26 a
381,58 ms y de 386,24 a 439,73 ms respectivamente. El tiempo incluye
el arranque, la espera del contenido y el cambio de título al modificar
el documento. La CPU mediana tras AvPág pasó del 35,67 al 58,75 % de
un núcleo. Dos muestras del candidato superaron el 80 %.

Para comprobar si se repite el resultado se aisló esa misma condición
en [ocho pares adicionales](recheck.jsonl) con perfiles nuevos, los
mismos ejecutables y orden alternado. Cada proceso conserva la secuencia
completa de edición, desplazamiento y guardado. Esta segunda serie se
analiza por separado. Para repetirla con los dos binarios locales, usar
el entorno de paridad en Linux desde la raíz.

```bash
PYTHONPATH="parity:${PYTHONPATH:-}" xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/phase76g/rows/recheck.py "$QT_ANTERIOR" target/qt/vrs-qt
```

En los ocho pares adicionales, cada versión fue más rápida en cuatro
primeras ediciones. La mediana pasó de 365,42 a 372,66 ms. Los intervalos
de 318,16 a 568,75 ms y de 287,56 a 433,31 ms se solaparon. El p50 de
tecla pasó de 84,60 a 56,65 ms y el p95 de 130,06 a 91,69 ms sobre
160 pulsaciones por versión. La CPU mediana pasó del 32,41 al 34,66 %
de un núcleo y la mediana del pico de RSS pasó de 62,87 a 66,45 MiB.
Los 16 guardados adicionales coincidieron con el resultado esperado.

La mejora al escribir se repitió. La demora inicial de la primera serie
queda como señal para vigilar en una sesión física. La repetición no
permite atribuir al cambio una mejora del arranque ni de la memoria.

## Corrección y cobertura

Las [pruebas del editor](../../../crates/editor/tests/editing.rs)
comprueban el mismo texto y las posiciones esperadas desde cada fila
inicial, una ventana vacía y una línea de más de 128 KiB parcialmente
indexada. La [prueba del puente](../../../crates/qt-bridge/src/tests.rs)
inicia la ventana en mitad de un comentario Rust. Comprueba la fila
absoluta y la posición local UTF-16 de la palabra clave que sigue a un
emoji y al cierre del comentario.

Se ensayó el [recorrido de líneas largas para Omarchy](../../../packaging/arch/README.md#editar-líneas-unicode-largas-en-hyprland)
con el ejecutable de compilación en Sway anidado. Tras escribir `z` se
pulsó Inicio antes de tomar la referencia. En el primer intento la región
comparada incluía el cursor en otra columna, con dos píxeles de diferencia
de ancho. Con el cursor en la misma columna se recuperó exactamente la
franja de la primera línea (x de 130 a 1039, y de 90 a 109) al alternar
Fin e Inicio tres veces y al volver con Ctrl+Inicio desde AvPág.
Ctrl+Q no cerró la ventana en este perfil. Se repitió el recorrido con
la solicitud de cierre del compositor y se verificaron los 10 485 761
bytes del archivo tras la salida normal del editor.

Los 46 pasos de estado se comprobaron contra las tres referencias de
cada perfil. Los CSV por ventana y región de X11 y Sway coinciden byte
por byte con los de la [comparación anterior](../priority/README.md#regresión).
Persisten las diferencias visuales frente a VS Code.

Pasaron las 207 pruebas del workspace con integración, una del laboratorio,
236 de Python y las 16 de CTest en Linux, además de formato, Clippy,
arquitectura y actionlint. Se repitieron las pruebas de composición,
edición, navegación, entrada y extensiones en Xvfb con xcb y en Weston
anidado con el complemento Wayland.

La instalación cruzada de MinGW superó la inspección de dependencias.
Las pruebas de composición, ventana, entrada y navegación pasaron en Wine
con FreeType. Se observaron avisos de Wine sobre Bluetooth y menús.
Las comprobaciones cruzadas de Cargo para Windows MSVC y macOS Intel y
Apple Silicon excluyen CXX. Persiste el aviso de compatibilidad futura
de `block 0.1.6`. Quedan pendientes las pruebas de escritorio y rendimiento
en los cinco destinos con hardware real.
