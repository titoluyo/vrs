# P06 · Filtro de recursos de Extensiones

Con el ejemplo [Aurora](../../../examples/aurora), el
[control de Qt](../../../qt/extensions_test.cpp) fuerza una selección
tardía de «Prueba unitaria» tras buscar `HOLA`. En `2e62a6a`, enviar Intro
a la lista insertaba el fragmento oculto. Falló la comprobación del texto
y la revisión. La prueba reproduce la selección por programa, sin asumir
que se produzca al escribir normalmente.

El [adaptador](../../../qt/extensions.cpp) comprueba que la lista se
vea y que la fila esté habilitada y pase el filtro antes de aplicar el
recurso por ratón o teclado. El puente de Rust sigue validando la versión
del catálogo. Al escribir se conserva el índice persistente de la primera
fila. La búsqueda compara etiquetas sin distinguir mayúsculas.

| Acción | Resultado comprobado |
|---|---|
| Buscar sin coincidencias o solo el identificador del paquete y pulsar ↓ | El foco permanece en el filtro |
| Activar un tema oculto o un fragmento con la sección plegada | Se conservan el fondo y la revisión |
| Volver a abrir la sección | Se conserva la consulta |
| Buscar `testfn` y pulsar ↓ | Se enfoca «Prueba unitaria» |
| Repetición automática de Intro o Ctrl+Intro | Sin cambios en la revisión |
| Intro del teclado numérico | Una revisión nueva y selección de `nombre` |
| Deshacer | Se recupera el texto inicial con CRLF |

El control usa archivos temporales. También verifica la expansión con
Tab, la restauración del tema y los bytes originales del archivo en disco.
Cada paquete aporta una fila informativa, incluso si el lenguaje actual
no admite sus fragmentos. El número de paquetes excluye la opción para
restaurar el tema. Solo se importan recursos declarativos locales.

## Comparación con VS Code 1.151.1 en Linux x64

Se ejecutaron los [46 pasos](../../README.md) con tres referencias por
perfil, en Xvfb y Sway anidado. Pasaron los controles de estado con
`--qt-input`. De las 92 capturas, 80 coincidieron píxel a píxel con Qt
en `2e62a6a`. En las doce restantes solo cambió la barra lateral de P06.

En [P06/extensions](qt.png), la diferencia de píxeles RGB en la barra
lateral bajó del 6,60 % al 3,48 % en ambos perfiles. El
[desglose](sidebar.csv) usa la región de 304 × 733 desde (48, 35)
de [regions.py](../../regions.py), sin máscaras. Las dos versiones
se comparan con el primer control. La última columna indica la máxima
variación entre los tres controles. La diferencia disminuyó en los seis
pasos de cada perfil. Quedan diferencias tipográficas, de iconos y de
contenido. La [referencia](../../linux/ref1/P06/extensions.png) muestra
el buscador del Marketplace, las secciones Popular y Recommended y un
error de red. La barra de VRS ofrece la importación local y muestra
el estado del catálogo instalado.

La [prueba de foco](../selection-focus/README.md) repitió la misma traza
de cinco pasos en ambos perfiles con la barra actual. Pasó también el
control de recursos en Xvfb y Weston anidado, y con `offscreen` a 100 %,
125 %, 150 % y 200 %. Estas sesiones virtuales dejan pendientes las
pruebas físicas en los cinco destinos y la ejecución nativa de esta
revisión en macOS Intel, Apple Silicon y Windows 11.

Pasaron las 19 pruebas de CTest, 267 del workspace con rust-analyzer,
una del laboratorio Rust y 494 de Python, además de formato, Clippy,
actionlint y los cuatro grafos de arquitectura. Se observaron avisos de
vigilancia de rutas ausentes durante la integración de rust-analyzer.
Entrega intermedia con `[skip ci]`.

## Repetir en Omarchy

Desde la raíz del proyecto con las [dependencias de Arch](../../../packaging/arch/README.md#preparar-el-equipo)
y una sesión Wayland

```bash
set -e
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt --target extensions-test vrs-qt --parallel 2
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/extensions-test "$PWD/examples/aurora"
ensayo=$(mktemp -d)
printf 'fn main() {}\r\n' > "$ensayo/demo.rs"
env -u DISPLAY QT_QPA_PLATFORM=wayland target/qt/vrs-qt "$ensayo/demo.rs"
```

El control automático debe salir con código cero. En la ventana de VRS
abrir Extensiones con Ctrl+Mayús+X. Importar `examples/aurora` con +.
Buscar `testfn`, plegar y desplegar Installed. Debe quedar un paquete
y conservarse el filtro. Pulsar ↓ desde el filtro y luego Intro. Comprobar
que se selecciona `nombre`. Volver al editor con Ctrl+1 y deshacer con
Ctrl+Z. Cerrar sin guardar. Registrar si Hyprland interceptó un atajo.
