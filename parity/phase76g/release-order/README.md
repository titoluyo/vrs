# P06 · Soltar Mayús antes que X en Xvfb y Sway

El 2 de enero de 2027, en una ejecución de egui en Xvfb, Ctrl+Mayús+X
cortó el texto seleccionado `001`. Se vio el indicador de cambios y el
portapapeles pasó de `BASE` a `001` en los pasos extensions y return.
El control y una repetición con el mismo binario pasaron los 46 controles
de estado. El archivo de prueba no cambió en disco.

Para reproducir, [la prueba](../../release_order.py) abre un proyecto
sintético en una pantalla privada, comprueba la selección y escribe una
marca en el portapapeles. Suspende solo el proceso hijo con SIGSTOP,
encola el atajo completo y lo reanuda con SIGCONT incluso si falla xdotool.
Se varía el orden de liberación y se repite en orden inverso. Tras el atajo
se verifica el título y el portapapeles. Se vuelve al editor y se copia la
selección si el texto sigue limpio. Si hubo un corte, se deshace antes del
siguiente intento. El lanzador devuelve error si un caso modifica el
documento, cambia la marca o pierde la selección.

Con los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11)
y las compilaciones Release, usar destinos nuevos. Solo Linux X11.

```sh
python3 parity/release_order.py qt target/qt/vrs-qt target/orden-qt --cases P06
python3 parity/release_order.py vrs target/release/vrs-desktop target/orden-egui --cases P06
```

## Resultado

Linux x64, Qt 6.8.2 xcb, egui con Glow y renderizado por software.
Se usaron los [binarios de recuperación](../debian13/groups/packages.json).

| Orden de liberación | [Qt](qt.json) | [egui](vrs.json) |
|---|---|---|
| X, Mayús, Ctrl | Conservó la selección 2/2 | Conservó la selección 2/2 |
| Ctrl, Mayús, X | Conservó la selección 2/2 | Cortó 2/2 |
| Mayús, X, Ctrl | Conservó la selección 2/2 | Cortó 2/2 |

egui-winit 0.31.1 entrega `Event::Cut` sin los modificadores de pulsación.
La [normalización de egui](../../../crates/desktop/src/input.rs) consulta
los de liberación de X o los del fotograma. Si ya se soltó Mayús, esa
información no permite distinguir el atajo de un corte deliberado.
Ignorar todos los cortes de ese lote rompería Ctrl+X. La prueba se
conserva como regresión de Qt y como fallo conocido del respaldo egui.
El [ensayo de Qt](../../../qt/input_test.cpp) comprueba además que se
enfoque el filtro de Extensiones. Se repitió la ráfaga con clientes Wayland en Sway anidado.

## Contraprueba con un solo ejecutable

En `deb1437` se compiló también el prototipo de [fase 7](../../../FASE7.md)
en modo de desarrollo sin información de depuración. El mismo binario
(`e4753859ebaae161f7bd6e1c7d5b68d16c9f408f53e7229e2af2727ac7166a7b`)
ejecutó las dos rutas. Con eframe y Glow se reprodujo el fallo en los
mismos cuatro intentos. El archivo del ensayo coincidió byte a byte con
[vrs.json](vrs.json). Con [winit y wgpu](wgpu.json) sobre Vulkan y
llvmpipe LLVM 19.1.7, las seis selecciones y el portapapeles se conservaron.
[El prototipo](../../../crates/desktop/src/native.rs) registra los
modificadores al pulsar antes de delegar el evento a egui-winit.
El cambio de ruta incluye también el renderizador y el bucle de eventos.

```sh
CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 cargo build --locked -p vrs-desktop --features native-probe
env -u VRS_NATIVE_PROBE python3 parity/release_order.py vrs target/debug/vrs-desktop target/orden-glow --cases P06
VRS_NATIVE_PROBE=1 python3 parity/release_order.py vrs target/debug/vrs-desktop target/orden-wgpu --cases P06
```

El segundo comando debe señalar el corte en esta revisión. El tercero
ejercita el prototipo, que no se incluye en el paquete de recuperación.
Si se necesita el respaldo, abrir Extensiones mediante la paleta en vez
de usar Ctrl+Mayús+X con texto seleccionado. Verificar que el texto y el
portapapeles no hayan cambiado antes de guardar.

## Repetición con clientes Wayland

En `e9d6e2c` se repitió el control X11 y se usaron los mismos binarios
con [Sway 1.10.1 anidado](../sway/README.md), sin XWayland, sobre Xvfb.
Las teclas se inyectan en la ventana anfitriona de Sway. El cliente usa
Wayland y el portapapeles se mide con wl-copy y wl-paste. Se reanuda
el proceso hijo incluso si la inyección falla. No se probó Hyprland físico.

```sh
python3 parity/release_wayland.py qt target/qt/vrs-qt target/orden-wl-qt --cases P06
python3 parity/release_wayland.py vrs target/release/vrs-desktop target/orden-wl-egui --cases P06
```

El segundo comando debe detectar el fallo. Los [informes de cada ruta](repeat.json)
coincidieron byte por byte con los de X11. El egui de distribución y la
ruta Glow del prototipo cortaron en cuatro de seis intentos por perfil.
Qt y la ruta wgpu del prototipo conservaron las seis selecciones.
Los ensayos `glow` y `wgpu` de la repetición usan el mismo ejecutable
de desarrollo, con las variables de la contraprueba anterior.

Como [control de la alternativa](palette.json) se sustituyó la ráfaga
por F1, espera de 400 ms, escritura de `extensiones` con 55 ms de
intervalo, espera de 350 ms y Enter. Se repitió dos veces en egui de
distribución sobre Xvfb (`palette-no`) y dos sobre Sway (`palette-yes`).
Se conservaron la marca BASE, la selección 001 tras Ctrl+1 y los archivos.
Este ensayo verifica la integridad del texto, sin comprobar visualmente
el panel. La incidencia de egui continúa abierta.
