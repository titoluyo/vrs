# 7.6G · Explorador y archivo activo

## P04 · Apertura desde Ctrl+P

Las capturas mostraban que al aceptar `c.txt` el editor abría la pestaña
pero la carpeta `src` seguía plegada. La prueba de navegación fallaba al
exigir cuatro filas después de Enter. Cancelar conservaba las tres filas
y el archivo anterior.

Ahora el [proyecto](../../../crates/app/src/project.rs) descubre los
antecesores bajo su raíz y agrega las listas nuevas juntas al encontrar
el archivo. Se vuelven a leer los directorios sin la entrada buscada.
Una ruta externa o ausente no despliega ramas parciales. Si una carpeta
cambió a enlace se evita leer la nueva ubicación en la comprobación previa.
La verificación y la lectura son operaciones separadas.

El [puente](../../../crates/qt-bridge/src/navigation.rs) localiza la
fila por ruta nativa y valida la generación al recibir acciones.
Editar un archivo después de plegar su carpeta a mano no vuelve a
desplegarla. Una nueva ruta, incluso tras guardar como, vuelve a comprobarse.
Qt conserva la visibilidad de la barra y la vista lateral elegida.
Se ajustó la sangría de cada nivel de 16 a 8 píxeles lógicos.

### Diferencia frente a las tres referencias del mismo perfil

Porcentaje de píxeles distintos al aceptar la búsqueda en P04. Se usó
[la serie anterior](../recent/README.md) como control de VRS. Los metadatos
registran la revisión base `7ac0172` y el hash del ejecutable con los cambios.

| Perfil | Barra anterior | Barra actual | Ventana anterior | Ventana actual |
|---|---:|---:|---:|---:|
| [X11 en Xvfb](x11/regions.csv) | 5,397 | 2,660 | 10,010 | 9,414 |
| [Wayland en Sway anidado](wayland/regions.csv) | 5,398 | 2,664 | 10,071 | 9,476 |

- X11. [Captura](x11/open.png), [diferencia](x11/diff-open.png),
  [traza](x11/trace.json) y [46 pasos](x11/results.csv).
- Wayland. [Captura](wayland/open.png), [diferencia](wayland/diff-open.png),
  [traza](wayland/trace.json) y [46 pasos](wayland/results.csv).

Los 46 pasos pasaron las comprobaciones de estado frente a los tres
controles de cada perfil. Los seis casos siguen parciales. Aún difieren
el encabezado del explorador, el foco después del clic simple, la paleta,
el contenido del editor vacío y otras zonas de la ventana. La
[serie posterior de P02](keys/README.md) corrige el foco del clic simple
y separa la selección de la navegación con flechas.

### Pruebas

Pasaron 130 pruebas Rust con rust-analyzer, una del laboratorio, 92 de
Python, formato, Clippy, arquitectura, actionlint y 15 pruebas de CTest.
En Linux pasaron diez pruebas Qt y cuatro escalas por perfil en Xvfb
y Weston anidado. Se comprobaron la cancelación de Ctrl+P, la apertura,
el foco, el plegado manual y la barra oculta. Rust cubre también ramas
nuevas, generaciones obsoletas, Unicode y dos rutas no UTF-8 que producen
la misma etiqueta en Unix.

Se comprobó Rust sin CXX para macOS Intel, Apple Silicon y Windows MSVC.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.
La compilación cruzada de Windows GNU incluye Qt y CXX. Bajo [Wine 10](wine.json)
pasaron las 19 pruebas del puente y 14 de Qt, con nueve cierres normales en
la recuperación. Wine registró una excepción anidada en la pila de señales
sin identificar aquí el ejecutable y hubo avisos de vigilancia de rutas
temporales. Queda la validación nativa en las tres plataformas fuera de
Linux y la gráfica en los escritorios físicos.
