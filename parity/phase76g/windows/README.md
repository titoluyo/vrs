# 7.6G · Instalación de Qt Widgets en Windows x64

En la ejecución de a0fadc5
el runner de Windows pasó la compilación con MSVC y CTest. Falló en
`cmake --install`. La anotación disponible solo indica salida 1. Sin el
registro completo se desconoce la causa.

En la ejecución de 4a58558
con MSVC pasaron CTest, la instalación con CMake, el verificador
estructural y el arranque de la copia reubicada sin rutas del SDK.
El runner usa el entorno de compilación de GitHub. Sigue pendiente
la sesión gráfica en un equipo Windows 11 sin SDK.

## Contenido del paquete de prueba

Para MSVC y el [ensayo MinGW cruzado](../mingw/README.md),
[CMake](../../../qt/deploy.cmake) toma las tres bibliotecas dinámicas y
el complemento de los destinos importados de Qt. Las rutas corresponden
a la configuración solicitada durante la instalación. Este paso no invoca
windeployqt ni busca módulos de otro SDK en PATH.

| Ruta en MSVC | Procedencia |
|---|---|
| `bin/vrs-qt.exe` | Ejecutable de Release |
| `bin/Qt6Core.dll`, `bin/Qt6Gui.dll`, `bin/Qt6Widgets.dll` | Mismo SDK dinámico que al enlazar |
| `bin/platforms/qwindows.dll` | Qt6::QWindowsIntegrationPlugin |
| `bin/qt.conf` | [Configuración local](../../../qt/windows/qt.conf) con prefijo y complementos relativos al ejecutable |

El equipo de destino necesita el [redistribuible oficial de Visual C++ x64](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist)
compatible con el compilador. El ensayo no distribuye ese componente.
La selección cubre la interfaz actual. Si se incorpora un módulo nuevo,
un estilo externo, traducciones del SDK o un formato que necesite un
complemento, revisar los archivos instalados, la posibilidad de sustituir
las bibliotecas, sus licencias y las pruebas en un equipo sin SDK antes
de publicar. El paquete de MinGW añade las tres DLL de su runtime.
No se incluyen binarios en esta evidencia.

El [verificador](../../../scripts/check_install.py) comprueba PE x64,
la ubicación de qwindows y las rutas locales de qt.conf. Rechaza
complementos duplicados y qt6.conf, que tendría prioridad sobre qt.conf.
El [diagnóstico del proceso](../../../qt/install_check.cpp) comprueba la
procedencia efectiva de las cuatro DLL de Qt después del arranque. La
lectura de la configuración por sí sola no acredita la carga de los módulos.

## Ejecución pendiente en Windows 11

En PowerShell, desde la raíz del repositorio con Visual Studio 2022,
Windows SDK, CMake, Python 3.12, Rust estable MSVC x64 y Qt 6.8.2 MSVC
x64. Usar el prefijo local del SDK y una carpeta de salida nueva.
Detenerse si un comando falla.

```powershell
$qt = "C:\Qt\6.8.2\msvc2022_64"
$env:Path = "$qt\bin;$env:Path"
$destino = Join-Path $PWD ("target\VRS edición " + [guid]::NewGuid())
cmake -S qt -B target/qt-msvc -G "Visual Studio 17 2022" -A x64 "-DCMAKE_PREFIX_PATH=$qt"
cmake --build target/qt-msvc --config Release --parallel 2
ctest --test-dir target/qt-msvc -C Release --output-on-failure
cmake --install target/qt-msvc --config Release --prefix "$destino"
python scripts/check_install.py "$destino"
python scripts/smoke_install.py "$destino" --expected-arch x86_64
```

El lanzador usa una copia reubicada y elimina las rutas del SDK en el
proceso de prueba. Comprobar que el resultado identifique MSVC, x86_64,
Qt 6 y la plataforma windows. El runner de GitHub puede ser Windows Server.
En otro equipo con Windows 11 sin SDK copiar el directorio completo y
ejecutar desde él en PowerShell.

```powershell
$proceso = Start-Process -FilePath .\bin\vrs-qt.exe -ArgumentList '--check-install' -Wait -PassThru
$proceso.ExitCode
```

Se espera cero. Registrar la versión de Windows y repetir las
[pruebas de escritorio](../../../FASE76.md#matriz-de-validación),
incluidos Narrador, método de entrada, AltGr, DPI por monitor, foco y
recuperación. El diagnóstico automático no cubre esos flujos.

## Comparación desde Linux

Se utilizó Debian 13 x64, Qt 6.8.2, GCC 14 POSIX, MinGW x64 y CMake
3.31.6. Los dos árboles de CMake usaron el mismo SDK y compartieron
la caché de Cargo. El segundo compiló los objetos de C++ en un directorio
nuevo. Para repetir la comparación, preparar la cadena de herramientas
del [ensayo cruzado](../mingw/README.md). Definir `toolchain` como ruta
absoluta al qt.toolchain.cmake de la compilación Windows de Qt.

```sh
cmake -S qt -B target/win-single -G Ninja -DCMAKE_TOOLCHAIN_FILE="$toolchain" -DCMAKE_BUILD_TYPE=Release
cmake -S qt -B target/win-multi -G 'Ninja Multi-Config' -DCMAKE_TOOLCHAIN_FILE="$toolchain"
for tipo in single multi
do
  cmake --build "target/win-$tipo" --config Release --target vrs-qt --parallel 2
  cmake --install "target/win-$tipo" --config Release --prefix "$PWD/target/edición $tipo"
  python3 scripts/check_install.py --mingw-cross "target/edición $tipo"
done
diff -qr 'target/edición single' 'target/edición multi'
```

En la [primera comparación](pe.json), `cmp -l` encontró cuatro bytes
distintos en el ejecutable, en las posiciones 137, 138, 217 y 218
(numeradas desde uno). Corresponden a la hora de enlace y al checksum
de la cabecera PE. Se verificó en memoria que, excluyendo esos campos,
coincidía el SHA-256 de los cuatro ejecutables. Con
`--no-insert-timestamp` solo en el enlace cruzado, el tiempo de cabecera
es cero. Los nueve archivos instalados coincidieron íntegramente, sin
filtrar campos ni editar binarios. La segunda instalación usó una ruta
con espacios, acentos y caracteres japoneses. Esta evidencia se limita
al contenido de archivos en los dos árboles ensayados. Falta comprobar
la reconstrucción en máquinas independientes y con MSVC.

## Controles de la entrega

En una copia temporal de la instalación MinGW se probaron, por separado,
`Plugins=C:/Qt/plugins`, un archivo `bin/qt6.conf` y una segunda copia de
`qwindows.dll` en `plugins/platforms`. Las tres variantes fallaron en la
inspección. El control original y su restauración pasaron. Los
[casos automatizados](../../../scripts/test_candidates.py) cubren además
la falta de configuración, rutas que no corresponden al producto, la
ausencia de una DLL del compilador y una arquitectura incorrecta.

En Linux pasaron las 177 pruebas del workspace de Rust con las integraciones,
una de lab75 en Rust, 174 de Python, arquitectura, formato, Clippy y las
15 de CTest. La instalación de Linux siguió usando las bibliotecas del
sistema y pasó el arranque reubicado en offscreen. En los dos destinos de
macOS y en Windows MSVC se comprobó Rust en cruzado sin el puente de Qt.
Sigue el aviso de compatibilidad futura de `block 0.1.6` para macOS.

## Ejecución del paquete cruzado

Se probó en Wine 10 sobre Xvfb con FreeType y el límite de memoria del
[ensayo de fuentes](../wine/FUENTES.md). Antes de quitar la marca de
tiempo pasó el recorrido completo de Ninja y se repitió tres veces el
diagnóstico del binario Multi-Config. En el primer intento del paquete
definitivo se agotaron los 40 segundos de espera del panel de diagnósticos
de rust-analyzer en `qt/language_test.cpp`. El mismo caso pasó al repetir
con `CARGO_BUILD_JOBS=2` y `RAYON_NUM_THREADS=2` en el entorno del ensayo,
sin cambiar el ejecutable, el límite ni las aserciones. La repetición
no permite atribuir la causa del retraso a una variable concreta.

El [informe del binario final](wine.json) registra tres arranques,
33 pruebas del puente, once suites de Qt, geometría a cuatro escalas y
tres recorridos Qt → egui → Qt. En los nueve cierres el código fue cero.
En cada recorrido el archivo final coincidió byte por byte con el primer
guardado de Qt. Los hashes del ejecutable y los cuatro módulos cargados
coinciden con el inventario de ambas instalaciones. Wine utiliza MinGW
y FreeType. Sigue pendiente la validación de Windows 11 x64 con MSVC.
