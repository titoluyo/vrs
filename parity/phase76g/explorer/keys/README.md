# P02 · Selección y foco al navegar por el explorador

En VS Code 1.151.1, un clic en a.txt abre la vista previa y deja el foco
en el explorador. Al pulsar ↓ se mueve el borde de foco a b.txt. El fondo
azul sigue en a.txt. Enter abre b.txt en otra pestaña y permite editarlo.
En la [versión anterior](before.json) de Qt, Enter modificaba a.txt.
El indicador de cambios aparecía en el título y el archivo en disco
seguía intacto. La [versión actual](after.json) coincide con los tres
controles de X11 ([1](ref1.json), [2](ref2.json), [3](ref3.json)) en los
diez pasos. Los hashes de los tres archivos se conservaron.

| Gesto | VS Code | Qt anterior | Qt actual |
|---|---|---|---|
| ↓ | [Foco en b.txt](ref1-down.png) | [Foco en el editor](before-down.png) | [Foco en b.txt](after-down.png) |
| Enter | [Abre b.txt](ref1-accept.png) | [Modifica a.txt](before-accept.png) | [Abre b.txt](after-accept.png) |

Los otros siete pasos son clic en src, → hasta c.txt, ← al padre, ← para
plegar, → para desplegar, → al hijo y Enter. b.txt sigue activo hasta
abrir c.txt. [Qt](../../../../qt/explorer.cpp) distingue el índice de foco
de la fila seleccionada y delega la apertura y el plegado al modelo Rust.
El [contexto del explorador](../../../../crates/commands/src/registry.rs)
limita los atajos globales disponibles. [La prueba de navegación](../../../../qt/navigation_test.cpp)
verifica también el foco interno, las pestañas, doble clic, el teclado
numérico, Suprimir, cortar y acceso rápido. No se implementa aquí la
eliminación ni el traslado de archivos.

## Reproducción

Usar el [entorno de paridad](../../../README.md) con CODE apuntando
al ejecutable de referencia y directorios nuevos. Añadir `--container`
a VS Code solo dentro del contenedor aislado.

```sh
for n in 1 2 3
do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/explorer_keys.py code "$CODE" "target/keys/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/explorer_keys.py qt target/qt/vrs-qt target/keys/qt
```

La [prueba](../../../explorer_keys.py) compara el documento del título,
el fondo de selección y el borde de foco. Se numeran las filas desde
cero y se muestrea la columna 212 en el borde superior y el centro de
cada una de las cuatro filas de 22 px a partir de y=96. Es específico de
este perfil de 1280 × 800 y tema oscuro. Se comprueban por separado
los gestos, el foco de la ventana y los archivos en disco. El muestreo
no acredita el foco de un lector de pantalla.

## Regresión de P01 a P06

Los 46 pasos pasaron las comprobaciones de estado frente a tres controles
de cada perfil. El recorrido adicional de diez pasos solo se midió en
Xvfb. Las diferencias de píxeles en la barra lateral al pulsar la carpeta
de P02 se comparan con [el control de Qt anterior](../README.md).

| Perfil | Antes | Ahora | Capturas y datos |
|---|---:|---:|---|
| X11 en Xvfb | 8,405 % | 2,855 % | [Carpeta](x11/folder.png), [diferencia](x11/diff-folder.png), [traza](x11/trace.json), [regiones](x11/regions.csv), [46 pasos](x11/results.csv) |
| Wayland en Sway anidado | 8,408 % | 2,859 % | [Carpeta](wayland/folder.png), [diferencia](wayland/diff-folder.png), [traza](wayland/trace.json), [regiones](wayland/regions.csv), [46 pasos](wayland/results.csv) |

Los metadatos de [X11](x11/meta.json) y [Wayland](wayland/meta.json)
registran la revisión base `1764ac4` y el mismo ejecutable modificado.
Persisten diferencias de tipografía, iconos, encabezados y contenido en
el editor. Los seis casos siguen parciales.

Pasaron formato, Clippy, arquitectura, actionlint, 131 pruebas Rust con
rust-analyzer, una del laboratorio, 92 de Python y 15 de CTest. En Linux
pasaron diez pruebas Qt y cuatro escalas tanto en Xvfb como en Weston
anidado. Se comprobó Rust sin CXX para macOS Intel, Apple Silicon y Windows
MSVC. Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.
Windows GNU se compiló de forma cruzada con CXX y Qt.

En [Wine 10](wine.json) pasaron 19 pruebas del puente, 14 de Qt y
tres ciclos de recuperación con nueve cierres normales. Durante el primer
intento una ventana auxiliar desapareció entre la consulta de sus atributos
y la geometría. El [comprobador](../../../../scripts/check_recovery.py)
omite ese identificador obsoleto de X11 y continúa esperando una ventana
visible del tamaño previsto. La repetición completa conservó avisos de
vigilancia de rutas temporales y de servicios de Wine. Falta verificar
Windows 11 y ambos macOS de forma nativa, además de los escritorios
físicos de Linux.

Al compartir la [captura de gestos](../../../probe.py) con la prueba
de [Ctrl+Tab](../../recent/README.md) se repitieron en ambas aplicaciones
los diez pasos de P02 y los 16 de P03. Las observaciones coincidieron
con sus respectivos controles.
