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

El [ensayo con portapapeles](PORTAPAPELES.md) repite la sustitución y el
retorno a la versión de Qt inicial con dos versiones de egui y verifica
los dos recorridos por instalación.

## Metadatos de Qt en Linux

La [revisión del lector](../reader-lines/adjacent.md#verificación-de-la-revisión-publicada)
pasaba las 17 pruebas con Qt 6.8.2. Con el mismo ejecutable y las bibliotecas
6.10.3 del ensayo anterior, la búsqueda de `QTabBar` en la ventana inicial
no devolvía ningún objeto. El lector aislado seguía funcionando. En el
conjunto completo fallaron 9 pruebas, incluidas dos terminaciones por
señal en los ejecutables de prueba de edición y navegación.

En Debian 13 x64 con GCC 14.2 y CMake 3.31.6, `readelf -Wr` mostró
reubicaciones `R_X86_64_COPY` para `QTabBar::staticMetaObject` y
`QToolButton::staticMetaObject` en `window-test`. Una copia de estos datos
en el ejecutable puede tener una dirección distinta a la que usa la
biblioteca al comprobar la clase de un objeto. Recompilar únicamente el
archivo de la prueba con `-fPIC` restauró la búsqueda y el ciclo de ventana.
El ejecutable del editor tenía otras dos copias de datos de Qt, de
`QString` y `QByteArray`. El fallo de las pruebas no demuestra un cierre
del editor en uso normal.

Se ajustó [CMake](../../../qt/CMakeLists.txt) para compilar los ejecutables
con `-fPIC` en Linux con GCC o Clang. Se conserva la posición independiente
al enlazar. La biblioteca estática de la ventana ya usaba esa opción.
Se añadieron controles de reubicaciones de datos de Qt con `readelf`
cuando está disponible. Ambos detectaron las copias en los binarios
anteriores. Después, `readelf -h` siguió mostrando ejecutables PIE y
ninguna reubicación de copia de Qt en los dos controles.

| Prueba en Linux | Qt 6.8.2 | Sustitución por Qt 6.10.3 |
|---|---:|---:|
| CTest en `2a688b6` | 17/17 | 8/17 |
| CTest con la corrección y los dos controles nuevos | 19/19 | 19/19 |
| Ventana y lector en Xvfb y Weston anidado | 4/4 | 4/4 |
| Arranque de la instalación con `--check-install` | Pasó | Pasó |

El binario corregido de Linux tiene SHA-256
`246c938dacf448e50be7a8297cdcdc4afcb1fd4116ebb75b7926eed22c9113b1`.
Se verificó la instalación y pasaron formato, Clippy, actionlint, grafo,
258 pruebas del workspace con rust-analyzer, una del laboratorio Rust y
412 de Python. Esta entrega intermedia omite Actions con `[skip ci]`.
En este control se usó GCC. La [repetición con Clang](clang/README.md)
comprueba también la vuelta a las bibliotecas del sistema y las
diferencias visuales con Qt 6.10.3. Quedan pendientes los escritorios
físicos.

Para repetir el ensayo con las bibliotecas extraídas y verificadas en
[Repetición](#repetición), usar un directorio de compilación nuevo con
el SDK Qt 6.8.2, rust-analyzer y rust-src. Desde la raíz del proyecto

```sh
cmake -S qt -B target/qt-runtime -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt-runtime --parallel 2
ctest --test-dir target/qt-runtime -C Release --output-on-failure
qt="$PWD/target/prueba-qt/PySide6/Qt"
LD_LIBRARY_PATH="$qt/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" QT_PLUGIN_PATH="$qt/plugins" \
    ctest --test-dir target/qt-runtime -C Release --output-on-failure
```

La sustitución se limita al último proceso y sus hijos. Cada compilación
de Qt puede resolver de forma distinta las referencias a datos externos.
