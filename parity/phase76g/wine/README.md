# 7.6G · Ejecución de Windows GNU bajo Wine

Ensayo en Debian 13 x64 con Wine 10.0 (Debian 10.0~repack-6),
Xvfb y Qt 6.8.2. Se usó el [SDK cruzado de MinGW](../mingw/README.md).
El [informe de ejecución](report.json) identifica los binarios probados.
Los hashes de Qt y sus pruebas coinciden con el [inventario PE](pe.json).
Es una prueba de compatibilidad sobre Linux. Siguen pendientes las
pruebas con MSVC en Windows 11, Narrador, IME y DPI por monitor.

En una repetición posterior, el motor predeterminado de Wine solicitó
varios TiB para dibujar texto. El [control de fuentes](FUENTES.md)
explica el riesgo y la configuración de FreeType del guion actual.
El primer informe se obtuvo con el motor predeterminado. No repetir
ese perfil sin limitar antes la memoria del proceso.

## Errores reproducidos

En la [primera medición](before.json) con los [binarios anteriores](../mingw/pe.json),
cinco de los 45 puntos de la línea bidireccional fallaron al 100 %.
En la posición UTF-16 6030 del emoji 🌍, la interfaz accesible devolvía
6032. La fuente de mapas de bits Noto Color Emoji daba un avance de
cero al glifo. Una caja mínima de un píxel ocultaba ese problema.

En Windows, después de la fuente fija, el editor da prioridad a Segoe UI
Emoji y a Noto Sans Symbols2 antes de usar Noto Color Emoji. En este
perfil faltaba Segoe UI Emoji y se usó la alternativa de contorno.
La prueba verifica también que el glifo tenga avance positivo.
Con escalas de 100, 125, 150 y 200 % se midieron 14 píxeles lógicos en
Wine y 15 en [X11](x11-scale.json) y [Wayland](wayland-scale.json).
Cada medición dio cero errores en los 45 puntos de texto mixto y en los
otros 65 puntos. El guion comprueba la escala efectiva porque Wine puede
filtrar variables QT_* heredadas de Linux.

El primer intento de volver a egui abortó en cosmic-text con
`no default font found`. El directorio Windows de fuentes del prefijo
estaba vacío. Al añadir fuentes el fallo desapareció. El adaptador de
egui ahora comprueba si la base contiene alguna fuente antes de delegar
la composición. En su ausencia usa las fuentes integradas de la vista,
que pueden carecer de algunos glifos. Se añadió una prueba unitaria y
se repitió la recuperación en un prefijo nuevo sin copiar fuentes.

## Pruebas

- Tres arranques con `--check-install` tras mover la instalación a una
  ruta con espacios y caracteres japoneses. Se verificaron los módulos
  de Qt y el complemento qwindows, el guardado temporal y la salida.
- Pasaron 17 pruebas del puente y 13 casos de Qt con plataforma windows,
  incluidas las cuatro escalas. Se excluyeron la prueba del puente con
  el servidor real y el caso de lenguaje de Qt. El [ensayo con las herramientas
  Rust de destino](LENGUAJE.md) amplía este primer control.
- Se completaron tres recorridos Qt → egui → Qt con nueve salidas
  normales. En `sesión 東京.txt`, Qt reemplaza el primer grafema 👩🏽‍💻
  por x, egui antepone r y Qt elimina esa r. Cada programa guarda y
  cierra antes de abrir el siguiente. Coincidieron los SHA-256 antes y
  después de cada paso con los controles en [Xvfb](x11.json) y
  [Weston anidado](wayland.json). Se conservaron los 400 finales CRLF,
  los acentos combinados y el resto de los emoji.
- En Linux pasaron 15 pruebas CTest, incluido el servidor real, y
  14 por sesión gráfica en X11 y Wayland. En Weston se observó que
  preparar el desplazamiento antes de medir las filas podía limitarlo
  a cero. La prueba de navegación ahora usa la restauración del editor
  y verifica ambas barras antes y después de cambiar de vista. Pasó
  cinco repeticiones adicionales en Weston.
- Pasaron formato, Clippy, arquitectura, actionlint, 121 pruebas de Rust
  del workspace, una del laboratorio y 86 de Python. Pasó Clippy para
  Windows GNU con el puente. Los controles cruzados de Rust para macOS
  y Windows MSVC excluyeron el puente. Persiste el aviso de compatibilidad
  futura de block 0.1.6 en macOS.

Wine emitió diagnósticos de inicialización de RPC, SysWOW64, Bluetooth
y setupapi. El ensayo solo cubre las operaciones observadas en x64.
Se necesita una instalación limpia de Windows para comprobar los
servicios del sistema y decidir sobre la distribución.

## Repetición

Usar solo binarios propios de confianza. Wine puede acceder a archivos
del anfitrión. Preparar Wine x64, Xvfb, xauth, xdotool, python-xlib,
Noto Color Emoji y Noto Sans Symbols2. Seguir primero la
[construcción cruzada](../mingw/README.md#construir-vrs) con un
directorio de compilación nuevo. Usar el único ejecutable del puente
que indicó Cargo con `--no-run` y un destino de informe que no exista.

```sh
export CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc
build="$PWD/target/qt-win"
export CARGO_TARGET_DIR="$build/cargo"
cargo build --locked --release -p vrs-desktop --target x86_64-pc-windows-gnu
lib="$CARGO_TARGET_DIR/x86_64-pc-windows-gnu/release"
(ulimit -v 16777216 && VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -noreset' \
  python3 scripts/check_wine.py target/install-win "$build" \
    "$lib"/build/vrs-qt-bridge/*/out/vrs_qt_bridge-*.exe \
    "$lib/vrs-desktop.exe" target/wine-76 --wine wine64)
```

El [guion](../../../scripts/check_wine.py) crea su propio WINEPREFIX
y escribe `report.json` al finalizar. Los binarios, el perfil y las
copias de trabajo quedan fuera del repositorio.
