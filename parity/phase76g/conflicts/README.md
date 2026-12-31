# 7.6G · Guardado desde dos ventanas

Una prueba contra `3fd8204` abrió el mismo archivo en dos espacios de trabajo
independientes. Ambos sustituyeron un emoji y conservaron el CRLF. La primera
ventana guardó. La segunda eligió guardar al cerrar. El resultado fue
`Ok(Outcome { effect: Exit, saved: true })` y se perdió la primera edición.

Ahora el núcleo devuelve `ExternalChange` si el contenido del archivo asociado
ha cambiado o si se borró. En la interfaz se puede guardar en una ruta
distinta. El error cancela el cierre. La ruta y el estado guardado avanzan
juntos solo tras una escritura correcta.

## Ruta reservada tras el borrado externo

En `f7214c1` el registro consultaba la ruta canónica únicamente cuando el
archivo existía. Tras un borrado externo, «Guardar como» desde otro grupo
podía adjudicar la misma ruta a dos documentos. Falló la nueva prueba
`deleted_file_stays_reserved_until_its_document_moves`.

Ahora el núcleo resuelve el directorio padre y conserva el nombre nativo
cuando falta el archivo. El registro comprueba esa identidad antes de
guardar. El documento original conserva la protección frente al borrado
externo. Al guardar ese documento en otra ruta se libera la anterior.
Se mantiene la comparación exacta del nombre ausente, sin inferir que dos
grafías distintas representan el mismo archivo.

En [Xvfb](x11-reserved.png) y [Sway anidado](wayland-reserved.png) con
Qt 6.8.2, Ctrl+P abrió `reserved.txt` con `inicial🌍` y CRLF. Se creó una
pestaña con Ctrl+N, se pegó `copia🦀` y se borró el archivo desde fuera.
En ambos perfiles el diálogo de Ctrl+Mayús+S mostró el conflicto en la
barra de estado sin recrear el archivo. Un segundo intento en
`recovered.txt` escribió exactamente los bytes UTF-8 de la copia. Tras
Ctrl+W, Ctrl+A y Ctrl+C recuperaron el original con CRLF y el foco en
la primera pestaña. [Repetir en Omarchy](../../../packaging/arch/README.md#probar-un-conflicto-entre-pestañas).

La prueba del registro incluye dos grupos, ediciones pendientes y una
ruta con `..`. La del puente cubre el error al cerrar la ventana y la
selección al reintentar. Ambas pasaron en Linux x64 y con binarios
Windows GNU x64 bajo Wine. También pasó `editing-test` en Wine. Falta
verificar los diálogos nativos en los cinco escritorios.

```sh
cargo test --locked -p vrs-workspace --test workspace deleted_file_stays
cargo test --locked -p vrs-qt-bridge save_during_close
```

## Cobertura

- [Núcleo](../../../crates/core/tests/storage.rs). Cambio de igual tamaño con
  el sello de modificación restaurado y un byte UTF-8 inválido después de
  64 KiB. Se usa una ruta con `..` y el historial desactivado. Se comprueba
  la limpieza del temporal, el reintento con los bytes originales, el
  borrado externo y el cambio de ruta tras guardar una copia.
- [Aplicación](../../../crates/app/tests/documents.rs). La segunda ventana
  conserva vista, ruta, cursor y cambios. Deshacer, rehacer, guardar una
  copia y cerrar dejan las dos versiones en disco.
- [Qt](../../../qt/editing_test.cpp). Dos ventanas con sesiones independientes.
  Tanto el atajo de guardado como la confirmación al cerrar devuelven el
  aviso. La segunda sigue abierta, la primera versión se conserva byte a
  byte y el usuario puede deshacer.
- [CLI](../../../crates/cli/tests/session.rs). Se espera a que el proceso
  hijo confirme la edición mediante `print` antes de modificar el archivo
  desde fuera. El guardado falla, el proceso permite recuperar el texto y
  devuelve un código de error al finalizar.

## Coste en Linux x86_64

AMD EPYC 9V45, Rust 1.101.0, compilación release, archivos recién escritos en
el directorio temporal del entorno. El [ejemplo](../../../crates/core/examples/measure_save.rs)
crea líneas de 16 bytes con Unicode y CRLF. Se mide abrir y, por separado,
guardar tras insertar una letra al principio. Se comprueban los bytes fuera
del intervalo. Se alternó el orden de las dos versiones en cada ronda,
con un proceso por muestra, una ronda de calentamiento y once rondas
medidas por tamaño. [Muestras en microsegundos](save.csv).

| MiB | Abrir antes (ms) | Abrir ahora (ms) | Guardar antes (ms) | Guardar ahora (ms) |
|---:|---:|---:|---:|---:|
| 1 | 0,465 | 1,009 | 1,067 | 2,142 |
| 10 | 5,418 | 10,576 | 3,707 | 14,489 |
| 50 | 28,870 | 56,090 | 21,060 | 73,964 |

Las medianas reflejan el cálculo de la huella al abrir y dos recorridos
adicionales al guardar en la misma ruta. En 50 MiB el guardado síncrono
puede bloquear varios fotogramas. Hay que repetir las medidas de interfaz
con el candidato final y estudiar la E/S en segundo plano para archivos muy
grandes. La edición por tecla y el índice progresivo no calculan huellas.

Para reproducir, copiar el mismo ejemplo en un árbol de trabajo de
`3fd8204` y ejecutar en cada árbol, alternando los binarios de release.

```sh
cargo build --locked --release -p vrs-core --example measure_save
for size in 1 10 50; do target/release/examples/measure_save "$size"; done
```

## Límites

La validación se hace al guardar en la ruta asociada. El usuario puede
elegir sobrescribir otro destino existente desde el diálogo de guardar
como. Un destino nuevo se crea sin sustituir un archivo que aparezca
durante la escritura. La [reserva entre procesos](../concurrency/README.md)
coordina los guardados de VRS. Un escritor externo aún puede intervenir
entre la última lectura y el reemplazo. Quedan pendientes el seguimiento
continuo, la resolución interactiva y las pruebas en escritorios físicos.

## Validación del cambio

Linux x64 completó 125 pruebas del workspace con las integraciones de
rust-analyzer, una del laboratorio, 92 de Python y 15 de CTest. Pasaron
formato, Clippy con y sin todas las características, arquitectura, actionlint
y la resolución con `--locked` de los seis proyectos de laboratorio. Se
ejecutaron diez pruebas Qt de eventos por perfil en Xvfb y Weston anidado
y cuatro escalas de geometría en cada uno. Se observaron avisos de vigilancia
de rutas temporales.

Las comprobaciones cruzadas de Rust para macOS Intel, Apple Silicon y
Windows MSVC excluyen el puente. Persiste el aviso de compatibilidad futura
de `block 0.1.6` en macOS. Windows GNU compiló con el puente y Qt 6.8.2.
En Wine 10 sobre Linux pasaron las dos pruebas de almacenamiento y las seis
de documentos, incluidas la ruta Unicode y la restauración de la fecha.
El [perfil sin servidor](../wine/README.md) pasó las 17 pruebas del puente
y las 13 de Qt, incluidas las dos ventanas. Quedan pendientes las pruebas
nativas con MSVC y los dos destinos de macOS.

### Recuperación con los binarios de f5ca67a

- [Paquetes internos](packages.json) y [ensayo de Debian 13.8 sin SDK](debian13.json).
  Pasaron los tres arranques reubicados, un recorrido Qt → egui → Qt en
  Xvfb y otro en Weston anidado. El inventario encontró avisos para las
  65 dependencias de Qt escritas en Rust y las 266 de egui. La revisión
  legal de la distribución sigue pendiente.
- Wine 10 con MinGW x64. Se ensayaron los mismos ejecutables en prefijos
  separados [sin servidor](wine.json) y [con rust-analyzer](wine-lsp.json).
  En el segundo perfil pasaron las 18 pruebas del puente y 14 de Qt,
  incluidas cuatro escalas. Cada perfil completó tres recuperaciones.

Los ocho recorridos reprodujeron la misma secuencia de hashes antes y
después de cada escritura. Los 24 procesos de recuperación salieron con
código cero.

**Incidencia en Wine.** En el primer intento con servidor, el programa
de pruebas de lenguaje terminó con código cero pero el lanzador agotó
sus 130 s esperando la salida capturada. Seguía vivo un proceso
`cargo.exe locate-project` en el prefijo privado de la prueba. Se cerró
ese prefijo y se repitió el ensayo completo en otro nuevo. La repetición
terminó y Wine registró de nuevo la excepción `0xc0000409` descrita en
[el diagnóstico de procesos auxiliares](../wine/LENGUAJE.md#excepción-al-terminar-un-proceso-auxiliar).
En esta repetición no se identificó el ejecutable de la excepción.
La estabilidad del cierre del servidor queda pendiente.
