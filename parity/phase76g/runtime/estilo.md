# Pestañas y atajos al sustituir Qt en Linux

La [comparación anterior](clang/README.md) detectó dos desplazamientos
en el mismo editor al pasar de Qt 6.8.2 a 6.10.3. Se reprodujeron con
las bibliotecas y los complementos de cada versión en Debian 13 x64.

- En la barra de pestañas, el margen derecho del botón de 20 × 20 pasó
  de cinco píxeles lógicos a uno. Cambiar el valor del relleno en la
  hoja de estilo no bastó. Se retiró la regla de la pestaña y se fijó el
  rectángulo del botón mediante un estilo local a la barra. Qt sigue
  posicionando el botón durante el desplazamiento. La × y el punto de
  cambios pendientes comparten el área de clic.
- En la tabla de atajos, el texto de Command, When y Source se desplazó
  dos píxeles a la derecha. Al medir las filas, la diferencia entre las
  dos versiones se anulaba con ese desplazamiento. Se retiró el relleno
  izquierdo de dos píxeles del elemento. La columna de teclas conserva
  su dibujo propio y los encabezados mantienen sus márgenes.

La prueba de ventana comprueba el margen, el centro vertical y la
identificación del botón bajo el puntero en la esquina superior
derecha de ambas pestañas. Fallaba
antes de la corrección con Qt 6.10.3. En el [recorrido del puntero](../tab-hover/README.md)
los 16 estados de la franja de pestañas coincidieron en RGB entre versiones
en Xvfb y en Sway anidado. Al cerrar B se conservó D activa. Al volver
a A se recuperó `xa` y al deshacer quedó `a`. Los archivos no cambiaron.

## Comparación con la referencia

Se usó el árbol de trabajo sobre `c6fa4dc` con estos cambios y el SDK
Qt 6.8.2 con GCC 14.2. Se mantuvo el ejecutable de SHA-256
`16e0cd2d98957c315fb83154a9ae78e5854b719effcfe17eba1a247ce2581463`
al cambiar las bibliotecas. Los [controles previos](clang/visual.csv)
de GCC y Clang con Qt 6.8.2 coinciden en RGB. El control previo de
6.10.3 se obtuvo con Clang.

| Perfil de 1280 × 800 | Xvfb | Sway anidado |
|---|---:|---:|
| Capturas idénticas entre versiones antes | 6/46 | 6/46 |
| Capturas idénticas entre versiones después, primera pasada | 45/46 | 46/46 |
| Píxeles RGB diferentes entre versiones en los 46 pasos, antes → después | 45 027 → 14 | 45 027 → 0 |
| P06 con Ctrl+K Ctrl+S, diferencia frente a VS Code con 6.10.3, antes → después | 19,65654 → 19,39033 % | 19,71709 → 19,45088 % |
| Pasos con menor diferencia frente a VS Code con 6.10.3 | 40/46 | 40/46 |
| Pasos con mayor diferencia frente a VS Code con 6.10.3 | 0/46 | 0/46 |

En Xvfb, la única diferencia residual fue el cursor de texto de
P04 `filtered`, en x = 540, y de 20 a 33. Con Qt 6.8.2 la diferencia
frente a VS Code aumentó 0,00049 puntos porcentuales en esa captura.
Se repitió P04 con 6.8.2 y sus ocho imágenes coincidieron con el control.
La tabla registra la primera pasada sin sustituir ni enmascarar píxeles.

Con 6.10.3, los 324 resultados por región de cada perfil coinciden
con los del control de 6.8.2. En la tabla de P06 desaparecieron 2705
píxeles distintos frente a cada una de las tres referencias por perfil.
La diferencia restante con la primera referencia fue de 91 533 píxeles
sobre 522 375. En las cuatro ejecuciones pasaron las comprobaciones de
estado frente a los tres controles del perfil. Los 46 pasos siguen
superando el ruido visual. Los seis casos siguen parciales.

## Repetición

Seguir la [preparación de las bibliotecas](README.md#repetición)
y las [capturas de Linux](../../README.md) en una sesión de prueba
aislada. Definir `qt` como la ruta absoluta al directorio que contiene
`lib` y `plugins` de la distribución alternativa de confianza. Desde la
raíz, con el editor compilado, ejecutar en Bash

```bash
(
set -eu
out=$(mktemp -d)
echo "$out"
for profile in x11 wayland; do
    runner=x11
    ref=parity/linux
    flags=()
    if test "$profile" = wayland; then
        runner=sway_flow
        ref=parity/phase76g/sway
        flags=(--wayland)
    fi
    for version in system other; do
        base="$out/$profile-$version"
        (
            if test "$version" = other; then
                export LD_LIBRARY_PATH="$qt/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
                export QT_PLUGIN_PATH="$qt/plugins"
            fi
            python3 "parity/$runner.py" qt target/qt/vrs-qt "$base"
        )
        for n in 1 2 3; do
            python3 parity/check_state.py "$base" "$ref/ref$n" --qt-input
        done
        python3 parity/regions.py "$base/regions.csv" "$base" "$ref"/ref{1,2,3}
        python3 parity/compare.py "$base/diff" "$base" "$ref"/ref{1,2,3}
    done
    python3 parity/keyboard_regions.py "$out/$profile-system" "$out/$profile-other" "${flags[@]}"
done
)
```

## Integración

Pasaron formato, Clippy, arquitectura, actionlint, las 258 pruebas Rust
del workspace con rust-analyzer, una del laboratorio y 417 de Python.
El observador de rust-analyzer avisó de rutas inexistentes. Pasaron las
19 pruebas de CTest con cada versión de Qt y las de ventana y entrada
también en Xvfb y Weston anidado con ambas versiones.

Dos empaquetados Linux de los mismos ejecutables resultaron idénticos.
En Xvfb y Weston anidado se repitió la [prueba de recuperación](clang/README.md#comprobar-la-sustitución-y-la-vuelta-al-sistema)
con el paquete, sustituyendo las bibliotecas y restaurando las del sistema.
El comparador verificó los 18 guardados y el cambio de Core, Gui y
Widgets. Para arrancar Weston en el entorno separado se añadió el
directorio de `libexec_weston.so.0` a la ruta de bibliotecas del proceso.

Se compiló e inspeccionó la instalación para Windows x64 con MinGW
y Qt 6.8.2. Pasaron ventana y entrada en Wine con FreeType, con avisos de
integración del menú y del controlador Bluetooth. Falta probar esta
revisión en Windows 11, macOS Intel y Apple Silicon y los escritorios
Linux físicos. La entrega intermedia usa `[skip ci]` según el plan de G.
