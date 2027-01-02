# Piloto de edición y guardado con entrada del sistema

La [prueba](../../../scripts/save_trial.py) observa una operación externa
común a egui, VS Code y Qt. Se abre un archivo de 100 KiB con líneas
Unicode de 128 bytes y CRLF en un proceso nuevo. Se repite en otro
proceso con el mismo perfil, restaurando el archivo original. Solo se
utilizan datos sintéticos y el tema base. El orden es fijo en este piloto.

Se mide hasta que la ventana en primer plano identifica el archivo
(`ready_ms`). Tras un segundo de margen y el atajo de inicio de documento,
se inserta X minúscula, se borra con Retroceso y se inserta Z minúscula.
Se comprueba el foco antes de cada tecla. Cada cambio se guarda y se espera
a que coincida **todo** el archivo antes de la siguiente edición.
Se verifican el cierre normal y los bytes finales. La prueba se interrumpe
ante pérdida de foco, cierre prematuro o divergencia del contenido.

- `first_save_ms` incluye arranque, foco, margen, posicionamiento,
  primera edición y verificación del primer guardado.
- `saves_ms` conserva tres intervalos desde la comprobación de foco previa
  a la tecla hasta la lectura correcta tras guardar. Incluyen la inyección
  nativa, la comprobación de foco del atajo de guardado y las lecturas.
  No miden el repintado ni la persistencia ante un corte de energía.
- `peak_kib` suma el RSS observado del árbol. `samples` y `gap_ms` indican
  el número de lecturas y el mayor intervalo. `idle_pct` mide un segundo
  sin entrada y puede incluir trabajo de inicialización. El 100 % equivale
  a un núcleo. Comparar solo dentro de la misma sesión de prueba.

## Repetición manual en CI

Verificar primero rama, SHA y presupuesto. La opción `compare` activa
el empaquetado, las pruebas de entrada y el piloto. No se activa en
pushes o PR. Cada runner usa el [ZIP con huella fijada](../../README.md#verificar-los-zip-de-macos-y-windows)
y coteja los manifiestos de nuevo después de extraerlo. No se distribuyen
los programas. En Windows se utiliza OpenGL por software para egui en una
copia de prueba. En Windows 11 se utiliza un escritorio temporal y x64
emulado. En macOS se usa la arquitectura nativa del runner.

```sh
gh workflow run ci.yml --ref main -f compare=true
gh workflow run windows11.yml --ref main -f compare=true
```

Para repetir solo un destino de la primera matriz, añadir
`-f retry_package=macos-15`, `-f retry_package=macos-15-intel` o
`-f retry_package=windows-latest`. Cada pareja válida emite una
anotación `VRS save` con las medidas y las huellas de los ejecutables,
del índice de paquetes y de la referencia.

Este piloto no cubre aún el presupuesto de rendimiento de G. Hacen
falta rondas alternadas, los demás tamaños y temas y una medición
común de tecla a repintado y de desplazamiento.

## Linux con pantalla privada

La [repetición con tres órdenes](ROTACION.md) comprueba la variación entre
arranques con los mismos binarios y el mismo documento.

El [lanzador](../../save_linux.py) crea un servidor Xvfb privado y un bus
temporal por serie. En Wayland añade Sway con XWayland desactivado y
comprueba además el PID de la superficie enfocada y la ventana del
compositor. Se usaron los dos ejecutables de [4c826fd](../debian13/groups/packages.json),
Qt 6.8.2, VS Code 1.151.1 y renderizado por software. Los doce procesos
completaron 36 guardados y conservaron el contenido al cerrar.

| Escritorio | Editor | Primer guardado nuevo (ms) | Reutilizado (ms) | RSS nuevo (MiB) | Reutilizado (MiB) |
|---|---|---:|---:|---:|---:|
| [Xvfb](xcb.json) | egui | 2087,90 | 1559,68 | 98,33 | 89,32 |
| Xvfb | VS Code | 11284,91 | 6439,18 | 1520,75 | 1567,89 |
| Xvfb | Qt | 1485,86 | 1448,54 | 37,20 | 37,20 |
| [Sway](wayland.json) | egui | 2131,17 | 1592,60 | 109,21 | 100,83 |
| Sway | VS Code | 12226,42 | 5428,55 | 1563,41 | 1627,58 |
| Sway | Qt | 1648,25 | 1703,59 | 45,02 | 44,69 |

En Sway, egui llegó antes al primer guardado con perfil reutilizado.
Qt tardó menos con perfil nuevo y en los dos arranques de Xvfb. En este
equipo los intervalos de muestreo del RSS llegaron a superar los 280 ms
y la suma de procesos puede contar memoria compartida varias veces.
No inferir el consumo de una sesión física a partir de este piloto.

Con los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11),
psutil y dbus-run-session, ejecutar desde la raíz con las compilaciones
Release y el ejecutable de referencia verificado. Para la segunda prueba
se necesitan también Sway y swaymsg. En este laboratorio desechable se
añadió `--container` para Code. No usar esa opción en un escritorio normal.

```sh
python3 parity/save_linux.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/piloto-x11.json
python3 parity/save_linux.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/piloto-sway.json --wayland
```

Para revisar las muestras archivadas sin instalar Qt ni dependencias de Python

```sh
python3 -S parity/save_report.py parity/phase76g/save-trial/xcb.json
python3 -S parity/save_report.py parity/phase76g/save-trial/wayland.json
```

## Localización de la aplicación en macOS

En [la primera matriz](https://github.com/titoluyo/vrs/actions/runs/53274075756)
de `03fe6ce`, el runner Apple Silicon completó los cinco recorridos de
entrada, pero el piloto de guardado terminó antes de arrancar egui.
Tras verificar y extraer el ZIP de VS Code se buscó un archivo llamado
`Electron` que no existía. El lanzador ahora localiza el paquete a partir
del único `product.json` de la referencia y consulta `CFBundleExecutable`
en su `Info.plist`. Solo admite un archivo dentro de `Contents/MacOS`.

En [la repetición arm64](https://github.com/titoluyo/vrs/actions/runs/53275103702)
de `2ae2f03` se resolvió la ruta y egui terminó las dos sesiones. El
guardado de VS Code agotó los 30 segundos sin observar los bytes previstos.
El título indica qué documento se abrió, pero no permite comprobar que la
entrada llegue al texto. Se desconoce la causa exacta del fallo.

En los siguientes pilotos de macOS los tres editores deben copiar el
primer carácter del documento sintético (`0`) antes de editar.
El lanzador escribe una marca distinta en el portapapeles del runner
antes de cada copia, comprueba el foco y cancela la selección con
la flecha izquierda. Permite tres intentos sin repetir ninguna edición.
Al reintentar en Code usa ⌘1 para enfocar el primer grupo. Se registra
`selection_attempts`. El primer guardado incluye esta comprobación,
por lo que solo se compara dentro del mismo protocolo. Un fallo al guardar
identifica el perfil, la tecla y el tamaño sin publicar texto del archivo.

Los [resultados de Actions](NATIVOS.md) distinguen los trabajos completos
de los ensayos interrumpidos y permiten verificar las muestras publicadas
contra las anotaciones de cada trabajo.

En Linux, añadir `--confirm` activa un protocolo separado para los tres
editores. En la pantalla privada se selecciona el primer carácter, se
comprueba que se copió y se cancela la selección. Se necesitan `xclip`
en Xvfb y `wl-copy` y `wl-paste` en Sway. Después de cada edición se
espera el indicador en el título, se guarda una sola vez y se comprueban
tanto los bytes como la desaparición del indicador antes de continuar.
`dirty_ms` mide hasta la señal del título, sin garantizar que se haya
repintado el texto. No mezclar estas muestras con las del piloto inicial.
