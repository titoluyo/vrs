# Ctrl+P mientras se recorre el proyecto

Con `dd3ece0` el selector presentaba los recientes y los eliminaba al
recibir un primer lote vacío mientras Rust buscaba archivos. Orca todavía
consultaba la primera fila. La [prueba del cierre](../close-identity/README.md)
pasaba porque solo contaba las consultas fallidas desde la pulsación de ×.

## Resultado

La [sonda adicional](../../quick_pending.py) lee los registros completos
de Qt y Orca y comprueba también la [traza de cierre](../close-identity/after.json).
En Debian x64 con Qt 6.8.2 se midieron tres sesiones independientes por
perfil y binario. Se registró la salida de texto de Orca sin sintetizador.

| Sesión del editor | Consultas fallidas a filas antes | Después | Selecciones de objetos destruidos antes y después |
|---|---|---|---|
| Xvfb con xcb | 80, 76, 80 | 0, 0, 0 | Una por sesión, después cero |
| Weston anidado con Qt Wayland sin DISPLAY | 80, 24, 24 | 0, 0, 0 | Una por sesión, después cero |

En todos los casos el lector preparó una vez cada anuncio en orden,
`1 of 1, a/nota.txt` y `1 of 1, b/nota.txt`. Tras cerrar A se mantuvieron
el botón de B, el foco y su texto modificado `xdos`. Los archivos siguieron
conteniendo `uno` y `dos`. Los [registros](runs.json) separan el piloto
del ejecutable final. Orca y la inyección de teclado se ejecutaron en Xvfb.

## Alcance

[FileRows](../../../qt/file_rows.cpp) conserva solo el primer índice
anterior mientras la búsqueda sigue pendiente sin resultados. Se oculta
y se eliminan los datos y las acciones. Las flechas y la aceptación
quedan inactivas durante esa espera. No se crea una fila al partir de una
lista vacía. El siguiente lote con resultados repuebla la fila y un
resultado vacío definitivo la elimina. La [regresión de navegación](../../../qt/navigation_test.cpp)
fallaba al invalidar el índice con la implementación anterior. Comprueba dos
lotes pendientes, la nueva selección y el fin del inventario. No se ha
comprobado que un lector lento pueda consultar cualquier otra fila retirada.
La [prueba posterior de arranque](../blank-start/README.md) elimina la
creación del botón de cierre de `Untitled-1` antes de abrir un documento.

También se comprobaron la [apertura lateral](../quick-reader/button.json),
la [retirada de recientes](history.json) y [Ctrl+Tab](cycle.json). Las
dos últimas sondas esperaban el antiguo título común. Ahora exigen la
carpeta correcta en el nombre del editor mientras ambos homónimos sigan
abiertos. Se conservan las trazas históricas y las verificaciones de
contenido, grupo, anuncios y cancelación.

## Repetición

Preparar la [sesión aislada](../orca/README.md#reproducción). Usar un
directorio nuevo por ensayo. El registro de caché se activa con `VRS_FILES=close`.

```bash
set -e
out=$(mktemp -d)
ctest --test-dir target/qt -C Release -R '^navigation$' --output-on-failure
for n in 1 2 3; do
    VRS_FILES=close sh parity/orca.sh target/qt/vrs-qt "$out/x11-$n"
    python3 parity/quick_pending.py "$out/x11-$n"
    VRS_FILES=close VRS_WESTON=$(command -v weston) \
        sh parity/orca.sh target/qt/vrs-qt "$out/wayland-$n"
    python3 parity/quick_pending.py "$out/wayland-$n"
done
```

Para probar el botón, la retirada y el cambio de pestañas, repetir
`orca.sh` con `VRS_FILES=button`, `history` y `cycle`, respectivamente.
Cada uno comprueba su propia traza. Ejecutar las sesiones en serie porque
Orca rechaza la segunda instancia concurrente.

## Verificación local

Los sufijos `history3` y `cycle3` identifican las repeticiones con las
sondas actualizadas. Dieron trazas idénticas a las primeras en ambos
perfiles. Un intento intermedio coincidió con otro lector activo y
terminó antes de lanzar el editor.

Pasaron 244 pruebas del workspace con rust-analyzer y una del laboratorio,
332 de Python y 16 de CTest. También pasaron formato, Clippy, arquitectura
y actionlint. En Xvfb y Sway anidado se comprobaron 46 pasos contra tres
referencias por perfil. Los CSV de ventana y de 324 regiones coincidieron
con los del [cambio anterior](../close-identity/README.md). Persisten las
diferencias visuales con VS Code.

Se repitieron navegación y entrada en Xvfb, Weston anidado y Wine con
FreeType. Se inspeccionó la instalación cruzada para Windows x64 con
MinGW y CXX. Se comprobó Rust sin el puente para Windows MSVC y macOS
Intel y ARM. Hubo avisos de vigilancia de rutas de rust-analyzer,
compatibilidad futura de `block 0.1.6` en macOS y servicios winebth y
winemenubuilder en Wine. Faltan las ejecuciones nativas del cambio en
Windows 11 y ambos Mac y las sesiones en equipos físicos de los cinco
destinos. La entrega intermedia reserva Actions para los hitos nativos.
