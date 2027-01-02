# 7.6G · Volver al grupo original tras cerrar una división

## Prueba con lector

En Debian x64 con Orca 48.1 se abrieron dos archivos `nota.txt` en
carpetas distintas mediante Ctrl+P. La [sonda](../../atspi_group.py)
escribe `x` al principio de B. Divide el editor con Ctrl+\\, añade otra
letra al principio desde la nueva vista y cierra esa vista con Ctrl+W.
Repite el recorrido tres veces sin guardar. Se usó Xvfb para X11 y
Weston anidado para el cliente Wayland.

La sonda consulta a AT-SPI desde un proceso nuevo en cada muestra y
verifica por separado los eventos de foco procesados por Orca. En ambos
editores se leyó sucesivamente `yxdos`, `zyxdos` y `wzyxdos`. El lector
volvió a B en el grupo 0 tras cada división. Los archivos en disco
conservaron `uno` y `dos`. Estas verificaciones cubren el contenido,
la identidad y el foco. No comprueban la voz de un sintetizador físico.

| Ejecutable y Qt | Sesión | Consultas a rutas AT-SPI inexistentes en tres cierres |
|---|---|---:|
| `089104d` · 6.8.2 | X11 | 495 |
| `089104d` · 6.8.2 | Wayland | 495 |
| Grupo retenido, botón destruido · 6.10.3 | Wayland | 43 |
| Grupo y botón retirados · 6.8.2 | X11 | 0 |
| Grupo y botón retirados · 6.8.2 | Wayland | 0 |
| Grupo y botón retirados · 6.10.3 | X11 | 0 |
| Grupo y botón retirados · 6.10.3 | Wayland | 0 en cada una de dos ejecuciones |

Los [resultados y SHA-256](groups.json) distinguen el control, la
variante intermedia y la corrección. Las 495 consultas de cada control
se reparten entre editor (243), área de visualización (84) y contenedores
(168). Al retirar el grupo sin conservar la ×, Qt 6.10.3 eliminó el
botón que Orca aún consultaba durante el primer cierre. Los conteos
dependen de la planificación de ambos procesos.

## Duración y acciones pendientes

La primera implementación de la [ventana](../../../qt/window.cpp) conservaba una división cerrada
tras procesar las eliminaciones diferidas y solo con accesibilidad activa.
El [grupo](../../../qt/group.cpp) desactiva el editor y sus controles,
vacía la barra y descarta desplazamientos y vistas ocultas. Cada
[barra](../../../qt/accessible_tabs.cpp) separa el último botón retirado
de su fila antes de eliminarla y lo libera junto con la identidad anterior
al siguiente cierre. El botón oculto carece de nombre y acciones. Un
lector retrasado más de un cierre podía perder la referencia anterior. La
[prueba en ráfaga](#cierres-consecutivos-y-ritmo-del-lector) reprodujo este caso.

La [prueba de ventana](../../../qt/tests.cpp) invoca señales tardías de
división y cierre e intenta escribir con la interfaz anterior. Sin la
comprobación del botón de división se reprodujo la creación involuntaria
de otro grupo en la plataforma offscreen. La [prueba de arrastre](../../../qt/drop_test.cpp)
comprueba también que la × retirada no cierre otra pestaña y que su
referencia expire al retirar la siguiente. Ambas pruebas se ejecutaron
con AT-SPI activo en Xvfb con Qt 6.8.2 y 6.10.3.

## Quince grupos abiertos a la vez

La [sonda de grupos simultáneos](../../atspi_overflow.py) divide un archivo
hasta 15 grupos con Orca activo y consulta todo el árbol desde otro proceso
en cinco momentos. Se ejecuta con `VRS_FILES=overflow`. Con `eae247b` el
foco, el texto y el guardado eran correctos, pero aparecieron dos defectos.

- Los 15 grupos se declaraban a la vista (`SHOWING`) aunque el área central
  solo mostraba cinco. Ahora el editor, sus pestañas y la × se declaran
  fuera de la vista cuando el contenedor recorta la zona de texto.
- Los grupos se leían del último al primero. QSplitter envía al fondo cada
  vista que inserta y Qt recorre los hijos en ese orden. También afectaba a
  la barra lateral, el centro y la barra secundaria.
  [readInOrder](../../../qt/reading.h) restablece el orden de las columnas.

Tras el cambio pasaron Xvfb y Weston anidado con Qt 6.8.2 y 6.12.1. Orca 51
recibió los 31 cambios de foco en orden y no hubo consultas perdidas. Los
[resultados](overflow.json) incluyen el control anterior. `manyGroups`
comprueba lo mismo dentro del proceso y falla sin la corrección.

De las 46 capturas de Xvfb, 45 coinciden píxel a píxel con las anteriores.
En la primera de P01 varían 198 píxeles del borde de la «V» de fondo, como
máximo en 2 niveles de 255. El botón de dividir y la ruta de los grupos
recortados siguen declarándose a la vista. Un lector que conserve en caché
el estado de un grupo no recibe un aviso cuando este entra o sale de la vista.

El modo `burst` a 10 ms por tecla falla de forma intermitente en este
equipo con seis ensayos en paralelo, en 5 de 9 ejecuciones con el binario
anterior y en 4 de 9 con el nuevo. No se atribuye a este cambio.

## Repetición

En la [sesión aislada para Orca](../orca/README.md#reproducción),
desde la raíz del repositorio, usar un binario de confianza y un
directorio nuevo en cada ejecución. Ejecutar los perfiles en serie.

```bash
set -e
out=$(mktemp -d)
ctest --test-dir target/qt -C Release -R '^(drop|lifecycle)$' --output-on-failure
VRS_FILES=group sh parity/orca.sh target/qt/vrs-qt "$out/x11"
VRS_FILES=group VRS_WESTON=$(command -v weston) \
    sh parity/orca.sh target/qt/vrs-qt "$out/wayland"
```

El lector espera al editor si quedan consultas en curso al terminar.
El lanzador cierra ahora ambos procesos de prueba antes de esperar la
salida de Orca en este recorrido. El control anterior devuelve un error
después de escribir `files.json` por las consultas fallidas.

## Verificación local

Pasaron formato, Clippy, actionlint, arquitectura, 261 pruebas Rust
del workspace con rust-analyzer, una de laboratorio y 449 de Python.
Se ejecutaron 19 pruebas de CTest por versión de Qt. Se comprobaron los
46 pasos de estado ante tres referencias por perfil en Xvfb y Sway
con ambas versiones de Qt. Las 184 capturas RGB y los informes por
región coinciden con VRS en `089104d`. Persisten las diferencias visuales
frente a VS Code.

Se repitió también la [activación de la × desde AT-SPI](../close-identity/README.md)
en X11 con Qt 6.8.2 y Weston con Qt 6.10.3. En ambos casos se conservó
la identidad de la otra pestaña, el foco y el contenido modificado de B,
con cero consultas a rutas inexistentes durante el cierre.

También se comprobó la instalación cruzada MinGW x64 y pasaron ventana,
arrastre, entrada, navegación y edición en Wine. Se observaron avisos de
arranque de Bluetooth y del generador de menús. Esta entrega intermedia
reserva Actions para la próxima validación nativa agrupada. Quedan
pendientes Windows 11 con MSVC, macOS Intel y Apple Silicon y las pruebas
físicas con lector en los cinco destinos.

## Cierres consecutivos y ritmo del lector

En Linux con Qt 6.8.2 y Orca 51 se reprodujo un fallo intermitente en
`overflow`. En Xvfb con el ejecutable de `1884f59`, Orca identificó 24 de
31 cambios de foco y Qt registró 1028 consultas a rutas inexistentes.
Con el ajuste de mosaicos de `a7524bb`, una ejecución obtuvo 25 de 31 y
770 consultas. En ambos casos se guardó `zxuno`. Los recuentos varían con
la carga. La primera serie con cierres cada 1,5 segundos obtuvo los 31
cambios sin consultas perdidas en Xvfb y Weston anidado.

El modo `overflow` conserva las pausas de 250 ms. `overflow-paced` solo
cambia la pausa tras Ctrl+W a 1500 ms. Los dos aplican las mismas
comprobaciones de identidad, foco, visibilidad, texto y guardado. Una
pasada lenta correcta no acredita la rápida. En la sesión de prueba
aislada, ejecutar los recorridos en serie.

```bash
out=$(mktemp -d)
for mode in overflow overflow-paced; do
  VRS_FILES="$mode" sh parity/orca.sh target/qt/vrs-qt "$out/$mode-x11"
  VRS_FILES="$mode" VRS_WESTON=$(command -v weston) \
    sh parity/orca.sh target/qt/vrs-qt "$out/$mode-wayland"
done
```

Revisar en cada `files.json` la pausa `close_ms`, el orden de los 31 cambios
de foco en `focus`, el mapa vacío `missing`, las cinco observaciones en
`views` y los bytes guardados en `saved`. El lanzador cierra la aplicación
antes de esperar a Orca también en estos dos recorridos para evitar que el
lector se quede esperando una consulta al terminar.

## Identidad durante una ráfaga

Las consultas de Orca seguían llegando después del cierre siguiente.
Demorar solo la destrucción dejó avisos de foco sin nombre. Mantener el
nombre en el árbol abierto hizo aparecer editores ya cerrados sin interfaz
de texto. Se descartaron ambas variantes.

- Si ya existe la vista de destino, se le transfiere el foco antes de
  ocultar la anterior. Así el lector no recibe un segundo aviso de foco
  del editor que acaba de cerrarse.
- [RetiredGroups](../../../qt/retired_groups.h) separa los grupos retirados
  en una ventana oculta. Se mantiene el nombre accesible mientras llegan
  consultas. El editor no ofrece interfaces de texto ni de edición.
  Las pestañas inactivas de grupos abiertos siguen borrando el nombre.
- Con accesibilidad activa se retienen hasta 15 grupos por ventana tras
  procesar los borrados diferidos. El decimosexto desplaza al primero y
  a los cinco segundos sin cierres se liberan los restantes. El límite
  cubre la ráfaga del ensayo y no garantiza que un lector más lento o
  una secuencia mayor terminen todas sus consultas.

En Linux x64 con Qt 6.8.2 Release, el ejecutable
`a695374068f929f461766977581360ccaedccc7ab7d70d3ef4c0fcd8fa5dcbf5`
pasó `overflow` en Xvfb y Weston anidado. En ambos obtuvo los 31 cambios
en orden sin consultas perdidas y guardó `zxuno`. Se midieron eventos
con Orca y AT-SPI. Queda pendiente escuchar la voz en el equipo real.

También pasó `overflow-paced` en ambos perfiles. En `group` con otras
pruebas simultáneas aparecieron 24 consultas a ListItem inexistentes en
cada perfil. Los tres cierres registraron cero pérdidas durante el cierre
y el foco y el texto fueron correctos. En serie pasaron ambos perfiles
tanto con el control de `1884f59` como con el candidato. La causa de las
consultas a ListItem sigue sin aislarse.

Pasaron los 19 CTest con Qt 6.8.2 y otra vez con el runtime 6.10.3.
También pasó `window-test` en Xvfb con el bus AT-SPI activo. Comprueba
la expulsión de la primera vista al cierre 16, la caducidad del último
editor y que las señales tardías no alteran el documento. Frente al
ajuste de mosaicos coincidieron las 92 capturas y las 12 trazas de Xvfb
y Sway. Los 46 pasos por perfil pasaron los controles de estado contra
las tres referencias correspondientes.
