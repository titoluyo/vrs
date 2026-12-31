# 7.6G · Atajos y recuperación desde el mismo paquete

La opción `--with-editing` ejecuta dos recorridos con un único diagnóstico
de Qt. Tras el diagnóstico se abren seis ventanas, una por vez. En cada
ventana haz clic en el texto y sigue las teclas que imprime el lanzador.
El primer recorrido comprueba [la edición por palabras](../host/README.md).
El segundo usa otro archivo para [la recuperación con egui](../rollback/README.md).
Ambos comprueban UTF-8, grafemas compuestos y saltos CRLF.

| Recorrido | Procesos | Bytes tras cada guardado |
|---|---|---|
| `words` | Qt → Qt → Qt | 39, 39, 25 |
| `recovery` | Qt → egui → Qt | 6 786, 6 787, 6 786 |

Cada proceso usa un perfil nuevo y abre los bytes que dejó el anterior en
su recorrido. El lanzador comprueba los ejecutables y los módulos de Qt
antes de cada ventana y al final. Comprueba cada cierre y los bytes
guardados. Si falla un paso, no escribe el informe. Al repetir, usa un
directorio de salida nuevo. Los archivos son desechables. La prueba no
cubre la restauración de cambios sin guardar.

## Equipos de prueba

Usa Python 3.12 y solo paquetes locales de confianza. Verifica su origen y
las sumas antes de iniciar. Mantén abierta la terminal junto a las ventanas.
El lanzador guiado no envía pulsaciones ni sube informes. Conserva
`report.json`, el SHA de la revisión de cada binario y el tipo de sesión.
Indica cualquier tecla interceptada por el escritorio.

En Omarchy puedes [compilar ambas interfaces y probarlas con un comando](../../../packaging/arch/README.md#probar-qt-y-la-recuperación-en-un-solo-comando).
El informe añade el commit en `revision` y la suma de las fuentes en
`source_sha256`. Si ya tienes el paquete, puedes probarlo por separado.

En [Omarchy](../../../packaging/arch/README.md#comprobar-la-recuperación-en-hyprland),
con `$pkg` junto a su `.sha256` y egui compilado en release, usa el comando
siguiente. En una sesión X11 cambia `wayland` por `xcb`.

```bash
python3 scripts/native_recovery.py "$pkg" target/release/vrs-desktop ensayo --linux wayland --with-editing
```

En [Windows 11 x64](../windows-zip/README.md) usa el índice y ambos ZIP de
MSVC. En [macOS](../macos/README.md#paquetes-internos-de-macos) verifica
primero la firma de la aplicación y usa el par de paquetes de la arquitectura
del Mac con Python nativo. Coloca los archivos de cada destino en `actual`.

```powershell
python -X utf8 scripts/packaged_recovery.py actual/packages.json ensayo --with-editing
```

```bash
python3 scripts/packaged_recovery.py actual/packages.json ensayo --with-editing
```

Para [volver a egui de otra revisión](../rollback/README.md#windows-11-y-macos),
añade `--fallback anterior/packages.json` al comando de Windows o macOS
y cambia `ensayo` por otra carpeta nueva. El lanzador verifica ambos juegos
antes y después de las pruebas. El informe registra el índice usado en
`index` y la procedencia del segundo ejecutable en `rollback`.

## Comparar los informes

Con el lanzador de [Arch](../../../packaging/arch/README.md#volver-a-una-versión-anterior-de-egui)
o el de [Windows y macOS](../rollback/README.md#windows-11-y-macos),
ejecuta un control de la revisión actual y una segunda sesión con
`--fallback`. Usa la misma versión de los scripts y el mismo entorno
de escritorio. En ambos ensayos deben coincidir los recorridos elegidos.
Se necesitan informes nuevos que incluyan `revision` e `index`. En Arch
el índice es la huella SHA-256 de `session.json`. En los otros destinos
es la de `packages.json`. Los informes del ejecutable suelto de
`native_recovery.py` carecen de esta vinculación.

```bash
python3 scripts/compare_recovery.py control/report.json retorno/report.json
```

En Windows 11 sustituye `python3` por `python -X utf8`. El
[comparador](../../../scripts/compare_recovery.py) solo lee los dos JSON.
Comprueba la identidad del paquete y de Qt, el cambio de revisión y de
ejecutable de egui, el diagnóstico de plataforma y el contexto de sesión.
Recalcula las huellas de los bytes anteriores y posteriores a cada paso,
incluso si los dos informes coinciden. Verifica también el editor, las
teclas solicitadas y la salida de cada proceso. Un error devuelve código
distinto de cero.

La salida identifica las dos revisiones, el sistema, el complemento de Qt,
la arquitectura y los indicios de sesión. Los tres guardados de recuperación
deben medir 6 786, 6 787 y 6 786 bytes. Los de edición por palabras deben
medir 39, 39 y 25 bytes. Conserva ambos informes y anota el escritorio
y equipo utilizados. El cotejo comprueba la coherencia de los datos. La
procedencia de los artefactos y la sesión física requieren evidencia aparte.

## Entorno del ensayo

En los nuevos informes guiados, `diagnostic.runtime.qpa` identifica el
complemento del editor. `session` registra indicios de la terminal que lo
inició. En Linux recoge el tipo de sesión declarado por XDG y la presencia
de pantallas X y Wayland. Un informe con `xcb` y sesión Wayland requiere
distinguir XWayland de un servidor X11 independiente. En Windows se
registra si el nombre de la sesión comienza por `RDP-`. En los tres
sistemas se indica la presencia de variables SSH. No se incluyen sus
valores, direcciones ni identificadores de sesión. La ausencia de esas
señales no acredita hardware físico.

## Evidencia reproducida en Linux

Se usaron los paquetes conservados de [la prueba entre revisiones](../rollback/README.md).
La revisión de Qt fue `05b0b2e`. Estos resultados validan los nuevos
lanzadores con esos paquetes concretos. Cada compilación posterior
requiere su propia validación.

- [Debian 13.8 sin SDK](guided.json). Un controlador externo siguió el
  procedimiento de [prueba de los paquetes](../host/README.md#ensayo-de-los-paquetes-de-0f58a11)
  en Xvfb y Weston anidado. Usó el [paquete de Arch](../rollback/arch.json)
  y egui de `2ba6c65`. Los 12 guardados, el diagnóstico y las huellas
  coincidieron con [los recorridos por separado](../rollback/guided.json).
- [Wine 10 con FreeType](wine.json). Se ejecutó el
  [ensayo cruzado con retorno](../rollback/README.md#ensayo-cruzado-de-los-zip-en-linux)
  con los ZIP MinGW y egui de `b8dcc87`. El lanzador comprueba ahora
  las tres ediciones antes de los tres recorridos de recuperación.
  Los 12 guardados coincidieron con los de ambos perfiles Linux. El
  detector de pintura cubre también las primeras líneas del documento
  corto. Los avisos de OLE, SysWOW64 y winebth se mantuvieron.
  Se descartó un intento interrumpido al agotarse el espacio temporal
  y se repitió la sesión completa en un directorio nuevo.

Las pruebas de [Linux](../../../scripts/test_native_editing.py) y
[Windows](../../../scripts/test_windows_candidate.py) comparan los
SHA-256 previos y posteriores, los tamaños y los códigos de salida.
Se ensayó la selección de paquetes MSVC y de ambos Mac con archivos
sintéticos. Quedan pendientes los cinco escritorios físicos, incluidos
Windows 11 con MSVC, ambos Mac y pacman con Hyprland. Wine no acredita
la latencia ni la ejecución en Windows 11.

Pasaron 224 pruebas del workspace con rust-analyzer, una de Rust del
laboratorio, 290 de Python y 16 de CTest, además de formato, Clippy,
actionlint y la comprobación de arquitectura. Los chequeos cruzados
de Rust para Windows MSVC y ambos Mac excluyeron el puente CXX.
Persiste el aviso de compatibilidad futura de `block 0.1.6` en macOS.

## Prueba del lanzador de Arch

El [informe de las dos sesiones](arch-session.json) corresponde a los
binarios de `3b560dd3649a`. Se prepararon por separado el paquete Qt y
el ejecutable de egui usando el mismo archivo de Git. Se comprobó su
revisión y la suma SHA-256 de la receta. Cargo usó un directorio de
compilación temporal exclusivo para egui. El paquete de prueba x86_64
sin firma pasó las 14 pruebas de CTest. Se inspeccionaron sus metadatos
con `pacman -Qip`. En el host Debian se usó `makepkg --nodeps` con las
dependencias ya disponibles.

Con los dos binarios y su manifiesto reunidos en el laboratorio se
ejecutó `arch_session.py --repeat` en Xvfb y en Weston anidado. El
contenedor Debian 13.8 carecía de compilador, SDK Qt y acceso a la red.
Se proporcionaron Git y zstd para verificar las fuentes y abrir el
paquete. Un controlador externo envió las teclas y declaró el tipo de
sesión de cada ensayo. Los doce guardados coincidieron byte a byte con
el recorrido esperado, incluida la recuperación desde egui. La prueba
de regresión compara también ambos informes con los de la ejecución
anterior. Queda por ejecutar el flujo completo desde la compilación
hasta la última ventana en Arch con un escritorio físico.

Pasaron 321 pruebas de Python, 235 del workspace con rust-analyzer y una
de Rust del laboratorio, formato, Clippy, actionlint y arquitectura.
Los chequeos cruzados de Rust para MSVC y ambos Mac excluyeron CXX.

## Recuperación de Arch entre revisiones

El lanzador permite conservar el paquete de Qt actual y seleccionar el
egui de otra compilación de Arch. Git confirmó que `3b560dd` precede a
`1dc17c0`. Se reutilizó el [egui anterior](arch-session.json) y se
compilaron los dos editores de `1dc17c0` desde el mismo archivo de
fuentes. Los scripts de control corresponden a esta entrega.

La receta pasó 14 pruebas de CTest en Debian con Qt 6.8.2. Se usó
`makepkg --nodeps` por la ausencia de la base de paquetes de Arch y se
inspeccionó el resultado con `pacman -Qip`. El paquete sin firma tiene
SHA-256 `1047bf8a4e0e11d08d7eb491a08fbf48eb08860e138d713dcacc6d47069f5b1d`.
El primer intento simultáneo de compilar egui y crear el contenedor
agotó el disco. Se liberó espacio de copias temporales de Wine y se
completaron ambas operaciones por separado.

Se repitió el procedimiento anterior en un [contenedor sin red ni
SDK](arch-return/environment.json) con raíz de solo lectura. La única
interfaz fue la de bucle local. El controlador de laboratorio envió las
teclas en Xvfb y Weston anidado. Pasar el mismo paquete en `--repeat` y
`--fallback` detuvo la ejecución antes de abrir una ventana.

| Perfil | Qt y egui de 1dc17c0 | Qt de 1dc17c0 y egui de 3b560dd |
|---|---|---|
| X11 en Xvfb | [Control](arch-return/xcb-control.json) | [Retorno](arch-return/xcb-fallback.json) |
| Wayland en Weston | [Control](arch-return/wayland-control.json) | [Retorno](arch-return/wayland-fallback.json) |

Para comprobar las trazas conservadas desde la raíz, sin SDK ni pantalla,
ejecuta en Bash

```bash
dir=parity/phase76g/paired-keys/arch-return
for perfil in xcb wayland; do
  python3 scripts/compare_recovery.py "$dir/$perfil-control.json" "$dir/$perfil-fallback.json" || break
done
```

Además, se repitieron el control y el retorno con los
[ZIP de Windows GNU](../rollback/README.md#ensayo-cruzado-de-los-zip-en-linux)
de `05b0b2e` y `b8dcc87`. Wine con FreeType reprodujo los 24 guardados
esperados, tres de edición y nueve de recuperación por ensayo. Coincidieron
los índices, módulos y binarios de la prueba previa. Persisten los avisos
de servicios y componentes de Wine. El comparador de informes guiados
exige MSVC para Windows.

En los dos perfiles Linux, los 24 guardados coincidieron con los bytes
esperados y con los de la sesión anterior. Las [pruebas de los informes](../../../scripts/test_compare_recovery.py)
comprueban el retorno con las trazas conservadas. Los casos de macOS y
MSVC de ese archivo usan datos simulados. Faltan las pruebas de Windows
11 y ambos Mac en sus propios equipos, además de las sesiones físicas
de Linux y la instalación en Arch con pacman.

Pasaron formato, Clippy, actionlint, arquitectura, 252 pruebas de Rust
del workspace con rust-analyzer, una de Rust del laboratorio, 368 de
Python y 16 de CTest en Linux. Los chequeos cruzados de Rust para MSVC
y las dos arquitecturas de macOS excluyeron el puente CXX. Se mantuvieron
los avisos del observador de rust-analyzer y de compatibilidad futura
de `block 0.1.6`. Se reservó Actions para una validación nativa posterior.
