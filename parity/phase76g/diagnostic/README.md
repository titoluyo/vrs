# 7.6G · Datos del proceso en la instalación reubicada

El [lanzador](../../../scripts/smoke_install.py) ya registraba el equipo
donde se ejecutó Python, la plataforma solicitada y el ejecutable. Eso
no identifica la arquitectura de Qt ni permite descartar que el editor
se esté ejecutando con Rosetta. El [proceso de Qt](../../../qt/install_check.cpp)
ahora entrega un informe propio tras completar lectura, edición, guardado
y cierre. El lanzador lo incorpora al resultado que muestra la CI.

Para reproducir el ensayo, seguir la [verificación de una instalación](../../../qt/README.md#verificar-una-instalación).
Usar el lanzador de la misma revisión que el ejecutable. El directorio
de trabajo temporal se reserva para una ejecución. El lanzador exige
un informe válido, el complemento solicitado y Qt 6. Una versión de Qt 6
compatible puede reemplazar a la original. Las versiones de compilación y
ejecución se registran por separado.

| Campo | Interpretación |
|---|---|
| `host` | Arquitectura que ve Python |
| `runtime.qt_arch`, `runtime.system_arch` | Arquitectura de compilación de Qt y del sistema según QSysInfo |
| `runtime.qt_build`, `runtime.qt` | Versión de las cabeceras y de las bibliotecas cargadas |
| `runtime.qpa` | Complemento de plataforma informado por la aplicación |
| `runtime.translated` | En macOS se consulta sysctl.proc_translated en VRS. El lanzador rechaza una ejecución traducida |
| `runtime.abi` | En Windows la validación nativa requiere MSVC x64. El ensayo cruzado verifica MinGW x64 |
| `runtime.host_os` | El lanzador de Windows registra compilación y tipo de producto. Identifica como Windows 11 una estación de trabajo con versión NT 10.0 desde la compilación 22000. Un servidor con el mismo número no cuenta como Windows 11 |

## Resultados

- [Debian 13 x64](linux.json). Tres ejecuciones por perfil con Qt 6.8.2.
  Se confirmaron offscreen, xcb en Xvfb y wayland en Weston anidado. Una
  repetición de la serie produjo informes idénticos. Se usaron las
  [bibliotecas del sistema y los complementos de Wayland](../README.md#arranque-desde-otra-ubicación).
  El control sin petición de informe no creó archivos en el directorio
  de trabajo. El control con un informe preexistente devolvió 9 y conservó
  los bytes originales.
- [Wine 10 sobre Linux](wine.json). El ejecutable cruzado de MinGW y Qt
  6.8.2 informó x86_64, windows y versión 10.0.19043 del núcleo en tres
  arranques. El [lanzador de Wine](../../../scripts/check_wine.py) usa
  `windows:fontengine=freetype`. Pasaron 19 pruebas del puente y 14 de
  Qt, con nueve cierres normales en tres recuperaciones. Persisten avisos
  de vigilancia de rutas temporales y servicios de Wine.
- Pasaron las 15 pruebas CTest de Linux, 95 de Python y el verificador
  de arquitectura. Los [casos de prueba del lanzador](../../../scripts/test_smoke_install.py)
  simulan las distinciones entre cliente y servidor de Windows, MSVC y
  MinGW, Intel y Apple Silicon, ejecución nativa y traducida.

## Verificación del destino en 7.6G

En ambos trabajos de la matriz, [ci_host.py](../../../scripts/ci_host.py)
contrasta la etiqueta con el sistema, la arquitectura visible desde Python
y el host de `rustc -vV`. Rechaza un `CARGO_BUILD_TARGET` diferente.
Los paquetes reubicados de macOS y Windows reciben la arquitectura
verificada con `--expected-arch`. Esto impide contabilizar dos ejecuciones
en un mismo tipo de Mac como cobertura de ambos. Se comprueban también
las arquitecturas de Qt y del sistema en los ensayos locales.

En Linux x64 con Rust 1.101.0 el verificador aceptó el destino de
`ubuntu-latest` y rechazó el de `macos-15`. En la [imagen de Debian 13](../../../packaging/debian13/Dockerfile)
sin SDK ni red, el ejecutable instalado con Qt 6.8.2, SHA-256
`4e448b8da25100a6a04895f96a36d3c1b9a41d29fde4d35100089dfd5a169450`,
terminó con código cero en modo offscreen. El lanzador aceptó `x86_64` y
rechazó el mismo binario al exigir `arm64`. Las 15 pruebas CTest y 151 de
Rust pasaron en Linux. Los [controles de la matriz](../../../scripts/test_ci.py)
para MSVC y ambos Mac usan entradas simuladas.

Faltan la compilación y la ejecución de esta revisión en los dos macOS
y en Windows 11 con MSVC. El registro de plataforma no demuestra que el
equipo carezca de SDK, que el escritorio sea físico ni que la interacción
con lectores de pantalla sea correcta.
