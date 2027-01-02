# Windows y macOS con entrada del sistema

Recorridos automatizados de la [ADR 0002](../../../docs/adr/0002-acreditacion-automatizada.md).
Un programa escribe y mueve el ratón mediante `SendInput` en Windows y
CoreGraphics en macOS sobre los paquetes extraídos en una ruta nueva. No hay una
persona ni un equipo físico. El informe declara `mode: automated`.

| Sistema | Revisión | Resultado |
|---|---|---|
| [Windows Server 2025 x64](windows-server.json) | `e599f62` | [Cinco casos correctos](https://github.com/titoluyo/vrs/actions/runs/53043003358) |
| [macOS 15 Apple Silicon](macos-arm64.json) | `4d03451` | [Cinco casos correctos](https://github.com/titoluyo/vrs/actions/runs/53045672491), sin Rosetta |
| [macOS 15 Intel](macos-intel.json) | `4d03451` | [Cinco casos correctos](https://github.com/titoluyo/vrs/actions/runs/53045676481) |
| [Windows 11 ARM64](../windows/windows11-job.json) | `7e3c3ec` | [Cinco casos correctos](https://github.com/titoluyo/vrs/actions/runs/53266301301), MSVC x64 emulado |

La [matriz completa de `b81a7f7`](https://github.com/titoluyo/vrs/actions/runs/53047455514)
repitió los cinco casos en los tres sistemas ejecutados y pasó sus diez trabajos.

Los casos son palabras, pestañas, ratón, portapapeles y Qt → egui → Qt. Cada
paso compara los bytes guardados con los esperados y exige un cierre normal.

## Ctrl+Tab en macOS

En `24ed5c1` y `e599f62` el caso de pestañas falló en ambos Mac. La traza mostró
Untitled-2 antes y después de Ctrl+Tab. En Linux y Windows cambiaba a Untitled-1.

[Qt 6.8.2](https://github.com/qt/qtbase/blob/v6.8.2/src/plugins/platforms/cocoa/qnsview_keys.mm)
recibe Ctrl+Tab de Cocoa en `performKeyEquivalent` y solo lo ofrece como atajo.
El editor lo reservaba para sí y esperaba una pulsación que no llegaba. CTest
no lo detectó porque envía la pulsación directamente al control.

`852a257` registra el atajo y lo entrega como tecla. Esa versión entraba en
recursión, porque Qt vuelve a ofrecer como atajo una tecla enviada por el
programa. CTest falló en ambos Mac y no llegó a empaquetarse. Se reprodujo en
Linux con AddressSanitizer y se corrigió en `4d03451`.

## Ayudas de la prueba

- Windows Server ofrece OpenGL 1.1 y egui necesita 2.0. Se copia junto a
  `vrs-desktop.exe` la biblioteca por software de Qt, con suma fijada en
  [ci_packages.py](../../../scripts/ci_packages.py). No forma parte del paquete.
- Las imágenes de macOS de GitHub ya autorizan a `bash` a enviar entrada.
  Un usuario tendría que conceder ese permiso para repetirlo.

## Límites

No se probaron VoiceOver, Narrador, métodos de entrada, AltGr, escalado,
varias pantallas ni el rendimiento.

## Cliente Windows 11 ARM64

`scripts/ci_packages.py target/install --arch x86_64 --windows-11-arm`
comprueba el paquete MSVC x64 bajo emulación. Es una prueba para una
sesión exclusiva de CI porque envía entrada del sistema y usa el portapapeles.
El modo exige Windows cliente (tipo de producto 1, versión 10.0 desde la
compilación 22000) y procesador ARM64 (código 12 de Win32_Processor).
Bajo emulación Qt puede ver el procesador como x86_64 o arm64. Se conserva
la arquitectura que comunica Qt y se registra por separado la emulación.
Las comprobaciones nativas habituales mantienen el rechazo de arquitecturas
distintas. El informe incluye la revisión del inventario y la suma del índice.

La aceptación requiere cinco casos correctos con SendInput, cierre normal
y bytes comprobados. La validación local de los controles de plataforma
cubre Windows Server, Windows 10, CPU x64, ABI incorrecta, Qt ARM y
complemento sin pantalla como casos negativos. Los paquetes temporales
son de uso interno.

En el [primer ensayo](https://github.com/titoluyo/vrs/actions/runs/53263339453)
pasaron la comprobación del cliente, la construcción, la reproducción de los
dos ZIP y el arranque de Qt. Una ventana de cuenta de Microsoft retuvo el
primer plano en los cinco casos. Ninguno acredita la entrada.

Para repetir, ejecutar `gh workflow run windows11.yml --ref main` desde
este repositorio. El recorrido usa ahora un escritorio temporal del runner
hospedado por GitHub. Los editores se inician en el escritorio de prueba.
Se mantiene la comprobación del foco por proceso y al salir se restaura el
escritorio original. Los paquetes siguen siendo internos.

El [segundo ensayo](https://github.com/titoluyo/vrs/actions/runs/53264933588)
abrió el escritorio temporal pero no encontró las ventanas de VRS con el
manejador heredado. La siguiente versión especifica el escritorio por
nombre en `STARTUPINFO.lpDesktop`. Usa pywin32 311 solo en el runner de
Windows 11 y comprueba antes de compilar que puede abrir y enfocar una
ventana de prueba. El sondeo no sustituye los cinco casos con VRS.

El recorrido de ratón comprueba el proceso en primer plano antes de cada
movimiento, pulsación, copia y lectura del portapapeles. Si se interrumpe
un arrastre, libera el botón. Los diagnósticos de búsqueda omiten el texto
copiado. Con el ejecutable Qt de `7e3c3ec` en Xvfb pasaron los cinco gestos,
incluidos los arrastres en ambas direcciones y la selección de un emoji
compuesto. Los bytes guardados tras cada gesto coincidieron. Este control
local ejercita el controlador de entrada con el ejecutable compilado.

Para comprobar la duración, ejecutar `python3 scripts/ci_usage.py ID`
con el número de la ejecución. Los dos primeros intentos de Windows 11
sumaron 712 y 708 segundos, 12 minutos redondeados cada uno. El informe
cuenta el tiempo de `windows-11-arm` incluso si falla. Separa la gratuidad
del cómputo estándar público del precio hipotético en privado, que queda
sin estimar para este runner.


## Resultado de Windows 11

En [la ejecución de `7e3c3ec`](https://github.com/titoluyo/vrs/actions/runs/53266301301)
pasaron la sonda, la reproducción de los dos ZIP, el arranque de Qt 6.8.2
y los cinco recorridos con entrada del sistema. El trabajo duró 946 segundos
(16 minutos redondeados). Los tres intentos sumaron 40 minutos. El
[extracto de GitHub](../windows/windows11-job.json) contiene los campos del trabajo y
los dos avisos de la comprobación. La descarga del registro devolvió
`Forbidden`, por lo que falta el informe detallado por paso.

La validación acredita el recorrido automatizado de la ADR 0002 en el
cliente Windows 11 ARM64 con el ejecutable x64 emulado. No acredita un
procesador x64 nativo, una instalación en un equipo sin SDK, Narrador,
AltGr, IME, DPI por monitor, rendimiento o la paridad de P01–P06.
El refuerzo del control de foco del ratón de `0a45673` y el contorno de
`f0f07bc` son posteriores a este ensayo.

## Comprobación de la fila antes de seleccionar

El [trabajo de Intel](https://github.com/titoluyo/vrs/actions/runs/53283175362)
de `d374eed` verificó los paquetes, pero los bytes tras el primer gesto
no coincidieron. No llegó al control de RSS. Se contabilizaron 16 minutos
redondeados y 0 USD de cómputo estándar público, sin almacenamiento.
Las anotaciones no permiten distinguir un problema de coordenadas,
selección, escritura o guardado. Se conserva el fallo.

El documento contiene foo_bar en tres filas. La búsqueda por palabra
admitía coincidencias en otra fila. Ahora se comprueba primero la línea
completa con un clic, inicio de línea y selección hasta el final. Se prueban
hasta cinco alturas cercanas antes de localizar la palabra. En Mac se
escribe una marca en el portapapeles antes de copiar. Una vez enviado
el gesto solo se edita una vez. Se conserva la comparación byte a byte
sin reintentar cambios. Si falla se indica si hubo modificación y, en
su caso, la fila del primer cambio y las longitudes observada y prevista.

En el [control local con Xvfb](xcb/mouse-row.json) pasaron los cinco gestos
de Qt 6.8.2, incluidos el emoji, ambos arrastres y el triple clic. Para
repetir con una instalación de Qt y el ejecutable de recuperación en Linux

```sh
xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' dbus-run-session -- \
  python3 scripts/ci_session.py "$PREFIX" target/release/vrs-desktop \
  target/raton-fila --only mouse --linux xcb
```

### Comprobar el gesto que se utilizará para editar

En [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53290023282)
con `0ed073a` el cuarto paso de ratón modificó la fila 4, como se esperaba,
pero se guardaron 69 bytes en lugar de 54. El archivo anterior contenía
68 bytes. Esto es compatible con insertar la letra sin sustituir los 15
bytes del emoji. No se conserva el contenido del fallo para confirmarlo.
El trabajo se detuvo antes de P05. Consumió 10 minutos redondeados de
cómputo estándar público, estimados en 0 USD sin almacenamiento.

Al localizar la palabra ya se había realizado un doble clic y comprobado
por copia. Repetirlo en las mismas coordenadas podía cambiar esa selección.
El recorrido conserva el gesto verificado y comprueba que la selección
siga presente antes de escribir. También compara el texto seleccionado
al soltar cada arrastre. Un fallo detiene la operación antes de editar
e informa del intervalo entre pulsaciones sin exponer el portapapeles.
Se mantienen los cinco guardados y sus expectativas byte a byte.
En Xvfb el informe completo coincidió con el [control previo](xcb/mouse-row.json).

### Confirmación del triple clic antes de Suprimir

En [Intel con `57960cf`](https://github.com/titoluyo/vrs/actions/runs/53304759020)
el quinto paso de ratón guardó 53 bytes en vez de 46. El primer cambio
afectó a la segunda fila. El archivo anterior tenía 54 bytes. El resultado
es compatible con borrar un byte en lugar de la fila completa, pero faltan
la selección original y los tiempos entre clics para determinar la causa.

Ctrl+C también copia la fila si el cursor no tiene selección. Por eso el
control adicional contrae la selección con Mayús+Izquierda, exige que la
copia devuelva `dos  y` sin salto, la restaura con Mayús+Derecha y exige
que la nueva copia incluya el salto. Se aceptan LF y CRLF al copiar. Los
bytes originales del proyecto siguen exigiendo CRLF. Si una copia falla
se informa de los intervalos de clic sin exponer el portapapeles. No se
envía Suprimir ni se repite el gesto. Las dos selecciones y copias son
instrumentación adicional al recorrido manual.

En Linux x64, Qt 6.8.2 en Xvfb, los cinco pasos de ratón con estas
comprobaciones dieron el mismo [informe JSON](xcb/mouse-row.json)
que el control anterior, incluida la huella final de los 46 bytes.
El cambio afecta al ensayo y no modifica la lógica del editor.
