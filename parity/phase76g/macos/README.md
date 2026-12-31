# 7.6G · Dependencias del paquete de macOS

## Alcance

Desde Linux x64 se inspeccionaron las dos arquitecturas de un paquete
de ensayo. El ejecutable es una [sonda mínima de Rust](probe.py)
enlazada con QtWidgets. El resto de las imágenes Mach-O son los módulos
reales de Qt 6.8.2. El ensayo solo lee sus cabeceras y comandos de carga.
La ejecución nativa se registra por separado. La firma, la notarización,
la sustitución de Qt y la recuperación continúan pendientes en ambos Mac.

El [verificador](../../../scripts/macos_install.py) sigue las dependencias
del ejecutable indicado por `Info.plist` y añade el complemento Cocoa
que carga Qt. Comprueba la arquitectura solicitada en cada imagen. Resuelve
`@loader_path`, `@executable_path` y las rutas de búsqueda de `@rpath`
heredadas de los módulos que las cargan. Acepta las rutas de sistema de
`/usr/lib/` y `/System/Library/`, que pueden estar en la caché de dyld.
Permite que falte una dependencia débil. El control cubre solo el grafo
estático y Cocoa. Otros complementos cargados en ejecución necesitan
pruebas propias.

## Reproducción en Linux

Se usaron Rust 1.101.0 con los destinos `x86_64-apple-darwin` y
`aarch64-apple-darwin`, rust-lld, Python 3.12.14 y LLVM 19.1.7
(`llvm-nm`, `llvm-lipo` y `llvm-otool` en PATH).
Se leyeron los binarios universales del archivo
[PySide6_Essentials 6.8.2 para macOS 12 universal2](https://pypi.org/project/PySide6-Essentials/6.8.2/#files)
con SHA-256 `abe8446367413b7b56626352e05adc7b15a180956ac9d90e4ee6419c16eab23d`.
Para repetir el ensayo, colocar las imágenes de `Versions/A` de QtCore,
QtGui, QtWidgets y QtDBus, y `libqcocoa.dylib` de `plugins/platforms`
en una carpeta plana. La sonda crea el paquete con los enlaces relativos
en un directorio temporal. Los binarios externos quedan fuera del repositorio.

```sh
python3 parity/phase76g/macos/probe.py /ruta/a/las/cinco/imagenes
```

| Paquete de ensayo | x86_64 | arm64 |
|---|---|---|
| Editor sin `LC_RPATH`, con todos los módulos presentes | Rechazado en QtWidgets | Rechazado en QtWidgets |
| Ejecutable universal, cuatro frameworks y Cocoa | 6 imágenes verificadas | 6 imágenes verificadas |
| Sin QtDBus, que requiere QtGui en esta distribución | Rechazado | Rechazado |
| QtDBus solo Intel | 6 imágenes verificadas | Rechazado en QtDBus |
| Cocoa solo Apple Silicon | Rechazado en Cocoa | 6 imágenes verificadas |
| QtWidgets enlazado a `/Users/build/Qt/6.8.2/macos/lib/QtWidgets.framework/Versions/A/QtWidgets` | Rechazado | Rechazado |

En Apple Silicon
e Intel
`otool` mostró que el ejecutable instalado declaraba QtWidgets, QtGui
y QtCore mediante `@rpath`. Faltaba la orden `LC_RPATH` del propio
ejecutable. Las rutas de los frameworks solo intervienen después de
cargar el primer módulo. Se reprodujo el error de QtWidgets en los dos
destinos de la sonda. Con `@executable_path/../Frameworks` se resolvieron
las seis imágenes en ambos. [CMake](../../../qt/deploy.cmake) configura
esa ruta en la instalación de la aplicación. Se conserva la resolución
del SDK durante la compilación y CTest.

La comprobación anterior buscaba la cadena `.framework/Qt` en enlaces
directos. Omitía la ruta con `Versions/A` y la ausencia de QtDBus.
La nueva comprobación exige los módulos que declare cada distribución
de Qt. En un Mac, seguir los [pasos de instalación](../../../qt/README.md)
con la herramienta nativa y repetir el arranque reubicado en cada arquitectura.

## Ejecución nativa en Actions

En `0159f7b` pasaron CTest, la instalación y la inspección del paquete
en macOS 15 Intel
y macOS 15 Apple Silicon.
El [lanzador](../../../scripts/smoke_install.py) copió la instalación a
`VRS edición 東京` y arrancó el editor con Cocoa sin las rutas del SDK.
Se verificaron la arquitectura del proceso, la ausencia de traducción
mediante Rosetta y la carga de Qt y Cocoa desde la copia. El editor abrió,
modificó y guardó un documento temporal con Unicode y CRLF. Se comprobaron
los bytes y las huellas de los módulos antes y después de la ejecución.

El ensayo usa el directorio instalado por CMake en la máquina de
compilación. Quedan por probar los archivos de distribución en otros
equipos, la recuperación y la interacción en los escritorios físicos.

## Menú global

En P01 la barra se forzaba a modo local incluso en Cocoa. Ahora cada
ventana registra su propia barra en `QMainWindow`. Qt mueve la única
acción con `QuitRole` al menú de la aplicación. Los demás comandos usan
`NoRole` para que la integración no dependa del texto o del idioma.
En los demás perfiles se conserva el menú local a dos anchos.

Con la [compilación nativa](../../../qt/README.md#construcción-nativa)
y una sesión gráfica de macOS, ejecutar en cada arquitectura sin Rosetta

```sh
ctest --test-dir target/qt -C Release -R '^(cocoa-menu|navigation|editing)$' --output-on-failure
```

- [cocoa-menu](../../../qt/macos/menu_test.mm) usa Objective-C++ solo en
  el ejecutable de prueba. Abre dos ventanas a 820 y 1280 píxeles lógicos.
  Selecciona Split Editor desde el menú de AppKit en cada una, escribe
  una letra acentuada en la segunda, invoca la entrada de ⌘Q y cancela
  la confirmación. Comprueba la vista, los bytes pendientes y la primera
  ventana antes de deshacer. Activa diálogos de Qt para automatizar la
  respuesta. No sintetiza las teclas ni comprueba la voz.
- Las pruebas portátiles de navegación y edición con `offscreen` cubren
  la barra local, el menú compacto, la búsqueda y la cancelación de la
  acción Salir con cambios pendientes. Comprueban el contenido en disco.

En Linux pasaron las 16 pruebas de Qt con rust-analyzer y cinco pruebas
de ventana por perfil con xcb sobre Xvfb y Wayland sobre Weston. También
pasaron las cinco en el binario MinGW x64 con Wine. En Xvfb y Sway anidado
los 46 pasos coincidieron en estado con las tres referencias de cada
perfil. Las tablas de diferencias globales y por región fueron idénticas
a las del control anterior de 7.6G. Persisten diferencias de imagen en
P01 a P06. La CI anota los errores de Clang en las pruebas de AppKit.

En la [matriz pública de `ba8fb67`](https://github.com/titoluyo/vrs/actions/runs/52901260197)
pasaron los diez trabajos. En macOS 15
[Intel](https://github.com/titoluyo/vrs/actions/runs/52901260197/job/163776482200)
y [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52901260197/job/163776482154)
pasaron CTest con `cocoa-menu`, instalación y arranque reubicado. La
prueba de AppKit usa el binario de CTest. La de instalación abre la
aplicación empaquetada. El cómputo estándar sumó 27 minutos redondeados,
0 USD en este repositorio público. Se incluyó el trabajo de resumen
al consultar `python3 scripts/ci_usage.py 52901260197` tras el cierre.

En equipo real abrir una copia temporal de un archivo en la aplicación
instalada. Probar View → Split Editor y ⌘Q después de editar. Cancelar,
comprobar el foco y los cambios, repetir con Guardar y reabrir. Registrar
versión de macOS, arquitectura, escalado y lectura con VoiceOver. Repetir
con la barra en la otra pantalla cuando se disponga de ella.

## Paquetes internos de macOS

El [empaquetador](../../../scripts/macos_candidate.py) genera dos
`.tar.gz` por arquitectura y un índice `packages.json`. La aplicación
conserva su estructura, los enlaces relativos de los frameworks, los
directorios vacíos y los permisos de ejecución. Los avisos se añaden
fuera de `vrs-qt.app`. La versión de recuperación usa un ejecutable
independiente de Cargo en `vrs-desktop/bin/vrs-desktop`.

El [índice compartido con Windows](../../../scripts/candidate_pair.py)
vincula los paquetes, los manifiestos y los ejecutables por SHA-256. La
revisión identifica el inventario, sin acreditar por sí sola el origen de
los binarios. El manifiesto del Mac registra los destinos de los enlaces
y las huellas del contenido. Los nombres se comparan en NFC. Dos nombres
que solo difieren por mayúsculas o normalización impiden el empaquetado.
Se rechazan enlaces absolutos, rotos o dirigidos fuera de la aplicación.

El archivo tar no conserva atributos extendidos ni las ACL de macOS.
Falta verificar las firmas en equipos reales. Mantener los paquetes
en el laboratorio y revisar los [avisos y límites de uso](../../../qt/macos/DISTRIBUCION.md)
antes de considerar una distribución.

### Construir en cada Mac

Desde el mismo checkout limpio, con Xcode, Qt 6.8.2 de la arquitectura
nativa, Rust estable y Python 3.12. Ajustar el prefijo del SDK y la ruta
a LICENSES de las fuentes de qtbase correspondientes. Ejecutar en una
terminal nativa de cada equipo. Usar un directorio de trabajo nuevo
y detenerse si falla una comprobación.

```bash
set -eu
arch=$(uname -m)
case "$arch" in
  arm64) target=aarch64-apple-darwin ;;
  x86_64) target=x86_64-apple-darwin ;;
  *) exit 1 ;;
esac
qt="$HOME/Qt/6.8.2/macos"
licencias="$HOME/Qt/6.8.2/Src/qtbase/LICENSES"
mkdir -p target
work=$(mktemp -d "$PWD/target/mac-$arch.XXXXXX")
cmake -S qt -B "$work/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$qt"
cmake --build "$work/build" --config Release --parallel 2
ctest --test-dir "$work/build" -C Release --output-on-failure
cmake --install "$work/build" --config Release --prefix "$work/install"
python3 scripts/check_install.py "$work/install"
python3 scripts/smoke_install.py "$work/install" --expected-arch "$arch"
cargo build --locked --release --target "$target" -p vrs-desktop
python3 scripts/macos_candidate.py --arch "$arch" build "$work/install" \
  "target/$target/release/vrs-desktop" "$licencias" "$work/packages"
shasum -a 256 "$work/packages/packages.json"
```

Para una [prueba con un egui anterior](../rollback/README.md#windows-11-y-macos),
conserva también la carpeta completa de la compilación previa y la huella
de su índice. Usa paquetes de la misma arquitectura nativa en ambos casos.

### Probar en un Mac independiente sin Qt instalado

Conservar por separado la huella del índice. Copiar ambos paquetes y el
índice juntos. Usar los scripts del mismo checkout y Python 3.12. Verificar
la procedencia y comparar `shasum -a 256 packages/packages.json` con el
valor original antes de extraer. Los dos binarios deben ser propios y de
confianza. Una suma no sustituye una firma. Los directorios de salida de
la prueba deben ser nuevos.

```bash
set -eu
arch=$(uname -m)
index=packages/packages.json
dest="VRS edición 東京"
python3 scripts/macos_candidate.py --arch "$arch" unpack "$index" "$dest"
codesign --verify --deep --strict --verbose=2 "$dest/vrs-qt/vrs-qt.app"
python3 scripts/smoke_install.py "$dest/vrs-qt" --expected-arch "$arch"
python3 scripts/native_recovery.py "$dest/vrs-qt" "$dest/vrs-desktop/bin/vrs-desktop" ensayo-mac
python3 scripts/macos_candidate.py --arch "$arch" verify "$index" "$dest"
```

Si falla la firma, conservar el diagnóstico y detener la prueba. El
lanzador comprueba Rosetta en el proceso Qt. Seguir los tres pasos de la
[prueba de recuperación](../guided/README.md#macos-intel-y-apple-silicon).
Faltan ambos Mac, las pruebas de VoiceOver, Retina y dos monitores y la
revisión de firma y notarización para distribución.

### Ensayo de empaquetado en Linux

Con los requisitos de la sonda anterior, las dependencias de Cargo ya
descargadas y un directorio nuevo para los índices, ejecutar desde la raíz.

```bash
python3 parity/phase76g/macos/probe.py "$IMAGENES" \
  --packages "$QTBASE/LICENSES" target/indices-mac
```

El modo `--probe` marca los índices y manifiestos con `static_probe`.
En el lugar del editor se usa la sonda universal enlazada a QtWidgets.
En el lugar de egui se usa una segunda sonda de una sola arquitectura
sin Qt. Los avisos se calculan para los grafos de los dos productos de VRS.
Los tamaños siguientes corresponden a las sondas.

| Destino | Paquete con Qt, bytes | Paquete de recuperación, bytes | Imágenes Mach-O del bundle tras extraer |
|---|---:|---:|---:|
| [Intel](x86_64.json) | 18 684 675 | 128 061 | 6 |
| [Apple Silicon](arm64.json) | 18 684 684 | 128 335 | 6 |

Para cada arquitectura se compararon byte a byte dos empaquetados de las
mismas entradas, se verificaron los archivos y se volvieron a inspeccionar
las dependencias en otra ruta. Coincidieron los cuatro archivos y ambos
índices entre rondas. Esto comprueba el proceso de empaquetado en Linux.
En este ensayo solo se inspeccionaron las sondas. De 67 dependencias normales de Qt se hallaron
avisos en todas. De 197 de egui quedan [nueve por revisar](../notices/README.md),
registradas en cada índice. No se guardan las sondas ni las bibliotecas
de terceros en el repositorio.
