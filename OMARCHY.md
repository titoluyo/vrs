# Omarchy · Validar 7.6G y entregar los resultados

Empieza por **1–4** en tu escritorio físico. Si tienes poco tiempo, entrega
esas pruebas y marca el resto como pendiente. El paso 5 comprueba a mano
el último cambio de grupos. El 6 reúne pruebas adicionales. Al final hay
una [plantilla de entrega](#7-qué-compartir) y un [prompt](#8-prompt-para-la-siguiente-llm).

**Precaución en egui sobre Linux.** Con texto seleccionado, abre
Extensiones con F1, escribe `extensiones` y pulsa Enter. Al soltar
Mayús antes de X, [Ctrl+Mayús+X puede cortar la selección](parity/phase76g/release-order/README.md).
Si ocurre, deshaz el corte antes de guardar y revisa el portapapeles.

## 1. Equipo y software

Usa una terminal **Bash en Hyprland** como usuario normal de Omarchy
sobre Arch Linux x86_64. Si usas fish o zsh, ejecuta `bash` antes de empezar.
Mantén la misma terminal para conservar las variables. Necesitas un
controlador OpenGL funcional para egui, espacio para dos compilaciones y
red para descargar fuentes y dependencias. No necesitas SSH, una cuenta
de GitHub, publicar resultados ni instalar VRS en el sistema.

| Componente | Qué usar |
|---|---|
| Rust y Cargo | Estable actual con edición 2024. El workspace no declara una versión mínima de Rust. Usa Cargo.lock. Para las dos pruebas de lenguaje añade rust-analyzer y rust-src |
| C++ y CMake | GCC con C++17, CMake ≥ 3.21 y Ninja |
| Qt | Qt 6 ≥ 6.5 dinámico con Widgets y complemento Wayland. Referencia 6.8.2 |
| Python | ≥ 3.11 para el lanzador de Arch. Referencia 3.12 para las suites del proyecto. psutil para el ensayo de rendimiento |
| Empaquetado | Git, base-devel, makepkg de pacman, bsdtar de libarchive y zstd |
| Opcionales | Orca con salida de voz, IME capaz de componer 日, dos pantallas extendidas, preferiblemente con escalas distintas |

El [ensayo de referencia](parity/phase76g/arch/README.md) usó Rust 1.101.0,
GCC 14.2.0, CMake 3.31.6, Ninja 1.12.1 y Python 3.12.14. Arch es de
actualización continua. Registra tus versiones reales y evita rebajar
paquetes. En un sistema actualizado instala lo que falte.

```bash
sudo pacman -S --needed base-devel git cmake ninja python libarchive zstd qt6-base qt6-wayland
pacman -T cargo
```

Si el último comando imprime `cargo`, falta un proveedor reconocido por
pacman. Elige **una** ruta.

- Si ya usas rustup, ejecuta el bloque siguiente sin reinstalarlo. En una
  máquina sin Rust puedes instalar antes `sudo pacman -S --needed rustup`.
- Si usas Rust de Arch, conserva ese proveedor. Los paquetes son
  `sudo pacman -S --needed rust rust-analyzer rust-src`. Omite el bloque
  de rustup y usa la versión del sistema.
- Si rustup instalado fuera de pacman funciona pero `pacman -T cargo`
  sigue imprimiendo `cargo`, haz la compilación directa del paso 3 y
  registra el empaquetado como pendiente. Evita instalar dos proveedores.

```bash
rustup toolchain install stable
export RUSTUP_TOOLCHAIN=stable
rustup component add rust-analyzer rust-src rustfmt clippy
```

## 2. Fijar la revisión y crear una carpeta de resultados

En un directorio de trabajo, para obtener una copia limpia del repositorio público

```bash
git clone --branch main https://github.com/titoluyo/vrs.git vrs-76g
cd vrs-76g
```

Si ya tienes una copia pública, entra en ella y comprueba `git status -sb`.
Con el árbol limpio usa `git switch main` y `git pull --ff-only origin main`.
No cambies de revisión entre pruebas. CMake lee tus archivos locales y
makepkg usa solo el commit. Si hay cambios locales, usa una copia nueva.

```bash
set -o pipefail
export CARGO_BUILD_JOBS=2 CMAKE_BUILD_PARALLEL_LEVEL=2
mkdir -p target
out=$(mktemp -d "$PWD/target/omarchy.XXXXXX")
printf 'Resultados en %s\n' "$out"
df -h .
{
  git rev-parse HEAD
  uname -smr
  printf 'Sesión %s, escritorio %s\n' "$XDG_SESSION_TYPE" "$XDG_CURRENT_DESKTOP"
  pacman -Q hyprland qt6-base qt6-wayland gcc cmake ninja python pacman libarchive zstd git
  rustc --version
  cargo --version
  rust-analyzer --version
  python3 --version
} 2>&1 | tee "$out/equipo.txt"
test -n "$WAYLAND_DISPLAY" && test -d "$XDG_RUNTIME_DIR" && echo 'Wayland disponible'
```

Si falta el último mensaje, abre una terminal desde Hyprland. Evita SSH,
sudo y sesiones anidadas para acreditar la prueba física. Anota a mano
versión de Omarchy, GPU y controlador, resolución y escala de cada pantalla.
Puedes consultarlas con `hyprctl monitors`. No copies identificadores ni
números de serie. Si un bloque falla, conserva el error y detén los pasos
que dependan de él.

## 3. Compilar y comprobar el escritorio

Desde la raíz, con la misma terminal. Si no dispones de rust-analyzer y
rust-src, cambia ON a OFF en VRS_TEST_RUST_ANALYZER y anota la omisión.

```bash
b=target/qt-omarchy
cmake -S qt -B "$b" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DVRS_TEST_RUST_ANALYZER=ON &&
cmake --build "$b" --parallel 2 &&
ctest --test-dir "$b" --output-on-failure 2>&1 | tee "$out/ctest.txt"
```

Se esperan cero fallos. La revisión del relevo tenía 19 pruebas con
lenguaje y 17 sin él. CTest usa también ventanas fuera de pantalla.
Ahora prueba navegación con el cliente Wayland real. Deja que las ventanas
se abran y cierren sin intervenir. La escala 2 solo afecta al comando
y se multiplica por la del escritorio.

```bash
for escala in 1 1.25 2; do
  QT_SCALE_FACTOR="$escala" "$b/navigation-test" -platform wayland \
    >"$out/nav-$escala.log" 2>&1
  printf 'factor=%s salida=%s\n' "$escala" "$?" | tee -a "$out/navegacion.txt"
done
```

Cada salida debe ser 0. Si falla, incluye el archivo nav correspondiente y
el tamaño de pantalla. No cambies la configuración global para que pase.

Para reproducir el fallo de medio mosaico en Hyprland, deja la terminal
ocupando media pantalla y repite con el factor 2. Anota la escala del
monitor, el ancho que asigna Hyprland y si la ventana invade el otro
mosaico al dividir o buscar. Una pasada a pantalla completa sirve de control.

```bash
QT_SCALE_FACTOR=2 "$b/navigation-test" -platform wayland >"$out/nav-mosaico.log" 2>&1
printf 'mosaico factor=2 salida=%s\n' "$?" | tee -a "$out/navegacion.txt"
```

## 4. Empaquetado y recuperación con egui

Con la terminal visible junto al editor, inicia el [recorrido de Arch](packaging/arch/README.md#probar-qt-y-la-recuperación-en-un-solo-comando).
Compila otra vez desde HEAD, crea un paquete local y conserva egui.
No instala nada. No redirijas la entrada del lanzador.

```bash
python3 scripts/arch_session.py --linux wayland
```

Sigue las instrucciones de la terminal para las seis ventanas. En cada una
haz clic en el texto y usa exactamente las teclas solicitadas. Guarda el
comando de repetición impreso y la ruta de `report.json`. Conserva
la carpeta completa de `target/arch`. Copia al informe solo el JSON.

Si el archivo de un paso sigue intacto al cerrar, la terminal ofrece repetir
ese paso y anota el intento en `repeats`. Un archivo modificado de otra forma
detiene el recorrido. `report.json` solo se escribe al completarlo entero.

```bash
read -r -p 'Ruta del report.json de control, sin comillas > ' informe
cp -- "$informe" "$out/control.json"
read -r -p 'Ruta del .pkg.tar.zst que sigue a --repeat, sin comillas > ' pkg
python3 scripts/arch_session.py --linux wayland --repeat "$pkg" --full-input --conflict
```

El segundo recorrido comprueba ratón, atajos y conflicto de escritura.
Cuando lo pida deja Qt abierto, vuelve a la terminal y confirma únicamente
lo observado. Copia cada nuevo informe con un nombre diferente.

```bash
read -r -p 'Ruta del nuevo report.json > ' informe
cp -- "$informe" "$out/entrada-conflicto.json"
```

## 5. Comprobar grupos y guardado a mano

Usa archivos desechables. El comando devuelve el control a la terminal
cuando cierres la ventana.

```bash
proyecto=$(mktemp -d)
seq 1 300 > "$proyecto/lineas.txt"
cp "$proyecto/lineas.txt" "$out/antes.txt"
QT_QPA_PLATFORM=wayland "$b/vrs-qt" "$proyecto" "$proyecto/lineas.txt"
```

1. Estrecha la ventana. Desplázate con la rueda hasta la línea 50.
   Divide con Ctrl+barra inversa. Abre Buscar en archivos con Ctrl+Mayús+F.
   Vuelve al segundo grupo con Ctrl+2. Repite la división hasta que aparezca
   la barra horizontal de grupos. La prueba automática llega a 15 grupos.
2. Cambia con Ctrl+1 y Ctrl+2. Comprueba que el grupo activo queda visible
   y el primero conserva su posición de lectura. Mueve la barra de grupos
   y amplía la ventana. Registra saltos, recortes, cierres o pérdida de foco.
3. En el segundo grupo pulsa Ctrl+Inicio y escribe una sola `x` minúscula.
   Vuelve al primero y guarda con Ctrl+S. Cierra una vista con Ctrl+W,
   luego la ventana. Comprueba los bytes y vuelve a abrir el archivo.

```bash
{ printf x; cat "$out/antes.txt"; } > "$out/esperado.txt"
cmp "$out/esperado.txt" "$proyecto/lineas.txt" && echo 'Guardado idéntico'
sha256sum "$out/esperado.txt" "$proyecto/lineas.txt" | cut -d' ' -f1 > "$out/hashes.txt"
QT_QPA_PLATFORM=wayland "$b/vrs-qt" "$proyecto/lineas.txt"
```

Se esperan dos hashes iguales y primera línea `x1`. Si Hyprland intercepta
una tecla, anótala junto con la distribución de teclado. Puedes usar
View → Split Editor para continuar y registrar el atajo como pendiente.

## 6. Pruebas adicionales según el equipo

Ejecuta cada prueba por separado. Si abriste otra terminal, vuelve a la
raíz y recupera los valores de `out`, `b` y `pkg`. Para conservar cada
nuevo `report.json`, repite el bloque de copia del paso 4 cambiando el
nombre de destino.

**Portapapeles e IME.** Guarda antes cualquier contenido importante.
La primera prueba reemplaza el portapapeles. Ejecuta la segunda solo si
ya puedes componer 日 en una aplicación Qt Wayland, por ejemplo con
Fcitx5 y Mozc o IBus y Anthy. Pegar el carácter no prueba composición.
No cambies variables globales del IME. Anota motor, versión, cancelación,
confirmación y posición del cursor. Consulta el [guion de IME](parity/phase76g/guided/IME.md).

```bash
python3 scripts/arch_session.py --linux wayland --repeat "$pkg" --clipboard
python3 scripts/arch_session.py --linux wayland --repeat "$pkg" --ime
```

**Accesibilidad.** Si usas Orca, comprueba la voz primero en el escritorio.
Si falta, Arch ofrece `sudo pacman -S --needed orca speech-dispatcher espeak-ng`.
Ejecuta `orca` en otra terminal solo si aún no está activo. Registra
`orca --version`. Con el proyecto temporal del paso 5 repite la navegación
entre grupos, incluidos los que quedan fuera de pantalla, sin editar.
Anota si anuncia el grupo, la selección y el foco tras cerrar. Comprueba
también la [paleta](packaging/arch/README.md#probar-la-paleta-con-orca-en-hyprland).

```bash
QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_QPA_PLATFORM=wayland "$b/vrs-qt" "$proyecto" "$proyecto/lineas.txt"
```

**Dos monitores.** Usa pantallas extendidas. Sin forzar la escala, mueve
la ventana al segundo monitor y de vuelta al primero al recibir cada
aviso. Tienes un minuto por movimiento. Se esperan salida 0 y tres líneas
con pantallas A, B, A. Si las escalas coinciden solo se acredita traslado.

```bash
QT_QPA_PLATFORM=wayland "$b/geometry-test" --monitors > "$out/monitores.jsonl"
echo "Salida de monitores $?"
```

**Rendimiento Qt.** Reserva 1280 × 800 puntos lógicos, deja la ventana
visible en el mismo monitor, sin interactuar ni compilar durante las series.
Usa una ruta nueva por repetición. Registra CPU, GPU, alimentación y modo
de energía. [Serie completa](parity/phase76g/steady/README.md) y
[avance por páginas](parity/phase76g/steady/forward/README.md).

```bash
sudo pacman -S --needed python-psutil
python3 -c 'import psutil; print(psutil.__version__)'
cmake --build "$b" --target steady-bench --parallel 2
python3 parity/steady.py "$b/steady-bench" wayland "$out/steady.json"
python3 parity/steady_pages.py --forward "$b/steady-bench" wayland "$out/avance.json"
```

Para comprobar los dos informes sin repetir las mediciones, incluso en otro
equipo, ejecuta desde la raíz del proyecto

```bash
python3 -S parity/steady_report.py "$out/steady.json"
python3 -S parity/forward_report.py "$out/avance.json"
```

Conserva los dos JSON originales. El segundo resumen separa el primer
avance de los siguientes, porque el primero desplaza aproximadamente media
pantalla. Si falla la validación, adjunta el mensaje con el SHA probado.

**Recuperación de una versión anterior.** Solo si guardaste un paquete
de confianza de otra revisión con egui distinto y su carpeta completa.
Usa el control básico del paso 4 con las mismas opciones y protocolo.
Comprueba el orden de los commits como indica la [guía de recuperación](packaging/arch/README.md#volver-a-una-versión-anterior-de-egui).

```bash
read -r -p 'Paquete anterior .pkg.tar.zst > ' previo
python3 scripts/arch_session.py --linux wayland --repeat "$pkg" --fallback "$previo"
read -r -p 'Informe nuevo de recuperación > ' retorno
cp -- "$retorno" "$out/retorno.json"
python3 scripts/compare_recovery.py "$out/control.json" "$out/retorno.json"
```

**Límites.** En Hyprland `xcb` normalmente usa XWayland. Para validar
X11 repite en una sesión X11 física, con carpeta de resultados separada,
`-platform xcb`, `QT_QPA_PLATFORM=xcb` y `--linux xcb`. No necesitas
instalar otro escritorio para entregar los resultados de Wayland.
El paquete local no acredita una instalación en otra máquina sin SDK.
Las series Qt no sustituyen la comparación con egui y VS Code en el mismo
equipo. Para declarar paridad siguen vigentes los [criterios de G](FASE76.md#evidencia-exigida).

## 7. Qué compartir

Revisa la carpeta indicada por `echo "$out"`. Adjunta los archivos de las
pruebas realizadas. Borra de las copias compartidas usuarios, rutas privadas,
credenciales, nombres de equipos y datos personales. No envíes todo target,
paquetes, session.json, el historial del terminal o capturas del escritorio.

- `equipo.txt`, resumen de `ctest.txt`, `navegacion.txt` y solo los
  fragmentos pertinentes de los registros fallidos.
- `control.json`, `entrada-conflicto.json` y los informes de portapapeles,
  IME y retorno disponibles. Conserva el contenido original de report.json.
- `hashes.txt`, `monitores.jsonl`, `steady.json` y `avance.json` si existen.
- Completa esta ficha. Si el lanzador se interrumpe antes de crear el JSON,
  bastan el comando, número de ventana, error y pasos para reproducirlo.

```text
SHA probado y árbol limpio o modificado =
Omarchy / Hyprland / protocolo / físico, remoto o anidado =
CPU / GPU / controlador / energía / resolución y escala por monitor =
Teclado / atajos interceptados / IME y versión / Orca y versión =
CTest / navegación 1, 1.25 y 2 =
Recuperación, conflicto, portapapeles y retorno =
Grupos, foco, desplazamiento, guardado y reapertura =
Monitores, lector y rendimiento =
Fallo, pasos, esperado, observado, frecuencia y posible pérdida de datos =
Pruebas omitidas y motivo =
```

## 8. Prompt para la siguiente LLM

> Retoma titoluyo/vrs en main desde 7.6G. Lee RELEVO.md, OMARCHY.md,
> AGENTS.md, PLAN.md, FASE76.md, PARIDAD.md y las ADR. Adjunto la ficha y
> los resultados de Omarchy. Compara el SHA probado con main y distingue
> pruebas físicas, simuladas, cruzadas y pendientes. Registra la evidencia
> anonimizada, identifica lo que falta y reproduce primero fallos de datos,
> foco, accesibilidad o escala. Verifica grupos fuera de pantalla, IME,
> recuperación y rendimiento. No cuentes XWayland como X11 nativo.
> Conserva modelo y servicios en Rust, Qt 6 Widgets con CXX y egui como
> recuperación hasta acreditar G en Linux X11 y Wayland, macOS Intel y
> Apple Silicon y Windows 11. Continúa hasta 7.6H solo si se cumplen sus
> criterios. Por etapa prueba localmente, documenta diferencias, usa
> noreply, haz commit y push a main y verifica SHA y CI. Reserva Actions
> para validaciones nativas importantes dentro del presupuesto autorizado,
> sin cambios de facturación. Informa en español y pide solo la intervención
> imprescindible. No presentes resultados ausentes como pruebas superadas.
