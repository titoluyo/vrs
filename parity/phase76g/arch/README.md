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
