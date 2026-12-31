# P06 · Entrada con IBus y candidatos

**Resultado parcial.** En Linux x64 el candidato Qt corrige el desplazamiento
del texto durante la composición sobre una selección de una línea. Conserva
el texto al cancelar. En la referencia de VS Code, al pulsar Escape y luego
guardar se perdió el texto seleccionado. Se conserva deliberadamente la
protección de VRS conforme a [PARIDAD.md](../../PARIDAD.md#cómo-decidir-si-pasa).

Se ejecutó la [sonda](../ime.py) tres veces por perfil en Debian 13 x64
con Qt 6.8.2, IBus 1.5.32-2, ibus-table 1.17.11-1 y
ibus-table-cangjie5 1.8.12-2. Cada ejecución usa archivos y perfiles nuevos,
un bus de sesión privado, un socket de IBus privado y Xvfb a 96 ppp.
En el cuarto perfil Weston anidado con Pixman aloja al editor Qt sin DISPLAY
ni XAUTHORITY. El panel GTK de IBus y la inyección de teclas siguen en X11.
Se verificó la entrada wl_keyboard. El panel aparece en el origen en este
montaje y también en la referencia X11. Quedan pendientes una sesión Wayland
completa con el método del compositor y las sesiones nativas de los otros
sistemas. La posición observada del panel no se generaliza al escritorio real.

## Protocolo y resultados

1. Abrir `a.txt` con las líneas `foo café 🌍` y `segunda`, ambas terminadas
   en CRLF. Seleccionar `foo` con Ctrl+Inicio y Ctrl+Mayús+Derecha.
2. Pulsar `a` en Cangjie 5 para ver los candidatos. El primer candidato
   provisional es 日. Pulsar Escape, guardar y leer los bytes. Si la referencia
   ha quitado `foo`, deshacer y guardar para recuperar la entrada común.
3. Repetir la selección y pulsar `a` y `2`. Comprobar que la primera línea
   guardada es `曰 café 🌍`. Deshacer una vez y guardar. Las doce ejecuciones
   recuperaron los bytes iniciales, incluidos el emoji y los saltos de línea.

| Perfil | Píxeles distintos en el sufijo | Origen del panel | Primera línea tras cancelar y guardar |
|---|---:|---|---|
| [VS Code 1.151.1](ime/code-1/candidates.png) | 0 | (0, 0) | [Sin la selección](ime/code-1/run.json) |
| [Qt 774c0e9](ime/before-1/candidates.png) | 816 | (162, 110) | [Original](ime/before-1/run.json) |
| [Qt candidato X11](ime/qt-1/candidates.png) | 0 | (137, 110) | [Original](ime/qt-1/run.json) |
| [Qt candidato Wayland](ime/wayland-1/candidates.png) | 0 | (0, 0) | [Original](ime/wayland-1/run.json) |

Los tres ensayos de cada perfil coincidieron. La [comprobación de capturas](../test_ime.py)
compara dentro de cada ejecución la región de 90 × 15 en (141, 92) al
mostrar candidatos y tras confirmar. Ambas opciones ocupan el mismo ancho.
Se excluye el carácter elegido y se comprueba el texto posterior. Antes se
dibujaba el candidato sobre la línea original, después de `foo`, tapando
parte del sufijo. El panel de GTK ocupa 106 × 229 píxeles. Los [registros](ime)
incluyen el SHA-256 de los ejecutables y los cinco estados del archivo.

El adaptador Qt compone una fila temporal con el mismo motor de texto que
la fila final. Ajusta los formatos a ambos lados de la selección, dibuja
el subrayado y calcula allí la posición del IME. La copia temporal se limita
a la línea en edición y se reutiliza entre repintados. Una línea muy larga
puede requerir una copia grande. Las selecciones multilínea siguen mostrando
el candidato en el extremo activo sin redistribuir las filas antes de
confirmar. La vista accesible mantiene el contenido del modelo hasta el
commit del IME. La [prueba de entrada](../../qt/input_test.cpp) cubre la
selección invertida, el cambio de candidato y el historial de deshacer.

## Validación

Los 46 pasos X11 del [binario medido](ime/meta.json) pasaron contra los tres
controles en los campos comprobados. El campo revision indica el commit de
partida. Las capturas, trazas y medidas coincidieron con el [perfil oscuro
anterior](contrast/flow). Siguen abiertos los seis casos de paridad.

Pasaron 14 pruebas Qt en offscreen, xcb y Wayland anidado. Se repitió la
prueba de composición de líneas tras un fallo de conexión a Xvfb. También
pasaron formato, Clippy, arquitectura, 113 pruebas Rust del workspace, una
del laboratorio y 64 de Python. La comprobación cruzada de macOS y Windows
excluye CXX y Qt. Se mantienen los avisos de notify y block 0.1.6. El
entorno de prueba usa el socket directo de IBus. Se observaron avisos por
ausencia del portal de IBus y de systemd en el bus privado.

## Repetición

Usar la [configuración de X11](../README.md), Python con Pillow y psutil,
D-Bus, IBus con panel GTK 3, Cangjie 5, los complementos de IBus para GTK 3
y Qt, Weston con kiosk-shell y el complemento Qt Wayland. El ensayo de Code
usó la opción de contenedor aislado de la referencia. Usar el aislamiento
predeterminado fuera de ese entorno. Cada destino debe ser nuevo.

```sh
for n in 1 2 3; do
    python3 parity/ime.py code "$CODE" "target/ime/code-$n"
    python3 parity/ime.py qt target/qt/vrs-qt "target/ime/qt-$n"
    python3 parity/ime.py qt target/qt/vrs-qt "target/ime/wayland-$n" --weston weston
done
python3 -m unittest discover -s parity -p test_ime.py
```
