# Relevo de VRS · 7.6G en curso

El trabajo se retomó el 31 de diciembre de 2026 en Omarchy. Para continuar, usar el repositorio público `titoluyo/vrs`, rama
`main`. El respaldo privado y su historial se quedan separados. Leer
[AGENTS.md](AGENTS.md), [PLAN.md](PLAN.md), [FASE76.md](FASE76.md#matriz-de-validación),
[PARIDAD.md](PARIDAD.md), las [ADR](docs/adr/) y la
[matriz de resultados](parity/phase76g/README.md) antes de modificar nada.

**Estado del producto.** El objetivo es reproducir la apariencia y la
interacción de VS Code con lógica y servicios en Rust y Qt 6 Widgets
mediante CXX. Las entregas E y F y los avances de G están en main.
egui sigue siendo la interfaz predeterminada y la vía de recuperación.
G está abierta. No retirar egui en H hasta validar los cinco destinos.

**Precaución con egui en X11 y Wayland.** [Ctrl+Mayús+X puede cortar la selección](parity/phase76g/release-order/README.md)
si se suelta Mayús antes que X y se procesan todos los eventos juntos.
Usar la paleta para abrir Extensiones. En Qt se verificó que la selección
y el portapapeles permanecen intactos en los seis intentos de cada perfil anidado o virtual.

## Comprobaciones de enero de 2027

- En [Sway anidado](parity/phase76g/save-trial/memory/growth/README.md#linux-x64-con-sway-anidado)
  abrir la segunda pestaña de 10 MiB incrementó la mediana de RSS por
  proceso en 14,24 MiB en Qt y 19,36 MiB en egui. Al abrir un archivo
  vacío el incremento fue mayor en Qt. Se conservaron las 480 lecturas.

- La [restauración independiente de egui](packaging/recovery/RESTAURAR.md)
  pasó en Xvfb con el índice de `4c826fd`. La [prueba sin SDK](parity/phase76g/debian13/groups/README.md#respaldo-anterior-sin-qt)
  también pasó en Xvfb y Weston con el respaldo de `9dcced9` sin su Qt.
  Se probó la restauración con paquetes de ambos Mac y Windows 11 ARM64.
  Aún falta la descarga del respaldo final.
- [P03, P04 y P05](parity/phase76g/switch/README.md#dos-arquitecturas-de-macos-15)
  pasaron en `cb67633` en ambos Mac con 23 pasos por editor. En
  [Windows 11 ARM64 con x64 emulado](parity/phase76g/switch/README.md#resultado-con-ambos-editores-en-windows-11)
  pasaron los cinco controles de entrada y 31 pasos por editor en
  `612bb51`. La referencia de Windows explica la espera agotada al usar
  la expectativa de Linux. Escape con Ctrl mantenido deja activo b.txt.
  Para conservar a.txt, volver a la primera fila con ↑ y soltar Ctrl.
  Las comparaciones no acreditan un escritorio físico de Windows.

- [Windows 11 ARM64 con x64 emulado](parity/phase76g/groups/README.md#resultados-de-los-paquetes-recuperados)
  pasó los cinco recorridos y P05 en ambos editores en `6bb1b06`.
  Apple Silicon completó los mismos controles en `d4c2c11` e Intel en
  `006f63c`. La repetición de Intel ya comprueba el indicador de cambios
  antes de cerrar el primer grupo. Los tres registros están cotejados
  con las anotaciones públicas y los índices de sus paquetes.
- Las doce ejecuciones de P05 y memoria de enero, desde `d374eed` hasta
  `006f63c`, sumaron 238 minutos redondeados según `scripts/ci_usage.py`,
  incluidos fallos y cancelaciones. Se estiman 0 USD de cómputo público
  estándar, sin almacenamiento. No se modificaron presupuestos.
  Consultar las [limitaciones de las sondas en Mac](parity/phase76g/save-trial/memory/README.md#límites-del-control-de-macos)
  y los [controles de ratón](parity/phase76g/sessions/README.md#comprobación-de-la-fila-antes-de-seleccionar)
  antes de repetir un trabajo.

- Las cinco ejecuciones de [RSS con dos pestañas](parity/phase76g/save-trial/memory/growth/README.md)
  sumaron 81 minutos redondeados, 0 USD estimados de cómputo estándar
  público sin almacenamiento. Solo Apple Silicon entregó una serie
  completa verificable en macOS. En Intel falta comprobar el ajuste
  del marco después de un fallo de System Events en `0ff7181`.

- `a7524bb` conserva el tamaño de un mosaico de 375 puntos al dividir y
  buscar. Pasó la [matriz con paquetes](https://github.com/titoluyo/vrs/actions/runs/53265025129)
  con diez trabajos y 44 minutos redondeados. Se repitió la entrada del
  sistema en Windows Server y en las dos arquitecturas de macOS.
- `7e3c3ec` conserva el foco y las [identidades consultadas por Orca](parity/phase76g/tab-reader/GRUPOS.md#identidad-durante-una-ráfaga).
  Pasó la [matriz sin paquetes](https://github.com/titoluyo/vrs/actions/runs/53266411207)
  con diez trabajos y 29 minutos redondeados. Las dos matrices usaron
  runners estándar del repositorio público, con 0 USD de cómputo según
  `scripts/ci_usage.py`. El cálculo excluye almacenamiento.
- `0a45673` detiene las acciones del ratón al perder el foco durante el
  recorrido de entrada. Pasaron los cinco gestos en Xvfb. Consultar las
  [sesiones automatizadas](parity/phase76g/sessions/README.md) para
  distinguir la ejecución en Windows 11 de la de Windows Server.
- En `7e3c3ec` pasaron los cinco casos en [Windows 11 ARM64 con MSVC x64 emulado](parity/phase76g/sessions/README.md#resultado-de-windows-11).
  Se verificaron los avisos del trabajo. La descarga del registro completo
  devolvió Forbidden. No hace falta repetir el ensayo solo para obtenerlo.
- `f0f07bc` mejora el [contorno de la barra de actividad](parity/phase76g/activity/outline/README.md).
  Pasaron navegación y ventana con MinGW y Wine. Persisten los avisos
  de winemenubuilder y winebth. Agrupar la comprobación nativa con la
  próxima entrega importante. En `70644a4` pasaron 269 pruebas Rust del
  workspace, una del laboratorio y 554 de Python, además de formato,
  Clippy, arquitectura y actionlint.
- En `1d14e1b` se [repitió el avance por páginas](parity/phase76g/steady/after-groups/README.md)
  con 72 procesos entre Xvfb y Weston. El pico de 81,693 ms en el p95
  de Weston no se reprodujo. Vigilar la escritura en líneas de 64 KiB.
- El [piloto con los tres editores](parity/phase76g/compare-groups/README.md)
  detectó una pausa de 340,36 ms en Qt en Xvfb que queda fuera del p95.
  La [repetición con Qt](parity/phase76g/compare-groups/pauses/README.md)
  no reprodujo el pico. Conservar la traza externa si reaparece.
- El [ensayo de recuperación sin SDK](parity/phase76g/debian13/groups/README.md)
  de `4c826fd` pasó con egui actual y con el de `9dcced9`. Se conservan
  los pares internos en `target/g76/current-recovery/one` y
  `target/g76/split-source/packages`. No se han publicado binarios.
- La [matriz de Xvfb con los ejecutables de P04](parity/phase76g/compare-groups/MATRIZ.md)
  completó 216 arranques. Qt registró 43 de 1440 teclas por encima de
  100 ms. Hubo siete intentos incompletos de Code con el perfil reutilizado.
  Sway anidado completó otros 216 arranques. Se descartaron cinco parejas
  de Code. Revisar los dos casos en que Qt tardó más que egui y los
  máximos de tecla en líneas de 64 KiB antes de extrapolar a Hyprland.
- La [serie nativa de Qt](parity/phase76g/steady/native/README.md)
  tiene resultados para los cinco destinos y Windows Server. Se conservan
  las muestras locales y los resúmenes de Actions con sus huellas. El
  almacenamiento de Actions devolvió 403 al descargar los ZIP. Si llegan
  los archivos, cotejarlos con `parity/steady_receipt.py`. La comparación de
  tecla a repintado con los otros dos editores sigue pendiente en los
  destinos nativos.
- En [Linux](parity/phase76g/save-trial/LINEAS.md) pasaron las doce series
  de guardado con tema base. Para repetir 10 MiB con líneas cortas usar
  `--confirm`. Antes falló el primer cambio de Code incluso al reintentar.
  Las [muestras de Windows](parity/phase76g/save-trial/NATIVOS.md) se
  verifican con `parity/save_receipt.py`. En el cliente ARM64, dos tiempos
  sin resolución se conservan como tales. La comparación de guardado no
  sustituye la de repintado ni permite aún retirar egui.
- Se verificaron los [ZIP de VS Code](parity/README.md#resultado-de-las-referencias-11511)
  en `ffb713f`. Las cuatro ejecuciones de CI de esta etapa sumaron 80
  minutos redondeados según `scripts/ci_usage.py` (40 de la primera matriz,
  19 de Windows 11, 1 de referencias y 20 de la repetición de macOS).
  El cómputo en runners estándar públicos es gratuito. El cálculo no
  incluye almacenamiento. No se cambiaron los presupuestos.

- Los [pilotos de guardado de Mac](parity/phase76g/save-trial/NATIVOS.md)
  pasaron en Intel y Apple Silicon en `7126c88`. Qt llegó antes al primer
  guardado, con un pico de RSS superior al de egui en ambos perfiles.
  El [control rotado sin editar](parity/phase76g/save-trial/memory/README.md)
  confirmó 20,43 MiB más en Apple Silicon y 12,09 MiB más en Intel a igual marco.
  El [control con dos pestañas](parity/phase76g/save-trial/memory/growth/README.md)
  ya detecta la diferencia con la primera vacía en Apple Silicon.
  Se descartó [diferir Acceso rápido](parity/phase76g/save-trial/memory/growth/picker/README.md) en X11.
  Sigue abierta la investigación. Las pruebas nuevas de
  los 46 pasos en Linux y la incidencia de egui están en
  [la secuencia de paridad](parity/README.md#secuencia-p01p06).

- [P03 por teclado](parity/phase76g/switch/README.md) completó tres rondas
  por editor en Xvfb y Sway anidado. La opción manual `groups` ahora
  combina P03, P04 y P05. Usar `parity/group_receipt.py` con `--switch`
  para exigir los tres recorridos en un trabajo nuevo.
- [P04 por teclado](parity/phase76g/quick/README.md) verificó consultas y edición
  tras cancelar, abrir y confirmar en la paleta en los dos perfiles Linux.
  Windows 11 ARM64 pasó P04 y P05 en ambos editores con `ae394c2`.
  Apple Silicon pasó ambos casos en `57960cf`. Intel falló en el triple clic
  y completó los dos casos en `16e8469` al comprobar la selección de línea.
  Los cuatro trabajos usaron 71 minutos redondeados de cómputo público
  estándar. Sigue pendiente Windows 11 x64 sin emulación. Estas pruebas
  son anteriores a la restauración independiente de `8880418`.
- [P05 por teclado](parity/phase76g/groups/README.md) verificó siete posiciones
  del cursor, cambios y guardado con ambos editores y VS Code en Xvfb y Sway anidado.

## Últimos cambios y fallos reproducidos

- `ee03a32` conserva la selección de Problemas al recibir de nuevo los
  mismos diagnósticos. La [evidencia de lenguaje](parity/phase76g/late-input/DIAGNOSTICOS.md)
  y los ensayos previos de líneas Unicode están vinculados en FASE76.md.
- `0d62be2` corrige la pérdida de foco al alternar menú y botón compacto.
  Ocultar antes de enfocar emitía una señal intermedia. En X11 a 820 puntos
  el buscador pasó de x=280 a 219. [Medidas y captura](parity/phase76g/header/README.md#foco-al-redimensionar).
- `935317c` evita que dos grupos con Buscar en archivos pidan 668 puntos
  en una pantalla de 640. Weston cerraba la conexión con riesgo para cambios
  sin guardar. [Reproducción y ajustes de las pruebas](parity/phase76g/ESCALA.md#dos-grupos-a-640-puntos).
  Con tres grupos aún se pedían 729 puntos y con quince, 2421.
- El commit que introduce este archivo contiene el paso siguiente.
  [GroupScroll](qt/group_scroll.h) limita el desplazamiento al centro y
  reserva ancho para un grupo y muestra dos cuando caben. [Shell](qt/shell.cpp) muestra el grupo
  enfocado. La primera versión desplazaba al grupo anterior porque Qt aún
  estaba actualizando la barra. La conexión en cola consulta el grupo
  vigente mediante QPointer y comprueba su padre al procesar el evento.
  No mantener referencias a vistas cerradas ni mover el cursor como
  sustituto del desplazamiento del grupo.

[La prueba manyGroups](qt/navigation_test.cpp) solicita 640 × 400, divide
hasta 15 grupos, comprueba el tamaño de la ventana y ambos extremos visibles
del editor enfocado, vuelve al primero en la fila 50, cambia al segundo y
cierra hasta dejar uno. La prueba narrowSplit busca en el proyecto y
guarda «東京abc» desde el grupo opuesto. Un compositor puede imponer otro
tamaño. La prueba aislada de arrastre a 1280 usa WA_DontShowOnScreen.

- `fe659b9` permite recortar los rótulos laterales. En Windows impedían
  reducir la ventana a 640 puntos. [Causa y prueba](parity/phase76g/columns/README.md#dos-grupos-y-búsqueda-a-640-en-windows).
- `eae247b` adapta los ensayos de lector a [Orca 51](parity/phase76g/orca/README.md#orca-51).
- `7057f47` corrige el orden de lectura de los grupos y deja de declarar a
  la vista los que quedan recortados. [Ensayo con 15 grupos](parity/phase76g/tab-reader/GRUPOS.md#quince-grupos-abiertos-a-la-vez).
- `98c0ae8` hace que la prueba de grupos espere el tamaño que asigna Hyprland.
- El método de entrada sigue activo al cambiar de pestaña en Wayland. Antes la
  primera tecla se guardaba sin componer. [Causa y prueba](parity/phase76g/ime-tabs/README.md).

- Ctrl+Tab no llegaba al editor en macOS. Lo encontró el
  [recorrido con entrada del sistema](parity/phase76g/sessions/README.md), que se
  ejecuta con `retry_package` o `packages=true` en Actions. Con él se validan
  Windows y macOS según la [ADR 0002](docs/adr/0002-acreditacion-automatizada.md).

Los [resultados en Omarchy](parity/phase76g/omarchy/README.md) separan lo
ejecutado en la sesión física de lo simulado y enumeran lo que falta.

## Repetir en una copia limpia

Para Omarchy, sigue la [guía de validación física](OMARCHY.md). Incluye
prerrequisitos, comandos, resultados que entregar y el [prompt actualizado](OMARCHY.md#8-prompt-para-la-siguiente-llm).

Usar Rust estable con Clippy, rustfmt, rust-analyzer y rust-src, Python
3.12 y Qt dinámico según [qt/README.md](qt/README.md#construcción-nativa).
Ejecutar también los controles de AGENTS.md, incluidos los de Rust con
todas las características y pruebas ignoradas.

```sh
git status -sb
git rev-parse HEAD
git ls-remote origin refs/heads/main
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --config Release --parallel 2
ctest --test-dir target/qt -C Release --output-on-failure
```

En Omarchy con Wayland, dentro de la sesión gráfica, desde la raíz

```sh
QT_SCALE_FACTOR=2 target/qt/navigation-test -platform wayland
python3 scripts/arch_session.py --linux wayland
```

Seguir la [guía de Arch](packaging/arch/README.md) para las dependencias
y el informe de recuperación. Para probar en una sesión X11 real usar
`-platform xcb` y `--linux xcb`. Conservar el informe y anotar revisión,
resolución, escala y compositor. Evitar capturas con datos personales.
El workspace de esta entrega tenía menos de 0,5 GiB libres. Comprobar
`df -h .` antes de recompilar. Los archivos de target son locales y los
registros bajo target/g76/overflow no estarán en otro clon.

## Siguiente paso al reanudar

0. Completar en Omarchy lo que requiere a una persona, según la
   [lista de pendientes](parity/phase76g/omarchy/README.md#pendiente-en-este-equipo).
   Confirmar el ajuste a 375 puntos en el medio mosaico de Hyprland.
1. Probar el desplazamiento manual y por teclado con varios grupos en
   Omarchy. En un proyecto temporal abrir un archivo largo, dividir con
   Ctrl+\\, abrir Buscar en archivos y repetir las divisiones hasta ver
   la barra horizontal. Cambiar de grupo con Ctrl+1 y Ctrl+2, estrechar
   y ampliar la ventana, cerrar un grupo, guardar y volver a abrir.
   Comprobar foco, visibilidad, posición de lectura y bytes. Repetir con
   Orca y una transición entre monitores con escalas distintas. Comprobar
   también el árbol accesible cuando una vista queda fuera de pantalla.
2. Para la siguiente comprobación nativa, agrupar las entregas locales
   posteriores a `7e3c3ec`. Revisar antes el presupuesto y el SHA.
   No cambiar facturación. Las entregas locales usan `[skip ci]` según
   [FASE76.md](FASE76.md#integración-continua). Verificar siempre autor y
   confirmador noreply, hacer commit y push por etapa y cotejar el SHA de main.
3. Completar la matriz de G. Los 46 pasos de Linux no certifican paridad
   visual de P01–P06. Siguen pendientes las sesiones físicas de Linux X11 y
   Wayland. Para Windows 11 consultar los [resultados del recorrido](parity/phase76g/sessions/README.md). Registrar por destino
   referencias, foco, IME, accesibilidad con lector, rendimiento frente a
   egui y VS Code, instalación limpia sin SDK y recuperación con el paquete
   anterior. Separar compilación cruzada, ejecución nativa y sesión física.
   Solo después aplicar los [criterios de H](FASE76.md#paso-a-la-fase-8),
   actualizar grafo y CI, y comprobar que el producto solo distribuya Qt.

## Matrices anteriores

- [`b81a7f7`](https://github.com/titoluyo/vrs/actions/runs/53047455514)
  probó paquetes y entrada del sistema en Windows Server y ambos macOS.
  Diez trabajos correctos y 43 minutos redondeados.
- [`3e61822`](https://github.com/titoluyo/vrs/actions/runs/53038620848)
  incluyó el orden de lectura de los grupos. La activación del método de
  entrada se probó aparte en Wayland. Diez trabajos y 29 minutos.
- [`a3521a9`](https://github.com/titoluyo/vrs/actions/runs/52989653701)
  es la referencia anterior al paso de grupos. Diez trabajos y 29 minutos.

## Evidencia del paso de grupos

Base `935317c`, Linux x64, Qt 6.8.2 Release. El SHA-256 del ejecutable
medido es `4e97a1626b565a61c5d20fd72503d02f7ef047e59f7d3e67e86d8491e53e300f`.

- Pasaron 269 pruebas Rust del workspace incluidas las de rust-analyzer,
  una de laboratorio y 524 de Python. Pasaron formato, Clippy, arquitectura
  y actionlint.
- Pasaron 19 de 19 CTest con Qt 6.8.2 y de nuevo con el runtime 6.10.3.
  Navegación pasó en Xvfb y Weston anidado con QT_SCALE_FACTOR 1, 1.25 y 2.
  El ensayo de 15 grupos comprueba la navegación y el tamaño en Qt.
- El ensayo independiente de Orca y AT-SPI en Xvfb y Weston anidado
  (`VRS_FILES=group` con [orca.sh](parity/orca.sh)) verificó los cambios
  de foco 0 → 4 → 0 → 5 → 0 → 6 → 0. Este ensayo abre y cierra grupos
  sucesivamente. La lectura de 15 grupos simultáneos se probó después.
- MinGW compiló la prueba de navegación y pasó bajo Wine con FreeType.
  Hubo avisos de winemenubuilder y winebth. Falta ejecución nativa en
  Windows 11 con MSVC y en ambos macOS para esta revisión.
- Los 46 pasos en Xvfb y los 46 en Sway anidado pasaron los controles de
  estado contra las tres referencias de cada perfil. Las 92 capturas y las
  12 trazas coincidieron con `935317c`. Reproducción en la [guía X11](parity/README.md)
  y la [guía Sway](parity/phase76g/sway/README.md). Este resultado compara
  versiones de VRS y no certifica igualdad visual con VS Code.
