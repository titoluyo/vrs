# 7.6G · Recuperación entre instalaciones en un escritorio

El [recorrido guiado](../../../scripts/native_recovery.py) permite usar
los ejecutables de confianza de Qt y egui en un equipo sin compilador
ni SDK. El lanzador muestra los atajos en la terminal. Comprueba los
bytes y las salidas de los procesos sin leer el teclado ni enviar
pulsaciones al escritorio. Para las pruebas automatizadas de Debian
y Wine se comparte el mismo texto y la misma secuencia de ediciones.

## Preparar el equipo de destino

Usar Python 3.12 y una cuenta de pruebas. Se necesitan los scripts
`native_recovery.py`, `compare_arch.py`, `check_install.py` y `smoke_install.py` juntos,
el [directorio instalado](../../../qt/README.md#verificar-una-instalación)
y el ejecutable de recuperación de Cargo compilado en release para la
misma arquitectura. Verificar su procedencia y hashes antes de ejecutarlos.
El programa crea un directorio nuevo con copias, perfiles separados,
un documento sintético y el informe. Conserva ese directorio incluso si
la prueba falla para facilitar el diagnóstico.

### Linux x64

Usar una sesión del protocolo elegido y las bibliotecas de ejecución de
la distribución. Elegir un directorio de salida distinto en cada intento.

```sh
python3 scripts/native_recovery.py target/install target/release/vrs-desktop ensayo-x11 --linux xcb
python3 scripts/native_recovery.py target/install target/release/vrs-desktop ensayo-wayland --linux wayland
```

En Omarchy también se admite el [paquete local de Arch](../../../packaging/arch/README.md#comprobar-la-recuperación-en-hyprland)
como primer argumento. Se requiere `zstd` para esa variante. Las pruebas
con directorios de instalación siguen funcionando sin él.

### macOS Intel y Apple Silicon

Usar el directorio que contiene `vrs-qt.app`. Repetir en ambas
arquitecturas. Se comprueba Rosetta en el proceso Qt y se verifica que el
binario Mach-O de una arquitectura generado por Cargo coincida con Qt.
La prueba de egui usa un binario por arquitectura.

```sh
python3 scripts/native_recovery.py target/install target/release/vrs-desktop ensayo-mac
```

### Windows 11 x64

Usar el directorio que contiene `bin` y los complementos de Qt instalados.
Se comprueban el tipo de producto de Windows, el número de compilación,
la ABI MSVC de Qt y el formato PE x64 de egui. El diagnóstico de Windows
Server de CI se conserva como prueba de arranque separada.

```powershell
python -X utf8 scripts/native_recovery.py target/install target/release/vrs-desktop.exe ensayo-win
```

## Criterios

1. Qt abre `sesión 東京.txt`. Seleccionar el primer grafema 👩🏽‍💻 con
   Mayús+Derecha, escribir x, guardar y cerrar la ventana.
2. egui abre el archivo guardado. Insertar r al principio, guardar y cerrar.
3. Qt vuelve a abrirlo. Suprimir la r inicial, guardar y cerrar.

El lanzador muestra la secuencia completa de cada ventana, incluidos
ir al principio y cerrar. Los atajos cambian según el sistema. Una
salida distinta de cero, la pérdida de un CRLF, una copia alterada o un
guardado incorrecto interrumpen la prueba. Al terminar se crea
`report.json` con la identidad de los binarios, diagnóstico de Qt, tamaños,
huellas antes y después y secuencias indicadas. El informe acredita los
resultados en disco. Las instrucciones registradas describen la secuencia
propuesta y no permiten deducir qué teclas pulsó una persona.

## Alcance comprobado

Se ensayó la ruta guiada en Debian 13.8, sin SDK, red externa ni permisos
de escritura en la raíz del contenedor. Un controlador externo usó Xvfb
privado para introducir los atajos, con Weston anidado en la segunda
sesión. Se usaron los [paquetes internos](../notices/packages.json).
Se volvió a ejecutar también la ruta automatizada anterior, que produjo
el mismo [informe](../notices/debian13.json) tras compartir los datos de
prueba. Las pruebas unitarias de Windows y macOS emplean cabeceras y datos
de sistema sintéticos. Quedan por ejecutar los recorridos en escritorios
reales de los cinco destinos. Faltan la firma, las comprobaciones de
distribución y la recuperación de cambios que solo estén en memoria.

Las tres ejecuciones en contenedores nuevos dieron el mismo
[informe](debian13.json) byte por byte. En los seis recorridos salieron
normalmente los 18 procesos y se conservaron los tamaños de 6786, 6787
y 6786 bytes. Cada huella coincide con la obtenida mediante el ensayo
automatizado. Pasaron 126 pruebas Python y la verificación de los cuatro
grafos de Cargo. Este cambio solo afecta a las herramientas de validación.
