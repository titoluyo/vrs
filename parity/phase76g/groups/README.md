# P05 con comprobación del cursor por teclado

En Linux x64 con Xvfb privado a 96 ppp, [Qt](qt.json) y [egui](egui.json)
coincidieron con los siete estados de la [referencia Linux](../../linux/ref1/P05/trace.json)
en el indicador de cambios y el SHA-256 de a.txt. Las posiciones esperadas
se leyeron en la barra de estado de las capturas de esa referencia.

| Paso | Línea | Columna | Cambios sin guardar |
|---|---:|---:|---|
| A | 1 | 1 | No |
| split | 1 | 1 | No |
| jump | 150 | 1 | No |
| edited | 1 | 2 | Sí |
| undo | 1 | 1 | No |
| closed | 1 | 2 | Sí |
| save | 1 | 2 | No |

Se abre a.txt directamente y se aplica la secuencia de grupos de
[scenarios.py](../../scenarios.py). En cada parada se comprueba el foco
del proceso, se copia el carácter de la izquierda cuando lo hay (z o y),
el primer dígito a la derecha y después los tres dígitos. Cada selección
se contrae hacia su origen antes de continuar. Así una copia omitida
dejaría un valor diferente en el portapapeles. Se comprueban todos los
archivos tras cada operación y de nuevo al salir. Al deshacer en el
segundo grupo la posición activa vuelve a la primera línea.

Estas sondas alteran la selección y el portapapeles. Complementan el
recorrido gráfico original de 46 pasos. La última sección mide el desplazamiento visual
de la vista inactiva en Linux.
Usar los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11)
con dbus-run-session, xclip y rutas de salida nuevas.

```sh
python3 parity/group_trial.py target/qt/vrs-qt target/grupos-qt.json
python3 parity/group_trial.py target/release/vrs-desktop target/grupos-egui.json
```

## Ensayo de paquetes en CI

Tras verificar los dos pares y el recorrido de entrada y recuperación,
la opción manual `groups` ejecuta P05, [P04](../quick/README.md) y [P03](../switch/README.md) con
ambos editores, usando la misma compilación y proyectos independientes.
Si uno falla, se intenta el otro y el trabajo queda fallido. Cada éxito
produce una anotación `VRS groups` con las posiciones, filtros, huellas y el
índice del par. Windows usa una copia de egui con OpenGL por software.
En Windows 11 los binarios x64 se ejecutan en ARM64 con escritorio
aislado. En Mac se utiliza ⌘ para dividir y cambiar de grupo, y Control
para saltar a una línea. Cada comando inicia un trabajo de distribución
en un único destino. Reservarlos para hitos de validación.

```sh
gh workflow run windows11.yml --ref main -f groups=true
gh workflow run ci.yml --ref main -f retry_package=macos-15 -f groups=true
gh workflow run ci.yml --ref main -f retry_package=macos-15-intel -f groups=true
```

Para verificar un trabajo nuevo se exigen los tres recorridos con

```sh
python3 -S parity/group_receipt.py "$JOB_ID" target/p03-p05.json --switch
```

El lector admite los informes históricos de P05 sin esa opción.
Para exigir P04 y P05 en los trabajos anteriores a P03 usar `--quick`.
Si un editor incluye P03, se exigen los tres recorridos en los dos. Si
alguna anotación incluye P04, se comprueban los dos editores incluso
sin `--quick`. El trabajo rechaza anotaciones de más de 4096 bytes.
Los resultados nativos de esta sección corresponden solo a P05.

## Referencia directa y Wayland anidado

El 2 de enero de 2027 se ejecutó el mismo control con VS Code 1.151.1,
tras comprobar su revisión y el inventario de extensiones incorporadas.
En los seis procesos los siete estados coincidieron, incluida la posición
tras deshacer. Las tres huellas de ejecutables se conservan entre sesiones.

| Aplicación | Xvfb | Sway anidado con XWayland desactivado |
|---|---|---|
| VS Code | [X11](code.json) | [Wayland](wayland/code.json) |
| Qt | [xcb](qt.json) | [Wayland](wayland/qt.json) |
| egui | [X11](egui.json) | [Wayland](wayland/egui.json) |

Se usó renderizado por software. La prueba de Wayland comprueba que
el compositor tenga una sola superficie de aplicación xdg_shell y
lee el portapapeles con wl-paste. Sigue pendiente la sesión física.
Usar un binario de referencia verificado en `CODE` con los requisitos
de [captura en Linux](../../README.md). Aquí se añadió `--container`
solo a la referencia dentro del contenedor desechable aislado. Omitir
esa opción al ejecutar en el equipo habitual.

```sh
python3 parity/group_trial.py "$CODE" target/grupos-code.json --code
python3 parity/group_trial.py "$CODE" target/grupos-code-wayland.json --code --wayland
python3 parity/group_trial.py target/qt/vrs-qt target/grupos-qt-wayland.json --wayland
python3 parity/group_trial.py target/release/vrs-desktop target/grupos-egui-wayland.json --wayland
```

Para recuperar las anotaciones públicas, indicar el identificador del
trabajo de empaquetado. Si el archivo existe, se coteja sin modificarlo.

```sh
python3 -S parity/group_receipt.py "$JOB_ID" target/p05.json
```

El [verificador](../../group_receipt.py) exige que pasen los cinco
recorridos, que se verifique el mismo índice de paquetes y que los dos
ejecutables correspondan al escritorio y arquitectura del trabajo.
Compara los siete estados lógicos con Code en Linux. No demuestra
paridad visual ni sustituye una referencia de cada sistema.

## Alternancia entre las dos vistas

Para repetir esta variante, añadir `--views` a los comandos de Linux
y usar salidas nuevas. Los [seis resultados](views/) corresponden a
VS Code, Qt y egui en Xvfb y Sway anidado. Los valores de los siete
pasos y los hashes coincidieron con el control sin alternancia.

| Momento | Grupo de partida | Tras cambiar | Al volver |
|---|---|---|---|
| Salto a 150 | 2 | Grupo 1, línea 1, columna 1 | Grupo 2, línea 150, columna 1 |
| Escribir z | 1 | Grupo 2, línea 150, columna 1 | Grupo 1, línea 1, columna 2 |

Se comprueba el indicador de cambios de la ventana tras cada cambio de
grupo y se leen las posiciones por selección y copia. Se vuelve al grupo
de partida sin repetir el salto. Así se distingue una posición de edición
compartida por error de dos posiciones independientes. El resultado se
limita al cursor y al documento.

## Resultados de los paquetes recuperados

Estos trabajos sin el control opcional `--views` comprobaron los
siete estados de P05, los dos pares de paquetes y los cinco recorridos de
entrada y recuperación. Los minutos redondeados incluyen el trabajo de
planificación cuando procede. El cómputo estándar público se estima en
0 USD, sin incluir almacenamiento.

| Destino | Revisión | Trabajo | Registro verificado | Minutos |
|---|---|---|---|---:|
| Windows 11 ARM64 con x64 emulado | `6bb1b06` | [165013377658](https://github.com/titoluyo/vrs/actions/runs/53284118272) | [Qt y egui](native/windows-11-arm.json) | 17 |
| macOS Apple Silicon | `d4c2c11` | [165036477667](https://github.com/titoluyo/vrs/actions/runs/53291355123) | [Qt y egui](native/macos-15.json) | 12 |
| macOS Intel | `006f63c` | [165040413277](https://github.com/titoluyo/vrs/actions/runs/53292619320) | [Qt y egui](native/macos-15-intel.json) | 19 |

## Posición visible en las capturas sin sondas

En las capturas de 1280 × 800 de Xvfb y Sway anidado se comparó el
texto de la segunda vista entre `jump` y `edited`. Los [resultados RGB](scroll.json)
fueron iguales entre ambos escritorios para cada editor. La primera línea
visible se leyó manualmente. El programa identifica 28 bandas de texto
con un paso de 19 píxeles y calcula la altura de la línea 150 a partir
de esa lectura. Las coordenadas de la tabla empiezan en cero e incluyen
ambos extremos.

| Editor | Primera línea | Píxeles verticales con tinta en la línea 150 | Cambio al editar en el otro grupo |
|---|---:|---:|---|
| VS Code | 132 | 433–442 | Solo el resaltado de 150 |
| Qt | 132 | 433–442 | Ninguno en la franja |
| egui | 133 | 415–423 | Ninguno en la franja |

Se midieron 74 columnas de píxeles desde x=738 en Code y Qt y x=902 en
egui entre y=90 e y=616. Las bandas se detectan en `edited` por luminancia
de al menos 140 sobre 255. El control exige igualdad RGB salvo el
resaltado de Code en x=738–760, y=429–447. Las seis referencias de
Code coinciden. Los valores de Qt están tomados de las capturas locales
de la [secuencia](../../README.md#secuencia-p01p06) y se conservan sus
huellas. Coincidir en altura no acredita tipografía ni paridad del panel.

Para repetir después del recorrido de 46 pasos, indicar la carpeta del
editor y el escritorio correspondientes. El programa rechaza cualquier
cambio de las huellas calibradas, incluida una variación en ambas imágenes.

```sh
python3 parity/group_scroll.py code parity/linux/ref1/P05
python3 parity/group_scroll.py qt "$QT_RUN/P05"
python3 parity/group_scroll.py egui parity/phase76g/sway/egui/P05
```

## Esperas al cambiar de grupo

En [Intel](https://github.com/titoluyo/vrs/actions/runs/53290025791)
con `0ed073a` pasaron los cinco recorridos y Qt emitió su registro P05.
En egui venció una espera sin precisar el paso. El trabajo falló y se
contabilizaron 22 minutos redondeados, 0 USD estimados de cómputo público.
La siguiente revisión registra la operación y el número de pasos completos
cuando caduca una espera. También requiere que aparezca el indicador
de cambios tras escribir y antes de cerrar el primer grupo. No se reenvía
la tecla ni se reintenta el guardado. La causa del primer fallo no está
confirmada.

La repetición de Intel terminó con los 14 estados esperados. No se
reprodujo la espera agotada. Los tres trabajos verifican la entrada
del sistema y la recuperación en los paquetes de cada revisión. En
los tres se usó la referencia de Linux solo para las posiciones y
cambios lógicos. Falta capturar y contrastar la referencia nativa de
cada Mac y del cliente Windows.

```sh
python3 -S parity/group_receipt.py 165013377658 parity/phase76g/groups/native/windows-11-arm.json
python3 -S parity/group_receipt.py 165036477667 parity/phase76g/groups/native/macos-15.json
python3 -S parity/group_receipt.py 165040413277 parity/phase76g/groups/native/macos-15-intel.json
```
