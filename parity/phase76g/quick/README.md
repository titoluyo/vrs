# P04 por teclado con comprobación del foco de edición

Se abre la carpeta de [prueba](../../fixture.py) con a.txt activo.
Se ejecuta [quick_open](../../scenarios.py) con el teclado del sistema
y dos comprobaciones adicionales.

- En cada filtro se copia el último carácter y después el texto completo.
  Se comprueban ambos valores para que no baste un portapapeles desactualizado.
  El campo de comandos puede incluir el prefijo `>`.
- Al inicio, tras cancelar, al abrir c.txt y tras confirmar en la paleta se
  escribe z en el documento activo. Se exige que el título del archivo
  indique cambios y vuelva a limpio al deshacer. Se comprueban los archivos
  del proyecto en cada paso y al cerrar sin guardar.

## Resultados

Linux x64 con renderizado por software, VS Code 1.151.1 y binarios de
[recuperación](../debian13/groups/packages.json). Dos recorridos por
combinación con informes idénticos. Ocho pasos por recorrido.

| Perfil | Referencia | Qt 6.8.2 | egui |
|---|---|---|---|
| Xvfb | [8](xcb/code.json) | [8](xcb/qt.json) | [8](xcb/egui.json) |
| Sway anidado | [8](wayland/code.json) | [8](wayland/qt.json) | [8](wayland/egui.json) |

En ambos perfiles Escape conservó a.txt y la segunda consulta abrió
c.txt. Qt coincidió con la referencia en los campos de los ocho pasos.
En la paleta de egui se filtra por `explorador` para Mostrar explorador.
En Qt y VS Code se busca `Toggle Primary Side Bar Visibility`.
Confirmar el filtro y recuperar el foco no demuestra qué panel se mostró
u ocultó. Este control no acredita el historial, las dimensiones ni la
lista de resultados. Los cambios y el uso del portapapeles se intercalan
en la secuencia, por lo que se conserva también el [recorrido gráfico](../../README.md#secuencia-p01p06).
Los códigos de tecla para macOS y Windows cuentan con pruebas de cobertura.
Las ejecuciones de Windows y macOS se describen a continuación.

## Repetición

Usar los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11)
con dbus-run-session y xclip. Para la referencia indicar el ejecutable
de la versión fijada con el inventario de extensiones verificado.

```sh
python3 parity/quick_trial.py target/qt/vrs-qt target/p04-qt.json
python3 parity/quick_trial.py target/release/vrs-desktop target/p04-egui.json --egui
python3 parity/quick_trial.py "$CODE" target/p04-code.json --code
```

Para [Sway](../sway/README.md) añadir `--wayland` e indicar salidas
nuevas. Solo en el contenedor desechable aislado de estas mediciones
se añadió `--container` a la referencia para ejecutar Electron sin
su sandbox. La prueba escribe en el portapapeles de la sesión temporal.

El [lanzador de sesiones](../../trial_session.py) se comparte con P05.
Tras extraerlo se repitió P05 con Qt en Xvfb y el resultado coincidió
byte a byte con el [informe anterior](../groups/qt.json).

## Control conjunto con P05

La [opción manual de paquetes](../groups/README.md#ensayo-de-paquetes-en-ci)
ejecuta ambos recorridos sin recompilar por caso. En Xvfb, al ejecutar
`trial_session.compare` con Qt y egui locales y una huella de índice
ficticia de 64 dígitos, coincidieron los ocho pasos de P04, los siete
de P05 y las huellas de los ejecutables con los recorridos separados.
Los mensajes de Qt y egui ocuparon 1538 y 1516 bytes respectivamente.
Es una comprobación del lanzador local, sin acreditación de paquetes.

## Windows 11 ARM64 con ejecutables MSVC x64

El [trabajo con escritorio aislado](https://github.com/titoluyo/vrs/actions/runs/53301226532)
en `ae394c2` completó la verificación de paquetes, los cinco recorridos con
SendInput y los dos casos adicionales en Qt y egui. Cada editor reprodujo
los ocho pasos de P04 de su control Linux y los siete de P05. Se
[cotejaron las dos anotaciones](native/windows-11-arm.json) con la huella
del índice de paquetes. La identidad del cliente ARM64 y el uso de
emulación se comprueban en el flujo Windows 11. No acredita x64 nativo
ni el aspecto de los paneles frente a VS Code en Windows.

```sh
python3 -S parity/group_receipt.py 165067301673 parity/phase76g/quick/native/windows-11-arm.json --quick
```

El trabajo usó 19 minutos redondeados según scripts/ci_usage.py.
Se estiman 0 USD de cómputo estándar público, sin almacenar paquetes.

## macOS 15

En [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53303428675)
con `57960cf` se verificaron los paquetes, los cinco casos de entrada del
sistema y los 15 pasos de teclado en ambos editores. Los [informes de
Cocoa](native/macos-15.json) coinciden con los pasos esperados para cada
editor, incluido el filtro distinto de egui. Se comprobó el índice del
par de paquetes y se contabilizaron 13 minutos redondeados.

```sh
python3 -S parity/group_receipt.py 165074330634 parity/phase76g/quick/native/macos-15.json --quick
```

En [Intel](https://github.com/titoluyo/vrs/actions/runs/53304759020)
con la misma revisión se verificaron los paquetes pero falló el quinto
paso de ratón. El recorrido guardó 53 bytes en vez de 46. El trabajo
se detuvo antes de P04 y P05 y consumió 19 minutos redondeados. En ambos
trabajos se estiman 0 USD de cómputo público estándar. El resultado
[histórico de P05](../groups/README.md#resultados-de-los-paquetes-recuperados)
en Intel corresponde a otra revisión.

La [repetición de Intel](https://github.com/titoluyo/vrs/actions/runs/53310676045)
en `16e8469` con [comprobación de la selección de línea](../sessions/README.md#confirmación-del-triple-clic-antes-de-suprimir)
completó los cinco controles y P04 y P05 con ambos editores.
Se cotejaron los [dos informes](native/macos-15-intel.json) con el
índice y las anotaciones del trabajo. Son 20 minutos redondeados de
cómputo estándar público, 0 USD estimados sin almacenamiento. Este
resultado no explica el fallo del gesto anterior ni valida el cambio
posterior de restauración independiente de egui.

```sh
python3 -S parity/group_receipt.py 165097071483 parity/phase76g/quick/native/macos-15-intel.json --quick
```
