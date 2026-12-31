# 7.6G · Paquete de Arch y recuperación de documentos

## Dos compilaciones locales

Se compiló dos veces `c071b1b54841853ad51b8656a9480111a25752f9` con
makepkg 7.0.0 en Debian 13.7 x64, en dos directorios nuevos y con las
mismas fuentes de Cargo ya descargadas. Se usaron Qt 6.8.2, GCC 14.2.0,
Rust 1.101.0, Ninja 1.12.1, CMake 3.31.6 y Python 3.12.14. Cada
construcción pasó las 14 pruebas de CTest del paquete, la comprobación de
instalación y la suma SHA-256. Se consultaron ambos archivos con
`pacman -Qip`. El índice de Arch devolvió HTTP 403 desde este entorno.
En Debian se omitió la comprobación de dependencias de makepkg contra la
base local de pacman. La [receta para Arch](../../../packaging/arch/README.md)
conserva esa comprobación.

El [resultado](result.json) registra las dos sumas de los archivos
comprimidos y la del ejecutable. Los 124 archivos de `usr/` coinciden
byte a byte. Se comprobaron también permisos, identificadores de usuario
y grupo, tiempos y rutas. Los paquetes completos tienen sumas distintas.
Se conservaron los valores reales de `builddir` y `startdir` de
`.BUILDINFO` y la huella correspondiente en `.MTREE`. El
[comparador](../../../scripts/compare_arch.py) informa de las diferencias
de esos metadatos. La fecha de compilación procede del commit.

En el ejecutable del [ensayo anterior](../../../packaging/arch/README.md#validación-del-empaquetador)
de `d351501` aparecían 54 prefijos del directorio de Cargo y 24 del
directorio de herramientas Rust. Ambos ejecutables de esta prueba
tienen cero apariciones de esos prefijos y de la raíz del proyecto.
El remapeo conserva las opciones de compilación de la distribución.
El caso de Rust instalado en `/usr` se probó por separado con una ruta
simulada y el binario extraído. Se limita el remapeo a `lib/rustlib`
para conservar rutas de ejecución como `/usr/share`.

## Recuperación

Se usó una [imagen de Debian 13.8](../../../packaging/debian13/Dockerfile)
sin SDK, con red aislada, raíz de solo lectura y una cuenta sin privilegios.
Cada recorrido abrió un documento Unicode con CRLF en Qt, guardó una
edición, volvió a editarlo en egui y lo reabrió y guardó en Qt.
Se registraron 6786, 6787 y 6786 bytes tras los tres guardados. Los
cuatro recorridos dieron las mismas huellas en cada paso y los doce
procesos terminaron con código cero.

| Origen | Verificación | Perfiles |
|---|---|---|
| Primer paquete | [Prueba automática](debian.json) del ejecutable extraído, reempaquetado con egui por separado según el [índice](packages.json) | Xvfb y Weston anidado |
| Segundo paquete | [Prueba guiada](guided.json) sobre la carpeta `usr` extraída, con el mismo egui | Xvfb y Weston anidado |

En la prueba guiada, un controlador externo introdujo los atajos en las
pantallas privadas. Los [controles](../../../scripts/test_linux_rebuild.py)
contrastan ambos informes con el archivo esperado en cada paso y los
binarios del índice. El primer intento automático expiró en egui bajo
Weston mientras se compilaba el segundo paquete. El arnés podía pulsar
las teclas cuando solo era visible el compositor. Se añadió una espera
por contenido pintado en la región del editor antes del clic. Pasó la
repetición. Queda por confirmar la causa exacta de la espera inicial.

## Alcance

Pasaron 191 pruebas del workspace con las opcionales, una del laboratorio,
202 pruebas de Python, formato, Clippy y los controles de arquitectura.
Las comprobaciones cruzadas de Rust para macOS Intel, Apple Silicon y
Windows MSVC excluyeron el puente. Se mantiene el aviso de incompatibilidad
futura de `block 0.1.6`. No se publicó ningún binario.

Quedan pendientes la instalación y retirada en Arch con resolución de
dependencias, [Hyprland en Omarchy](../../../packaging/arch/README.md#comprobar-la-recuperación-en-hyprland),
las compilaciones en equipos independientes y el resto de la matriz de
escritorios reales. La recuperación comprobada requiere archivos guardados.

## Revisión pública de 7.6G

En `15c105f` se repitió la construcción desde dos archivos fuente de
la misma revisión, sin reutilizar los directorios de compilación. La
[comparación](public.json) verificó 124 archivos instalados idénticos,
incluido el ejecutable. Los dos paquetes comprimidos difieren en
`.BUILDINFO` y `.MTREE` por las rutas registradas por makepkg. En las
dos compilaciones pasaron las 14 pruebas de CTest de la receta y la
inspección de la instalación. Se usó el laboratorio Debian con makepkg,
sin comprobación de dependencias contra la base de pacman. En Arch se
mantiene el control de dependencias.

El primer paquete y egui se compilaron por separado a partir del mismo
archivo fuente. Para preparar la sesión se reutilizó ese ejecutable de
egui ya compilado. Se ejecutó `arch_session.py --repeat` con
[`--full-input`](../guided/README.md#recorrido-ampliado) en la imagen
Debian sin SDK. Se usaron Xvfb y un cliente Wayland en Weston anidado.
Un controlador externo envió las entradas en la pantalla privada.
Cada perfil repitió la prueba con `--fallback` y el binario de egui
conservado en el [ensayo anterior](../paired-keys/arch-return/xcb-fallback.json).

El comparador cotejó los informes originales antes de resumir los
resultados. El registro identifica el binario anterior por su huella y
omite las rutas y la revisión del archivo privado. Se rechazó el intento
de usar la misma compilación como versión anterior. Las cuatro sesiones
completaron 13 guardados cada una con el contenido esperado, incluidos
los cambios entre Qt y egui. Este ensayo deja pendientes la instalación
en un equipo Arch independiente, la sesión de Omarchy, los lectores
de pantalla y el rendimiento con GPU física.

## Instalación, cambio de versión y retirada con pacman

Se ensayó el paso de `15c105fcf47e` a `dc797d2775ad` y la vuelta al
primero. El paquete anterior es la segunda compilación del
[ensayo público](public.json). El nuevo pasó las 17 pruebas de CTest
activadas por la receta y la inspección de la instalación. Ambos se
construyeron en Debian x86_64 con makepkg 7 y Qt 6.8.2. El índice de
Arch volvió a responder HTTP 403. Se omitió la comprobación de makepkg
contra la base de Arch en el laboratorio local.

| Sesión privada | Ciclo de pacman | Documento al volver a la versión anterior |
|---|---|---|
| X11 en Xvfb | [Tres instalaciones verificadas](pacman-xcb.json) | [Tres guardados](return-xcb.json) |
| Wayland en Weston anidado | [Tres instalaciones verificadas](pacman-wayland.json) | [Tres guardados](return-wayland.json) |

Se usó la [imagen de Debian 13.8](../../../packaging/debian13/Dockerfile)
sin SDK, con raíz de solo lectura, sin red exterior ni privilegios.
Se aportaron pacman, vercmp, fakeroot, zstd y sus bibliotecas en un
directorio temporal. El diagnóstico de los editores usó las bibliotecas
del sistema. En la prueba preliminar fuera del contenedor, fakeroot
avisó al simular el propietario de los archivos. Los dos informes del
contenedor registran cero avisos de propietario. La prueba comprueba
permisos y contenido bajo fakeroot. La propiedad real de root requiere
la instalación nativa.

El [ensayo](../../../scripts/arch_transaction.py) confirmó el rechazo por
dependencias ausentes y por conflicto con un archivo ajeno. Después usó
`--assume-installed` para las tres dependencias en la base temporal.
En Debian se usó `--simulate-deps`. En [Arch](../../../packaging/arch/README.md#ensayar-la-instalación-en-una-raíz-temporal)
se consulta además la base del equipo con `pacman -T`. Se comprobó cada
versión instalada con `pacman -Qkk`, el inventario de 124 archivos y
el arranque de una copia reubicada en una ruta Unicode. Tras la retirada,
pacman dejó de reconocer el paquete y solo quedó el archivo ajeno.

### Segunda pasada con edición durante la vuelta atrás

Un controlador de laboratorio repitió las transacciones y usó las
[funciones de entrada en pantalla privada](../../../scripts/check_recovery.py)
para editar un archivo fuera de la raíz de pacman. Para reproducir la
secuencia se usa el [caso de recuperación](../../../scripts/native_cases.py)
con los siguientes puntos de intervención tras verificar cada instalación.

1. Tras actualizar, Qt de `dc797d2` sustituyó el primer grafema por `x`.
2. Tras reinstalar el paquete anterior, el egui de `15c105f` conservado
   por separado insertó `r` al inicio.
3. Qt de `15c105f` eliminó esa letra. Se retiró el paquete y se volvió
   a leer el archivo.

Cada guardado coincidió byte a byte con el contenido esperado, incluidos
los CRLF. Se obtuvieron 6786, 6787 y 6786 bytes. Los seis procesos
salieron con código cero. La huella final tras la retirada coincidió
con la del primer guardado. Las [pruebas](../../../scripts/test_arch_transaction.py)
cotejan las huellas con ambos paquetes y el egui conservado.

La orden de transacción por sí sola solo ejecuta el diagnóstico de Qt.
La edición guiada de Omarchy se hace por separado. Quedan pendientes la
resolución real de dependencias y los hooks de instalación en Arch,
la sesión física con Hyprland y los demás destinos de 7.6G. Esta prueba
cubre documentos guardados.
