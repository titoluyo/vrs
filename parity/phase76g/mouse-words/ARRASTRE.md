# P06 · Selección al arrastrar fuera del editor

En `7c39477`, mover el puntero fuera del borde inferior avanzaba una fila
por evento. Al dejar de mover el ratón se detenía la selección, incluso
si se mantenía pulsado el botón. En horizontal la selección dependía de
las coordenadas del ratón y la vista seguía mostrando las mismas columnas.

El [adaptador de ratón](../../../qt/mouse.cpp) inicia el gesto tras una
pulsación aceptada. Conserva la posición local del puntero y consulta el
texto en el borde visible. Fuera de la vista, un temporizador por editor
desplaza las barras cada 38 ms mientras puedan avanzar. La velocidad
aumenta con la distancia, hasta ocho pasos verticales y como máximo una
página horizontal por turno. Al invertir el sentido se mantiene el ancla.
La selección por carácter, palabra y línea sigue a cargo del modelo Rust.

Al volver a la vista se detiene el temporizador. Al soltar el botón se
termina el arrastre y se conserva la posibilidad de un tercer clic. La
pérdida del foco o de la captura, el teclado, la entrada IME, una revisión
nueva y la desactivación o retirada de la vista cancelan el gesto.
La [prueba de eventos](../../../qt/editing_test.cpp) comprueba el ancla
con la interfaz accesible, la inversión en ambos ejes y los movimientos
tardíos tras soltar, perder la captura o perder el foco.

## Medición

La [sonda](../../drag_scroll.py) usa un archivo de prueba con CRLF.
La primera línea tiene 384 caracteres ASCII. Siguen 200 filas numeradas
con acentos, caracteres combinantes, ideogramas y un emoji. En una ventana
de 1280 × 800 con la barra principal oculta, se pulsa al inicio del texto,
se mueve el puntero una sola vez por debajo o a la derecha del editor y
se suelta al cabo de 150 o 1600 ms. Se comprueban el foco, la coincidencia
del texto copiado con un prefijo exacto del documento y los archivos del
proyecto al terminar.

[Las muestras](drag.json) incluyen una referencia de X11 descartada
(`ref3`). Tras 150 ms se copió solo la primera fila con CRLF. Ctrl+C
también puede hacer eso sin selección. El [verificador](../../test_drag_scroll.py)
exige al menos dos saltos y se repitió la referencia con `ref4`.
Los intervalos reflejan la variación del temporizador, compositor y carga
en el laboratorio de Linux x64 con Xvfb y Sway anidado sin XWayland.

Cada intervalo indica mínimo y máximo de tres ejecuciones. Se hizo una
sola con el control de VRS, que permanecía inmóvil. Las dos columnas
verticales cuentan saltos CRLF y la última indica caracteres copiados
sobre la primera fila, en las dos duraciones.

| Perfil | Versión | Abajo 150 ms | Abajo 1600 ms | Derecha 150 y 1600 ms |
|---|---|---:|---:|---:|
| X11 | VS Code 1.151.1 | 35–45 | 162–166 | 384 |
| X11 | VRS anterior | 35 | 35 | 109 |
| X11 | Qt con 32 ms | 46–52 | 181–187 | 384 |
| X11 | Qt con 38 ms | 46 | 142–160 | 384 |
| Wayland | VS Code 1.151.1 | 35–56 | 149–165 | 384 |
| Wayland | VRS anterior | 35 | 35 | 109 |
| Wayland | Qt con 32 ms | 46–52 | 160–184 | 384 |
| Wayland | Qt con 38 ms | 46 | 157 | 384 |

Con 38 ms, la mediana del gesto largo pasó de 184 a 157 en X11 y
de 178 a 157 en Wayland, frente a 163 y 160 en VS Code. Es un ajuste
provisional de la respuesta al mantener el puntero a esta distancia.
El intervalo de X11 quedó por debajo del de la referencia. Hubo pruebas
y compilaciones concurrentes. El resultado acredita el avance continuo y
la conservación del ancla en este ensayo. No acredita paridad temporal.
Queda contrastar el gesto en los cinco escritorios físicos.

## Pruebas de regresión

Pasaron las 19 pruebas CTest en Linux con Qt 6.8.2 y 6.10.3, además de
las de ventana, edición y entrada en Xvfb y Weston anidado. Los doce
[gestos por palabra y línea](README.md) reprodujeron el texto esperado en
Xvfb y Sway con Qt 6.8.2. La compilación cruzada de Windows x64 con MinGW
pasó la comprobación de instalación, y las tres pruebas pasaron bajo Wine
con FreeType. Wine registró avisos de sus componentes de escritorio y
Bluetooth. La ejecución nativa del cambio con MSVC y en los dos Mac queda
para la siguiente matriz. Esta entrega intermedia omite Actions según
[la política de G](../../../FASE76.md#integración-continua).

En ambas versiones de Qt se comprobaron los 46 pasos frente a las tres
referencias de cada perfil. Se mantuvieron los estados, los píxeles
de las 184 capturas y las tablas de diferencias por región respecto a
`7c39477`. Las diferencias visuales frente a VS Code siguen abiertas en
P01 a P06.

## Reproducción en Linux

Preparar las [dependencias del ensayo](README.md#repetición) y la variable
`CODE`. Usar Bash desde la raíz del repositorio con la compilación Release
de Qt 6.8.2. Para repetir el control usar el binario de `7c39477` y conservar
su traza cuando el verificador indique que el arrastre se detuvo. Para
repetir el ensayo intermedio, compilar en otra copia cambiando solo el
intervalo de `dragTimer` a 32 en [editor.cpp](../../../qt/editor.cpp).

```bash
set -eu
out=$(mktemp -d)
for profile in x11 wayland; do
  flags=()
  if [ "$profile" = wayland ]; then flags+=(--wayland); fi
  for n in 1 2 3; do
    for app in code qt; do
      bin=target/qt/vrs-qt
      if [ "$app" = code ]; then bin=$CODE; fi
      VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --drag-scroll "${flags[@]}" \
          "$app" "$bin" "$out/$profile-$app-$n"
    done
  done
done
```

## Comprobación manual

Desde una terminal en la raíz, crear un archivo temporal. Abrir en Qt la
ruta que imprime el programa. Se puede sustituir `python3` por `python` en Windows.

```bash
python3 parity/drag_scroll.py
```

Arrastrar desde el comienzo hasta debajo del editor y mantener el botón
izquierdo sin mover el puntero. Comprobar que la selección sigue aumentando.
Invertir el sentido por encima del borde superior. Volver al interior y
comprobar que la vista se detiene. Repetir en horizontal en la primera
fila. Soltar, mover el ratón y comprobar que se mantiene la selección.
Cambiar el foco durante el gesto y verificar que la vista anterior deja
de avanzar. Copiar para comprobar los extremos de la selección.
