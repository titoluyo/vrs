# P03 · Cerrar y recorrer editores desde Ctrl+Tab

Con tres pestañas fijas y b.txt activo, el orden reciente es b.txt, a.txt,
src/c.txt. En [VS Code 1.151.1](../../reference.json) Ctrl+Tab resalta la
segunda fila. Mantener Control y pulsar abajo dos veces y arriba tres
veces recorre las filas 3, 1, 3, 2 y 1. Escape deja b.txt activo. Al
reabrir, el clic en la X de a.txt cierra solo esa pestaña. Soltar Control
deja abierto el selector sin fila resaltada. Otro Ctrl+Tab resalta la
primera. Tras Escape y Ctrl+Tab, Enter activa c.txt antes de soltar Control.

Los tres controles de X11 ([1](ref1.json), [2](ref2.json), [3](ref3.json))
coincidieron en las 16 observaciones. La [versión anterior](before.json)
de Qt en `aee889b` difería en 11, algunas por arrastre del clic que activaba
a.txt. La [actual](after.json) coincidió en las 16. Se volvió a ejecutar
el script con ambos programas y se reprodujeron los dos informes.

| Gesto | Referencia | Antes | Ahora |
|---|---|---|---|
| Flecha abajo | [c.txt](ref1-down.png) | [a.txt](before-down.png) | [c.txt](after-down.png) |
| Clic en la X | [Quedan dos filas](ref1-close.png) | [Activa a.txt](before-close.png) | [Quedan dos filas](after-close.png) |
| Enter | [Activa c.txt](ref1-accept.png) | [Selector abierto](before-accept.png) | [Activa c.txt](after-accept.png) |

El [resolvedor](../../../crates/commands/src/lib.rs) restringe estos gestos al
selector. El [puente](../../../crates/qt-bridge/src/navigation.rs) mantiene
la selección por identificador de vista y usa el flujo normal de cierre.
Las [pruebas de sesión](../../../crates/qt-bridge/src/tests.rs) cubren
eventos obsoletos, grupos distintos, cierre de la última vista del grupo
y cancelación de una confirmación con texto modificado. El
[adaptador Qt](../../../qt/recent.cpp) reutiliza el control de cierre de las
pestañas y mantiene a lo sumo dos botones activos, para la fila resaltada y la
que queda bajo el puntero. El [ensayo de cierres tardíos](../recent-close/README.md)
explica la retirada de botones al cambiar la selección.
La [prueba posterior de accesibilidad](../cycle-reader/README.md)
también comprueba la estabilidad de las filas y lo que Orca anuncia al
recorrer rápidamente pestañas con el mismo nombre.

## Reproducción

Desde la raíz con el [entorno de paridad](../../README.md), indicar en
`CODE` la ruta al ejecutable de la referencia. Cada salida debe ser nueva.
Añadir `--container` solo a VS Code dentro del contenedor aislado.

```sh
for n in 1 2 3
do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/recent.py code "$CODE" "target/recent/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/recent.py qt target/qt/vrs-qt target/recent/qt
```

La [sonda](../../recent.py) comprueba el foco de la ventana, las entradas y
los hashes de los tres archivos. Cada estado contiene el nombre inicial
del título, la visibilidad estimada del selector y los índices resaltados
desde cero. El muestreo de color en x=630 e y=22, 44 y 66 está limitado a
este tema, escala y ventana de 1280 × 800. Las capturas permiten revisar
las etiquetas y los botones. Persisten diferencias en iconos, tipografía,
sombra y fondo al pasar el puntero. La coincidencia de las señales externas
no demuestra que el foco accesible sea idéntico en ambos programas.

## Regresión

Los 46 pasos ordinarios pasaron las comprobaciones de estado con cada
uno de los tres controles de cada perfil. Frente a la [serie del
menú](../header/README.md) solo cambió el porcentaje de píxeles
distintos de la imagen completa en P03 al mantener Control.

| Perfil | Anterior | Actual | Evidencia de P03 |
|---|---:|---:|---|
| [X11](x11/results.csv) | 11,085 % | 10,749 % | [Traza](x11/trace.json), [captura](x11/held.png), [diferencia](x11/diff-held.png), [regiones](x11/regions.csv) |
| [Wayland en Sway anidado](wayland/results.csv) | 11,147 % | 10,811 % | [Traza](wayland/trace.json), [captura](wayland/held.png), [diferencia](wayland/diff-held.png), [regiones](wayland/regions.csv) |

Los metadatos identifican el ejecutable y la revisión base. Pasaron 15
pruebas de Qt 6.8.2 en offscreen, 14 con Xvfb y 14 en Weston anidado,
120 de Rust en el workspace con rust-analyzer, una del laboratorio, 83
de Python, formato, Clippy y arquitectura. Las comprobaciones cruzadas
para macOS Intel, Apple Silicon y Windows MSVC cubren Rust sin CXX. Sigue
el aviso de compatibilidad futura de block 0.1.6 en macOS. Faltan la
ejecución nativa y la validación gráfica en esos tres destinos y las
sesiones físicas en Linux. El recorrido ampliado con clic en la X se midió
en X11. En Weston el clic se simuló dentro de la prueba de navegación.
