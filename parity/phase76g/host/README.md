# 7.6G · Probar el teclado con Qt en el escritorio

La [prueba guiada](../../../scripts/native_editing.py) sirve para comprobar
un ejecutable local de confianza, con el teclado y el compositor del
equipo. No requiere egui ni envía teclas al escritorio. Guarda los
resultados en un directorio nuevo que se debe elegir en cada ensayo.

En Omarchy se puede usar [el paquete de makepkg](../../../packaging/arch/README.md#probar-los-atajos-sin-instalar)
con su archivo de suma SHA-256. La suma comprueba la integridad de una
copia local. El lanzador no autentica paquetes descargados de terceros.

## Probar una instalación de CMake

Usar Python 3.12 y el [prefijo de instalación de prueba](../../../qt/README.md#verificar-una-instalación)
de la arquitectura del equipo. Evitar los directorios del sistema como
`/usr` porque el lanzador copia el árbol. Elegir un comando por sesión.

| Equipo | Comando |
|---|---|
| Linux x64 en X11 | `python3 scripts/native_editing.py target/install ensayo-x11 --linux xcb` |
| Linux x64 en Wayland | `python3 scripts/native_editing.py target/install ensayo-wayland --linux wayland` |
| macOS Intel | `python3 scripts/native_editing.py target/install ensayo-intel` |
| macOS Apple Silicon | `python3 scripts/native_editing.py target/install ensayo-arm` |
| Windows 11 x64 | `python -X utf8 scripts/native_editing.py target/install ensayo-win` |

El diagnóstico de Qt identifica el complemento, las versiones del SDK y
del entorno de ejecución y la arquitectura. En macOS comprueba Rosetta
y en Windows exige MSVC x64 y Windows 11 cliente. El complemento xcb
también funciona sobre XWayland. Documentar el tipo de sesión aparte.

## Tres ventanas sucesivas

Tras el diagnóstico, colocar la terminal y el editor a la vista. Cada
ventana abre el mismo archivo de prueba, `sesión 東京.txt`, con un perfil
nuevo. En cada ventana hacer clic en el área de texto, ir al principio
con Ctrl+Inicio, ejecutar el paso correspondiente, guardar con Ctrl+S
y cerrar la ventana con Ctrl+Mayús+W. En macOS el lanzador muestra
los equivalentes con Cmd, Opción y Fn.

1. Pulsar Ctrl+Mayús+→ dos veces y Ctrl+Retroceso. Deben desaparecer
   `uno  café` y sus dos espacios interiores. La línea empieza por un punto.
2. Pulsar Ctrl+Supr, Ctrl+Z, escribir `x` y pulsar Ctrl+Supr otra vez.
   Debe quedar `xfoo_bar` al principio. La posición de la inserción permite
   detectar si Deshacer dejó el cursor al otro lado del punto.
3. Pulsar Abajo y Fin. Pulsar Ctrl+Mayús+← y escribir `x`. Se debe
   reemplazar el emoji 👩🏽‍💻 entero al final de la segunda línea.

El lanzador compara todos los bytes, incluidos el acento combinado y los
dos CRLF. Detiene el recorrido si cambia el documento entre procesos,
falla un guardado o cambia un binario comprobado. Solo escribe `report.json`
al terminar. El informe registra los atajos propuestos y las huellas del
contenido antes y después, sin grabar lo que escribió el usuario. Para
documentar un ensayo físico, indicar además la revisión, la distribución
del teclado, el tipo de sesión y cualquier intervención necesaria.

## Ensayo de los paquetes de 0f58a11

Se compiló el commit `0f58a11d526978298da306c22d437b1d75fa99a6` en dos
directorios nuevos del mismo equipo Debian 13.7 x64 con makepkg 7.0.0,
Qt 6.8.2 y Rust 1.101.0. Se usaron las dependencias en caché y se
omitió la resolución de dependencias de pacman en Debian. La receta de
Arch conserva esa comprobación. Cada construcción pasó las 14 pruebas
de CTest del paquete y la inspección con pacman. Las dos pruebas de
integración opcionales de lenguaje en Qt están deshabilitadas en makepkg.

La [comparación](comparison.json) verifica que los 124 archivos instalables
coinciden, incluidos los permisos. Las rutas de compilación en
`.BUILDINFO` y su registro en `.MTREE` cambian las sumas de los archivos
comprimidos. Se ejecutó el primer paquete en la [imagen de Debian
13.8](../../../packaging/debian13/Dockerfile) sin SDK, con red aislada,
raíz de solo lectura y usuario sin privilegios. Para descomprimir el archivo
se proporcionó zstd 1.5.7 al lanzador. El editor usó Qt del sistema.

| Recorrido | Xvfb con xcb | Weston anidado con Wayland |
|---|---|---|
| Atajos, bytes al guardar en tres procesos Qt | 39, 39, 25 | 39, 39, 25 |
| [Recuperación](../guided/README.md), bytes al guardar en Qt, egui y Qt | 6786, 6787, 6786 | 6786, 6787, 6786 |

En este [ensayo automatizado](guided.json) un controlador externo envió
los atajos en pantallas privadas. El primer intento en Xvfb agotó la espera
de pintura antes de enviar teclas. El área observada empezaba en y=160,
debajo del archivo corto. Se repitieron los recorridos observando el
rectángulo de 500 × 160 píxeles desde (50, 60) en el controlador.
La [prueba del informe](../../../scripts/test_native_editing.py)
compara las huellas de cada guardado con los textos esperados y comprueba
la identidad del ejecutable y el complemento de Qt.

Pasaron 204 pruebas Rust del workspace con integración, una del laboratorio,
234 de Python, formato, Clippy y arquitectura. Las comprobaciones cruzadas
de Rust en Windows MSVC y macOS Intel y Apple Silicon excluyen CXX.
Persiste el aviso de compatibilidad futura de `block 0.1.6`. Quedan pendientes
la instalación en Arch, Hyprland, los teclados físicos y la matriz nativa
de los cinco destinos. Ningún archivo de instalación se publicó en Releases.
