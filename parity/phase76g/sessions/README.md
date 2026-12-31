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
| Windows 11 | — | Sin ejecutar. Windows Server no lo acredita |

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
