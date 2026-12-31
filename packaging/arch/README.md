# Compilar y empaquetar VRS Qt en Omarchy o Arch Linux

Para validar la fase 7.6G en un equipo físico, empieza por la [guía de Omarchy](../../OMARCHY.md).

El paquete de prueba `vrs-qt-preview` para Linux x86_64 instala
`/usr/bin/vrs-qt` y un acceso al menú de aplicaciones. Conserva las
asociaciones de archivos del escritorio. Usa Qt 6 del sistema mediante
enlace dinámico. El editor de recuperación egui se mantiene en el
repositorio y se compila por separado.

## Preparar el equipo

Usa una terminal del escritorio y una instalación actualizada de Arch.
Necesitas Rust estable con Cargo, Python 3.11 o posterior y Qt Widgets.
En una instalación con Rust de los repositorios o con rustup de Arch,
comprueba el proveedor de Cargo con `pacman -T cargo`.

```bash
sudo pacman -S --needed base-devel git cmake ninja python zstd qt6-base qt6-wayland
cargo --version
rustc --version
```

Si falta Rust, puedes instalarlo con `sudo pacman -S --needed rust`.
Si ya tienes rustup, usa `rustup toolchain install stable` y
`export RUSTUP_TOOLCHAIN=stable` en la terminal actual. Elige un solo
proveedor de Rust. Si instalaste rustup fuera de pacman, makepkg podría
no reconocer la dependencia `cargo`. En ese caso puedes usar la
[compilación directa con CMake](../../qt/README.md#construcción-nativa).

## Probar Qt y la recuperación en un solo comando

Desde la raíz de una copia de confianza, con las dependencias anteriores,
Git, bsdtar y un controlador OpenGL, abre una terminal del escritorio.
Para probar la versión local de `HEAD`, sin sudo, ejecuta

```bash
python3 scripts/arch_session.py
```

El [lanzador](../../scripts/arch_session.py) crea el paquete Qt y compila
egui en un directorio temporal con las mismas fuentes de Git. Comprueba
el commit y la suma del archivo que usó makepkg. Los cambios locales sin
commit en Rust y Qt quedan fuera del ensayo. Conserva el paquete,
`vrs-desktop`, las fuentes y `session.json` en la carpeta nueva dentro de
`target/arch`. No instala el paquete ni sube archivos.

Si la terminal tiene `WAYLAND_DISPLAY`, elige Wayland. En caso contrario
usa X11. Puedes especificar `--linux wayland` o `--linux xcb`. En Hyprland,
xcb suele pasar por XWayland. Registra el escritorio utilizado. En equipos
con poca memoria puedes emplear `CARGO_BUILD_JOBS=2 CMAKE_BUILD_PARALLEL_LEVEL=2 python3 scripts/arch_session.py`.

Tras el diagnóstico se abren seis ventanas sucesivas. Coloca el editor y
la terminal lado a lado. Haz clic en el texto de cada ventana, sigue la
secuencia que aparece en la terminal y cierra la ventana con el atajo
indicado. Las letras `x` y `r` se escriben en minúscula. Cada recorrido
usa un documento desechable. Consulta [qué se comprueba](../../parity/phase76g/paired-keys/README.md).

- Para compartir los resultados basta con el `report.json` cuya ruta aparece
  al final. Indica si usaste Hyprland físico, una sesión anidada o una
  conexión remota y si el escritorio interceptó algún atajo.
- Si falla un paso, conserva el error y el número de ventana. Para repetir
  sin recompilar, copia el comando con `--repeat` que se imprimió antes de
  abrir las ventanas. Conserva la carpeta de compilación completa. Cada
  intento usa una nueva subcarpeta y deja intactas las anteriores. Usa
  solo compilaciones locales de confianza. Las sumas detectan cambios
  accidentales y no acreditan el origen de un paquete descargado.

Para comprobar también los atajos de pestañas y la selección con el ratón,
añade `--full-input` al primer comando o al comando de repetición. El
[recorrido ampliado](../../parity/phase76g/guided/README.md#recorrido-ampliado)
abre trece ventanas sucesivas. Puedes aprovechar la misma compilación
para repetirlo desde otra sesión, eligiendo el protocolo correspondiente.

El [ensayo de portapapeles](../../parity/phase76g/guided/PORTAPAPELES.md)
añade tres ventanas con `--clipboard`. **Reemplaza el portapapeles**.
Guarda antes su contenido y copia texto de prueba. Puedes añadir la opción
al comando con `--repeat` para usar el mismo paquete.

Para [probar un conflicto con egui](../../parity/phase76g/guided/CONFLICTO.md),
añade `--conflict`. Puedes combinarlo con `--full-input`. En la sección de
recuperación deja Qt abierto y vuelve a la terminal después de escribir
la x. El lanzador espera dos respuestas y abre dos ventanas adicionales
de egui, de una en una. Confirma solo si observaste lo indicado.

Si ya tienes un método de entrada para componer 日, puedes añadir
`--ime` para [cancelar y confirmar una composición](../../parity/phase76g/guided/IME.md).
Son tres ventanas adicionales. Confirma en la terminal si viste el texto
provisional y la posición de la vista al cancelar.

Guarda la ruta del paquete que muestra `--repeat` y el identificador del
commit. Si conservas otra compilación, puedes [probar egui de la versión
anterior](#volver-a-una-versión-anterior-de-egui) sin recompilar.

## Crear el paquete

En una copia local del repositorio público, desde la raíz y sin sudo,
actualiza la rama main si quieres probar su última revisión.

```bash
git switch main
git pull --ff-only origin main
pkg=$(bash packaging/arch/build.sh) && pacman -Qip "$pkg"
```

El script compila el código del commit HEAD. Los cambios locales sin
commit quedan fuera del archivo fuente. Makepkg verifica su SHA-256,
descarga las dependencias de Cargo fijadas en Cargo.lock y compila Rust
y Qt en modo release. Ejecuta CTest sin pantalla, comprueba la instalación
en una carpeta temporal e incluye el inventario de avisos de Rust.
El empaquetador usa la fecha del commit y sustituye los prefijos de las
rutas del árbol de compilación, Cargo y Rust en los diagnósticos del
ejecutable. Conserva las opciones de compilación de makepkg.
La compilación local no inicia trabajos de GitHub Actions.

La salida normal del script es la ruta absoluta del archivo
`.pkg.tar.zst` en una carpeta nueva de `target/arch/`. El resto de mensajes
va a la salida de error. Conserva el archivo y su suma `.sha256` si quieres
reinstalar esta revisión. Para reducir el uso de memoria usa
`CARGO_BUILD_JOBS=2 CMAKE_BUILD_PARALLEL_LEVEL=2 bash packaging/arch/build.sh`.

Para comprobar los atajos y la recuperación con un solo informe, salta a
[la prueba combinada](#comprobar-la-recuperación-en-hyprland). Para probar
solo Qt basta el siguiente recorrido.

## Probar los atajos sin instalar

Desde la raíz del repositorio, en el escritorio de Omarchy y con el
paquete recién creado en `$pkg`, ejecuta sin sudo el siguiente comando.
Se necesitan `zstd`, Python 3.11 o posterior y Qt 6 con Wayland.

```bash
ensayo=$(mktemp -d "$HOME/vrs-atajos.XXXXXX") &&
    python3 scripts/native_editing.py "$pkg" "$ensayo/prueba" --linux wayland
```

Usa solo un paquete local de confianza y conserva el archivo `.sha256`
junto a él. El lanzador valida la suma, inspecciona el archivo y extrae
únicamente `usr/bin/vrs-qt` para la prueba. Una ventana de diagnóstico se
cierra sola. Después se abren tres ventanas consecutivas con un documento
desechable. Lee las teclas en la terminal, haz clic en el área de texto
y sigue la secuencia hasta guardar y cerrar cada ventana. La letra
`x` se escribe en minúscula. Si la ventana cubre la terminal, coloca
las dos en mosaico o consulta [los tres pasos](../../parity/phase76g/host/README.md).

La última línea muestra la ruta de `report.json`. Para documentar el
resultado bastan ese archivo y la salida de `git rev-parse HEAD` de la
compilación. Anota si usaste Hyprland, otro compositor o una sesión
anidada. El lanzador no sube archivos. Si falla, conserva el mensaje y
el número de paso. Crea un directorio nuevo al repetir.

## Probar el ratón sin instalar

Desde la raíz con el paquete recién compilado en `$pkg`, ejecuta en Omarchy

```bash
ensayo=$(mktemp -d "$HOME/vrs-raton.XXXXXX") &&
    python3 scripts/native_editing.py "$pkg" "$ensayo/prueba" --linux wayland --mouse
```

Se abren cinco ventanas sucesivas. Sigue las instrucciones de la terminal.
En cada arrastre mantén pulsado el segundo clic, mueve el puntero hasta
la palabra indicada y suelta antes de escribir. Para probar X11 sustituye
`wayland` por `xcb` desde una sesión X11. El [recorrido](../../parity/phase76g/mouse-words/README.md#guardado-guiado)
crea un archivo desechable y un informe local sin consultar el portapapeles.

## Verificar el paquete

Para [probar la navegación entre pestañas](../../parity/phase76g/tab-mac/README.md)
con el mismo paquete, ejecuta la prueba opcional de dos ventanas.

```bash
ensayo=$(mktemp -d "$HOME/vrs-pestanas.XXXXXX") &&
    python3 scripts/native_editing.py "$pkg" "$ensayo/prueba" --linux wayland --tabs
```

En cada ventana se crean dos documentos vacíos. Antes de escribir la letra,
comprueba que está activa la pestaña `sesión 東京.txt`. Si sigues en un
archivo sin nombre, cierra sin escribir ni guardar. Una prueba correcta
deja `yx` al inicio del archivo y genera `report.json`.

Desde la misma terminal puedes verificar la suma antes de instalar.
Esto comprueba la integridad de la copia local. La suma generada junto
al paquete no acredita la procedencia de una descarga de terceros.

```bash
(cd "$(dirname "$pkg")" && sha256sum -c "$(basename "$pkg").sha256")
```

Opcionalmente, para comprobar que dos compilaciones de la misma revisión
producen los mismos archivos, deja intacto el primer paquete y ejecuta
estos comandos. Se necesita `zstd`.

```bash
otro=$(bash packaging/arch/build.sh) &&
  python3 scripts/compare_arch.py "$pkg" "$otro"
```

El [comparador](../../scripts/compare_arch.py) lee ambos archivos sin
instalar ni ejecutar su contenido. Comprueba el inventario, los permisos,
los identificadores de propietario y grupo, los tiempos y el SHA-256
de cada archivo. Acepta rutas de origen distintas en los campos
`builddir` y `startdir` de `.BUILDINFO` y verifica su tamaño y suma en
`.MTREE`. Muestra los metadatos que cambiaron en `metadata_changed` y las
sumas de los paquetes completos en `archives`. Compara únicamente
compilaciones locales de confianza. Conserva el paquete que corresponde
a la suma registrada al probarlo.

## Ensayar la instalación en una raíz temporal

Desde la raíz del repositorio, usa el paquete local de confianza creado
con `build.sh`. Si ya usaste `arch_session.py`, asigna a `pkg` la ruta del
paquete que apareció después de `--repeat`. Conserva su archivo `.sha256`
al lado. Este ensayo ejecuta el binario. Una suma correcta por sí sola
no garantiza la procedencia.

En Omarchy con Hyprland, ejecuta sin sudo y con fakeroot de base-devel

```bash
python3 scripts/arch_transaction.py "$pkg" --linux wayland
```

Para probar también una actualización y la vuelta atrás, asigna a
`anterior` la ruta de un paquete local de versión inferior y ejecuta

```bash
python3 scripts/arch_transaction.py "$pkg" --previous "$anterior" --linux wayland
```

Para X11 usa `--linux xcb`. El único acceso a la base del sistema es
la consulta de dependencias con `pacman -T`. La prueba usa una raíz y una
base temporales sin repositorios, simula allí las dependencias y comprueba
que pacman protege un archivo ajeno. Comprueba versión, integridad,
arranque de Qt y retirada. No instala VRS en el equipo. Comparte el JSON
de la salida si quieres registrar el resultado. La sesión guiada de
edición y recuperación produce un informe independiente.

## Probar sin instalar

Desde la misma terminal, tras comprobar que el paquete se creó correctamente,
prueba con un documento desechable en el escritorio Wayland.

```bash
prueba=$(mktemp -d "$HOME/vrs-prueba.XXXXXX")
bsdtar -xf "$pkg" -C "$prueba" usr
python3 scripts/smoke_install.py "$prueba/usr" --linux wayland --expected-arch x86_64
printf 'Hola, Omarchy 👩🏽‍💻\r\n  café 東京\r\n    fin\r\n' > "$prueba/ejemplo.txt"
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$prueba/ejemplo.txt"
```

La prueba automática abre una copia del editor en una ruta temporal
con caracteres Unicode y la cierra. Comprueba que el JSON indique
`"exit_code": 0`, `"qpa": "wayland"` y `"qt_arch": "x86_64"`. Guarda
el resultado junto con `git rev-parse HEAD` para identificar la revisión.

En la ventana con el ejemplo, la barra de estado debe mostrar `Spaces: 2`. Selecciona las tres líneas,
pulsa Tab y luego Mayús+Tab. Comprueba que recuperas la sangría inicial.
Pulsa `Spaces: 2`, elige `Indent Using Tabs` y cancela con Esc en la
segunda lista. Comprueba que sigue indicando `Spaces: 2`. Repite y pulsa
3 e Intro. Debe aparecer `Tab Size: 3` sin alterar el texto. Con
`Change Tab Display Size` cambia a 4 y comprueba que el modo sigue siendo
tabuladores. Prueba también editar, deshacer, guardar,
cerrar y volver a abrir el ejemplo. La detección se repite al abrirlo.
Si hay algún error, conserva el mensaje de la terminal y el resultado
de `pacman -Q qt6-base qt6-wayland hyprland`. Evita compartir datos personales.

### Seleccionar desde los números de línea

En el [ejemplo sin instalar](#probar-sin-instalar), pulsa el número 2.
Debe resaltarse la segunda fila. Pulsa Supr y comprueba que quedan la
primera y la tercera, sin una línea vacía entre ambas. Deshaz con Ctrl+Z.
Vuelve a pulsar el número 2 y usa Mayús+clic primero en el 3 y después
en el 1. Deben quedar seleccionadas las dos primeras. Arrastra desde el
número 3 hasta el texto de la primera fila. Deben resaltarse las tres.

Si usas Orca, comprueba qué anuncia al cambiar el sentido. Registra la
escala de Hyprland y la versión de Qt si el resaltado invade otra fila
o difiere de la [selección de referencia](../../parity/phase76g/mouse-words/numbers/README.md).
Haz el ensayo en un documento desechable.

### Comprobar espacios y tabuladores

Después de [crear el paquete](#crear-el-paquete), usa la variable `pkg` en
esa misma terminal de Omarchy. La prueba abre un archivo temporal.

```bash
prueba=$(mktemp -d) &&
  bsdtar -xf "$pkg" -C "$prueba" usr &&
  printf 'a b  c   d\r\n\tuno\tfin  \r\nabc\tx\tZ\r\ncafé é   🌍\r\n' >"$prueba/espacios.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$prueba/espacios.txt"
```

Desde el inicio pulsa Derecha una vez y Mayús+Derecha cuatro veces.
Deben aparecer tres puntos. Pulsa Ctrl+A y comprueba que también se ven
flechas en las tabulaciones y que el fondo une las filas. Pulsa Ctrl+C
y pega en otro editor para comprobar los espacios y tabuladores originales.
Al volver a VRS, pulsa Ctrl+Inicio para quitar las marcas. Compara con
las [capturas de Linux](../../parity/phase76g/selected-spaces/README.md).
Indica la escala de pantalla, el tema y si Hyprland interceptó algún atajo.

### Comprobar los botones de distribución

Con el [ejemplo abierto](#probar-sin-instalar), pulsa Ctrl+B y Ctrl+J.
En la esquina superior derecha comprueba que el relleno del primer icono
cambia con la barra principal y el del segundo con el panel inferior.
Cierra la barra secundaria con su X y ábrela con el tercer icono.
Maximiza el panel inferior. Los dos iconos laterales deben quedar vacíos.
Pulsa uno de ellos y comprueba que vuelven el editor y la barra elegida.
Anota si algún atajo lo intercepta Hyprland.

### Alternar la barra secundaria sin perder la selección

Con el [ejemplo abierto](#probar-sin-instalar), selecciona una palabra
y pulsa Ctrl+Alt+B con Alt izquierdo. Comprueba que la barra derecha
se oculta, que el editor usa el espacio libre y que la selección sigue
activa. Pulsa Ctrl+C y comprueba lo copiado con `wl-paste --no-newline`
si tienes instalado `wl-clipboard`. Vuelve a pulsar Ctrl+Alt+B para
restaurar la barra. Repite el recorrido desde F1 buscando
`Toggle Secondary Side Bar Visibility`. Si usas Orca, escucha si anuncia
la barra oculta y luego visible. Si Hyprland intercepta la combinación,
anota por separado el resultado de la paleta y el de View → Secondary Side Bar.
La prueba no requiere iniciar sesión en ningún servicio de chat.

### Abrir junto a la pestaña activa

Con el [paquete extraído](#probar-sin-instalar), inicia un proyecto
temporal desde una terminal en Omarchy.

```bash
caso=$(mktemp -d "$HOME/vrs-orden.XXXXXX") && (
  for nombre in a b d e f g; do
    printf '%s' "$nombre" > "$caso/$nombre.txt" || exit 1
  done
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso"
)
```

1. Abre con doble clic A, B y D. En el explorador haz clic simple en A
   y luego en E. El orden debe ser A, E, B, D con E en cursiva.
2. Con clics simples en B y F debe quedar A, B, F, D. Repite con A y G
   para obtener A, G, B, D.
3. Pulsa la tercera pestaña. Debes ver `b`. Con Ctrl+Tab vuelve a `g`.
4. Haz doble clic en la pestaña de G para fijarla, selecciona B y abre
   E con doble clic. Debe quedar A, G, B, E, D. Confirma que la última
   pestaña muestra `d` y que las seis rutas de la carpeta siguen intactas.

### Recorrer pestañas con el teclado

Repite el bloque de [apertura](#abrir-junto-a-la-pestaña-activa) en
una carpeta nueva. Usa el editor como punto de partida de los atajos.

1. Abre A, B y D con doble clic. Pulsa las pestañas A y B en ese orden.
   Ctrl+Av Pág debe mostrar D. Ctrl+Tab y soltar Ctrl debe volver a B.
2. Pulsa Ctrl+Re Pág dos veces. Debes ver A y después D. Vuelve a A
   con Ctrl+Av Pág y divide con `Ctrl+\`. Abre E con doble clic a la derecha.
3. Pulsa Ctrl+K y luego Ctrl+Av Pág. Debe aparecer A a la derecha.
   Ctrl+K seguido de Ctrl+Re Pág debe volver a E sin cambiar de grupo.
4. Pulsa Ctrl+Av Pág cinco veces. Comprueba A, B y D a la izquierda,
   luego A y E a la derecha. Ctrl+Re Pág dos veces debe llevarte
   a A a la derecha y D a la izquierda. Ctrl+Tab debe volver a B.
5. Pulsa Ctrl+K y luego Ctrl+S. En Keyboard Shortcuts activa Record Keys
   y pulsa Ctrl+K. Deben aparecer tres filas. Ctrl+Av Pág debe dejar
   solo «View: Open Next Editor in Group» sin cambiar de archivo.

### Cerrar una pestaña inactiva

Usa otra carpeta nueva con el [bloque de apertura](#abrir-junto-a-la-pestaña-activa).
Anota la escala de Hyprland y comprueba el comportamiento del puntero.

1. Abre A, B y D con doble clic. Sin pulsar, pasa sobre el nombre de A.
   Deben aparecer el fondo de la pestaña y la ×. Al salir desaparecen.
   D sigue activa.
2. Selecciona A, pulsa Inicio y escribe `x`. Vuelve a D. Pasa sobre el
   nombre de A. Su punto de cambios pendientes solo se convierte en ×
   al situarte sobre el botón. Al volver al nombre debe reaparecer el punto.
3. Cierra B con su ×. Debes seguir viendo `d`. Pulsa Ctrl+Re Pág para ver
   `xa` y Ctrl+Z para volver a `a`. Comprueba que ya no aparece el punto.
   Cierra sin guardar y confirma que los seis archivos siguen intactos.

### Cerrar pestañas con el botón central

Con el [paquete extraído](#probar-sin-instalar), crea tres archivos de
prueba en otra carpeta y abre el proyecto.

```bash
caso=$(mktemp -d "$HOME/vrs-pestanas.XXXXXX") &&
  printf 'uno\n' > "$caso/a.txt" &&
  printf 'dos\n' > "$caso/b.txt" &&
  printf 'tres\n' > "$caso/c.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso"
```

1. Abre con doble clic A, B y C en ese orden. Deben quedar tres pestañas.
2. Con el botón central pulsa B y suelta sobre C. Comprueba que sigues
   viendo `tres` y las tres pestañas. Ahora haz clic central sobre B.
   Debe cerrarse solo B sin activar su editor.
3. Ctrl+Tab debe mostrar `uno`. Cierra A con el botón central.
   Comprueba que queda C y que Ctrl+Tab conserva `tres`.
4. Modifica C, vuelve a abrir A e intenta cerrar C con el botón central.
   Comprueba que se pide guardar C. Cancela y verifica que el texto
   modificado sigue en C. Para terminar, guarda solo en esta carpeta de
   prueba. Anota el paso y el archivo activo si algo difiere.

### Cancelar el cierre al salir de la barra

Con el [paquete extraído](#probar-sin-instalar), abre ocho archivos
desechables en otra carpeta desde la misma terminal.

```bash
(
set -eu
caso=$(mktemp -d "$HOME/vrs-borde.XXXXXX")
for letra in a b c d e f g h; do
    printf '%s\n' "$letra" > "$caso/$letra.txt"
done
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso"
)
```

1. Abre los ocho archivos con doble clic en orden alfabético. Desde H,
   pulsa Ctrl+Av Pág para volver a A. Ajusta el ancho de la ventana hasta
   ver el principio de G junto a las flechas de desplazamiento.
2. Mantén pulsado el botón central en la parte visible de G y suéltalo
   sobre la flecha derecha. A debe seguir activa. Pulsa dos veces
   Ctrl+Re Pág y comprueba que aparece `g`.
3. Vuelve a A con dos pulsaciones de Ctrl+Av Pág. Repite el gesto,
   soltando esta vez sobre el botón de dividir el editor. Debes volver
   a obtener `g` tras dos pulsaciones de Ctrl+Re Pág.
4. Vuelve a A y haz un clic central completo sobre la parte visible de
   G. Ahora dos pulsaciones de Ctrl+Re Pág deben mostrar `f`. Anota
   si Hyprland intercepta el gesto.

### Comprobar el retorno del foco en Hyprland

Para repetir la [prueba de dos grupos](../../parity/phase76g/orca/sway/README.md)
en el escritorio con el paquete [extraído](#probar-sin-instalar), usa
tu sesión habitual de Orca y un documento desechable.

```bash
caso=$(mktemp -d "$HOME/vrs-foco.XXXXXX") &&
  printf 'one two\nhola café\ntres\n' > "$caso/reader.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/reader.txt"
```

1. Pulsa Ctrl+Inicio, Ctrl+\ y ↓. El segundo grupo debe estar en
   la línea de `hola café`. Anota si al dividir Orca te lleva a una
   pestaña o lee la ruta en lugar del editor.
2. Vuelve con Ctrl+1, pulsa Ctrl+Inicio y Ctrl+Mayús+→ para seleccionar
   `one`. Abre los atajos con Ctrl+K seguido de Ctrl+S.
3. Escribe `@command:workbench.action.files.save` y pulsa Ctrl+W.
   Comprueba que se vuelve directamente al primer editor con `one`
   seleccionado. Anota si escuchaste el botón de línea y columna en el
   camino, si se cortó alguna frase o si el compositor capturó un atajo.
4. Pulsa Ctrl+N y vuelve a la pestaña `reader.txt` del primer grupo.
   Comprueba que recuperas la selección de `one` y el foco en el texto.
   Anota si Orca anuncia el botón de posición durante este cambio.
   Con Ctrl+2 comprueba que la segunda vista sigue en la segunda línea.
5. Pulsa Ctrl+W para cerrar el grupo derecho. Debes recuperar el foco en
   el texto de la izquierda con `one` seleccionado. Anota cualquier
   mensaje inesperado en la barra de estado.

### Cortar con Mayús+Supr en Hyprland

Con el paquete [extraído](#probar-sin-instalar), guarda antes cualquier
texto del portapapeles que quieras conservar. En una terminal Bash ejecuta

```bash
caso=$(mktemp -d "$HOME/vrs-corte.XXXXXX") &&
  printf 'café 🌍\r\n0123\r\n\r\nfin' > "$caso/base.txt" &&
  cp "$caso/base.txt" "$caso/a.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/a.txt"
```

1. Pulsa Ctrl+Inicio, ↓, → y Mayús+Supr. Debe desaparecer la línea
   `0123` completa y mantenerse la línea vacía. Pulsa Ctrl+Z.
2. Pulsa Ctrl+Inicio, Fin y Mayús+←. Con el globo seleccionado, pulsa
   Mayús+Supr. Solo debe desaparecer el globo. Pulsa Ctrl+Z y guarda.
3. Abre un documento nuevo con Ctrl+N y pega con Ctrl+V. Debe aparecer
   solo el globo. Cierra y descarta únicamente este documento de prueba.
   Cierra la ventana y verifica el archivo.

```bash
cmp "$caso/base.txt" "$caso/a.txt" && echo "Texto original recuperado"
```

### Continuar la sangría con Intro en Hyprland

Con el paquete [extraído](#probar-sin-instalar), prepara una copia desechable.

```bash
caso=$(mktemp -d "$HOME/vrs-intro.XXXXXX") &&
  printf 'inicio\r\n    café 🌍 fin\r\n\t\tdos\r\n  \tmixta\r\n      seis\r\n    \r\nfin\r\n' > "$caso/base.txt" &&
  cp "$caso/base.txt" "$caso/a.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/a.txt"
```

1. Comprueba que aparece `Spaces: 4`. Pulsa Ctrl+Inicio, baja tres veces
   y pulsa Fin para quedar después de `mixta`.
2. Pulsa Intro y guarda. Escribe `x` y guarda otra vez. Debe haber cuatro
   espacios antes de la marca. La fila anterior sigue empezando por dos
   espacios y un tabulador.
3. Deshaz una vez para retirar la marca. Deshaz de nuevo para retirar
   el salto y su sangría. Guarda, cierra y compara los bytes.

```bash
cmp "$caso/base.txt" "$caso/a.txt" && echo "Texto original recuperado"
```

### Convertir la sangría en Hyprland

Con el paquete [extraído](#probar-sin-instalar) y sin sudo, prepara un
archivo de prueba y conserva el original.

```bash
caso=$(mktemp -d "${prueba:?Falta extraer el paquete}/sangria.XXXXXX") &&
  printf 'uno é\r\n\tdos\t🌍\r\n\t\ttres\r\n \tmixta\r\n      seis\r\n\t \t\r\nfin\r\n' > "$caso/base.txt" &&
  cp "$caso/base.txt" "$caso/a.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/a.txt"
```

1. Comprueba que el ancho indicado sea 4. Pulsa Ctrl+Inicio, ↓ y Fin. Mantén
   Mayús y pulsa ← cinco veces para seleccionar la palabra, el tabulador
   interior y el emoji.
2. Pulsa F1, escribe `Convert Indentation to Spaces` y confirma. Comprueba
   que aparece `Spaces: 4`, se conserva la selección y la fila de
   `mixta` tiene cinco espacios. Guarda, deshaz y rehace.
3. Pulsa el indicador de sangría y elige `Convert Indentation to Tabs`.
   La fila de `seis` debe comenzar con un tabulador y dos espacios.
   Deshaz dos veces, guarda y cierra. Comprueba los bytes originales.

```bash
cmp "$caso/base.txt" "$caso/a.txt" && echo "Sangría original recuperada"
```

### Alternar vistas laterales en Hyprland

Con la instalación temporal anterior, abre una carpeta de prueba.

```bash
carpeta=$(mktemp -d "$HOME/vrs-lateral.XXXXXX") &&
  cp "$prueba/ejemplo.txt" "$carpeta/a.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$carpeta"
```

1. Abre `a.txt`, pulsa Ctrl+\ para dividir y selecciona texto en el
   segundo grupo. Pulsa el icono de búsqueda y escribe `Hola`.
2. Pulsa Ctrl+B. Debe desaparecer la barra lateral, quedar todos los
   iconos sin marcar y volver el foco al segundo grupo con su selección.
3. Pulsa Ctrl+B de nuevo. La búsqueda debe reaparecer con la consulta.
   Pulsa dos veces el icono, dejando una pausa entre los clics. Debe
   ocultarse, volver a abrirse y dar el foco a la consulta.
4. Repite con Extensiones y su filtro. Pulsa el icono del Explorador
   y usa las flechas en el árbol. Otro clic en el icono debe ocultar la
   barra y devolver el foco al editor. Comprueba que el archivo sigue intacto.

### Mover y enfocar la barra principal en Hyprland

Abre la [carpeta de prueba](#alternar-vistas-laterales-en-hyprland)
en una ventana nueva. Abre `a.txt` y selecciona una palabra.

1. Pulsa F1 y escribe `Toggle Primary Side Bar Visibility`. Debe aparecer
   primero la acción exacta. Bajo `similar commands`, pulsa dos veces
   Flecha abajo desde la primera fila y confirma que está seleccionada
   `View: Toggle Primary Side Bar Position` antes de pulsar Intro.
2. Comprueba que el Explorador y los iconos de actividad están a la
   derecha. Los dibujos de los botones de la barra de título deben
   corresponder con la posición de las barras.
3. Ejecuta `Close Primary Side Bar` con F1. Repite la consulta y
   comprueba que la acción desapareció. Cancela con Escape.
4. Pulsa Ctrl+0 y comprueba que el Explorador vuelve a la derecha con
   el foco en el árbol. Pulsa Ctrl+1 y copia la selección con Ctrl+C.
   Debe conservar la palabra inicial. Repite el cambio de posición desde
   el menú View para volver a la izquierda.
5. Abre la búsqueda con Ctrl+Mayús+F e introduce `Hola`. Pulsa Ctrl+B
   y luego Ctrl+0. La consulta debe seguir en el campo de búsqueda
   con el foco. Indica si Hyprland interceptó alguna combinación.

### Abrir un atajo con el puntero quieto

Abre un archivo de prueba con la barra principal visible y pulsa F1.
Escribe `Toggle Primary Side Bar Visibility`. Coloca el puntero en el
engranaje de la quinta fila, `View: Focus into Primary Side Bar`. Pulsa
Escape. Sin mover el ratón, vuelve a abrir la paleta y repite la consulta.

El engranaje de la quinta fila debe aparecer aunque la primera siga
seleccionada. Pulsa el engranaje y comprueba que se abre Atajos con el
filtro `@command:workbench.action.focusSideBar`. Ctrl+C debe copiar
la asignación de Ctrl+0. Ctrl+W debe devolverte al archivo original.
Anota si la distribución de ventanas o el compositor movieron el puntero.

### Probar la paleta con Orca en Hyprland

Con Orca activo, selecciona una palabra, abre la búsqueda con Ctrl+Mayús+F
y escribe `one`. Oculta la barra con Ctrl+B. Pulsa F1 y pega
`Toggle Primary Side Bar Visibility`. Espera a que termine la lectura de
cada resultado antes de pulsar dos veces Flecha abajo, una fila por vez.
Comprueba si oyes los [tres anuncios](../../parity/phase76g/command-reader/README.md).
Confirma la posición con Intro, recupera la búsqueda con Ctrl+0 y ciérrala
con Ctrl+B. Deben conservarse la consulta y la selección original.
Indica si se oye el botón de posición del cursor o si la paleta sigue
leyendo filas después de cerrarse. Repite escribiendo en lugar de pegar.

### Pasar del editor al Explorador con el teclado

Abre la carpeta y el documento de la [prueba anterior](#alternar-vistas-laterales-en-hyprland).
Selecciona una palabra en el segundo grupo. Pulsa Ctrl+B para ocultar la
barra si está visible.

1. Pulsa Ctrl+Mayús+E. Debe aparecer el Explorador con la selección de
   `a.txt` activa. Repite el atajo. La barra sigue visible y se recupera
   el foco en el segundo grupo, con la selección original.
2. Abre Búsqueda con Ctrl+Mayús+F y escribe `Hola`. Pulsa Ctrl+Mayús+E
   para volver al árbol. Repite desde el filtro de Extensiones. Al volver
   a cada vista se debe conservar su consulta.
3. Contrae la carpeta del proyecto haciendo clic en su encabezado.
   El borde de foco debe quedar en el encabezado. Ctrl+Mayús+E devuelve
   el foco al editor y otra pulsación vuelve al encabezado sin expandirlo.
4. Escribe `explorador` en la paleta de comandos. Comprueba que aparece
   `View: Show Explorer`. Si el escritorio o el método de entrada
   intercepta el atajo, anota qué aplicación se abrió y repite con
   `View → Explorer`.

### Dividir el editor sin perder la posición de lectura

Desde la raíz, reutiliza el paquete [extraído en `$prueba`](#probar-sin-instalar).
La [prueba P05](../../parity/phase76g/scroll/track/README.md#dividir-con-la-selección-fuera-de-pantalla)
crea un archivo desechable de 200 líneas numeradas con CRLF.

```bash
caso=$(mktemp -d "${prueba:?Falta extraer el paquete}/division.XXXXXX") &&
python3 parity/fixture.py "$caso/p05" &&
doc="$caso/p05/project/a.txt" &&
cp "$doc" "$caso/control.txt" &&
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$doc" &&
cmp "$caso/control.txt" "$doc" && echo "Archivo intacto"
```

1. Pulsa Ctrl+Inicio y tres veces Mayús+Derecha para seleccionar `001`.
   Haz clic hacia la mitad de la pista de la barra vertical. Comprueba
   que la selección queda fuera de pantalla. Anota la primera fila completa.
2. Sin volver a pulsar sobre el texto, divide con `Ctrl+\` o el botón
   de división si el teclado requiere AltGr para escribir la barra inversa.
   Ambos grupos deben mostrar la misma fila a la misma altura. La barra
   de estado debe seguir indicando tres caracteres seleccionados.
3. Gira la rueda sobre el texto del grupo derecho. Solo debe moverse ese
   grupo. Cierra con Ctrl+Mayús+W y comprueba el resultado de `cmp`.
   Anota las filas de cada grupo, el método de división y la escala
   de pantalla. Esta prueba visual es independiente de `report.json`.

### Editar líneas Unicode largas en Hyprland

Para [medir solo el modelo](../../parity/phase76g/rows/README.md) desde
la raíz, ejecutar `cargo run --locked --release -p vrs-editor --example viewport`.
La columna `positions` indica si se calcularon también las posiciones
de cada fila (`true`) o solo se obtuvo el texto (`false`). Los tiempos están en microsegundos
por ventana de 32 filas. Se puede ejecutar esta prueba sin instalar Qt.

Para comprobar además la interfaz, usar el paquete extraído en `$prueba`.
El siguiente ejemplo crea 160 filas de 64 KiB con texto repetitivo y
terminaciones CRLF. El archivo esperado contiene una `z` al principio.

```bash
caso=$(mktemp -d "${prueba:?Falta extraer el paquete}/filas.XXXXXX") &&
python3 - "$caso" <<'PYTHON' &&
from pathlib import Path
import sys
folder = Path(sys.argv[1])
word = "café e\u0301 東京 🌍 ".encode()
count, tail = divmod(65536 - 2, len(word))
data = (word * count + b"." * tail + b"\r\n") * 160
(folder / "largo.txt").write_bytes(data)
(folder / "esperado.txt").write_bytes(b"z" + data)
PYTHON
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/largo.txt"
```

Pulsar Ctrl+Inicio y escribir `z`. Alternar varias veces entre Fin e
Inicio, avanzar con AvPág y volver con Ctrl+Inicio. Comprobar que la
primera fila recupera la `z` sin duplicar texto ni dejar columnas en
blanco. Guardar con Ctrl+S, cerrar y comprobar todos los bytes.

```bash
cmp "$caso/esperado.txt" "$caso/largo.txt" && echo "Guardado correcto"
```

El recorrido verifica el desplazamiento y el guardado. La latencia de
la sesión de Hyprland requiere medición independiente.

Para probar la [actualización de una fila en dos vistas](../../parity/phase76g/single-row/README.md),
vuelve a abrir el archivo largo de la prueba anterior.

```bash
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/largo.txt"
```

Pulsa Ctrl+Inicio y divide con `Ctrl+\`. En el segundo grupo pulsa dos
veces ↓, Inicio y escribe `XYZ`. Debe aparecer en la tercera línea de
ambos grupos. Deshaz con Ctrl+Z hasta que desaparezcan esas tres letras.
Comprueba que la primera línea conserva la `z`, que las demás siguen
alineadas y que el primer grupo conserva su cursor al volver con Ctrl+1.
Guarda, cierra la ventana y repite el comando `cmp` anterior.

Para comprobar la [barra horizontal](../../parity/phase76g/hscroll/README.md)
en otra copia desechable, usa el mismo paquete extraído.

```bash
fila=$(mktemp -d "${prueba:?Falta extraer el paquete}/ancho.XXXXXX") &&
python3 -c 'import sys, pathlib; pathlib.Path(sys.argv[1]).write_bytes("abc café e\u0301 東京 🌍 ".encode() * 620)' "$fila/a.txt" &&
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$fila/a.txt"
```

Pulsa Fin, Ctrl+A y escribe una `x`. Al guardar, la barra horizontal
debe desaparecer. Usa Ctrl+Z y comprueba que puedes volver al final
de la línea larga. Pulsa Ctrl+A, escribe otra vez una `x`, guarda y
cierra. Verifica el contenido y vuelve a abrir el archivo.

```bash
printf x | cmp - "$fila/a.txt" &&
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$fila/a.txt"
```

Comprueba que ves la misma letra y que no puedes desplazarte hacia
la derecha sobre un espacio vacío.

### Cancelar la salida sin perder documentos

Con el paquete extraído en `$prueba`, iniciar una ventana sin abrir
archivos personales.

```bash
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt"
```

Escribir `uno`, pulsar Ctrl+N y escribir `dos`. Pulsar Ctrl+Q, elegir
descartar el primer documento y cancelar la segunda pregunta. Comprobar
que ambas pestañas siguen abiertas, con su texto y su marca de cambios.
Repetir desde File → Exit y guardar cada archivo con un nombre nuevo
en la carpeta de prueba. La ventana debe cerrarse al terminar el segundo
guardado. Si el compositor intercepta el atajo, anotar ese comportamiento
por separado del resultado del menú.

### Distinguir archivos con el mismo nombre

Usa el [paquete extraído](#probar-sin-instalar) y dos archivos desechables.

```bash
caso=$(mktemp -d "$HOME/vrs-cierre.XXXXXX") &&
  mkdir "$caso/uno" "$caso/dos" &&
  printf 'base\r\n' > "$caso/uno/notas.txt" &&
  cp "$caso/uno/notas.txt" "$caso/dos/notas.txt" &&
  QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/uno/notas.txt" "$caso/dos/notas.txt"
```

Comprueba que las dos pestañas muestran `notas.txt` y que las carpetas
`uno` y `dos` las distinguen. Si usas Orca, verifica que al cambiar de
pestaña el anuncio del editor incluye la carpeta correspondiente.

1. Al inicio de la segunda pestaña escribe `y`. Vuelve a la primera con
   Ctrl+Tab y escribe `x` al inicio. Pulsa Ctrl+Q o usa File → Exit.
2. Verifica que la primera pregunta indica `uno/notas.txt` y descarta.
   La segunda debe indicar `dos/notas.txt`. Cancela. Si usas Orca,
   comprueba que anuncia la carpeta antes de decidir.
3. Comprueba que sigues viendo `ybase` y que Ctrl+Tab recupera `xbase`.
   Vuelve a salir. Guarda solo `uno/notas.txt` y descarta el segundo.
   Si alguna ruta no coincide, cancela y anota qué pregunta viste.
4. Verifica en la misma terminal que solo cambió el primer archivo.

```bash
printf 'xbase\r\n' | cmp - "$caso/uno/notas.txt" &&
  printf 'base\r\n' | cmp - "$caso/dos/notas.txt" && echo "Guardado correcto"
```

### Probar un conflicto entre pestañas

Con el paquete extraído, abre otro ejemplo en segundo plano para
seguir usando la misma terminal.

```bash
caso=$(mktemp -d "$prueba/conflicto.XXXXXX")
printf 'inicial🌍\r\n' > "$caso/reserved.txt"
printf '%s\n' "$caso"
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$caso/reserved.txt" &
```

Cuando veas el texto, pulsa Ctrl+N y escribe `copia🦀`. En la terminal,
mueve el archivo de prueba y conserva el original.

```bash
mv "$caso/reserved.txt" "$caso/original.txt"
```

Desde la pestaña nueva pulsa Ctrl+Mayús+S y elige `reserved.txt` en
la carpeta indicada. Debe aparecer el [aviso de conflicto](../../parity/phase76g/conflicts/wayland-reserved.png).
Guarda en `recovered.txt`, cierra esa pestaña y comprueba que la anterior
sigue mostrando `inicial🌍`. Verifica en la terminal que la primera
ruta sigue libre y la copia contiene exactamente lo que escribiste.

```bash
test ! -e "$caso/reserved.txt" && printf 'copia🦀' | cmp - "$caso/recovered.txt" && echo OK
```

### Abrir una coincidencia con Intro en Hyprland

Con el [paquete extraído](#probar-sin-instalar), abre una carpeta
desechable con un nombre de archivo en forma descompuesta.

```bash
carpeta=$(mktemp -d "${prueba:?Falta extraer el paquete}/buscar.XXXXXX") &&
printf 'café\n' > "$carpeta/a.txt" &&
printf 'uno\r\n🦀 café' > "$carpeta/"$'n\u0303.txt' &&
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$carpeta" "$carpeta/a.txt"
```

Pulsa Ctrl+Mayús+F y escribe `café`. Espera a ver dos resultados,
pulsa ↓ y elige la fila de `ñ.txt`. Pulsa Intro. Comprueba el título
y que esté seleccionado solo `café` en la segunda línea. Pulsa Ctrl+C
y pega en un editor de prueba para verificar la selección. Si tienes
teclado numérico, repite la búsqueda y abre `a.txt` con su Intro.

### Probar Ctrl+P en Hyprland

En la misma terminal, después de cerrar el ejemplo anterior, crea un
proyecto desechable dentro de la carpeta de prueba.

```bash
proyecto=$(mktemp -d "$prueba/proyecto.XXXXXX")
mkdir "$proyecto"/{src,tools,docs}
printf 'exacto' > "$proyecto/tools/scope.rs"
printf 'prefijo' > "$proyecto/docs/aa-scope.rs"
printf 'tercero' > "$proyecto/src/quick_open.rs"
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$proyecto"
```

Abre Ctrl+P y escribe `scope.rs`. Deben aparecer los tres archivos en el
orden de creación del ejemplo. Pulsa ↓ dos veces e Intro. La pestaña
debe decir `quick_open.rs` y el editor debe mostrar `tercero`. Vuelve a
Ctrl+P y escribe `sqop`. Debes ver el mismo archivo con las letras
destacadas en el nombre y en la carpeta. Pulsa Escape y comprueba que
puedes volver a editar con el teclado. Si usas Orca, comprueba también
si anuncia la ruta de cada fila al navegar y anota las omisiones.

### Abrir en otro grupo

Continúa con `quick_open.rs` abierto en la izquierda. Estos pasos solo
usan el proyecto de prueba anterior.

1. Pulsa Ctrl+P, escribe `scope.rs` y pulsa Ctrl+Intro. Debe aparecer
   `exacto` a la derecha y mantenerse `tercero` a la izquierda.
2. Pulsa Ctrl+1 y abre Ctrl+P. Escribe `aa-scope.rs` y haz clic en
   el botón de división del extremo derecho de la fila. Debe aparecer
   `prefijo` a la derecha, en el mismo grupo que `exacto`.
3. Pulsa Ctrl+W. Debe volver `exacto`. Comprueba que Ctrl+1 activa
   `tercero` y Ctrl+2 activa `exacto`. Si Hyprland intercepta alguna
   combinación, indica cuál y si el botón funciona.

### Abrir en una línea y columna

Tras cerrar la ventana anterior, crea otra carpeta dentro de la prueba.

```bash
ubicacion=$(mktemp -d "$prueba/posicion.XXXXXX")
mkdir "$ubicacion/src"
printf 'uno\n🌍Afin\ndos' > "$ubicacion/src/unicode.txt"
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$ubicacion"
```

Pulsa Ctrl+P, escribe `src/uni:2:4` y pulsa Intro. El cursor debe quedar
entre `A` y `f`. Mayús+Fin debe seleccionar `fin`. La columna de la
consulta cuenta el emoji como dos unidades UTF-16 y la barra de estado
muestra `Ln 2, Col 3`. Prueba también `src/uni:3` con Ctrl+Intro. La vista
derecha debe mostrar el cursor antes de `dos` y Ctrl+1 debe recuperar la
selección de la izquierda.

### Comprobar Ctrl+P con Orca

Si usas Orca en Hyprland, cierra la ventana anterior y abre este
segundo proyecto en la misma terminal. Usa el lector de tu sesión
habitual para escuchar los mensajes de la aplicación.

```bash
lector=$(mktemp -d "$prueba/lector.XXXXXX")
mkdir "$lector"/{a,b}
printf uno > "$lector/a/nota.txt"
printf dos > "$lector/b/nota.txt"
QT_QPA_PLATFORM=wayland "$prueba/usr/bin/vrs-qt" "$lector"
```

Con Qt 6.8 o posterior, pulsa Ctrl+P. En la ventana nueva aún no hay
recientes. Espera a que el lector identifique el campo y escribe `nota`.
El eco de las teclas puede interrumpir la
[lectura inicial](../../parity/phase76g/quick-reader/VOZ.md). Espera entre
pasos para escuchar cada cambio. Debes distinguir la primera fila
`a/nota.txt` de la segunda `b/nota.txt` al pulsar ↓. Añade `z` para
quedarte sin resultados. Pulsa Retroceso, ↓ y Ctrl+Intro. El editor
de la derecha debe mostrar `dos`. Pulsa Ctrl+P y Escape enseguida.
Anota si se repite alguna ruta, si escuchas resultados después del
cierre o si el foco no vuelve al editor.

### Escuchar la retirada de rutas con Orca

Cierra esa ventana y vuelve a ejecutar el último comando con el mismo
directorio `$lector`. Con Ctrl+P busca `a/n` y pulsa Intro. Abre también
`b/n`. Pulsa Ctrl+Inicio y escribe una x antes de `dos` sin guardar.

1. Pulsa Ctrl+P. Debes escuchar la primera de dos rutas, `b/nota.txt`.
2. Pulsa la × de esa fila. Orca debe identificar la ruta retirada e
   indicar que puedes elegir otra con las flechas.
3. Pulsa ↓. Debes escuchar `a/nota.txt`. Pulsa su × y comprueba que el
   lector identifica la ruta y anuncia que no quedan recientes.
4. Pulsa Escape. El editor debe recuperar el foco y conservar `xdos`.
   Deshaz la x de prueba con Ctrl+Z.

Al informar del resultado incluye las versiones de Qt y Orca, las frases
omitidas o repetidas y cualquier cambio de foco inesperado. Usa solo los
archivos de prueba. La [traza de laboratorio](../../parity/phase76g/history-reader/README.md)
permite comparar las frases.

### Recorrer pestañas con Orca

Con el mismo proyecto de prueba en una ventana nueva, abre `a/n` y
después `b/n` con Ctrl+P e Intro. Pulsa Ctrl+Inicio y escribe una x
antes de `dos` sin guardar.

1. Mantén Control, pulsa Tab una vez y espera el anuncio de `a/nota.txt`.
   Suelta Control y comprueba que el editor contiene `uno`.
2. Mantén Control y pulsa Tab varias veces, un número impar de veces.
   Haz una pausa antes de soltar Control. Debes escuchar `b/nota.txt`
   y el aviso de cambios pendientes. Al soltar debes ver `xdos`.
3. Pulsa Ctrl+Tab otra vez y espera a escuchar `a/nota.txt`. Pulsa Escape
   antes de soltar Control. El editor debe seguir mostrando `xdos`.
   Deshaz la x de prueba con Ctrl+Z.

Si Hyprland intercepta la combinación, anota ese hecho junto con las
versiones de Qt y Orca. El [ensayo de laboratorio](../../parity/phase76g/cycle-reader/README.md)
usa pausas para distinguir el anuncio de la fila del eco de las teclas.

### Recorrer los recientes con Ctrl+P

En una ventana nueva abre tres archivos distintos por nombre con Ctrl+P
e Intro. Vuelve a pulsar Ctrl+P y suelta las teclas. Deben aparecer los
tres en orden inverso de apertura. Mantén Control y pulsa P dos veces
más. La tercera fila debe quedar seleccionada y al soltar Control debe
abrirse el primer archivo. Repite el recorrido y pulsa Escape antes de
soltar Control. Comprueba que el documento activo sigue siendo el mismo.
El [ensayo de referencia](../../parity/phase76g/quick-cycle/README.md)
incluye los resultados esperados con más de cien archivos.

### Quitar rutas recientes sin cerrar pestañas

En una ventana nueva abre tres archivos de prueba con Ctrl+P. Escribe una
letra en el último y déjala sin guardar. Vuelve a Ctrl+P sin escribir
nada y pulsa la × de la segunda fila. Deben quedar dos rutas y tres
pestañas. Quita la primera ruta y comprueba que ninguna fila esté
seleccionada. Pulsa Escape y verifica la letra y el indicador de cambios.
Quita la ruta restante y vuelve a abrir Ctrl+P. La lista debe seguir
vacía hasta que escribas el nombre de un archivo. Comprueba que puedes
abrirlo de nuevo y que el documento modificado conserva su texto.

### Repetir y borrar comandos de la paleta

En una ventana de prueba nueva, abre un archivo desde el Explorador
y escribe una letra sin guardar. Pulsa F1, escribe `tpsbv` y confirma con
Intro. Debe ocultarse la barra lateral. Vuelve a pulsar F1 y comprueba
que el comando está seleccionado y marcado como `recently used`. Intro
debe devolver la barra a su posición.

Busca `Clear Command History` desde F1. Pulsa Intro y cancela el
diálogo. Vuelve a abrir F1 y comprueba que el primer comando sigue
siendo el de la barra lateral. Repite el borrado y elige `Clear`.
Comprueba que desaparece la sección de recientes y que se conserva
la letra pendiente. Pulsa Escape y deshaz la escritura con Ctrl+Z.

### Consultar el atajo de un comando

Con un ejemplo abierto y la barra lateral visible, pulsa F1 y escribe
`Toggle Primary Side Bar Visibility`. Haz clic en el engranaje de la
primera fila. Debe abrirse la tabla de atajos con Ctrl+B seleccionado.
Pulsa Ctrl+C para copiar el JSON, Ctrl+F para enfocar el filtro y Ctrl+W
para volver al editor. Comprueba que la barra lateral siga visible y el
archivo conserve su contenido. Repite con `Toggle Maximized Panel`.
La combinación de este segundo comando debe estar vacía.

### Buscar un atajo pulsando las teclas

Con un documento de prueba abierto, selecciona una palabra y pulsa Ctrl+K
seguido de Ctrl+S. Haz clic en el teclado del filtro o pulsa Alt+K.

1. Con el indicador `Recording Keys` visible, pulsa Ctrl+K y Ctrl+S.
   Debe aparecer `"ctrl+k ctrl+s"` y una fila para abrir la tabla.
2. Pulsa Ctrl+W. La consulta debe cambiar a `"ctrl+w"`. El documento y
   la tabla deben seguir abiertos.
3. Haz clic en el teclado para detener la captura. El texto del filtro
   queda seleccionado y puedes copiarlo con Ctrl+C.
4. Activa de nuevo la captura y pulsa Escape. Comprueba que la palabra
   siga seleccionada y que el documento conserve su contenido.

### Ordenar y limpiar los atajos

Con un archivo desechable abierto, pulsa Ctrl+K y luego Ctrl+S. Deja
desactivada la captura. Escribe `toggle panel` en el filtro.

1. Comprueba que la primera fila sea `View: Toggle Maximized Panel`.
   Pulsa Alt+P. Debe quedar primero `View: Toggle Panel Visibility`.
   Si Hyprland intercepta Alt+P, prueba el botón central del filtro
   y anota la diferencia.
2. Selecciona esa fila y pulsa Ctrl+C. El JSON debe contener
   `workbench.action.togglePanel` y `ctrl+j`.
3. Pulsa el botón de borrar a la derecha del filtro. Comprueba que
   reaparezcan los demás comandos y que puedas copiar la primera fila.
4. Pulsa Ctrl+F para volver al filtro y Alt+P para recuperar el orden
   alfabético. Escape debe devolver el foco al documento, sin cambios.

### Seleccionar y borrar por palabra

Abre un documento nuevo y escribe `uno  café.foo_bar` con dos espacios.

1. Desde Inicio, pulsa Ctrl+Mayús+→ dos veces. Debe quedar seleccionado
   `uno  café`. Pulsa Ctrl+Retroceso y comprueba que queda `.foo_bar`.
2. Pulsa Ctrl+Z. Se deben recuperar texto y selección. Pulsa Fin
   y luego Ctrl+←. El cursor debe quedar justo después del punto.
3. Pulsa Ctrl+Supr. Debe quedar `uno  café.`. Deshaz y comprueba que el
   cursor esté otra vez delante de la primera `f` de `foo_bar`. Pulsa
   Ctrl+Retroceso para borrar solo el punto. Deshaz y cierra sin guardar.

## Comprobar la recuperación en Hyprland

Usa el mismo `$pkg` de la prueba de atajos junto a su archivo `.sha256`.
Puedes probar la recuperación sin instalar el paquete ni extraerlo a mano.
Desde la misma revisión de Git, con el árbol limpio y sin sudo, compila
el editor de recuperación. Se necesitan las bibliotecas gráficas del
escritorio y un controlador OpenGL.

```bash
cargo build --locked --release -p vrs-desktop --target-dir target &&
  ensayo=$(mktemp -d "$HOME/vrs-recuperacion.XXXXXX") &&
  python3 scripts/native_recovery.py "$pkg" target/release/vrs-desktop \
    "$ensayo/prueba" --linux wayland --with-editing
```

Tras el diagnóstico automático se abren seis ventanas, una por vez. Haz
clic en el editor y sigue la secuencia de la terminal hasta guardar y
cerrar cada ventana. Las tres primeras prueban atajos de Qt. Las otras
tres prueban el paso de Qt a egui y de vuelta a Qt con otro archivo.
Para probar solo la recuperación, omite `--with-editing`.

Conserva `$ensayo/prueba/report.json` y la salida de `git rev-parse HEAD`.
El campo `archive` identifica el paquete. La [prueba combinada](../../parity/phase76g/paired-keys/README.md)
guarda los pasos en `words` y `recovery`. Si falla, conserva el mensaje,
el recorrido y el paso. Usa un directorio nuevo para repetirla.

### Volver a una versión anterior de egui

Si ya tienes dos compilaciones del [lanzador de Arch](#probar-qt-y-la-recuperación-en-un-solo-comando),
conserva sus carpetas completas. Elige una versión anterior de confianza
en la que el ejecutable de egui sea diferente. El lanzador comprueba
revisiones y sumas. Confirma en Git el orden histórico de los commits.

En Bash, pega las rutas de los dos `.pkg.tar.zst` que aparecieron en los
comandos `--repeat`, sin comillas. Ejecuta los dos recorridos en la misma
terminal. Si acabas de completar el primero, reutiliza su informe.

```bash
read -r -p 'Paquete actual de Arch > ' actual
read -r -p 'Paquete anterior de Arch > ' previo
python3 scripts/arch_session.py --linux wayland --repeat "$actual"
python3 scripts/arch_session.py --linux wayland --repeat "$actual" --fallback "$previo"
```

Apunta el `report.json` que imprime cada comando al terminar. El segundo
ensayo mantiene Qt actual y sustituye solo egui. Cada recorrido crea
documentos desechables y comprueba los bytes de seis guardados. Puedes
[cotejar los informes](../../parity/phase76g/paired-keys/README.md#comparar-los-informes)
sin abrir otra ventana.

```bash
read -r -p 'Informe de control > ' control
read -r -p 'Informe con egui anterior > ' retorno
python3 scripts/compare_recovery.py "$control" "$retorno"
```

Si solo conservas un ejecutable anterior, puedes repetir manualmente la
[comparación de Debian](../../parity/phase76g/rollback/README.md). Usa
el paquete Qt actual en `$pkg` y un binario anterior de confianza. Si
no lo conservaste, puedes compilar el de `2ba6c65` en otra carpeta, sin
cambiar de rama ni sobrescribir la compilación actual. Se necesita el
historial local con ese commit y espacio para la compilación.

```bash
rev=2ba6c653a60cdea81d181f9c4685ae372c0c9770
anterior=$(mktemp -d "$HOME/vrs-anterior.XXXXXX") &&
  git archive -o "$anterior/egui.tar" "$rev" Cargo.toml Cargo.lock crates &&
  tar -xf "$anterior/egui.tar" -C "$anterior" &&
  cargo build --manifest-path "$anterior/Cargo.toml" --locked --release -p vrs-desktop \
    --target-dir "$anterior/target" &&
  python3 scripts/native_recovery.py "$pkg" "$anterior/target/release/vrs-desktop" \
    "$anterior/prueba" --linux wayland
```

Conserva el informe de `$anterior/prueba/report.json` con las revisiones
de ambos editores. En los dos informes, `archive` y `binaries.vrs-qt`
deben coincidir. `binaries.vrs-desktop` debe cambiar. Los tres guardados
deben conservar los mismos bytes que el ensayo habitual.

## Instalar y quitar

Si deseas instalar tu propia compilación después de probarla, usa
la variable `pkg` de la misma terminal.

```bash
sudo pacman -U "$pkg"
vrs-qt
```

Para quitarla, ejecuta `sudo pacman -R vrs-qt-preview`.

Este flujo está destinado a pruebas internas. Antes de compartir paquetes
hay que revisar las licencias y los metadatos que makepkg añade a
`.BUILDINFO`, que pueden incluir rutas locales, el nombre del empaquetador
y la lista de paquetes del sistema.

## Validación del empaquetador

El [ensayo con dos compilaciones](../../parity/phase76g/arch/README.md)
incluye la comparación de archivos instalables y la recuperación del
documento con Qt y egui en Debian sin SDK.

Se construyó el editor de `d351501` con Qt 6.8.2 y makepkg 7.0.0 en
Debian 13 x64. Para ese ensayo se omitió la consulta de dependencias
instaladas a pacman, ya que Debian utiliza otra base de paquetes. El
script para Omarchy conserva la comprobación. Pasaron los 14 casos de
CTest y se verificaron el SHA-256, los metadatos con `pacman -Qip` y la
extracción con bsdtar. Se probó el binario extraído sin SDK en Xvfb
y Weston anidado, con apertura, edición, guardado Unicode y cierre.
También se probó `smoke_install.py` en Weston sin SDK con esa extracción
y, por separado, sustituyendo el ejecutable en una copia temporal por el
de `75a1888`. Ambos informaron Wayland, Qt 6.8.2, x86_64 y código cero.
Falta comprobar la resolución de dependencias, instalación, lanzamiento
en Hyprland y desinstalación en un equipo con Omarchy.
