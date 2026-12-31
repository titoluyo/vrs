# 7.6G · Contexto del método de entrada en Wayland

**Resultado parcial.** Con el editor de `ecf7cea`, el método de entrada
seguía recibiendo la primera línea con cursor y ancla en cero tras
seleccionar, moverse a otra fila y deshacer. El documento guardado era
correcto. Ahora Qt recibe una actualización cuando cambia el texto o la
selección de la vista enfocada. El puente entrega el texto y ambas posiciones
como una sola unidad. El contexto abarca como máximo 4000 bytes UTF-8 y los
extremos de la selección se expresan en unidades UTF-16 relativas a ese
fragmento. La posición absoluta y la selección real se conservan en Rust.

## Observación del compositor

La [sonda de Rust](../../wayland-ime/src/main.rs) usa el protocolo
`input-method-v2` con Sway 1.10.1 en Debian 13 x64. Qt usa
`text-input-v3`. Los dos son clientes Wayland en un compositor privado
sin XWayland ni IBus. El teclado del compositor se controla desde Xvfb.
La sonda solo compone entradas sintéticas. No captura el teclado ni muestra
un panel. La prueba acredita la comunicación con Sway anidado y queda
pendiente reproducirla con el IME del escritorio físico.

Se hicieron [tres repeticiones por perfil](runs.json). Las versiones de las
bibliotecas se contrastan mediante SHA-256 con la
[prueba de sustitución dinámica](../runtime/README.md). La columna de la
derecha corresponde al mismo ejecutable con ambas versiones.

| Observación en el método de entrada, cursor y ancla en bytes | [Control 6.8.2](control.json) | [Cambio 6.8.2](new.json) y [6.10.3](other.json) |
|---|---|---|
| Seleccionar foo, componer 日 y cancelar | 0, 0 | 3, 0 |
| Fin de la línea `foo café 🌍` | 0, 0 | 14, 14 |
| Deshacer el reemplazo de 🌍 por 月 | 0, 0 | 14, 10 |
| Segunda fila, selección hacia delante | Primera fila, 0, 0 | Últimos 4000 bytes, 4000, 0 |
| Segunda fila, selección hacia atrás | Primera fila, 0, 0 | Primeros 3997 bytes, 0, 3997 |

La fila de 8004 bytes comienza con `q`, contiene 800 repeticiones de
`東京🌍` y termina con `終`. El byte 4000 cae dentro del último emoji de
la primera ventana. Se excluye el carácter incompleto. Cada informe incluye
la longitud y el hash de los fragmentos entregados. Las nueve ejecuciones
conservaron los bytes originales al cancelar y tras cada deshacer, incluidos
ambos CRLF. Los dos guardados intermedios contienen `曰 café 🌍` y
`foo café 月`, respectivamente.

### Diferencia abierta al confirmar

El campo `contexts` recoge las llamadas cortas a `set_surrounding_text`
enviadas por Qt. El campo `records` refleja lo que recibió la sonda. Con
ambas bibliotecas, después de confirmar un candidato del mismo ancho y
después de sustituir el emoji, Qt envió el texto nuevo y las posiciones
correctas, pero Sway aún entregaba el contexto anterior al consultar
250 ms después. El siguiente deshacer volvió a sincronizarlos.
En el código de Qt Wayland 6.8.2, `QWaylandTextInputv3::updateState`
puede enviar texto sin solicitar un nuevo `commit` cuando no cambia la
geometría. También tiene una condición específica tras solicitar un
borrado. La [prueba posterior](../composition/README.md) corrigió estos
dos casos en VRS y verificó confirmaciones consecutivas sin modificar Qt.

## Comprobaciones adicionales

- Se repitió [IBus con Cangjie 5](../IME.md) tres veces en Xvfb y tres con
  Weston anidado. Coincidieron los cinco estados del archivo y los píxeles
  del sufijo al confirmar y de la selección al cancelar. Las
  [capturas](ibus) conservan las diferencias fuera de esas regiones con el
  ensayo histórico, incluidas cabeceras y el panel de IBus.
- Coincidieron las señales de los 46 pasos con las tres referencias por
  sesión de X11 y Sway. Los [hashes](checks.json) identifican la compilación
  local sobre `ecf7cea` y los mismos resultados por región y trazas P05 que
  en el ensayo previo. Los seis casos aún son parciales.
- Pasaron 142 pruebas de Rust con rust-analyzer, 15 de CTest y los controles
  de entrada, Orca, AT-SPI y geometría a cuatro escalas en Linux. Se comprobó
  Rust sin el puente para macOS Intel y Apple Silicon y Windows MSVC. La
  compilación cruzada GNU x64 incluyó CXX, Qt y el adaptador de entrada.
  En [Wine 10 con FreeType](wine.json) pasaron 23 pruebas del puente,
  14 de Qt y tres ciclos de recuperación. Falta ejecución nativa en
  Windows 11 y macOS. Persisten avisos de rutas temporales en rust-analyzer,
  de NTLM en Wine y de compatibilidad futura de `block 0.1.6` en macOS.

## Repetición

Para reproducir el ensayo original usar la revisión `dbcacfe`. La
[versión actual](../composition/README.md) incluye más confirmaciones.

Usar las [dependencias de Sway](../sway/README.md) en una cuenta de pruebas.
La [prueba](../../wayland_ime.py) requiere un directorio nuevo y un Xvfb
privado. La sonda tiene su propio workspace y no se instala con el editor.
Se puede añadir `--qt /ruta/al/Qt` con una distribución de confianza que
contenga `lib` y `plugins`, como en el ensayo de sustitución.

```sh
export CARGO_TARGET_DIR="$PWD/target/ime-lab"
manifest=parity/wayland-ime/Cargo.toml
cargo build --locked --manifest-path "$manifest"
cargo fmt --manifest-path "$manifest" -- --check
cargo clippy --locked --manifest-path "$manifest" --all-targets -- -D warnings
for n in 1 2 3; do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/wayland_ime.py target/qt/vrs-qt \
        "$CARGO_TARGET_DIR/debug/vrs-ime-probe" "target/prueba-ime-$n"
done
python3 -m unittest discover -s parity -p test_wayland_ime.py
```
