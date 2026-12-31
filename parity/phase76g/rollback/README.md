# 7.6G · Recuperar con una versión anterior de egui

El ensayo comprueba el camino de vuelta tras guardar con Qt. Se usa una
copia de egui conservada antes del cambio. El control usa los dos editores
de la misma revisión. Cada prueba crea un archivo desechable con 400 finales
CRLF, emoji con tono de piel y secuencia ZWJ, acento combinado y texto
latino. Ningún paso depende del documento real de un usuario.

| Proceso | Cambio | Bytes en disco |
|---|---|---:|
| Qt actual | Sustituir el primer grafema 👩🏽‍💻 por `x` | 6 786 |
| egui | Insertar `r` al principio | 6 787 |
| Qt actual | Borrar la `r` | 6 786 |

Cada ventana vuelve a abrir el archivo que guardó la anterior. Se comprueban
los bytes y el cierre de cada proceso. El SHA-256 del último guardado debe
coincidir con el primero. Las [pruebas](../../../scripts/test_linux_rebuild.py)
contrastan las transiciones con el [caso común](../../../scripts/native_recovery.py).
Esto cubre archivos ya guardados. Quedan fuera las ediciones sin guardar,
las preferencias y la recuperación después de un fallo del proceso.

## Linux x64

El [índice actual](packages.json) corresponde a los ejecutables de
`05b0b2e` con Qt Widgets 6.8.2 y egui. Dos empaquetados de los mismos
binarios coincidieron byte a byte. Para la recuperación se usó el
[índice de 2ba6c65](../rebuild/packages.json), comprobado contra las
[dos compilaciones independientes](../rebuild/README.md) conservadas
de esa revisión. Se comprobó con Git que es un antecesor de `05b0b2e`.

En Debian 13.8 sin SDK, cada contenedor usó una raíz de solo lectura,
un usuario sin privilegios y la interfaz de red local como única interfaz.
El [control](debian.json) y la [recuperación entre revisiones](previous.json)
coincidieron en cada guardado en Xvfb y Weston anidado. Las dos copias
anteriores de egui produjeron el mismo informe. Los campos que cambian
respecto al control son la identidad de egui y el registro de selección
de las versiones. El arranque de Qt también se comprobó con offscreen.

El primer intento de crear el contenedor agotó el disco antes de abrir
el editor. Se liberó la caché de desarrollo de Cargo y se repitió el ensayo.
En el control negativo, ofrecer otra copia de la versión actual como
anterior detuvo la prueba antes de la primera ventana.

### Repetición en Debian

Preparar [dos juegos de paquetes locales](../README.md#repetición-en-debian-13-x64)
con el mismo formato, en `target/actual` y `target/anterior`. Guardar los
índices de confianza y verificar su procedencia. Usar GNU tar y Docker.

```bash
bash packaging/debian13/check.sh target/actual > target/control.json &&
  bash packaging/debian13/check.sh target/actual --fallback target/anterior > target/retorno.json
```

El [lanzador](../../../packaging/debian13/check.sh) comprueba cada par
por separado, incluidos revisión y hash de Cargo.lock. Se exige la
identidad del producto, plataforma, tamaño de archivo y sumas del
contenido, manifiesto y ejecutable. Las rutas duplicadas se rechazan.
La combinación se prepara en un directorio temporal. Se vuelven a
verificar los archivos extraídos de cada aplicación después del recorrido.

### Paquete de Arch

Se construyó el [paquete de prueba](arch.json) de `05b0b2e` con makepkg
en Debian x64. Se omitió la consulta de dependencias de pacman en esta
máquina. La receta de Arch la conserva. Pasaron las 14 pruebas de CTest
habilitadas por la receta. Se revisaron `pacman -Qip` y el SHA-256.
Este ejecutable tiene su propia huella por las opciones de la receta.

Un controlador externo ejecutó los [recorridos guiados](guided.json) en
Debian 13.8 sin SDK, en pantallas privadas Xvfb y Weston anidado. Se usó
el [procedimiento del ensayo de paquetes](../host/README.md#ensayo-de-los-paquetes-de-0f58a11)
con zstd 1.5.7 y la misma zona de detección de pintura. En los dos perfiles,
los atajos produjeron archivos de 39, 39 y 25 bytes. La recuperación
con el egui conservado de `2ba6c65` reprodujo los tres guardados de la
tabla inicial. Las [pruebas de los informes](../../../scripts/test_native_editing.py)
vinculan los cuatro recorridos al mismo paquete de Qt y la recuperación al
binario de egui del índice anterior. Queda pendiente comprobar la instalación
con pacman en Arch y las teclas reales en Hyprland.

En [Omarchy con Hyprland](../../../packaging/arch/README.md#volver-a-una-versión-anterior-de-egui)
se pueden comparar dos compilaciones del lanzador de Arch con
`--repeat` y `--fallback`. También se puede probar un ejecutable suelto
conservando la suma junto al paquete.

## Windows 11 y macOS

Se necesitan dos juegos locales de confianza del mismo destino, guardados
en `actual` y `anterior`. Cada uno contiene los dos archivos y su propio
`packages.json`. Seguir las instrucciones de [Windows MSVC](../windows-zip/README.md)
o [macOS](../macos/README.md#paquetes-internos-de-macos), incluida la
verificación de procedencia, sumas y firmas que corresponda. La revisión
del inventario no acredita el origen del ejecutable ni la antigüedad
del segundo paquete. Comprobar esa relación en el repositorio de origen.
Usar Python 3.12, la carpeta `scripts` de esta entrega y rutas de salida
nuevas. Detenerse ante cualquier error.

En PowerShell de Windows 11 x64 ejecutar desde una ruta corta.

```powershell
python -X utf8 scripts/packaged_recovery.py actual/packages.json control
python -X utf8 scripts/packaged_recovery.py actual/packages.json retorno --fallback anterior/packages.json
python -X utf8 scripts/compare_recovery.py control/report.json retorno/report.json
```

En cada Mac usar una terminal y Python nativos de la arquitectura de
ese equipo, Intel o Apple Silicon.

```bash
python3 scripts/packaged_recovery.py actual/packages.json control &&
  python3 scripts/packaged_recovery.py actual/packages.json retorno --fallback anterior/packages.json &&
  python3 scripts/compare_recovery.py control/report.json retorno/report.json
```

Se puede añadir `--with-editing` a ambos comandos de `packaged_recovery.py`
para [probar también los atajos de Qt](../paired-keys/README.md).

El [lanzador](../../../scripts/packaged_recovery.py) extrae cada par en
una carpeta distinta. El recorrido guiado muestra las [instrucciones de
teclado](../guided/README.md) en la terminal. Al terminar se verifican
otra vez los índices y el contenido de los directorios extraídos antes
de escribir `report.json`. Conservar ambos informes. La sección `rollback`
del segundo indica la huella del índice anterior y las dos revisiones.
Se requieren una revisión y un ejecutable de egui distintos. Una sonda
estática de macOS o un ZIP de MinGW no se admiten como paquete nativo.

### Ensayo cruzado de los ZIP en Linux

El [lanzador de Wine](../../../scripts/check_wine_zip.py) comparte la
extracción y selección de paquetes con el lanzador nativo. Se usaron el
[par de 05b0b2e](windows.json) y el [par de b8dcc87](../windows-zip/packages.json)
para Windows GNU x64. MinGW compiló los binarios y Wine 10 ejecutó las
sesiones con FreeType. Git confirmó que `b8dcc87` es antecesor de `05b0b2e`.

Para repetir con [dos paquetes MinGW por revisión](../windows-zip/README.md#ensayo-en-linux)
y las dependencias de Wine, usar dos directorios de salida nuevos.
El lanzador envía teclas en una pantalla privada de Xvfb.

```bash
(
  set -eu
  ulimit -v 16777216
  export VRS_PRIVATE_XVFB=1
  xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -noreset' \
    python3 scripts/check_wine_zip.py actual/packages.json control-wine
  xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -noreset' \
    python3 scripts/check_wine_zip.py actual/packages.json retorno-wine \
    --fallback anterior/packages.json
)
```

El [control](wine.json) y el [ensayo con egui anterior](wine-previous.json)
completaron tres arranques de diagnóstico y tres recorridos de recuperación
cada uno. Los 18 guardados coincidieron con las huellas esperadas y los
18 procesos de edición terminaron con código cero. Hubo avisos
al inicializar los servicios de Wine, incluidos OLE, SysWOW64 y winebth.
Las huellas del documento se pueden comparar entre plataformas.
Los tiempos hasta el foco de la ventana bajo Wine no sirven para evaluar
latencia nativa.

Los [controles de macOS](../../../scripts/test_macos_candidate.py) y
[Windows](../../../scripts/test_windows_candidate.py) usan archivos
sintéticos para comprobar la selección de versión, la estructura y el
rechazo de cambios durante la prueba. En Linux se ensayó también el
rechazo de dos paquetes locales de sondeo de LLVM para Intel y ARM y del
ZIP de MinGW para el destino MSVC. Las sondas locales de macOS eran
compilaciones de prueba distintas de las del informe histórico de macOS.
Faltan
las pruebas con teclado y pantalla físicos en los cinco destinos,
incluidas la instalación de paquetes propios y la recuperación nativa.
La fase 7.6G sigue abierta.

## Comprobaciones de la entrega

Pasaron 223 pruebas Rust del workspace con rust-analyzer, una del laboratorio,
272 de Python, 16 de CTest en la compilación con las herramientas de lenguaje,
formato, Clippy y la comprobación de arquitectura. Se reconstruyó la caché
de desarrollo con información de depuración desactivada en los perfiles
de desarrollo y prueba. Las pruebas de distribución usaron release.

Los chequeos cruzados de Rust para macOS Intel, Apple Silicon y Windows
MSVC excluyeron el puente CXX. Se mantiene el aviso de compatibilidad
futura de la dependencia `block 0.1.6` para macOS. Los ensayos de paquetes
utilizan los ejecutables de las revisiones indicadas y los lanzadores de
esta entrega. No se publicó ningún instalador.
