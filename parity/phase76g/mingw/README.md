# 7.6G · Comprobación cruzada de Windows x64 desde Linux

El ensayo sirve para identificar errores en las ramas condicionales de
Windows, la generación del puente, el enlace y la estructura del paquete
antes de usar Actions. La matriz del producto sigue exigiendo Windows 11
x64 con MSVC. En Linux se puede inspeccionar el formato PE y las tablas
de importación. Quedan pendientes la carga real de las DLL, los
complementos, la ejecución de las pruebas, la instalación sin SDK,
las sesiones gráficas y la recuperación en Windows.

## Reproducción

En Debian 13 x64 se usaron MinGW-w64 12, GCC 14 POSIX con excepciones SEH,
Ninja, CMake 3.31.6, Rust 1.101.0 y Qt 6.8.2 dinámico. El compilador de
destino debe encontrar las DLL de GCC, libstdc++ y winpthreads con
`-print-file-name`. En este ensayo solo se usaron directorios temporales.

Si ya se dispone de Qt para compilar en cruzado, pasar a la construcción
de VRS. En caso contrario, usar el código fuente de
[qtbase de Debian](https://deb.debian.org/debian/pool/main/q/qt6-base/)
`qt6-base_6.8.2+dfsg.orig.tar.xz` con SHA-256
`e0dddfea4dabb8ae4ad9224d674bef21cd101a6a5126fe988e3af69b251260b8`.
Usar herramientas de Qt de la misma versión para el host, incluido
syncqt. Establecer `QT_SRC` al directorio extraído y `QT_HOST` al
prefijo de la instalación nativa. Usar rutas absolutas.

```sh
export QT_WIN="$PWD/target/qtbase-win"
mkdir -p "$QT_WIN"
cat >"$QT_WIN/mingw.cmake" <<'CMAKE'
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR AMD64)
set(CMAKE_C_COMPILER x86_64-w64-mingw32-gcc)
set(CMAKE_CXX_COMPILER x86_64-w64-mingw32-g++)
set(CMAKE_RC_COMPILER x86_64-w64-mingw32-windres)
set(CMAKE_FIND_ROOT_PATH /usr/x86_64-w64-mingw32)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
CMAKE
cmake -G Ninja -S "$QT_SRC" -B "$QT_WIN" \
  -DCMAKE_TOOLCHAIN_FILE="$QT_WIN/mingw.cmake" \
  -DQT_HOST_PATH="$QT_HOST" \
  -DQT_HOST_PATH_CMAKE_DIR="$QT_HOST/lib/x86_64-linux-gnu/cmake" \
  -DQT_QMAKE_TARGET_MKSPEC=win32-g++ -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_SHARED_LIBS=ON -DQT_BUILD_TOOLS_BY_DEFAULT=OFF \
  -DQT_BUILD_TESTS=OFF -DQT_BUILD_BENCHMARKS=OFF -DQT_BUILD_EXAMPLES=OFF \
  -DFEATURE_pkg_config=OFF -DFEATURE_tabletevent=OFF -DFEATURE_dbus=OFF \
  -DINPUT_opengl=no -DFEATURE_dynamicgl=OFF -DFEATURE_opengl_dynamic=OFF \
  -DFEATURE_opengl=OFF -DFEATURE_network=OFF -DFEATURE_sql=OFF \
  -DFEATURE_testlib=OFF -DFEATURE_printsupport=OFF -DFEATURE_concurrent=OFF
cmake --build "$QT_WIN" --parallel 4 --target sync_headers
cmake --build "$QT_WIN" --parallel 4 --target Widgets QWindowsIntegrationPlugin EntryPointImplementation
```

Ajustar la raíz del compilador si se extrajo fuera de `/usr`. La fuente
de Debian excluye Wintab. Se desactivaron los eventos de tableta en este
SDK de laboratorio y se limitaron los módulos al ensayo de Widgets. CMake
advirtió de la falta de soporte básico C++/WinRT. La configuración conserva
accesibilidad. Falta validarla con Narrador en el destino nativo.

### Construir VRS

```sh
rustup target add x86_64-pc-windows-gnu
export CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc
cargo check --locked --workspace --all-targets --all-features --target x86_64-pc-windows-gnu
cargo clippy --locked --workspace --all-targets --all-features --target x86_64-pc-windows-gnu -- -D warnings
cmake -G Ninja -S qt -B target/qt-win -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$QT_WIN/lib/cmake/Qt6/qt.toolchain.cmake" \
  -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt-win --parallel 2
CARGO_TARGET_DIR="$PWD/target/qt-win/cargo" cargo test --locked --release \
  -p vrs-qt-bridge --target x86_64-pc-windows-gnu --no-run
cmake --install target/qt-win --prefix target/install-win
python3 scripts/check_install.py --mingw-cross target/install-win
x86_64-w64-mingw32-objdump -p target/install-win/bin/vrs-qt.exe | grep 'DLL Name'
```

[bridge.cmake](../../../qt/bridge.cmake) coordina el destino de Cargo,
el compilador de CXX, la ubicación del archivo estático y las bibliotecas
del sistema. En la configuración cruzada ambos compiladores apuntan a
Windows GNU. Antes Cargo producía el archivo de la máquina anfitriona.
Para Windows se añadió dbghelp a las dependencias que se pasan al
enlazador. Se comprobó el requisito de la biblioteca estándar con ambos
triples mediante el siguiente ensayo.

```sh
for abi in msvc gnu
do
    echo 'pub fn sample() -> u32 { std::process::id() }' | \
      rustc --target "x86_64-pc-windows-$abi" --crate-name sample \
      --crate-type staticlib --out-dir target --print native-static-libs -
done
```

El [despliegue](../../../qt/deploy.cmake) en cruzado usa los destinos
importados de Qt y las bibliotecas identificadas por el propio compilador.
La [revisión posterior de MSVC](../windows/README.md) comparte la selección de Qt.
Los binarios del laboratorio
son internos. No se adjuntan ni se publican como distribución.

## Control en Linux

Se volvió a construir VRS en un directorio nuevo con un espacio y
caracteres japoneses. Con Ninja y Qt 6.8.2 el SHA-256 del ejecutable
coincidió con el de la [prueba anterior](../recent/after.json) en Linux.
Pasaron las 15 pruebas de CTest, incluidas la de instalación y la de
lenguaje con rust-analyzer. El primer arranque reubicado en Weston falló
al faltar el complemento Wayland en la instalación del anfitrión. Se
incluyeron los tres directorios de qt6-wayland descritos en el
[ensayo de reubicación](../README.md#arranque-desde-otra-ubicación).
Los [nueve arranques](linux.jsonl) finales en offscreen, xcb y Wayland
anidado guardaron el documento de prueba y cerraron con código cero.

Pasaron formato, Clippy, 120 pruebas del workspace con rust-analyzer,
una del laboratorio, 84 de Python, arquitectura y actionlint. Persiste
el aviso de compatibilidad futura de block 0.1.6 para macOS. El control
negativo de CMake rechazó una configuración de 32 bits y el verificador
rechazó un paquete de prueba sin winpthreads y otro con ese módulo x86.

## Resultados del destino Windows GNU

Pasaron cargo check y Clippy para todo el workspace incluido el puente,
con todas las características y objetivos. Cargo generó en release el
binario de pruebas de vrs-qt-bridge con `--no-run`. Se compilaron 33
unidades de C++ de la aplicación, sus pruebas y el auxiliar de arrastre.
El ejecutable se identificó como PE32+ para el subsistema gráfico de
Windows x86_64. El listado de CTest incluye 14 casos. Contarlos con
`ctest -N` solo comprueba el registro.

En la primera configuración del SDK, desactivar únicamente
`FEATURE_opengl` dejaba activa la carga dinámica de OpenGL. El código de
qwindows acababa haciendo referencia a tipos ausentes. Se ajustó la
configuración de Qt indicada arriba para desactivar ambas opciones sin
modificar sus fuentes. Al compilar Qt aparecieron avisos de GCC sobre
posibles valores sin inicializar en md4c y D3D12MemoryAllocator. Esta
configuración reducida queda restringida al laboratorio.

Tras recompilar el SDK y volver a enlazar VRS se inspeccionaron los
[ocho archivos instalados](pe.json) con el verificador de paquetes y
`x86_64-w64-mingw32-objdump -p`. El informe conserva los hashes, el
subsistema y la lista de importaciones directas de cada archivo y los
hashes de los ejecutables construidos. Se verificaron las cabeceras x64
del editor, Qt6Core, Qt6Gui, Qt6Widgets, qwindows y las tres DLL de MinGW.
El editor importa dinámicamente los tres módulos de Qt. Las DLL de Qt
y del compilador que figuran en las importaciones directas están en el
paquete. Esta inspección no detecta dependencias cargadas bajo demanda.

El requisito de dbghelp se reprodujo al consultar rustc, pero sigue sin
confirmarse la causa exacta del fallo de la CI de 7.6E.
No se ejecutó ningún binario de Windows en este ensayo.
En un [ensayo posterior con Wine](../wine/README.md) se ejecutaron
los binarios sobre Linux y se comprobó la recuperación entre interfaces.
