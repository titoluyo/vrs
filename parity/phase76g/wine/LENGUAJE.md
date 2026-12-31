# 7.6G · Pruebas de lenguaje con Windows GNU bajo Wine

Se ampliaron las [pruebas en Wine](README.md) con Rust 1.101.0 para
x86_64-pc-windows-gnu. Las herramientas se instalaron en un directorio
temporal. El lanzador comprueba las cabeceras PE x64, ejecuta Cargo
sin acceso a la red, fija la ruta del servidor y anota las versiones.
La comprobación de la instalación reubicada precede a la configuración
de las herramientas Rust.

La [prueba del puente](../../../crates/qt-bridge/src/tests.rs) comprueba
que el servidor solo empieza bajo petición, que se descartan resultados
obsoletos y que cambiar de proyecto conserva el documento modificado.
La [prueba del editor](../../../qt/language_test.cpp) abre un proyecto
temporal, selecciona un diagnóstico, deshace, acepta el completado de
`saludo` después de un emoji y navega con F12 a la definición. Comprueba
que el archivo conserva sus bytes originales. Ambas pruebas utilizan el
servidor real. No se instalan extensiones ni se usa una carpeta del usuario.

## Ejecución integrada

El [informe final](language.json) registra 18 pruebas del puente sin
omisiones y los 14 casos de Qt con qwindows y FreeType. Los hashes del
puente, el editor y los ejecutables de pruebas coinciden con el
[inventario](pe.json). Se usaron las DLL originales, un prefijo nuevo
con el directorio Windows de fuentes vacío y el [límite de memoria](FUENTES.md).
Las cuatro mediciones de geometría coincidieron con el primer control.
Los tres recorridos Qt → egui → Qt dieron nueve salidas normales y los
mismos hashes de archivo que los controles de Linux. En esta ejecución
se registraron dos avisos de vigilancia de archivos. La excepción del
proceso auxiliar observada en pruebas anteriores no apareció esta vez.

## Reproducción

Tras la [construcción y preparación](README.md#repetición), añadir las
herramientas del destino con rustup. En este ejemplo `RUSTUP_HOME` solo
se modifica para la instalación aislada. No usar un directorio de salida
existente.

```sh
tools="$PWD/target/wine-rust"
triple=1.101.0-x86_64-pc-windows-gnu
RUSTUP_HOME="$tools" rustup toolchain install "$triple" --profile minimal \
  --component rust-analyzer,rust-src --force-non-host --no-self-update
(ulimit -v 16777216 && VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -noreset' \
  python3 scripts/check_wine.py target/install-win "$build" \
    "$lib"/build/vrs-qt-bridge/*/out/vrs_qt_bridge-*.exe \
    "$lib/vrs-desktop.exe" target/wine-lsp --wine wine64 \
    --rust-bin "$tools/toolchains/$triple/bin")
```

rustup en Linux no pudo consultar la versión del compilador recién
instalado. Se verificó con Wine. Los avisos de inicialización de Wine
incluyen la falta de NTLM. rust-analyzer también avisó sobre una ruta
de vigilancia inexistente.

## Excepción al terminar un proceso auxiliar

La [traza recortada](diagnostic.txt) permite distinguir los procesos.
En la sección `trace`, Wine con
`WINEDEBUG=-all,err+all,+process,+pid,+timestamp` registró que el proceso
0360 correspondía a `rustc --print sysroot`. Emitió la excepción
`0xc0000409` después de pasar la prueba del puente. La traza muestra el
proceso que falló en ese ensayo concreto.

Se ensayó en una copia temporal del transporte una petición `shutdown`
y, tras recibir la respuesta, la notificación `exit`. Los tres servidores
terminaron con código cero entre 36 y 143 ms después de la petición
(sección `three`). La primera repetición todavía emitió una excepción
en un proceso auxiliar. Se descartó la espera síncrona en el hilo de
la interfaz. El producto conserva la terminación anterior.

En dos controles externos se ejecutó el siguiente programa con el
mismo rustc para Windows en Wine. Para `control` se heredó stderr en
vez de capturarlo. Para `pipes-control` se capturaron ambas salidas.

```rust
use std::process::{Command, Stdio};
fn main() -> std::io::Result<()> {
    for _ in 0..3 {
        for reader in [true, false] {
            println!("Reading stdout: {reader}");
            let mut child = Command::new("rustc")
                .args(["--print", "sysroot"])
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .spawn()?;
            if reader {
                let data = child.wait_with_output()?;
                println!("Exit {}, read {} bytes", data.status, data.stdout.len());
            } else {
                drop(child.stdout.take());
                drop(child.stderr.take());
                println!("Exit {}", child.wait()?);
            }
        }
    }
    Ok(())
}
```

En los seis controles que leyeron la salida, rustc terminó con código
cero. Cerrando solo stdout devolvió 101 en tres intentos y registró
el error 232 de canal cerrado. Cerrando ambas salidas devolvió
`0xc0000409` en los tres intentos, sin ejecutar VRS ni rust-analyzer.
Este resultado es compatible con el cierre de canales al terminar el
servidor. No determina la causa de cada excepción ni el comportamiento
de MSVC en Windows 11. Queda abierta la comprobación nativa de los
procesos auxiliares.

## Estabilidad de la recuperación

Un intento en Wine falló al consultar una ventana auxiliar que ya había
desaparecido. Ahora la búsqueda continúa ante `BadWindow` al leer los
atributos o la geometría. Se mantienen el tiempo máximo, la comprobación
del título y el requisito de salida normal.

En un ensayo de Weston con actividad simultánea, egui guardó la letra r
en la posición del clic inicial. Al quitar esa letra los bytes coincidían
con el resultado de Qt. En otro ensayo de Wine la última ventana de Qt
no guardó la eliminación de la r en el tiempo previsto. Ambos intentos
se consideraron fallidos.

Los dos lanzadores comparten desde entonces la misma secuencia. Se
dejan 300 ms entre el clic y Ctrl+Inicio, 80 ms de retardo en xdotool y
300 ms entre atajos. El ensayo rechaza cualquier desviación de los bytes
esperados y comprueba el archivo otra vez después de cerrar el proceso.
Los tres recorridos de [X11](x11.json) y los tres de
[Weston](wayland.json) reprodujeron los informes de control íntegros.
Esto acredita la recuperación a la cadencia indicada. La entrada rápida
bajo carga sigue pendiente de diagnóstico.

Pasaron el verificador de arquitectura y las 88 pruebas de Python. Se
cubrieron la desaparición de la ventana auxiliar y la detección de una
herramienta de formato incorrecto antes de intentar ejecutarla.

En el primer intento de aplicar esta cadencia en Wine se completó el
primer recorrido. En el segundo, el archivo seguía intacto al vencer
el plazo del primer guardado de Qt. Una sonda en el mismo prefijo vio
el título y el foco a los 3,8 s, con la pantalla todavía negra a los
21 s. El contenido esperado se leyó a los 23,1 s y el proceso cerró con
código cero.

En Wine se espera ahora una señal de dibujo antes del clic. En la
pantalla privada de Xvfb de 24 bits, la sonda lee un rectángulo de
400 × 100 desde (50, 160), donde hay texto en las dos aplicaciones.
Se requieren más de ocho valores distintos de byte para descartar un
relleno uniforme. Se conceden hasta 90 s para esta señal. Se mantienen
los plazos de 20 s para esperar el archivo después del guardado y 15 s
para salir. Cada recorrido usa una copia nueva y no reenvía teclas.
`focus_ms` incluye el arranque, el ajuste de la ventana, la espera del
dibujo, una pausa de 800 ms y el clic. Esta medida sirve para revisar
el ensayo y no representa la latencia de edición en Windows 11.

## Cierre por sesión

Tras la [incidencia con Cargo](../conflicts/README.md#recuperación-con-los-binarios-de-f5ca67a)
se reprodujo la retención de un archivo mediante un servidor simulado en
Linux. Con el transporte anterior, el bloqueo del auxiliar seguía activo
cinco segundos después de terminar el servidor. El nuevo transporte crea
[un grupo por servidor](../../../docs/adr/0001-responsabilidades.md#aplicación-en-76g-al-cerrar-el-servidor-de-lenguaje).

La [prueba](../../../crates/services/src/lsp/transport/lifecycle.rs)
abre dos sesiones simultáneas, cada una con un auxiliar que retiene un
bloqueo. Comprueba que detener dos veces la primera libera su archivo,
que la segunda conserva el suyo y que al abandonar esta última también
se libera. Pasó en Linux x64 y con Windows GNU en Wine.

```sh
cargo test --locked -p vrs-services shutdown_only_releases_its_own_helpers
```

Se repitió la prueba de lenguaje de Qt con rust-analyzer tres veces
en Xvfb y tres en Weston anidado. En las seis terminó correctamente.
También pasaron 126 pruebas del workspace incluidas las integraciones,
una del laboratorio, 92 de Python y 15 de CTest. Pasaron formato, Clippy,
actionlint y el verificador de arquitectura.

El [ensayo integrado con Wine 10](sesiones.json) completó 18 pruebas
del puente, 14 de Qt y tres recuperaciones Qt → egui → Qt. Los nueve
cierres y los hashes coinciden con el control anterior. La nueva versión
no registró la excepción del ensayo anterior en esta ejecución.

Se hizo un [control de cierre adicional](cierre.json) con el mismo
`language-test.exe`, una pantalla privada de Xvfb y un prefijo Wine
exclusivo. Se mantuvieron el límite de memoria de 16 GiB, FreeType y
las variables de las herramientas Rust de la prueba integrada. Se
repitieron estos dos pasos tres veces seguidas en ese prefijo.

1. Ejecutar `wine64 language-test.exe -platform windows:fontengine=freetype`
   desde el directorio de los binarios, capturando stdout con una tubería
   y stderr en un archivo. Esperar hasta 130 s.
2. Ejecutar `wineserver64 -w` con plazo de 20 s para comprobar que la sesión
   puede terminar sin intervención. Exigir ambas salidas con código cero.

Las tres repeticiones terminaron sin excepciones registradas. La espera
de Wine duró entre 4,09 y 4,14 s. Este valor incluye el cierre del entorno
Wine y no mide el bloqueo del hilo de interfaz. Persisten avisos de
vigilancia de rutas temporales y de inicialización del entorno Wine.

Se comprobó Rust sin el puente para macOS Intel, Apple Silicon y MSVC.
Persiste el aviso de compatibilidad futura de `block 0.1.6` en macOS.
La compilación cruzada con MinGW incluye CXX y Qt. Queda comprobar el
cierre en Windows 11 con MSVC y en ambos macOS, incluido el caso de un
editor iniciado dentro de otro Job Object en Windows.
