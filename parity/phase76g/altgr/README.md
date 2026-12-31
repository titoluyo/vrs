# 7.6G · AltGr con distribución española

En el control `fffdeab`, después de seleccionar todo, escribir @ con
AltGr+2 y deshacer, pulsar Alt izquierdo+2 sustituyó el documento por
un único dígito en Qt y egui. Ctrl+S lo escribió en disco. VS Code
1.151.1 conservó el texto en X11 y Wayland. En Wine, Qt también aceptó
los caracteres de reserva `2E` con Ctrl izquierdo+Alt izquierdo+2 y E.

Se separó la decisión de insertar texto de la resolución de atajos en
[vrs-commands](../../../crates/commands/src/keys.rs). Se preserva Option
en macOS. El [adaptador de egui](../../../crates/desktop/src/input.rs)
filtra el evento de texto que sigue a Alt. En Windows, si Qt entrega
Ctrl+Alt, el [adaptador Qt](../../../qt/input.cpp) consulta la distribución
activa con ToUnicodeEx sin consumir el estado de las teclas muertas.
Acepta como texto la salida confirmada por el sistema. La entrada por
IME sigue su propia ruta.

## Resultados

Cada enlace lleva a la primera de tres trazas idénticas por combinación.
Los archivos numerados incluyen SHA-256 del ejecutable, los siete guardados
UTF-8 leídos sin conversión de fin de línea y el código de salida.

| Perfil | Code | egui | Qt |
|---|---|---|---|
| Debian 13 x64, Xvfb | [3/3](x11-code-1.json) | [3/3](x11-egui-1.json) | [3/3](x11-qt-1.json) |
| Sway anidado sobre Xvfb, cliente Wayland | [3/3](sway-code-1.json) | [3/3](sway-egui-1.json) | [3/3](sway-qt-1.json) |
| Windows GNU x64, Wine 10 | Sin referencia nativa | [3/3](wine-egui-1.json) | [3/3](wine-qt-1.json) |

El [ensayo](../../altgr.py) inyecta códigos físicos de XTest con el mapa
`es`. Escribe una letra, nueve símbolos con AltGr, ñ y á con acento
muerto. Sustituye todo por @ y deshace. Selecciona de nuevo el texto
antes de Alt+2 y de Ctrl+Alt+2 y E. Tras cada grupo mueve el cursor al
final y añade una marca. Un guardado omitido, la pérdida de texto o
la conversión de CRLF hacen fallar la prueba. Las 168 lecturas coincidieron.
Al calibrar la prueba, la primera lectura de Code a 300 ms precedió a la
escritura. Ahora se esperan hasta cinco segundos por guardado.

Wine entregó AltGr+2 como @ sin modificadores. No se observó la secuencia
sintética de Ctrl izquierdo y Alt derecho de un teclado físico de Windows.
En Windows 11 hay que repetir con Qt MSVC y Code en la misma distribución,
incluido Ctrl+Alt izquierdo cuando Windows lo trata como AltGr. No exigir
que esta última combinación produzca los mismos bytes que en Wine.
Quedan pendientes Option y teclas muertas en los dos destinos macOS.

## Regresión

Los 46 pasos de P01 a P06 pasaron la comprobación de estado con las tres
referencias de cada perfil Linux. En egui se mantienen los ajustes de
entrada conocidos de P02, P04 y P06. En Qt los CSV de pasos y de
324 regiones fueron idénticos a los de [units](../units/README.md).
Las diferencias visuales con Code siguen abiertas.

| Perfil | Mediana de píxeles diferentes en egui | Mediana en Qt |
|---|---|---|
| X11 | [32,404 %](egui-x11.csv) · [regiones](egui-x11-regions.csv) | [10,775 %](../units/x11/results.csv) |
| Wayland | [32,420 %](egui-wayland.csv) · [regiones](egui-wayland-regions.csv) | [11,712 %](../units/wayland/results.csv) |

En Linux pasaron 149 pruebas Rust incluidas las de integración, 129 de
Python y 15 de CTest. Se repitieron diez ejecutables de Qt con xcb y
Weston anidado y la prueba de geometría a cuatro escalas. La comprobación
cruzada de Rust para Windows MSVC y ambas arquitecturas macOS excluyó el
puente. El [informe de Wine](wine.json) recoge 24 pruebas del puente,
14 ejecuciones Qt y tres recorridos Qt → egui → Qt con nueve cierres
normales. Los hashes de los dos productos coinciden con los de teclado.

## Repetición

Se requieren Xvfb, xauth, XTest, xdotool, setxkbmap, python-xlib y Pillow.
Para Wayland añadir Sway y swaymsg. Usar las rutas de binarios locales y
un directorio nuevo. Solo en un contenedor aislado admitir la opción
`--container` de Code si el sandbox de Chromium no está disponible.

```sh
for n in 1 2 3; do
  for profile in x11 sway; do
    python3 parity/altgr.py code "$profile" "$CODE" "target/es/$profile-code-$n.json"
    python3 parity/altgr.py egui "$profile" target/release/vrs-desktop "target/es/$profile-egui-$n.json"
    python3 parity/altgr.py qt "$profile" target/qt/vrs-qt "target/es/$profile-qt-$n.json"
  done
done
```

Para el [laboratorio Wine](../wine/README.md) preparar las DLL, wine64 y
wineserver64. El guion usa un prefijo temporal por caso y FreeType en Qt.

```sh
(
  ulimit -v 16777216
  for n in 1 2 3; do
    python3 parity/altgr.py qt wine "$QT_EXE" "target/es/wine-qt-$n.json"
    python3 parity/altgr.py egui wine "$EGUI_EXE" "target/es/wine-egui-$n.json"
  done
)
```
