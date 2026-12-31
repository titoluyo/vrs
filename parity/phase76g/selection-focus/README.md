# P06 · Selección al pasar el foco a la barra lateral

En `12ff669` el grupo seguía activo al enfocar el filtro de Extensiones
o el Explorador. El editor seguía pintando la selección con el color
activo. Ahora [el editor](../../../qt/editor.cpp) exige que la vista
esté activa y tenga el foco del teclado. Al cambiar de foco se repinta
el área visible. Rust conserva la selección y el grupo activo.

## Recorrido con cuatro líneas

La [prueba](../../selection_focus.py) reutiliza el archivo de
[espacios y tabuladores](../selected-spaces/README.md), con CRLF,
acento combinado y emoji. Se abrió `alpha.txt` mediante Ctrl+P. Antes
de cada gesto se dejó `BASE` en el portapapeles. Se pulsó Ctrl+C
solo en los pasos del editor. El control externo verificó que la ventana
mantuvo el foco y que los archivos conservaron sus bytes. La prueba de
Qt comprueba por separado qué widget recibió el teclado.

| Paso | Lugar | VS Code | Qt anterior | Qt actual | Portapapeles |
|---|---|---|---|---|---|
| Ctrl+A | Editor | #264f78 | #264f78 | #264f78 | Texto completo |
| Ctrl+Mayús+X | Extensiones | #3a3d41 | [#264f78](old-extensions.png) | [#3a3d41](qt-extensions.png) | BASE |
| Ctrl+1 | Editor | #264f78 | #264f78 | [#264f78](qt-return.png) | Texto completo |
| Ctrl+Mayús+E | Explorador | #3a3d41 | #264f78 | #3a3d41 | BASE |
| Ctrl+1 | Editor | #264f78 | #264f78 | #264f78 | Texto completo |

Se ejecutaron tres controles de VS Code 1.151.1, uno de Qt anterior
y dos de la candidata en cada perfil Linux x64, Xvfb y Sway anidado.
Los doce recorridos produjeron la misma [traza](states.json).
El [informe](sessions.json) contiene las huellas de los ejecutables,
el color común de las cuatro filas y el recuento de píxeles distintos
respecto al primer control de cada perfil.

Se exigió que el fondo ocupara más de la mitad de cada franja de 88 × 19
desde (423, 90), una por fila. Para la diferencia RGB se usó el rectángulo
completo de 119 × 76 desde ese origen, incluidos los extremos de las filas,
sin máscaras. En Extensiones y el Explorador, la diferencia bajó de 7525 a
1591 píxeles de 9044 (83,20 % a 17,59 %) en ambos perfiles. En los tres
pasos del editor hubo 1594 píxeles distintos antes y después. Entre
controles se observaron hasta 66 píxeles distintos del primero. Quedan
diferencias de geometría y rasterización.

## Regresión y límites

En los flujos P01–P06 se comprobaron los 46 estados con tres referencias
por perfil. De las 92 capturas de Qt, 88 coinciden con las anteriores.
En ambos perfiles cambiaron 474 píxeles de la selección en
`P06/extensions` y 78 en `P06/chord`, donde la tabla de atajos cubre parte
del texto. Los CSV de ventana y regiones no variaron. En el caso original,
al seleccionar `001` con Ctrl+Mayús+Derecha, el fondo predominante de
VS Code es #495560 con foco y #4f5051 en Extensiones. Qt usa los colores
de la tabla. La diferencia de esa selección de una palabra sigue abierta.

El [control de contraste](../../../qt/contrast_test.cpp) comprueba la
selección accesible, el texto claro y los colores del tema al pasar al
filtro, regresar con Ctrl+1 y dividir el grupo. Falló en la versión
anterior al exigir el fondo inactivo #582154. En las primeras pruebas
gráficas se intentó leer el color activo antes de recibir el foco.
El control espera ahora hasta cinco segundos por el foco real. Pasó en
Xvfb y Weston anidado, y con `offscreen` a 100 %, 125 %, 150 % y 200 %.

Pasaron 19 pruebas de CTest, 267 del workspace Rust con rust-analyzer,
una del laboratorio Rust y 494 de Python. También pasaron formato, Clippy,
actionlint y los cuatro grafos de arquitectura. Se observaron avisos de
vigilancia de rutas ausentes de rust-analyzer. Esta entrega intermedia
usa `[skip ci]`. Quedan pendientes la ejecución nativa de esta revisión en
Windows 11 y los dos Mac y las pruebas físicas en los cinco destinos.

## Repetición

Preparar el [laboratorio de paridad](../../README.md) y compilar Qt en
Release. Ejecutar con la variable `CODE` apuntando a la referencia.
Usar `--container` con Code solo en un contenedor aislado que lo requiera.

```bash
set -e
out=$(mktemp -d)
for perfil in x11 wayland; do
    flags=()
    if [ "$perfil" = wayland ]; then flags+=(--wayland); fi
    for app in ref1 ref2 ref3 qt; do
        bin=(code "$CODE")
        if [ "$app" = qt ]; then bin=(qt target/qt/vrs-qt); fi
        VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
            python3 parity/quick_files.py --selection-focus "${flags[@]}" "${bin[@]}" "$out/$perfil-$app"
    done
done
```

Para comprobar el contraste en una sesión física de Omarchy

```bash
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target contrast-test vrs-qt --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/contrast-test "$PWD/parity/contrast"
```

El control debe salir con código cero. En la
[prueba de espacios de Omarchy](../../../packaging/arch/README.md#comprobar-espacios-y-tabuladores),
con el tema predeterminado, repetir los cinco pasos de la tabla y confirmar
el cambio de color sin perder selección al volver.
