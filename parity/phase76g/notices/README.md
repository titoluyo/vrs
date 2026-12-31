# 7.6G · Inventario de avisos de Rust

El [inventario](../../../scripts/cargo_notices.py) aplica el mismo destino
a los metadatos de Cargo y al árbol de dependencias normales de cada
ejecutable. Conserva por separado cada versión. Rechaza orígenes ambiguos.
El producto Qt se calcula a partir del puente de Rust. Se excluyen el
compilador, las bibliotecas nativas, las dependencias exclusivas de prueba
y los módulos C++ de Qt. Su revisión de distribución sigue pendiente.

[Resultados y huellas](summary.json) con Rust 1.101.0 en Debian 13 x64.
Los números corresponden a dependencias externas en los grafos de Cargo.
El inventario de otro destino se calcula localmente sin ejecutar sus
binarios.

| Destino | Qt | egui | Revisar en egui |
|---|---:|---:|---:|
| Linux x64 X11 y Wayland | 67 | 268 | 0 |
| macOS Intel | 67 | 197 | 9 |
| macOS Apple Silicon | 67 | 197 | 9 |
| Windows MSVC x64 | 78 | 206 | 0 |
| Windows GNU x64 de laboratorio | 78 | 207 | 0 |

Para Qt se encontraron avisos en todas las entradas. Un recuento de cero
pendientes solo indica que los controles del script no detectaron omisiones.
La licencia del producto y la distribución de las dependencias requieren
revisión independiente.

## Fallos encontrados

- Los dos archivos LICENSE de read-fonts 0.22.7 en Cargo contenían las
  cadenas `../LICENSE-MIT` y `../LICENSE-APACHE`. Ahora se incluyen los
  textos de la revisión registrada en Cargo. Se mantiene el espacio final
  de la línea 40 del archivo Apache original.
- Las dos versiones de objc2-foundation tenían código llamado `copying.rs`
  que se contaba como aviso. La comprobación excluye código, archivos
  vacíos, enlaces simbólicos y rutas relativas a otros archivos.
- Se recuperaron diez documentos de nueve revisiones. Sus identificadores
  de objeto Git coincidieron con los publicados. Ver [fuentes y límites](../../../packaging/recovery/README.md#recuperación-multiplataforma).
  En los dos destinos de Apple falta el aviso de dispatch. Otras ocho
  entradas tienen referencias a licencias y cuestiones sobre el SDK.
  Windows MSVC incorpora el aviso de clipboard-win.

## Verificación de winapi

Se recuperaron ambos avisos de `winapi-x86_64-pc-windows-gnu 0.4.0`.
La [revisión y las huellas SHA-256](../../../packaging/recovery/legacy.json)
se eligieron mediante estas comprobaciones sobre el archivo publicado.

1. Comparar la suma SHA-256 del archivo `.crate` de la caché de Cargo
   con el campo `checksum` de Cargo.lock. Leer los archivos regulares del
   tar sin normalizar finales de línea. Omitir el Cargo.toml generado y
   usar Cargo.toml.orig como Cargo.toml.
2. Obtener el [árbol recursivo](https://api.github.com/repos/retep998/winapi-rs/git/trees/9497609ef44cc9bcd16cd2411c0ee6ccaf5483aa?recursive=1)
   de la revisión candidata y comprobar que no está truncado. En
   `x86_64/` comparar las rutas que publica el manifiesto y sus objetos
   Git con los de la descarga. Se puede obtener cada identificador con
   `git hash-object --stdin` pasando el contenido original. Coincidieron
   Cargo.toml, build.rs, src/lib.rs y los 1416 archivos de lib/. El
   árbol de lib/ es `6c5c92eed868d1ffe0f3cd978be950ada2d3b0c0`.
3. Comprobar los objetos de los dos avisos de la raíz. Para LICENSE-MIT
   se obtuvo `796e929aa550bcf4840b199500b7c5bf96edcb75` y para
   LICENSE-APACHE `8dada3edaf50dbc082c9a125058f25def75e625a`.

En dos ejecuciones sin conexión los directorios fueron idénticos.
Respecto a `0406450` solo cambió el inventario de egui para MinGW.
Pasaron 151 pruebas de Rust con rust-analyzer, formato, Clippy, control
de arquitectura y 134 pruebas de Python. La verificación de avisos no
acredita funcionamiento de los binarios ni autoriza la distribución.

## Comprobaciones

Dos ejecuciones del inventario produjeron directorios idénticos. Los
[paquetes internos de Debian](packages.json) usan ejecutables de
`2beeeb0` y el empaquetador de esta entrega. Se reconstruyeron dos veces
con los mismos hashes. Se compararon con el inventario los 122 archivos
de Qt y 478 de egui, incluidos los dos índices de dependencias.

En [Debian 13.8 sin SDK](debian13.json) pasaron los tres arranques
reubicados, la recuperación Qt → egui → Qt en Xvfb y la de Weston
anidado. Los seis procesos cerraron normalmente y se recuperaron los
bytes de la primera edición. Sigue pendiente preparar y verificar las
instalaciones nativas en macOS y Windows 11. Pasaron 119 pruebas de
Python y 145 de Rust con rust-analyzer, formato, Clippy y el control de
arquitectura. El chequeo cruzado de macOS y MSVC excluyó el puente.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.

## Repetir

Usar la caché de Cargo de los destinos elegidos. El script usa los
cuatro destinos de producto por defecto. Para incluir también GNU de
Windows, desde la raíz ejecutar lo siguiente en un directorio de salida
nuevo.

```sh
python3 scripts/cargo_notices.py target/avisos \
    --target x86_64-unknown-linux-gnu \
    --target x86_64-apple-darwin --target aarch64-apple-darwin \
    --target x86_64-pc-windows-msvc --target x86_64-pc-windows-gnu
python3 -m unittest discover -s scripts -p test_cargo_notices.py
```

Cada directorio de producto contiene `dependencies.json`, los archivos
en `rust/` y `hashes.json` con rutas relativas. `summary.json` identifica
el Cargo.lock, cada índice de hashes y las entradas pendientes. Para
repetir el ensayo de instalación seguir la [guía de Debian](../debian13/README.md).
