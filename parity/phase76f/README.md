# 7.6F · Servicios en las dos ventanas

Linux x64, Xvfb a 96 ppp y 1280 × 800, renderizado por software.
Binarios release sobre la revisión base `c40d829`. Qt 6.8.2, CXX
1.0.206 y Rust con rust-analyzer 1.101.0. El [perfil Qt](x11/meta.json)
registra el SHA-256. El SHA-256 de egui fue
`a9af1738a2942c603eb9e909d17b046b774f2af4fb1d0c2933b0766c491b4461`.

## Mismo proyecto en ambos ejecutables

[El recorrido](../services.py) crea dos copias de un proyecto sintético,
verifica los archivos de partida, carga la extensión local
[Aurora](../../examples/aurora) y usa eventos X11 con ambos binarios.

| Acción | Qt Widgets | egui |
|---|---|---|
| Abrir main.rs y expandir hola con Tab | [Fragmento](qt/snippet.png) | [Fragmento](egui/snippet.png) |
| Guardar y buscar saludo en la carpeta | [Consulta](qt/search.png) | [Consulta](egui/search.png) |
| Abrir la coincidencia en lib.rs y copiar la selección | [Resultado](qt/result.png) | [Resultado](egui/result.png) |
| Cerrar la búsqueda y abrir Extensiones | [Catálogo](qt/extensions.png) | [Catálogo](egui/extensions.png) |

Las [trazas de Qt](qt/steps.json) y [egui](egui/steps.json) coinciden
en los hashes de los cinco archivos en los cuatro pasos. El portapapeles
contenía exactamente `saludo` en ambos casos. La única escritura esperada
fue la de main.rs con CRLF, cuatro espacios y `println!("Hola 🌍");`.
SHA-256 final `61da77208ef81150cd298e8807bbdf938a279dd31861994b3d8796be273fdc60`.
Qt inicia la búsqueda al dejar de escribir y abre la coincidencia con
Enter. En egui Enter inicia la búsqueda y se elige con clic. Los paneles,
la disposición, el texto y los colores predeterminados difieren. Estas
capturas comparan los dos adaptadores del proyecto.

## Casos adicionales

- [Búsqueda](../../qt/search_test.cpp) cambia de archivo a carpeta,
  sigue resultados en ambos sentidos, encuentra un documento sin guardar
  y cancela un trabajo de 5 000 coincidencias. El servicio limita la lista
  a 2 000. Busca texto exacto. Quedan pendientes el reemplazo, las opciones
  de coincidencia y los resultados agrupados de VS Code.
- [Extensiones](../../qt/extensions_test.cpp) comprueba el fondo del tema,
  la conservación del tema ante un error, los fragmentos, el historial,
  el campo seleccionado y la restauración de colores. La [prueba de
  Rust](../../crates/qt-bridge/src/tests.rs) importa un manifiesto con
  entrada JavaScript y comando. La entrada sigue desactivada y el comando
  queda fuera del registro. El resaltado léxico cubre Rust.
- [Lenguaje](../../qt/language_test.cpp) usa un proyecto temporal de Cargo
  y rust-analyzer real. Se muestran y recorren problemas, se acepta una
  sugerencia después de un emoji y F12 llega a la definición de saludo.
  El puente descarta una consulta al editar y rechaza filas antiguas.
  El servidor se detiene al cambiar de raíz. Queda por medir la latencia
  del sondeo y de sincronizar textos grandes.
- Las siete pruebas Qt pasaron con offscreen, X11 sobre Xvfb y Wayland
  sin DISPLAY en el cliente con Weston anidado. Se repitieron dos arranques
  de Xvfb que fallaron antes de conectar el cliente. El servidor de lenguaje
  emitió un aviso de notify por una ruta ausente durante las pruebas.

## Control de paridad

El control egui completó los 46 pasos. Las seis trazas y 43 capturas
coincidieron con 7.6E. Variaron el texto del panel P01 y el parpadeo de
los cursores de P04 y P06. Para Qt consultar las [capturas y trazas](x11),
[diferencias](diff), [medidas completas](results.csv) y
[regiones](regions.csv) frente a las tres referencias de VS Code.
Los 46 pasos coinciden en los campos verificados con cada referencia.
Hay 324 medidas regionales. La mediana de píxeles RGB distintos fue
del 11,14 % frente a la referencia 1. La mayor diferencia sigue en
la tabla de atajos P06 con 78,45 % frente a una variación máxima
del 0,92 % entre referencias. Los seis casos siguen parciales.
Se mantienen las diferencias de composición y accesibilidad de
[7.6E](../phase76e/README.md).

## Repetición

Usar los [requisitos de X11](../README.md), el [SDK de Qt](../../qt/README.md)
y directorios nuevos. El script limita los eventos a su Xvfb privado.

```sh
cargo build --locked -p vrs-desktop --release --features native-probe
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build target/qt --config Release --parallel 2
ctest --test-dir target/qt -C Release --output-on-failure
python3 parity/services.py vrs target/release/vrs-desktop target/servicios-egui
python3 parity/services.py qt target/qt/vrs-qt target/servicios-qt
python3 parity/x11.py qt target/qt/vrs-qt target/servicios-x11
for n in 1 2 3; do
  python3 parity/check_state.py target/servicios-x11 parity/linux/ref$n --qt-input
done
python3 parity/compare.py target/servicios-diff target/servicios-x11 parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
python3 parity/regions.py target/servicios.csv target/servicios-x11 parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
```
