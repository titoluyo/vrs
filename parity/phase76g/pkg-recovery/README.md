# 7.6G · Recuperación desde el paquete de Arch

El [procedimiento de Omarchy](../../../packaging/arch/README.md#comprobar-la-recuperación-en-hyprland)
permite hacer la prueba de teclado y la de recuperación con el mismo
`.pkg.tar.zst` de confianza. Se ejecutan por separado para que se puedan
probar los atajos sin compilar egui. Cada ensayo usa un directorio nuevo.

El lanzador comprueba la suma del paquete antes de abrirlo con zstd,
inspecciona el inventario y extrae solo el ejecutable de Qt. Al terminar
vuelve a comprobar el paquete y su archivo de suma. El campo `archive`
del informe identifica la copia usada. La recuperación rechaza una copia
idéntica de Qt en el lugar de egui. Las sumas detectan cambios accidentales.
Para identificar el origen de los programas se necesita una compilación
de confianza.

## Prueba en Linux x86_64

Se usaron los ejecutables de `714eaf5a116f452761117583f4898e874c02a62a`
con los lanzadores de esta entrega. El [informe de los recorridos](guided.json)
registra el entorno de Debian 13.8 sin SDK, sin red exterior y con el
sistema raíz de solo lectura. Se proporcionaron el primer paquete, su
suma, el ejecutable de egui, los scripts y zstd con sus bibliotecas.
Los dos lanzadores recibieron el archivo comprimido como argumento.

El controlador de laboratorio enviaba las teclas a la pantalla privada
como en el [ensayo anterior](../host/README.md). Esperaba la pintura
desde (50, 60) en un área de 500 × 160 píxeles. Los lanzadores del
escritorio solo muestran las instrucciones. Cada ventana usa un proceso
y un perfil nuevos. En ambos recorridos se reabre el mismo documento
de prueba entre pasos.

| Entorno con Qt 6.8.2 | Atajos en Qt, bytes guardados | Qt → egui → Qt, bytes guardados |
|---|---|---|
| xcb sobre Xvfb | 39, 39, 25 | 6786, 6787, 6786 |
| Wayland sobre Weston anidado | 39, 39, 25 | 6786, 6787, 6786 |

Los doce guardados coincidieron byte a byte, incluidos grafemas compuestos
y finales CRLF. El [control del informe](../../../scripts/test_native_editing.py)
recalcula las huellas de los contenidos, comprueba los ejecutables y
relaciona cada recorrido con su paquete. La prueba se limita a archivos
guardados. Falta comprobar el ciclo de instalación y retirada con pacman
y el teclado físico en Hyprland.

## Comparación de las dos compilaciones

Se ejecutó `packaging/arch/build.sh` dos veces en rutas nuevas del mismo
anfitrión Debian, con makepkg 7.0.0 y la caché de Cargo local. Solo en
este laboratorio se omitió la consulta a la base de dependencias de
pacman. En Omarchy la receta mantiene esa comprobación.

Ambas compilaciones pasaron los 14 casos de CTest del paquete, la
verificación de la instalación, la lectura con `pacman -Qip` y la
comprobación de sus respectivas sumas SHA-256. La [comparación](comparison.json)
encontró 124 archivos instalables idénticos. Las rutas de construcción en
`.BUILDINFO` y su registro en `.MTREE` difieren y con ellas la suma del
archivo comprimido. La prueba gráfica usó el primero de los dos paquetes.

Pasaron formato, Clippy, arquitectura, 210 pruebas Rust del workspace
con integración, una del laboratorio, 240 pruebas Python y los 16 casos
de Qt con las herramientas de lenguaje. Los controles cruzados de Rust
para macOS Intel y Apple Silicon y Windows MSVC excluyen el puente CXX.
Persiste el aviso de compatibilidad futura de `block 0.1.6` en macOS.
Estos resultados no cubren la ejecución nativa en macOS y Windows 11.
