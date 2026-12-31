# 7.6G · Guardar al confirmar una edición desde F1

En el [ensayo anterior](../line-commands/README.md) hubo un guardado
intermitente en egui. En `50f6dea` se reprodujo un fallo con el mismo
síntoma al entregar Intro y Ctrl+S en un solo fotograma. La paleta
bloqueaba la entrada del editor y dejaba de procesar las teclas al
llegar a Intro. Se insertaba la línea en memoria, quedaba el asterisco
en el título y el archivo conservaba sus bytes anteriores. La traza
original carece de eventos por fotograma para atribuirle la misma causa.

En el piloto se usó `xdotool key --delay 1 Return ctrl+s`. En 10 de
11 casos por perfil seguían pendientes los cambios a los 550 ms.
Se registró el título y se hizo una segunda pulsación de diagnóstico.
En los 20 casos se guardaron entonces los bytes correctos. En el ensayo
estricto se envía un solo Ctrl+S y se esperan hasta cuatro segundos.
El egui anterior falló en `above_first` tanto en Xvfb como en Sway anidado.

## Corrección de la versión de recuperación

El [adaptador de egui](../../../crates/desktop/src/commands.rs) comprueba
que la elección se confirmó con el teclado y que la acción de edición
cambió la revisión. Consulta el [lote original](../../../crates/desktop/src/input.rs)
porque el campo de texto puede haber consumido Escape. Solo recupera
el atajo de guardar del registro de Rust si sigue inmediatamente a Intro.
Se permiten las liberaciones de teclas entre ambos. Perder el foco,
cancelar o intercalar texto u otra acción impide ese guardado.
Se mantiene el flujo de guardado habitual con sus controles de conflictos.

La [prueba de Rust](../../../crates/desktop/src/tests.rs) entrega ambos
eventos en el mismo fotograma y comprueba en disco el contenido Unicode
con CRLF. Falló con la implementación anterior. La prueba gráfica usa
un intervalo breve para provocar la agrupación de eventos. El compositor
puede separarlos. El intervalo solicitado a xdotool no mide la latencia
del editor.

## Repetición

Preparar el [entorno de Linux](../../README.md) con una copia de confianza
de cada ejecutable en release. En el contenedor aislado se añadió
`--container` solo a la ejecución de Code.

```bash
set -e
cargo test --locked -p vrs-desktop palette_
out=$(mktemp -d)
probar_guardado() {
    local app=$1 bin=$2 nombre=$3
    shift 3
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py "$app" "$bin" "$out/$nombre" --line-palette --rapid-save "$@"
    cmp "$out/$nombre/states.json" parity/phase76g/insert-line/reference.json
}
for profile in x11 wayland; do
    flags=()
    if [[ $profile == wayland ]]; then flags+=(--wayland); fi
    for round in 1 2 3; do
        probar_guardado code "$CODE" "$profile-code$round" "${flags[@]}"
        probar_guardado vrs target/release/vrs-desktop "$profile-vrs$round" "${flags[@]}"
    done
    probar_guardado qt target/qt/vrs-qt "$profile-qt" "${flags[@]}"
done
```

## Resultados en Linux x64

En cada recorrido se guardaron la línea insertada, la marca del cursor
y los dos pasos de deshacer. Se compararon los estados y los bytes finales
con la [referencia](../insert-line/reference.json). Los [resultados](samples.json)
identifican los ejecutables por SHA-256 y los casos pendientes del piloto.
Las cantidades de la tabla cuentan casos con cuatro guardados correctos
por caso y sin reintentar Ctrl+S.

| Sesión | VS Code 1.151.1 | Qt 6.8.2 | egui corregido |
|---|---|---|---|
| X11 en Xvfb | 33/33 | 11/11 | 33/33 |
| Wayland en Sway anidado | 33/33 | 11/11 | 33/33 |

El control general de egui superó los 46 pasos contra las tres
referencias de cada perfil. Se calcularon las 46 diferencias de ventana
y las 324 regionales por perfil. Persisten diferencias visuales.
El registro de las sesiones incluye avisos de cierre de las conexiones
X11 y Wayland tras finalizar el recorrido.

Dos empaquetados de los mismos ejecutables produjeron archivos idénticos.
El manifiesto local identifica el commit base `50f6dea`. La huella de
egui distingue la compilación con la corrección. Los [guardados de
recuperación](recovery.json) de Qt, egui y Qt en ese orden coinciden
con los controles de [X11](../x11-recovery.json) y
[Weston anidado](../wayland-recovery.json). Los seis procesos salieron
con código cero. Estos paquetes de prueba se usaron dentro del workspace.

Pasaron formato, Clippy, arquitectura, actionlint, 244 pruebas de Rust
del workspace, una del laboratorio, 328 de Python y 16 de CTest.
Durante la ejecución concurrente de las sesiones gráficas y la compilación
cruzada, `lsp::tests::real_server` agotó sus 40 segundos. La repetición
del workspace con menos carga pasó con el mismo límite, incluida la
integración de Qt con rust-analyzer. Persisten avisos de notify sobre
rutas inexistentes.

Se comprobó Rust sin el puente para Windows MSVC y ambos Mac, con el aviso
de compatibilidad futura de `block 0.1.6` en macOS. Los tres casos de la
paleta compilados con MinGW pasaron bajo Wine con avisos de winebth y
winemenubuilder. Quedan por comprobar los atajos en hardware real de los
cinco destinos y la ejecución nativa en Windows 11 y ambos Mac.
Esta entrega intermedia reserva Actions para los hitos multiplataforma.
