# 7.6G · Guardado de dos editores sobre el mismo archivo

El parámetro opcional `--conflict` añade dos ventanas de egui durante la
primera edición de recuperación. La misma ventana Qt conserva los cambios
pendientes mientras otra instancia modifica el archivo. Todos los procesos
trabajan con un documento de prueba nuevo, en perfiles separados.

## Ejecutar en un equipo real

Desde una terminal del escritorio usa una instalación local de confianza.
Conserva la terminal visible y sigue sus instrucciones. En Arch u Omarchy
x64 con Wayland, desde la raíz del repositorio y como usuario normal

```bash
python3 scripts/arch_session.py --linux wayland --full-input --conflict
```

En una sesión X11 usa `--linux xcb`. Ejecutar xcb desde Hyprland prueba
XWayland. Para repetir sin compilar conserva el comando con `--repeat`
que muestra el [lanzador de Arch](../../../packaging/arch/README.md).
Con una instalación de CMake y el ejecutable de egui añade `--conflict`
a los [comandos de recuperación](README.md#preparar-el-equipo-de-destino).

En macOS Intel o Apple Silicon usa la pareja de paquetes nativa de esa
arquitectura. En Windows 11 x64 utiliza la pareja de MSVC. Sustituye la
ruta del índice por la de tu paquete y elige un directorio de salida nuevo.

```bash
# macOS
python3 scripts/packaged_recovery.py actual/packages.json ensayo --full-input --conflict

# Windows 11
python -X utf8 scripts/packaged_recovery.py actual/packages.json ensayo --full-input --conflict
```

## Qué comprobar

1. Al llegar a la sección de conflicto, sustituye el primer emoji por
   `x` en Qt. Deja la ventana abierta sin guardar. Vuelve a la terminal
   y responde `s` solo si ves la edición pendiente.
2. En la primera ventana de egui agrega `r` al principio, guarda y cierra
   **esa ventana**. La primera línea en disco debe comenzar por `r👩🏽‍💻a`.
3. Regresa a la misma ventana de Qt. Pulsa Ctrl+S o ⌘S. Confirma con
   `s` en la terminal solo si aparece el aviso de cambio externo y
   la primera línea de Qt sigue siendo `xa`. Si usas lector, registra
   por separado si oíste la opción Guardar como.
4. En la segunda ventana de egui borra la `r` inicial con Supr o
   Fn+Retroceso. Guarda y cierra. El proceso verifica que el archivo
   recuperó todos los bytes originales, incluidos los saltos CRLF.
5. Ahora guarda y cierra Qt. El ensayo habitual continúa con la reapertura
   en egui y después en Qt. Los tres guardados de recuperación deben
   producir 6786, 6787 y 6786 bytes.

Si una comprobación falla, responde `n` y cierra las ventanas de prueba
sin guardar. El directorio se conserva para diagnóstico. La salida final
muestra la ruta de `report.json`. Al compartirlo indica si la sesión era
física, remota o anidada y qué lector utilizaste.

## Qué acredita el informe

El [coordinador](../../../scripts/native_conflict.py) comprueba que el
proceso Qt sigue abierto y que los binarios coinciden con los de la
instalación comprobada. Registra la huella de la versión externa, la
observada tras el intento y la de la restauración. Las dos primeras deben
coincidir y la tercera debe corresponder al original.

La verificación del archivo por sí sola no prueba que se pulsó el atajo o
que se oyó el anuncio. El campo `confirmed` registra las respuestas del
ensayo. `terminal` indica si proceden de una entrada de terminal y no
certifica hardware físico. La [prueba con Orca](../conflicts/LECTOR.md)
examina las frases preparadas para síntesis en Linux.

Para comparar una pareja de la misma revisión con la recuperación mediante
`--fallback`, aplica `--conflict` a ambas. El [comparador](../../../scripts/compare_recovery.py)
valida las huellas contra el texto esperado, las instrucciones del sistema
y la coincidencia de los dos modos de entrada. Los informes anteriores
sin esta prueba siguen siendo comparables entre sí.

## Matriz nativa

La [ejecución 52942897916](https://github.com/titoluyo/vrs/actions/runs/52942897916)
validó el producto de `17f36174db49181b94fedf916c8bfe57083378fa`.
Incluye las identidades de pestañas, el cierre de grupos y los avisos de
guardado. Pasaron planificación, Rust y Qt en Linux x64, Windows MSVC x64,
macOS Intel y macOS Apple Silicon, y el resumen de uso. Los diez trabajos
sumaron 25 minutos redondeados de runners estándar en el repositorio
público con 0 USD de cómputo. Se comprobó tras finalizar mediante
`python3 scripts/ci_usage.py 52942897916`.

La matriz se ejecutó antes de incorporar el nuevo lanzador guiado. La
prueba manual en Windows 11, macOS y Linux sigue pendiente. No se activó
el ensayo opcional de empaquetado de Actions.

## Ejecución del laboratorio

El [informe de los dos perfiles](conflict.json) se generó en Debian 13.8
x64 con los binarios release de `17f3617` y Qt 6.8.2. Se usó una pantalla
privada de Xvfb a 1280 × 800 y 96 ppp para xcb y Weston anidado para
Wayland. Un controlador local envió gestos mediante xdotool y respondió
por tubería a los dos avisos del lanzador. Por eso figura `terminal: false`.
El resultado acredita los cambios en disco y la recuperación de la edición
pendiente. Sigue pendiente confirmar el aviso visual y escuchar al lector
en un escritorio real.

Cada perfil completó tres ediciones por palabra, dos con pestañas, cinco
con ratón y tres de recuperación. Con las dos escrituras externas fueron
15 guardados por perfil. El primer intento de Qt tras la escritura externa
conservó la huella del documento con la `r`. Al restaurarlo, el reintento y
las dos reaperturas dieron 6786, 6787 y 6786 bytes con los CRLF previstos.
El controlador se corrigió para enfocar la ventana superior en X11 y leer
el informe del directorio de la sesión completa. Solo se incluyen las
ejecuciones completas tras esas correcciones.

Dos empaquetados de los mismos binarios dieron archivos idénticos con
`cmp`. El SHA-256 de `packages.json` fue
`ac797e34919b399532bc378715f11782a31a237c93ea9e5a21127641e2c30b53`.
Se localizaron 67 avisos de dependencias de Rust para Qt y 268 para egui.
La revisión de licencias sigue pendiente.

También se ejecutó [check.sh](../../../packaging/debian13/check.sh) con
la imagen local ya construida `590cb898c17a` de Debian sin SDK, en lugar
de reconstruir la imagen. Cada prueba arrancó sin red externa, con la
raíz de solo lectura y UID 65534. Se verificaron la instalación reubicada
y los tres guardados ordinarios en xcb y Wayland, primero con la pareja
actual y luego con egui de `c6fa4dc480042c245313aff0a2aaea003f1601e5`.
Las cuatro secuencias coincidieron en tamaño y huellas, con salida cero.
Este segundo ensayo cubre la vuelta a egui anterior sin activar el conflicto.
