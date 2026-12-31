# P06 · Composición con la selección fuera de pantalla

En `fcd2683`, al seleccionar `foo` en la primera fila y girar la rueda
doce pasos hacia abajo, VRS seguía mostrando la fila 37 al componer
`日`. La lista de candidatos se abría sin que se viera la palabra
que se iba a sustituir. VS Code 1.151.1 volvía a la primera fila.

La [vista](../../../qt/editor.cpp) distingue la posición visible de la
posición guardada para la pestaña. Al recibir el [texto provisional](../../../qt/ime.cpp)
reutiliza la cuadrícula vertical para mostrar la línea completa antes
de preparar sus glifos y consultar el cursor. Los cambios de candidato
conservan el encuadre original, incluido el recorte superior en píxeles.
Al cancelar, se recupera ese encuadre. Al confirmar, el modelo de Rust
aplica una sola edición y el editor revela el cursor resultante.

## Cangjie 5 con IBus

Se usaron el [entorno de P06](../IME.md) y el mismo archivo desechable
de 200 filas con CRLF, acentos y emoji en cada ejecución. Se seleccionó
la primera palabra, se desplazó la vista y se pulsó A. Se canceló con
Escape, se guardó y se repitió desde la selección inicial para elegir
el segundo candidato, guardar, deshacer y guardar de nuevo.

[Mediciones y huellas de cada guardado](vertical.json). Se compararon
regiones de 500 × 360 capturadas en ventanas de 1280 × 800. Para saber
si la composición y el resultado estaban a la misma altura se comparó
la numeración en (70, 258), de 33 × 77. El panel de IBus podía tapar el
primer renglón de VS Code. En Qt se midió también el texto posterior al
candidato en (141, 92), de 90 × 15. Los porcentajes indican píxeles RGB
distintos entre estados del mismo recorrido.

| Perfil | Repeticiones | Numeración al componer frente a confirmar | Texto posterior | Numeración antes de componer frente a cancelar |
|---|---:|---:|---:|---:|
| VS Code, Xvfb | 3 | 0 % | Panel superpuesto | 24,39984 % |
| VRS anterior, Xvfb y Weston | 1 por perfil | 18,85085 % | 32,51852 % | 0 % |
| VRS actual, Xvfb y Weston | 3 por perfil | 0 % | 0 % | 0 % |

En los tres controles de VS Code, cancelar y guardar eliminó `foo`.
Se deshizo esa edición para repetir el gesto. VRS protege la selección
y los bytes originales al cancelar, conforme a [PARIDAD.md](../../../PARIDAD.md#cómo-decidir-si-pasa).
En ambos editores quedaron `曰 café 🌍` al confirmar y los bytes originales
al deshacer. Las primeras mediciones de Code se vieron afectadas por
la carga del tema y el guardado asíncrono. La sonda espera el fondo
definitivo antes de empezar y verifica en disco el resultado de cada
confirmación y deshacer.

## Comunicación con el compositor

La [sonda de text-input-v3](../../wayland_ime.py) compone y cancela
en Sway anidado sin XWayland. Verifica la selección recibida por el
compositor y lee las coordenadas del protocolo en la ventana de 1280 × 800.
A diferencia del panel externo de IBus, este ensayo comprueba directamente
qué rectángulo comunicó Qt. Tres ejecuciones por configuración dieron
informes idénticos.

| Cliente | Rectángulo durante la composición (x, y, ancho, alto) | Al cancelar |
|---|---|---|
| [Anterior con 6.8.2](vertical-before.json) | 53, 89, 0, 0 | Sin actualización |
| [Actual con 6.8.2](vertical-after.json) | 137, 91, 1, 19 | 53, 89, 0, 0 |
| [Actual con 6.10.3](vertical-other.json) | 137, 91, 1, 19 | 53, 89, 0, 0 |

La posición vacía al cancelar corresponde al retorno a la vista desplazada.
El contexto siguió siendo `foo café 🌍` con cursor 3 y ancla 0. En un
ensayo inicial se cerró el cliente antes de que le llegara la cancelación.
Ahora la sonda espera esa entrega y, en la candidata, el rectángulo de
respuesta antes de detener el proceso.

## Repetición

Partir de la [configuración de IBus](../IME.md#repetición) y de la
[sonda de Sway](../textv3/README.md#repetición). Usar directorios nuevos
en cada ejecución. Para probar la otra versión de Qt, añadir `--qt`
con la ruta que contiene `lib` y `plugins` al último comando.

```sh
python3 parity/ime.py code "$CODE" target/vertical-code --scrolled
python3 parity/ime.py qt target/qt/vrs-qt target/vertical-x11 --scrolled
python3 parity/ime.py qt target/qt/vrs-qt target/vertical-weston --scrolled --weston weston
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/wayland_ime.py target/qt/vrs-qt \
    "$CARGO_TARGET_DIR/debug/vrs-ime-probe" target/vertical-sway --vertical
```

En un escritorio real se puede usar el [archivo de prueba de Omarchy](../../../packaging/arch/README.md#dividir-el-editor-sin-perder-la-posición-de-lectura).
Seleccionar `001`, desplazar la vista con la rueda y empezar a componer
con el método de entrada local. Comprobar la fila y la posición del panel
antes de confirmar. Cancelar debe recuperar la vista y la selección.
Repetir, confirmar y deshacer. Anotar el sistema, el método de entrada,
la escala y cualquier diferencia. Cerrar sin guardar cambios.

## Regresiones

La [prueba de entrada de Qt](../../../qt/input_test.cpp) falló en el
ejecutable de control por el rectángulo vacío. Con la corrección pasó
para una selección situada por encima y por debajo de la vista, y para
una fila con siete píxeles recortados. También se probaron el cambio de
candidato, la selección invertida, Escape, la confirmación como una sola
edición y deshacer. Se comprobaron la revisión, la posición guardada y
los bytes del archivo. La prueba pasó en Xvfb con xcb y en Weston tras
reiniciar la pantalla de prueba con `-noreset` por un fallo de conexión
de Xvfb. Pasó también con `offscreen` a 100, 125, 150 y 200 %.

En Linux pasaron las 19 pruebas de CTest con Qt 6.8.2 y 6.10.3.
También se repitieron la [prueba horizontal](README.md) con ambas
bibliotecas y la prueba de IBus sin desplazar con Xvfb y Weston.
En Xvfb y Sway anidado los 46 pasos de P01–P06 conservaron las señales
de estado frente a las tres referencias de cada perfil.

Frente a `fcd2683` coincidieron las seis trazas por perfil, las 46
capturas de Xvfb y 45 de 46 en Sway. En `P06/chord.png` cambió una
columna de 19 píxeles en x=167, y=145…163, en el campo lateral de atajos.
La diferencia de ventana completa frente a VS Code pasó de 19,45020 %
a 19,45176 %, dentro del 0,03477 % de variación entre referencias.
Al repetir P06 coincidieron todas sus capturas, la traza y los bytes
guardados tras componer. Estos ensayos no acreditan la posición de los
paneles de candidatos ni la entrada en los cinco escritorios físicos.

Pasaron formato, Clippy con todas las características, arquitectura,
266 pruebas de Rust del workspace con las integraciones de rust-analyzer,
una del laboratorio y 475 de Python. Se observaron avisos de rutas de
`notify`. Se comprobó el núcleo y el modelo con `cargo check` para macOS
x64 y arm64 y Windows MSVC x64. El producto compilado con MinGW pasó
la inspección de instalación y las pruebas de entrada y geometría en
Wine con FreeType. Wine emitió avisos sobre el menú y Bluetooth.
Esta entrega intermedia usa `[skip ci]` y deja la ejecución nativa de
Windows y ambos Mac para la siguiente matriz de 7.6G.
