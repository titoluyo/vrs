# Recuperación después de los cambios de grupos

Se instalaron los [candidatos internos de 4c826fd](packages.json) en
Debian 13.8 x64 sin SDK, primero con [egui de la misma revisión](current.json)
y después con el [paquete anterior](previous.json) de
[9dcced9](../../scroll/track/split-packages.json). Qt y el egui anterior
son los ejecutables medidos en el [piloto de rendimiento](../../compare-groups/README.md).
El egui recompilado incluye los cambios del servicio de lenguaje de
`ee03a32`. Se conservaron los dos índices originales por separado.

Se usó la imagen local de la [receta de Debian](../../../../packaging/debian13/Dockerfile)
con identificador `sha256:590cb898c17ae90fa9d772ff71f8ef6aeac3132c18aad6eaa3e8d7f644971bbe`.
Se omitió la reconstrucción de la imagen y se desactivó su descarga.
Cada contenedor nuevo tuvo solo red local de bucle invertido, usuario
65534, raíz de solo lectura y un directorio temporal en memoria.

Cada combinación ejecutó Qt → egui → Qt dos veces, una con edición de
un archivo Unicode de 400 líneas CRLF y otra con corte, deshacer, foco y
pegado. El portapapeles se utilizó dentro de Qt. Entre programas se
transfirieron solo los bytes guardados. El [control automático](../../../../scripts/test_group_recovery.py)
recalcula los hashes desde los casos de entrada y comprueba el ejecutable
de cada paso, el orden y los cierres.

| egui | Xvfb xcb | Weston anidado | Cierres normales de edición |
|---|---|---|---:|
| 4c826fd | 2 recorridos | 2 recorridos | 12 |
| 9dcced9 | 2 recorridos | 2 recorridos | 12 |

Los diagnósticos de Qt reubicado pasaron con offscreen, xcb y wayland.
Offscreen avisó sobre propagateSizeHints. Los dos empaquetados de los
mismos binarios dieron archivos idénticos. Esto no comprueba dos
compilaciones independientes ni reemplaza la sesión física. Los archivos
comprimidos permanecen fuera del repositorio. Sigue pendiente disponer
de una recuperación descargable y revisar las condiciones de distribución
antes de retirar egui.

## Repetición

Conservar el directorio del par anterior y verificar su índice. Desde la
raíz, con las [dependencias de construcción](../../README.md#repetición-en-debian-13-x64)
y Docker para Linux, usar rutas nuevas. La receta normal construye la
imagen y puede obtener versiones más recientes de Debian.

```bash
set -eu
: "${ANTERIOR:?Indicar el directorio del par anterior}"
cmp "$ANTERIOR/packages.json" parity/phase76g/scroll/track/split-packages.json
cmake --build target/qt --target vrs-qt --parallel 2
cmake --install target/qt --prefix target/instalacion-grupos
python3 scripts/check_install.py target/instalacion-grupos
cargo build --release --locked -p vrs-desktop
for n in 1 2
do
    python3 scripts/linux_candidate.py target/instalacion-grupos target/release/vrs-desktop "target/grupos-$n"
done
diff -qr target/grupos-1 target/grupos-2
bash packaging/debian13/check.sh target/grupos-1 --clipboard >target/actual.json
bash packaging/debian13/check.sh target/grupos-2 --clipboard --fallback "$ANTERIOR" >target/anterior.json
```

## Respaldo anterior sin Qt

El [informe de recuperación independiente](isolated.json) corresponde
al Qt de `4c826fd` y al egui de `9dcced9`. El lanzador envía al contenedor
el par actual y **solo** packages.json y vrs-desktop.tar.gz del respaldo.
Se comprueba la huella del [índice anterior](../../scroll/track/split-packages.json)
antes de restaurar egui. Cada perfil recibe una copia de esa instalación.
Se verifica de nuevo su manifiesto y contenido. Si la copia está dañada
el ensayo falla aunque el paquete de egui actual sea válido.

Conservar ambos directorios fuera del contenedor e indicar en ACTUAL
el par de candidatos y en RESPALDO el directorio del respaldo anterior.
Esta huella solo vale para el índice de `9dcced9` usado aquí.

```sh
bash packaging/debian13/check.sh "$ACTUAL" --clipboard --standalone "$RESPALDO" \
  47aa3faa8e5888ffae3705110113c7fe9e4ca1c7318df008dcd1c6c0f7b27a41
```

Se reutilizó la imagen local indicada arriba con la descarga desactivada.
La comprobación de edición y la de portapapeles pasaron tanto en Xvfb
como en Weston anidado. Los doce cierres fueron normales. La repetición produjo un informe idéntico byte por byte. El informe
coincide con el del par anterior completo salvo por el indicador
`rollback.standalone`. Se conserva `--fallback` para verificar también
el archivo de Qt anterior cuando esté disponible.
