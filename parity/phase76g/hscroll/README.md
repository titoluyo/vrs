# P05 · Ancho de texto y desplazamiento horizontal en Qt

En la [prueba anterior](../single-row/README.md) una vista recuperó 14
píxeles de alto al escribir y deshacer. La revisión de
control histórico `87cd093`
usaba el borde derecho de la vista como ancho mínimo del documento al
editar. Esto dejaba una barra horizontal incluso si cabían todas las líneas.

En Linux x64 con Qt 6.8.2, el complemento offscreen y escalas 1, 1,25,
1,5 y 2, se observaron dos casos.

- Seleccionar todo, sangrar las 200 líneas cortas, revertir la sangría,
  deshacer ambas operaciones y dividir dejaba un máximo horizontal de 313
  píxeles en el primer grupo y cero en el segundo. La diferencia de altura
  desaparecía al editar.
- Seleccionar la única línea larga de texto Unicode y reemplazarla por
  una letra reducía la posición a cero. El máximo seguía en 93 673 píxeles.

Ahora el [editor](../../../qt/editor.cpp) calcula el ancho solo con las
medidas de texto. Mientras cambia el contenido, conserva el desplazamiento
actual de forma provisional hasta conocer el ancho. La última tanda de
medición progresiva actualiza la barra aunque el ancho medido no aumente.
Esto evita recortar una posición válida al editar en medio de una línea
larga y permite retirar la barra al acortarla.

La [prueba de edición](../../../qt/editing_test.cpp) comprueba que el
máximo es cero en los dos grupos y tras el reemplazo. Vuelve a comparar
la imagen completa de cada vista al deshacer. En la línea larga se
comprueba también que al insertar y deshacer en el centro se conserva
el desplazamiento y que al deshacer el reemplazo se recupera el recorrido.

## Guardado y reapertura

La [sonda](../../short_line.py) abre un archivo temporal con una fila
de 620 repeticiones de texto con acentos, una marca combinante, japonés
y emoji. Usa Fin, Ctrl+A, x, Ctrl+S y Ctrl+Inicio. Comprueba que el archivo
contiene un único byte y cierra la ventana. Lo abre de nuevo, pulsa
Ctrl+Inicio y compara los canales RGB de las dos capturas de 1280 × 800.
El tema es Aurora y el renderizado es por software.

| Perfil | Control al guardar y reabrir | Qt corregido al guardar y reabrir |
|---|---|---|
| Xvfb | [Guardar](before/x11/saved.png) · [Reabrir](before/x11/reopened.png) · 12 964 píxeles distintos | [Guardar](after/x11/saved.png) · [Reabrir](after/x11/reopened.png) · 0 |
| Sway anidado | [Guardar](before/wayland/saved.png) · [Reabrir](before/wayland/reopened.png) · 12 964 píxeles distintos | [Guardar](after/wayland/saved.png) · [Reabrir](after/wayland/reopened.png) · 0 |

Las tres ejecuciones por binario y perfil dieron el mismo resultado.
La tabla enlaza la primera. La diferencia del control ocupa exactamente
la barra horizontal, de x = 53 a 978 y de y = 754 a 767.
La comparación es interna a cada ejecución. La ruta temporal que muestra
la ventana cambia entre ejecuciones. Los informes de [control](before/report.json)
y [Qt corregido](after/report.json) identifican los ejecutables por SHA-256.

Con el [entorno de paridad](../../README.md) y los dos binarios release,
guardar la ruta anterior en `QT_ANTERIOR` y ejecutar desde la raíz.

```bash
out=$(mktemp -d)
python3 parity/short_line.py "$QT_ANTERIOR" "$out/before"
python3 parity/short_line.py target/qt/vrs-qt "$out/after"
python3 -m unittest discover -s parity -p test_short_line.py
```

La prueba unitaria recalcula los informes a partir de las capturas
publicadas. Para repetir en [Omarchy](../../../packaging/arch/README.md#editar-líneas-unicode-largas-en-hyprland)
se puede usar el recorrido sin instalar.

## Cobertura y límites

Pasaron las 233 pruebas de Rust con rust-analyzer, una del laboratorio,
301 de Python y 16 de CTest. Se verificaron formato, Clippy, arquitectura
y actionlint. El recorrido habitual de 46 pasos se comprobó contra tres
referencias por perfil. Las 92 imágenes y los CSV por ventana y región
coincidieron con los del control. Persisten las diferencias con VS Code.

Edición, ventana, entrada y navegación pasaron en Xvfb, Weston anidado
y Wine con FreeType. Se compiló con MinGW y se comprobó la instalación.
Wine emitió avisos de winemenubuilder y winebth. Los chequeos cruzados
de Rust para Windows MSVC y ambos macOS excluyeron el puente CXX. Sigue
el aviso de compatibilidad futura de `block 0.1.6` en macOS. Las pruebas
con barras superpuestas del sistema y los cinco escritorios físicos
siguen pendientes.
