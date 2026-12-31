# Contraste al cambiar de grupo

Se aplicó la misma [paleta local](../contrast/palette.json) a VS Code
1.151.1, Qt de `a2774a9` y el candidato de esta entrega. El manifiesto
declara `hc-light`. Se comparan diez colores RGB explícitos del editor,
con una prueba centrada en la selección y la línea actual. La interfaz
exterior de VRS conserva el estilo oscuro. Quedan pendientes la herencia
del tema base, transparencias, colores semánticos, alto contraste del
sistema y el resto de la interfaz en todos los destinos.

## Linux x64 sobre Xvfb

| Estado del primer grupo | VS Code | VRS previo | VRS actual |
|---|---:|---:|---:|
| Línea actual | [18,71](contrast/code-1/line.png) | [21,00](contrast/before-1/line.png) | [18,71](contrast/qt-1/line.png) |
| Selección con Mayús+Fin | [18,80](contrast/code-1/active.png) | [1,12](contrast/before-1/active.png) | [18,80](contrast/qt-1/active.png) |
| Foco en el segundo grupo | [11,93](contrast/code-1/split.png) | [1,92](contrast/before-1/split.png) | [11,93](contrast/qt-1/split.png) |
| Regreso con Ctrl+1 | [18,80](contrast/code-1/restored.png) | [1,12](contrast/before-1/restored.png) | [18,80](contrast/qt-1/restored.png) |

Los valores son razones de contraste respecto a 1 según la [fórmula de
luminancia relativa](https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio).
La [prueba](../test_contrast.py) utiliza los dos colores más frecuentes en
el interior de la primera línea, región de 221 × 12 con origen (77, 7) en
cada recorte. Se comprobaron texto y fondo en los nueve ensayos. El tema
indica blanco en la selección, azul oscuro al activarla y púrpura al
desactivarla. Antes se pintaba el texto negro del documento sobre ambos
fondos y el grupo inactivo usaba gris fijo. En la línea sin selección el
fondo era blanco porque se usaba el color de relleno solo para el borde.

La prueba verifica el foco externo, el portapapeles al regresar y los
bytes UTF-8 con CRLF. En las tres repeticiones por aplicación los recortes
coincidieron salvo la primera fila de píxeles de VS Code, en el extremo
inferior de la ruta del directorio temporal. Se conservan los recortes
originales. Siguen visibles diferencias en los indicadores de espacios,
el minimapa, los bordes y la rasterización. Estas mediciones no certifican
accesibilidad global ni la aprobación visual de P05.

Rust importa las claves RGB y distingue un color de selección negro de
una clave ausente. En ausencia de `editor.selectionForeground` Qt conserva
el color de cada token. El [ensayo de widgets](../../qt/contrast_test.cpp)
comprueba la selección en los dos estados y el cierre sin escritura.
La interfaz de recuperación egui conserva su presentación anterior.

## Repetición

Usar el [perfil X11](../README.md), Python con Pillow y psutil, Xvfb,
xdotool y xclip. La referencia se probó en contenedor aislado con
`--container` para VS Code. Fuera del contenedor usar el aislamiento
predeterminado. Repetir también con el binario previo en otra ruta.

```sh
for n in 1 2 3; do
    python3 parity/contrast.py code "$CODE" "target/contraste/code-$n"
    python3 parity/contrast.py qt target/qt/vrs-qt "target/contraste/qt-$n"
done
python3 -m unittest discover -s parity -p test_contrast.py
ctest --test-dir target/qt -C Release -R contrast --output-on-failure
```

## Regresión con el perfil oscuro predeterminado

El primer ensayo de P05 mostró el borde de la línea actual del grupo sin
foco un píxel por encima de la referencia. La fila superior ocupaba las
coordenadas 89 y 90 frente a 90 y 91 en VS Code. Tras alinear el borde
se repitieron los [46 pasos](contrast/flow) frente a los tres controles.
Coincidieron los campos de estado comprobados. La mediana de píxeles
diferentes frente al primer control bajó del 11,146 % al 10,979 %.
En 40 pasos la diferencia descendió y en los otros seis fue idéntica.
Ver los [valores previos](headers/x11/results.csv), los [actuales](contrast/flow/results.csv)
y las [regiones](contrast/flow/regions.csv). El campo revision registra
el commit de partida. El SHA-256 corresponde al binario con los cambios
locales aplicados. Ninguno de los seis casos alcanza aún paridad completa.

Pasaron las 14 pruebas Qt en offscreen, X11 con Xvfb y Wayland con Weston
anidado, incluidas las cuatro escalas del cliente y rust-analyzer. Se
repitió navegación en otra pantalla virtual al fallar una conexión xcb.
Pasaron las comprobaciones de AGENTS.md, 113 pruebas Rust del workspace,
una de laboratorio y 62 de Python. Las comprobaciones cruzadas de macOS
y Windows excluyen CXX y Qt. Siguen pendientes los ensayos nativos y
gráficos en esos destinos. Se mantienen los avisos de notify y block 0.1.6.
