# P03 por teclado con Ctrl+Tab mantenido

El [ensayo](../../switch_trial.py) abre a.txt, b.txt y src/c.txt como
pestañas permanentes desde la línea de comandos. La primera prueba de
preparación añadió también la carpeta. VS Code no confirmó a tiempo
c.txt en Xvfb ni en Sway. Para repetir en igualdad de condiciones, se
pasaron solo las tres rutas de archivo a todas las aplicaciones.

Se activa C y se avanza por índice dos veces para establecer el orden
de uso C → A → B. Desde B, avanzar por índice llevaría a C. Ctrl+Tab
debe recuperar A. Se comprueba que la ventana conserve el foco del
proceso y se libera Control incluso si falla la observación.

| Paso | Acción | Título esperado |
|---|---|---|
| C | Terminar de preparar las tres pestañas | c.txt |
| A | Ctrl+AvPág | a.txt |
| before | Ctrl+AvPág | b.txt |
| held | Pulsar Ctrl+Tab y mantener Control durante 600 ms | b.txt |
| released | Soltar Control | a.txt |
| held-again | Repetir sin soltar Control | a.txt |
| cancel | Escape y soltar Control | a.txt |
| undo | Escribir z, exigir cambios y deshacer | a.txt limpio |

Cada parada verifica las huellas de los tres documentos. Se vuelven
a comprobar después del cierre normal. El último paso comprueba que
se puede editar A tras cancelar. En macOS se conserva Control para el
selector y se usa ⌘+Mayús+] para avanzar por índice.

| Perfil de Linux x64 | VS Code 1.151.1 | Qt 6.8.2 | egui |
|---|---|---|---|
| Xvfb | [Referencia](xcb/code.json) | [Qt](xcb/qt.json) | [egui](xcb/egui.json) |
| Sway anidado sin XWayland | [Referencia](wayland/code.json) | [Qt](wayland/qt.json) | [egui](wayland/egui.json) |

En Linux x64, con los mismos binarios que P04, se repitió tres veces
cada combinación. En los 18 procesos se verificaron las ocho paradas.
Cada terna produjo informes idénticos byte a byte. Las seis secuencias
coincidieron en los documentos activos. Los archivos permanecieron
intactos tras cerrar.

Los pasos son controles lógicos adicionales al [recorrido gráfico](../../README.md#secuencia-p01p06).
El título por sí solo no acredita la visibilidad, el orden visual ni el
foco interno del selector. Se mantiene separado el [control con Orca](../cycle-reader/README.md).

## Repetición

Con los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11),
dbus-run-session y ejecutables Release, indicar salidas nuevas.

```sh
python3 parity/switch_trial.py target/qt/vrs-qt target/p03-qt.json
python3 parity/switch_trial.py target/release/vrs-desktop target/p03-egui.json
python3 parity/switch_trial.py "$CODE" target/p03-code.json --code
```

Para [Sway](../sway/README.md) añadir `--wayland`. En el contenedor
desechable del ensayo se usó `--container` solo con la referencia,
que ejecuta Electron sin sandbox. Omitir esa opción en equipos normales.

## Recorrido combinado

El [trabajo opcional de paquetes](../groups/README.md#ensayo-de-paquetes-en-ci)
comparte compilación y exige que coincidan las huellas de los binarios
y la plataforma gráfica entre P03, P04 y P05. En el control de Xvfb
con un índice simulado de 64 dígitos, coincidieron los 23 pasos por
editor con los ensayos separados. Las anotaciones midieron 1805 bytes
en Qt y 1783 en egui. La primera prueba nativa se hizo en `cb67633`.

## Selector en el recorrido gráfico de Linux

Con los binarios de `7126c88` y los recorridos de 1280 × 800, se
midieron las regiones de P03/held. Las tres referencias de cada
perfil coincidieron píxel a píxel en las cuatro regiones. Los resultados
de Xvfb y Sway anidado fueron iguales. Se cuentan píxeles con al menos
un canal RGB distinto de la referencia, sin realinear imágenes.

| Región de VS Code | Tamaño | Qt | egui |
|---|---|---:|---:|
| Selector completo | 602 × 84 | 6,84820 % | 99,95847 % |
| b.txt | 588 × 22 | 2,22635 % | 99,97681 % |
| a.txt seleccionado | 588 × 22 | 3,59462 % | 100 % |
| src/c.txt | 588 × 22 | 4,51453 % | 99,86085 % |

En Qt el borde azul de la segunda fila empieza en (346, 33), un píxel
a la izquierda de (347, 33) en VS Code. Coinciden el color del borde
`#0078d4` y el relleno `#04395e`. En egui el fondo y la posición de las
filas difieren. El porcentaje incluye esas diferencias aunque el título
al soltar Control sea el correcto. Sigue pendiente la igualdad visual.

Para repetir, indicar en CANDIDATO el directorio completo de cada
[recorrido](../../README.md#secuencia-p01p06) con su meta.json y
elegir una salida nueva por perfil y editor. Para Sway sustituir
`parity/linux` por `parity/phase76g/sway`.

```sh
python3 parity/regions.py "$SALIDA" "$CANDIDATO" parity/linux/ref{1,2,3}
grep '^P03,held,switcher' "$SALIDA"
```

## Diagnóstico de Windows 11

En [Windows 11 ARM64 con x64 emulado](https://github.com/titoluyo/vrs/actions/runs/53313709303)
en `cb67633` se verificaron los dos empaquetados y los cinco recorridos
de entrada del sistema con egui restaurado por separado. P03 agotó
el tiempo en los dos editores. El trabajo falló, sin anotaciones
individuales de P04 o P05. No se puede deducir qué gesto falló. Se
midieron 20 minutos redondeados de cómputo público estándar.

Para la siguiente ejecución se identifica la espera, el número de pasos
completados y, al observar una pestaña, el nombre sintético reconocido.
Nunca se publica el título completo. Si termina P04 y P05 pero falla
P03 se conservan sus pasos en la anotación de diagnóstico. El trabajo
sigue fallando y su resultado no se acepta como evidencia de paridad.


## Dos arquitecturas de macOS 15

La [ejecución de Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/53313940827)
y la [ejecución de Intel](https://github.com/titoluyo/vrs/actions/runs/53314145592)
usaron la revisión `cb67633` y Qt 6.8.2. Los dos empaquetados de cada
arquitectura produjeron índices idénticos. Los cinco recorridos de entrada
del sistema pasaron usando egui restaurado por separado con el segundo
archivo y la huella del primer índice. Los registros de [Apple Silicon](native/macos-15.json)
e [Intel](native/macos-15-intel.json) contienen 23 pasos por editor.
Incluyen las dos esperas con Control pulsado y el deshacer tras Escape.

Se cotejaron los trabajos, las huellas y las anotaciones mediante estos comandos.

```sh
python3 -S parity/group_receipt.py 165107405971 parity/phase76g/switch/native/macos-15.json --switch
python3 -S parity/group_receipt.py 165107944869 parity/phase76g/switch/native/macos-15-intel.json --switch
```

Se midieron 15 minutos redondeados en Apple Silicon y 23 en Intel.
El cómputo público estándar de ambas ejecuciones y del primer intento
de Windows se estima en 0 USD, sin contar almacenamiento. Las pruebas
no comparan los píxeles de Cocoa con VS Code ni acreditan VoiceOver.

### Repetición con diagnóstico

En [Windows 11 ARM64](https://github.com/titoluyo/vrs/actions/runs/53316438719)
con `ef8dacc` el control de Qt y el de egui alcanzaron el sexto paso.
Al pulsar Escape con Control mantenido y soltar Control, ambos dejaron
activo b.txt en vez de a.txt. Agotaron la espera de 30 segundos. En las
anotaciones del trabajo 165114986442 coincidieron los ocho pasos de P04
y los siete de P05 con los registros de cada editor. El trabajo terminó
con error, por lo que no se acepta como un recorrido combinado correcto.
Se midieron otros 20 minutos redondeados de cómputo estándar público,
0 USD estimados sin almacenamiento.

Windows asigna Ctrl+Esc al menú Inicio. El resultado por sí solo no
identifica qué aplicación recibió Escape en el escritorio aislado.
Para comprobar qué documento conserva VS Code en este entorno, ejecutar
la referencia de forma independiente. El trabajo usa el ZIP fijado de
Windows x64 y verifica la huella y el inventario antes de abrir Code.
Se prueban tres perfiles limpios para Escape y otros tres para ↑ con
Control mantenido. El ensayo comprueba la edición y el deshacer en el
documento observado y publica solo datos sintéticos. No compila VRS.

```sh
gh workflow run windows11.yml --ref main -f switch_reference=true
```

En Linux añadir `--return-row` a los comandos de repetición para volver
con ↑ a la primera fila antes de soltar Control. Es una acción distinta
de cancelar con Escape.
En Xvfb y Sway anidado esta variante mantuvo a.txt en los tres editores.
Los seis registros coincidieron con los de Escape al cambiar únicamente
la etiqueta del paso de cancel a return-row.

### Aislamiento de la referencia

El [primer trabajo](https://github.com/titoluyo/vrs/actions/runs/53319258337)
y [su repetición](https://github.com/titoluyo/vrs/actions/runs/53319881091)
en `51a9100` terminaron con error en up2, el cuarto lanzamiento, con
un escritorio distinto por proceso. Los seis recorridos de Escape
dejaron b.txt activo. Las cuatro observaciones completas de ↑ dejaron
a.txt activo. Cada trabajo consumió cinco minutos redondeados de
cómputo público estándar. Las anotaciones no indican dónde se produjo
el RuntimeError y no se combinan resultados parciales para aceptar la
referencia.

El siguiente control comparte un escritorio privado de Windows entre
los seis lanzamientos, mantiene separados los proyectos y perfiles,
comprueba el cierre de los procesos secundarios y registra las ubicaciones
del error sin títulos ni rutas locales. [El verificador](../../switch_reference.py)
exige un trabajo correcto, tres observaciones idénticas por gesto,
el ZIP de referencia, el mismo ejecutable y deshacer sobre el documento
observado.

El [control con el mismo escritorio](https://github.com/titoluyo/vrs/actions/runs/53320651750)
en `b274987` volvió a fallar en up2. Los otros cinco registros coincidieron
con los anteriores. Se midieron cinco minutos redondeados. El diagnóstico
localizó el error al consultar el documento tras cinco segundos de arranque
de Code, antes de enviar la primera tecla de prueba. La ventana o el foco
dejaron de estar disponibles. Se comprueba ahora que siga vivo el proceso
y conserve la misma ventana que mostró el título inicial. Si hace falta,
se pide el foco durante la preparación y se verifica el identificador de
ventana. Una vez iniciado el recorrido, la pérdida de foco sigue siendo
un error sin reintento.

En [3454060](https://github.com/titoluyo/vrs/actions/runs/53321412785)
el cuarto lanzamiento completó la secuencia y se emitieron los seis
informes. Tres veces se observó b.txt tras Escape y tres veces a.txt
tras ↑. El paso terminó con código 1 después de las anotaciones y sin
identificar la causa. No se acepta el trabajo fallido. Fueron otros
cinco minutos redondeados. Se amplió el diagnóstico al cierre del
escritorio y a la eliminación del directorio temporal. Ante un bloqueo
de archivos de Windows se vuelve a intentar solo la limpieza durante
un máximo de diez segundos. Un error persistente sigue siendo fatal.

### Referencia de Windows 11 ARM64 con x64 emulado

En [e3712fb](https://github.com/titoluyo/vrs/actions/runs/53322245557)
pasaron las seis ejecuciones de VS Code 1.151.1 y el cierre del trabajo.
La [referencia verificada](windows.json) conserva la huella del ZIP,
el binario y los pasos comunes de cada terna. Se midieron seis minutos
redondeados de cómputo estándar público. Los cinco trabajos de referencia
sumaron 26 minutos con coste estimado de 0 USD sin almacenamiento.

```sh
python3 -S parity/switch_reference.py 165133466684 parity/phase76g/switch/windows.json
```

| Desde a.txt tras el primer cambio | Antes de soltar Control | Después de soltar y tras deshacer |
|---|---|---|
| Ctrl+Tab y Escape | a.txt antes de Escape | b.txt en 3 de 3 |
| Ctrl+Tab y ↑ | a.txt antes de ↑ | a.txt en 3 de 3 |

El resultado con Escape reproduce lo observado en VRS en el paso
que agotó el tiempo. En el escritorio aislado de Windows 11, para
**seguir en el mismo documento**, mantener Ctrl, pulsar Tab una vez,
pulsar ↑ y soltar Ctrl. El ensayo solo observa documentos y foco.
No se ha comprobado si el sistema intercepta Escape o abre Inicio.

Se mantienen las expectativas anteriores de Escape para Linux y macOS.
En Windows 11 con escritorio aislado se exige el resultado de ambos
gestos en cada editor, con perfiles separados, edición y deshacer sobre
el documento correspondiente. Son 31 pasos por editor incluidos P04 y
P05. No se extiende esta medición a Windows Server ni a equipos físicos.

### Resultado con ambos editores en Windows 11

En [612bb51](https://github.com/titoluyo/vrs/actions/runs/53323095681)
se verificaron los dos empaquetados de MSVC x64, la restauración de
egui y los cinco recorridos de entrada del sistema mediante SendInput.
Los [registros de ambos editores](native/windows-11-arm.json) coinciden
con las dos ternas de Code. En un escritorio privado de Windows 11 ARM64
con x64 emulado se completaron ocho pasos con Escape, ocho con ↑, ocho
de P04 y siete de P05 por editor. El deshacer final se comprobó en
b.txt con Escape y en a.txt con ↑. No se cambió el teclado del producto.

```sh
python3 -S parity/switch_reference.py 165133466684 parity/phase76g/switch/windows.json
python3 -S parity/group_receipt.py 165136179503 parity/phase76g/switch/native/windows-11-arm.json --switch
```

El último trabajo consumió 18 minutos redondeados. Entre los tres
trabajos con VRS en Windows, los cinco de referencia y los dos de Mac
se midieron 122 minutos redondeados de cómputo público estándar, con
0 USD estimados sin almacenamiento. No se subieron paquetes. Sigue
pendiente verificar el respaldo descargable antes de retirar egui.
