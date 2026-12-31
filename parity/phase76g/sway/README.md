# Los 46 pasos en Wayland anidado

**Estado parcial en los seis casos.** Se ejecutaron tres perfiles nuevos
de VS Code 1.151.1, uno de Qt y uno de egui con seis proyectos por perfil.
Los dos ejecutables de VRS coinciden con los [paquetes internos](../exit/packages.json)
de ca6473b. La revisión de partida del arnés fue e98f1f2.
Los controles [1](ref1/meta.json), [2](ref2/meta.json) y [3](ref3/meta.json)
usan la misma revisión, fuente e inventario de extensiones integradas.

Qt coincide en las entradas, el título normalizado a documento y marca de
cambios, el foco de ventana, los bytes de los archivos y el portapapeles
medido en P06. En egui se mantienen tres ajustes del [guion](../../x11.py).
El doble clic en P02 se hace en x=382, en P04 se filtra por «explorador»
y en P06 se vuelve al editor con Escape. El comparador registra estas
diferencias y el verificador de estado admite solo las previstas.

## Diferencia visual

Mediana del porcentaje de píxeles RGB distintos respecto al primer control.
Sin máscaras ni realineación. Los enlaces de cada caso llevan a una
captura por aplicación y su diferencia absoluta frente al candidato Qt.

| Caso | Mediana egui | Mediana Qt | Referencia | Captura Qt | Diferencia |
|---|---:|---:|---|---|---|
| P01 · Ventana | 31,718 % | 12,354 % | [820](ref1/P01/820.png) | [820](qt/P01/820.png) | [Menú y barras](diff/P01.png) |
| P02 · Vista previa | 28,866 % | 11,900 % | [Fijada](ref1/P02/pinned.png) | [Fijada](qt/P02/pinned.png) | [Pestaña](diff/P02.png) |
| P03 · Recientes | 29,723 % | 11,710 % | [Ctrl mantenido](ref1/P03/held.png) | [Ctrl mantenido](qt/P03/held.png) | [Selector](diff/P03.png) |
| P04 · Comandos | 31,421 % | 12,817 % | [Filtro](ref1/P04/filtered.png) | [Filtro](qt/P04/filtered.png) | [Lista](diff/P04.png) |
| P05 · Grupos | 32,959 % | 13,810 % | [Línea 150](ref1/P05/jump.png) | [Línea 150](qt/P05/jump.png) | [División](diff/P05.png) |
| P06 · Entrada | 33,175 % | 11,924 % | [Atajos](ref1/P06/chord.png) | [Atajos](qt/P06/chord.png) | [Tabla](diff/P06.png) |
| 46 capturas | [32,420 %](egui/results.csv) | [12,213 %](qt/results.csv) | | | |

En cada paso Qt reduce la diferencia frente a egui. Las 46 diferencias
de Qt siguen por encima del máximo observado entre controles para el paso
correspondiente. La variación global más alta fue 6,1125 % al abrir el
panel de P01. Revisar esa variación antes de aceptar cambios de píxeles.
Las [regiones de Qt](qt/regions.csv) y las [de egui](egui/regions.csv)
usan los mismos límites de referencia. En Qt destacan las medianas de la
barra secundaria (31,925 %), título (15,031 %) y editor (5,110 %).
El chat sigue sin servicio. A 820 puntos la referencia recoge los menús
en un botón y Qt aún conserva la barra completa.

## Alcance del ensayo

- Debian 13 x86_64, Sway 1.10.1 y wlroots 0.18.2 con Pixman sobre Xvfb
  privado de 1440 × 960 a 96 ppp. Salida lógica inicial de 1280 × 800,
  escala 1. Cada editor usa xdg_shell sin DISPLAY, XAUTHORITY ni XWayland.
  Se comprobó el foco del cliente con swaymsg y el de Sway en X11.
  Falta verificar el foco de cada control, el árbol accesible completo,
  una sesión física, otras escalas y los demás perfiles de PARIDAD.md.
- Los eventos llegan al compositor por xdotool. El tamaño de P01 cambia
  mediante la salida de Sway. grim 1.4.0 captura los píxeles del compositor
  y wl-clipboard 2.2.1 comprueba el portapapeles de Wayland. El registro
  del anfitrión mostró avisos de átomos X11 y ausencia de swaybg. Se usó
  un único cliente que cubrió toda la salida en cada captura.
- En la prueba preliminar de P06 Xvfb restablecía el mapa al desconectar
  el último cliente. Se repitió el caso en los dos adaptadores exigiendo
  Multi_key en la tecla física 108 tras conectar Sway. Los tres controles
  también incluyen la comprobación. Después de la última captura se envía
  Ctrl+S al proyecto desechable. En [Qt](qt/P06/after-compose.json),
  [egui](egui/P06/after-compose.json) y [VS Code](ref1/P06/after-compose.json)
  se reemplazó exactamente `001` por `é`, conservando el resto del archivo.
  El intento histórico de X11 sigue separado. Compose y un IME de candidatos
  tienen pruebas independientes.
- La repetición X11 con el arnés compartido mantuvo las 46 imágenes de
  [Qt](../exit/flow/results.csv) y superó las comprobaciones de estado
  con sus tres referencias. Pasaron las 69 pruebas Python, las 115 del
  workspace con rust-analyzer, una de Rust del laboratorio, formato, Clippy
  y arquitectura. Esta entrega modifica el arnés y conserva los binarios
  probados en [las tres configuraciones de Linux](../exit/README.md).

## Repetición

Instalar los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11)
y añadir Sway, grim, wl-clipboard, xwininfo y xmodmap. Usar los binarios
release con el complemento Wayland de Qt instalado. Definir CODE y usar
directorios nuevos. Solo en el contenedor de pruebas aislado se añadió
`--container` al comando de VS Code. Conservar exclusivamente los metadatos,
capturas, trazas, resultados y la comprobación posterior de P06.

```sh
for n in 1 2 3; do
  python3 parity/sway_flow.py code "$CODE" "ref$n" || exit 1
done
python3 parity/sway_flow.py qt target/qt/vrs-qt qt-run
python3 parity/sway_flow.py vrs target/release/vrs-desktop egui-run
for n in 1 2 3; do
  python3 parity/check_state.py qt-run "ref$n" --qt-input
  python3 parity/check_state.py egui-run "ref$n"
done
for run in qt-run egui-run; do
  python3 parity/regions.py "$run/regions.csv" "$run" ref1 ref2 ref3
  python3 parity/compare.py "$run/diff" "$run" ref1 ref2 ref3
done
```
