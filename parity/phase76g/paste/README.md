# 7.6G · Cortar y pegar líneas en P06

En `c6271af`, Ctrl+C sin selección copiaba la línea y su terminador.
Ctrl+V insertaba los bytes en el cursor. Ctrl+X sin selección no actuaba.

## Comportamiento

En Qt, Ctrl+X sin selección corta la fila después de confirmar la copia.
Para la última línea sin salto se elimina el terminador anterior. Ctrl+V
pega una línea copiada de esta forma o con Ctrl+C antes de la fila actual.
El cursor sigue en el mismo punto de su texto original. Si había selección,
se reemplaza en su lugar. En macOS estos comandos usan ⌘.

El [modelo de Rust](../../../crates/editor/src/clipboard.rs) adapta CRLF,
LF y CR al salto del documento al pegar. Aplica la edición de línea en un
paso del historial y traslada las posiciones de las demás vistas.
[Qt](../../../qt/input.cpp) añade el formato `application/x-vrs-line` al
texto normal para distinguir una línea de una selección que termina en
salto. Si el sistema solo entrega texto, la [sesión](../../../crates/app/src/line_copy.rs)
reconoce la última línea mediante una huella local de 64 bits. Pegar otro
contenido o copiar una selección descarta la asociación. El formato
explícito tiene prioridad. Una coincidencia de la huella solo afecta al
lugar del pegado, nunca autoriza un borrado.

Antes de cortar, Qt comprueba que siga vigente el objeto entregado al
portapapeles y que se pueda leer el mismo texto. El [puente](../../../crates/qt-bridge/src/text.rs)
rechaza una confirmación si cambió la vista, la revisión o cualquier
extremo de la selección. La selección primaria y el método de entrada
siguen consultando exclusivamente la selección real.
El control de recuperación egui comparte la regla de pegado de texto plano.
Conserva el corte limitado a una selección explícita porque su evento de
salida no confirma la entrega del texto al sistema.

## Resultados en Linux x64

[27 observaciones de archivo y portapapeles](states.json). El
[recorrido](../../paste.py) usa un documento UTF-8 con CRLF, emoji
y una última línea sin terminador. Las inserciones de `x` permiten
verificar dónde quedó el cursor tras pegar, cortar y deshacer.
Se reemplazó el contenido externamente con `xclip` y `wl-copy`.
Las muestras incluyen un salto LF externo que se guardó como CRLF
y una selección explícita que coincide con el texto de una línea.

Se probaron Qt 6.8.2 y VS Code 1.151.1 con perfiles nuevos en Xvfb
y Sway anidado con XWayland desactivado. Se usó una salida de 1280 × 800.
En cada sesión, los tres controles de Code y el candidato Qt produjeron
un JSON idéntico byte por byte para las 27 observaciones.
No se incluyen perfiles ni archivos de usuario.

| Elemento | SHA-256 |
|---|---|
| Ejecutable de VS Code | `1211cf04b2b83bd76856e971817272d6a2da79458b8eb6702261762e656b2bae` |
| Candidato Qt | `88930f5606c65376c13ce2c2e4e0f453a5fbfa40eb4548a04a801c3b1b120417` |
| Resultado | `d47388d64470634ea1621121619680ed75963849ad13f1505ba48ff136ac2e31` |

Se repitieron los 46 pasos de P01 a P06 en cada sesión frente a tres
referencias. Las tablas de diferencias de ventana y por regiones
coincidieron con las anteriores en [X11](../status/x11/results.csv)
y [Wayland](../status/wayland/results.csv). La paridad visual sigue abierta.

Pasaron 170 pruebas de Rust con integración, 138 de Python y 15 de CTest.
Se ejecutaron diez pruebas Qt por sesión en Xvfb y Weston anidado y se
comprobó la geometría a cuatro escalas. La compilación de Windows GNU
con MinGW incluyó el puente y Qt. En [Wine](wine.json) pasaron 29 pruebas
del puente, 14 de Qt y tres recorridos de recuperación.
Se comprobó Rust para ambos macOS y MSVC sin el puente. Siguen pendientes
los ensayos nativos en esos tres destinos y las sesiones físicas.

## Lectura diferida

En `220c6bf`, la [prueba de Qt](../../../qt/input_test.cpp) entregó un
objeto de portapapeles que cambiaba la selección de 0..0 a 0..3 antes de
devolver el texto solicitado. El editor reemplazó los tres caracteres
recién seleccionados. Esto puede ocurrir cuando una lectura del sistema
operativo hace que Qt procese otros eventos. La reproducción usa un
proveedor local controlado.

El puente guarda las identidades de la vista activa y de destino, la
revisión del documento de destino, el ancla y el cursor. Comprueba esos
cinco valores después de la lectura, antes de modificar el documento o
el historial. El botón central permite pegar en un grupo inactivo.
Se calcula el punto de inserción al hacer clic, antes de esperar el
texto, y se conserva el grupo activo si el destino quedó obsoleto.

Las [pruebas de Rust](../../../crates/qt-bridge/src/tests.rs) cubren los
cambios de selección y de contenido con el mismo rango, deshacer y dos
grupos del mismo documento. En Qt 6.8.2 se conservó la revisión y continuó
seleccionado `001` tras la lectura diferida de Ctrl+V con offscreen y xcb.
En xcb también se comprobó el botón central con selección primaria
diferida y el pegado posterior de `東京` sin alterar CLIPBOARD.

Las tres repeticiones con [dos procesos en Xvfb](delayed-x11.json)
produjeron los mismos hashes y selecciones. Las 27 observaciones del
[candidato anterior](states.json) coincidieron byte a byte al repetir
en Xvfb y Sway anidado. La instalación reubicada pasó el diagnóstico
offscreen con el mismo ejecutable Linux. En las dos sesiones se verificaron
los 46 pasos contra las tres referencias de cada perfil. Las 92 capturas
PNG coincidieron con las de Qt en `034c269`. Siguen abiertas las diferencias
visuales con VS Code.

Pasaron 172 pruebas del workspace con integración, 161 de Python y
15 de CTest. Se repitieron diez pruebas por sesión y la geometría a
cuatro escalas en Xvfb y Weston anidado. Se comprobó el modelo para
MSVC y ambos macOS sin el puente. El ensayo con MinGW sí incluyó el
puente y Qt. En [Wine](delayed-wine.json) pasaron 31 pruebas de Rust,
14 de Qt y tres recuperaciones. Falta probar los portapapeles nativos
de Windows 11 y de ambos macOS.

## Reproducción

Desde la raíz, usar el [entorno de paridad](../../README.md) con Sway,
wl-clipboard y directorios nuevos. En un contenedor aislado que lo requiera,
añadir `--container` a las ejecuciones de Code.

```bash
sample() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/indent.py "$@" --paste-lines
  cmp "$3/states.json" parity/phase76g/paste/states.json
}
set -e
for session in x11 wayland; do
  flags=()
  if [ "$session" = wayland ]; then flags+=(--wayland); fi
  for n in 1 2 3; do
    sample code "$CODE" "target/paste/$session/ref$n" "${flags[@]}"
  done
  sample qt target/qt/vrs-qt "target/paste/$session/qt" "${flags[@]}"
done
```
