# Sustitución dinámica de Qt en Linux x64

En Debian 13 los [dos paquetes internos](packages.json) de la revisión
`e673178` se generaron dos veces con los mismos archivos de entrada y
coincidieron byte a byte. El ejecutable de VRS compilado con Qt 6.8.2
conservó su SHA-256 en los cuatro ensayos. Se sustituyó Qt para ese
proceso sin reinstalar ni recompilar el editor. El ejecutable de egui
usó las dependencias del sistema durante todo el recorrido.

| Pantalla privada | Control de Debian 6.8.2 | Sustitución por Qt 6.10.3 |
|---|---|---|
| X11 en Xvfb | [libqxcb.so](x11-system.json) | [libqxcb.so](x11-other.json) |
| Wayland en Weston anidado | [libqwayland-generic.so](way-system.json) | [libqwayland.so](way-other.json) |

Se repitió tres veces por celda el [recorrido de recuperación](../README.md#recorrido-de-recuperación)
de Qt a egui y de vuelta a Qt, con perfiles nuevos. Los tres informes
de cada celda coincidieron. En los 36 cierres el código fue cero.
El archivo final de 6786 bytes mantuvo el grafema sustituido, Unicode
combinado y CRLF. Su SHA-256 fue
`16833858976892892291e0bf4df1a5443e421e89534f9928105cba9b3868d5f2`.

Tras cada guardado y antes del cierre, la [sonda](../../../scripts/qt_runtime.py)
lee las rutas mapeadas en `/proc` y registra hashes de los módulos de Qt,
complementos y cliente Wayland observados. Exige Core, Gui, Widgets y el
complemento de plataforma correspondiente. Al sustituir Qt rechaza módulos
Qt o complementos cargados de la instalación del sistema. La observación
es puntual y puede omitir módulos ya descargados.

## Repetición

Preparar los [paquetes y controles](../README.md#repetición-en-debian-13-x64)
y usar exclusivamente bibliotecas de confianza. Para este ensayo se usaron
las bibliotecas compartidas de la distribución oficial PySide6 Essentials.
La aplicación sigue utilizando CXX. El paquete de Python no se instala
y las bibliotecas alternativas quedan fuera de los artefactos de VRS.

```sh
set -e
mkdir -p target/prueba-qt
python3 -m pip download --dest target/prueba-qt --no-deps --only-binary=:all: PySide6_Essentials==6.10.3
wheel=target/prueba-qt/pyside6_essentials-6.10.3-cp39-abi3-manylinux_2_34_x86_64.whl
echo "5fb32b48010f513335a2166ac3df279c5996fb96402fd91a4875fc717fe55de0  $wheel" | sha256sum -c -
unzip -q "$wheel" 'PySide6/Qt/lib/*' 'PySide6/Qt/plugins/*' -d target/prueba-qt
qt=target/prueba-qt/PySide6/Qt
python3 scripts/check_recovery.py target/candidatos target/alternativo-x11 --qt-runtime "$qt"
python3 scripts/check_recovery.py target/candidatos target/alternativo-wayland --qt-runtime "$qt" --weston "$(command -v weston)"
```

Usar directorios de salida nuevos en cada repetición. Comparar los
`recovery.json` de la misma celda con `diff`. Entre versiones deben cambiar
los hashes de Qt y mantenerse los del editor y de los archivos guardados.

Esto prueba dos juegos concretos de bibliotecas en el equipo de compilación.
Siguen pendientes la instalación en equipos limpios, las bibliotecas
modificadas por un usuario, macOS y Windows, la selección de una versión
mantenida y la revisión de licencias y fuentes para distribución.
