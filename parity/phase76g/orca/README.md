# Orca y AT-SPI con dos grupos de edición

Se ejecutó el [editor Qt de d195ade](../scale/meta.json) en Debian 13 x64,
con Qt 6.8.2, Orca 48.1 y AT-SPI 2.56.2. Se usó el mismo lanzador de
[7.6E](../../phase76e/README.md#lector-de-pantalla) en un Xvfb y un bus
D-Bus privados por ensayo. Se desactivó la salida hablada y braille. La
prueba mide lo que recibe el lector y lo que expone el editor a otro proceso.

En el primer perfil el editor usa xcb. En el segundo, Weston 14 con Pixman
recibe la entrada de Xvfb y el editor usa Wayland sin DISPLAY ni XAUTHORITY.
Las [trazas por ejecución](runs.json) incluyen título, entrada del foco de
teclado y pulsación en el protocolo Wayland. Orca y la inyección de teclado
permanecen en X11. Quedan pendientes la sesión Wayland completa, la salida
hablada y las comprobaciones en equipos reales. Tampoco se evalúan aquí
VoiceOver, Narrador ni la paridad con el lector de VS Code.

En el [ensayo posterior sin servidor X](sway/README.md) se repitió este
recorrido con Orca y el editor en Wayland, incluida la síntesis de voz.

## Comprobaciones

Se alternaron tres repeticiones por perfil. Cada una comprobó que al dividir
el documento, mover el segundo cursor y seleccionar la primera palabra en el
primer grupo, el lector reconoce ambas posiciones. Tras abrir el explorador,
Extensiones y la tabla de atajos, se consultó Guardar por ID y se cerró
la tabla con Ctrl+W. Se recuperó el foco del primer grupo. Los resultados
coincidieron byte a byte en los seis ensayos. Se conserva una copia de cada
JSON común y el SHA-256 de cada muestra en runs.json.

- [Inicio](views.json) y [regreso](restored.json) con cursores en 8 y 3,
  selección de `one` únicamente en el grupo 0 y el mismo contenido.
- [Filtro y celdas de la tabla](keyboard.json) con la combinación Ctrl+S,
  el contexto de edición y el origen del comando.
- [Rectángulos iniciales](views-geometry.json) y [finales](restored-geometry.json)
  relativos a la ventana. Se consultaron cinco puntos por carácter, veinte
  caracteres por vista, dos vistas y dos momentos. Las 2400 consultas
  devolvieron el desplazamiento correspondiente. El primer carácter del
  grupo 0 pasó de x=123 a x=423 y el del grupo 3 de x=588 a x=738.

El primer intento exploratorio con Weston mantuvo pulsada la flecha derecha
unos 450 ms. Se observó `repeat_info(40, 400)`, la selección esperada y
después un movimiento adicional. El [arnés](../../orca.sh) envía ahora
Ctrl+Mayús+Derecha con una demora de 90 ms entre eventos de xdotool en
ambos perfiles. Se conservan los avisos de Window:Destroy de Qt. El
[control de Qt independiente](../headers/README.md) también los produce.
No se registró el aviso de interfaz de texto inválida en las seis ejecuciones.

## Reproducción

En una cuenta de prueba aislada, sin otro lector activo, preparar el
[entorno de Orca](../../phase76e/README.md#reproducción), Weston con
kiosk-shell y el complemento Qt Wayland. El directorio debe ser nuevo
en cada ensayo. La [sonda](../../atspi_geometry.py) emplea PyGObject desde
el Python del sistema. Las pruebas de archivos solo requieren Python.

```sh
for n in 1 2 3; do
    sh parity/orca.sh target/qt/vrs-qt "target/orca-x11-$n"
    VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/orca-wayland-$n"
done
python3 -m unittest discover -s parity -p test_orca.py
```

## Orca 51

El arnés admite también Orca 51.x, que retiró `-e` y `-d`, añade una
dirección tras el nombre de cada objeto y no termina en punto las líneas
leídas. [orca_log.py](../../orca_log.py) retira esa dirección antes de
analizar el registro. Sin VRS_VOICE la voz queda activa y se dirige a un
socket inexistente.

En Arch, con Qt 6.8.2, pasaron todos los modos de VRS_FILES en Xvfb y Weston
y el recorrido de [orca_wayland.sh](../../orca_wayland.sh) en Sway anidado.
El modo `group` pasó además con Qt 6.12.1. Orca 51 rechaza una segunda
instancia del mismo usuario. Para ejecutar varios ensayos a la vez hay que
separar sus espacios de procesos con `unshare`.
