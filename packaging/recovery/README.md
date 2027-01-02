# Avisos del ejecutable de recuperación

[Restauración sin el paquete de Qt](RESTAURAR.md)

Quince crates del grafo normal de vrs-desktop en Linux publicaron su
licencia en Cargo sin incluir el archivo de texto en la descarga. Estos
avisos proceden del repositorio de cada dependencia. Los nombres de las
carpetas corresponden a git.sha1 en .cargo_vcs_info.json. El empaquetador
comprueba esa revisión antes de incluirlos. Una actualización sin aviso
coincidente requiere una nueva revisión.

| Fuente original | Paquetes |
|---|---|
| [AccessKit](https://github.com/AccessKit/accesskit/blob/405d578cdfd8496ee79020d24cfaac8c29a8a48f/LICENSE-APACHE) | accesskit, accesskit_atspi_common, accesskit_consumer, accesskit_unix, accesskit_winit |
| [atspi](https://github.com/odilia-app/atspi/blob/f7976706c3c8cff7117fd50d64b4f14693e81e72/LICENSE-MIT.txt) | atspi-proxies |
| [egui](https://github.com/emilk/egui/blob/1669e52a7ccfc3489c1b0999b9ed48894a0b3887/LICENSE-MIT) | ecolor, eframe, egui, egui-winit, egui_glow, emath, epaint |
| [profiling](https://github.com/aclysma/profiling/blob/8271551172eb6fa4cba47369aedd93790c623df9/LICENSE-MIT) | profiling |
| [zbus](https://github.com/dbus2/zbus/blob/25876f399b068749c337374505c35e92dc9e5872/LICENSE-MIT) | zbus_xml |

El archivo MIT de zbus no contiene una línea de titular. Se conserva tal
como fue publicado. Revisar las atribuciones y los demás requisitos antes
de distribuir fuera del laboratorio. Los avisos pertenecen al material
de recuperación y no se incorporan al grafo de Qt.

## Recuperación multiplataforma

La [revisión posterior](../../parity/phase76g/notices/README.md) amplió el
inventario a los destinos de macOS y Windows. El empaquetador usa la
revisión de Cargo y conserva los bytes de cada aviso. Los enlaces siguientes
corresponden a los archivos de origen del material adicional.

| Paquetes | Revisiones y documentos |
|---|---|
| read-fonts 0.22.7 | [Apache](https://github.com/googlefonts/fontations/blob/0e1ae54b7e55fe61b509883480b0bc765475c1c2/LICENSE-APACHE) y [MIT](https://github.com/googlefonts/fontations/blob/0e1ae54b7e55fe61b509883480b0bc765475c1c2/LICENSE-MIT) |
| clipboard-win 5.5.1 | [Boost 1.0](https://github.com/DoumanAsh/clipboard-win/blob/f5c82a7986ab40b61fc11969cdc10a243e73c175/LICENSE) |
| block2 0.5.1 y objc-sys 0.3.5 | [MIT](https://github.com/madsmtm/objc2/blob/4fc083f1c6d6784577e38b0ee8dbd344481e2fd2/LICENSE.txt) |
| objc2 0.5.3 | [MIT](https://github.com/madsmtm/objc2/blob/5237cbf081d04ef75a1f6a207b4018e7c1ae7438/LICENSE.txt) |
| objc2-app-kit y objc2-foundation 0.2.2 | [MIT](https://github.com/madsmtm/objc2/blob/e282618be4c3a3b9542957e0c8540e9588472ce8/LICENSE.txt) |
| dispatch2 0.3.1 | [Referencias y nota sobre el SDK](https://github.com/madsmtm/objc2/blob/8852b424193ca41602281b3d7540d7c8ed51e49a/LICENSE.md) |
| objc2 0.6.5 | [Referencias y nota sobre el SDK](https://github.com/madsmtm/objc2/blob/d7d2fa23ceaa5e6096c923b081040e5d81b3b9df/LICENSE.md) |
| objc2-encode 4.1.0 | [Referencias y nota sobre el SDK](https://github.com/madsmtm/objc2/blob/8d214f5477365ffcbcbb7de058c86ed9a518efb7/LICENSE.md) |
| objc2-app-kit, objc2-core-foundation, objc2-core-graphics, objc2-foundation y objc2-io-kit 0.3.2 | [Referencias y nota sobre el SDK](https://github.com/madsmtm/objc2/blob/7b1abfd750a2cacaea71d6a56ecfb83cb7de560b/LICENSE.md) |

Los cuatro archivos LICENSE.md de objc2 remiten a textos externos y
explican dudas sobre material derivado de los SDK de Apple. Se marcan para
revisión. [dispatch 0.2.0](https://github.com/SSheldon/rust-dispatch/tree/82d6c7a5b75dc0c71c3f46f87bb6c16a476f7748)
declara MIT y carece del aviso en la descarga y en la raíz de esa revisión.
Queda pendiente conseguir el texto aplicable y confirmar la atribución.

## Paquetes sin revisión de Cargo

La descarga de `winapi-x86_64-pc-windows-gnu 0.4.0` para el ensayo MinGW
no incluye `.cargo_vcs_info.json`. El [registro](legacy.json) vincula la
huella de la descarga en Cargo.lock con una revisión verificada y los
bytes de sus dos avisos. Se verificaron los archivos de la crate contra
la [carpeta de origen](https://github.com/retep998/winapi-rs/tree/9497609ef44cc9bcd16cd2411c0ee6ccaf5483aa/x86_64).
Los avisos [MIT](https://github.com/retep998/winapi-rs/blob/9497609ef44cc9bcd16cd2411c0ee6ccaf5483aa/LICENSE-MIT)
y [Apache 2.0](https://github.com/retep998/winapi-rs/blob/9497609ef44cc9bcd16cd2411c0ee6ccaf5483aa/LICENSE-APACHE)
proceden de la raíz de esa revisión. El
[cambio posterior](https://github.com/retep998/winapi-rs/commit/fa4e2c5a6dc495c71e6031bdde2e52870ebf6fdf)
que añadió los avisos a la subcarpeta también modificó el texto MIT.

El inventario sin conexión usa esta excepción únicamente si faltan los
avisos y los metadatos de revisión. Exige coincidencia de nombre, versión,
repositorio, origen del registro y suma en Cargo.lock. Una discrepancia
de identidad deja la entrada pendiente. Un aviso ausente, añadido o
modificado en la revisión verificada detiene la generación. El campo
`upstream` identifica la revisión cotejada. El
[procedimiento de verificación](../../parity/phase76g/notices/README.md#verificación-de-winapi)
distingue el cotejo de la descarga de las comprobaciones de cada ejecución.
