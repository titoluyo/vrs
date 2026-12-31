# 7.6G · Método de entrada al cambiar de pestaña en Wayland

Al volver a un archivo con Ctrl+Av Pág, la primera tecla no pasaba por el
método de entrada. Con Mozc en Fcitx5, escribir `ni` y confirmar guardaba
`nい` en lugar de `に`. Sin cambiar de pestaña el resultado era correcto.

## Causa

El registro de una sesión física de Hyprland con Qt 6.12.1 mostró
`enable()` sin el `commit()` que exige text-input-v3. Qt Wayland solo lo envía
cuando cambia el rectángulo del cursor, y dos pestañas con el cursor al
principio comparten rectángulo. El compositor mantenía desactivado el método
de entrada hasta la siguiente edición.

`Editor::publishInputFocus` confirma el contexto cuando Qt anuncia el nuevo
objeto enfocado, después de prepararlo. Se limita a Wayland y a un editor
activo sin composición en curso.

## Resultados

El [arnés](../../wayland_ime.py) consulta la [sonda](../../wayland-ime/src/main.rs)
tras cada cambio, en Sway 1.12 anidado y con entrada simulada.

| Paso | [Control 40b5d78](control.json) | Corregido con [6.12.1](new.json) y [6.8.2](other.json) |
|---|---|---|
| Primer archivo nuevo | Activo | Activo |
| Segundo archivo nuevo | Inactivo | Activo |
| Volver al archivo | Inactivo | Activo |

Con Mozc y Fcitx5 5.1.24 en perfiles aislados, el control guardó `nいabc` y
el corregido `にabc`. Pasaron también los recorridos normal, `--vertical` y
`--edge`. Falta componer a mano en la sesión física con el ejecutable corregido.

## Repetición

```sh
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/wayland_ime.py target/qt/vrs-qt \
    target/wayland-ime/release/vrs-ime-probe target/ime-pestanas --tabs
```
