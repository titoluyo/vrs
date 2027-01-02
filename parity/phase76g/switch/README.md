# P03 por teclado con Ctrl+Tab mantenido

El [ensayo](../../switch_trial.py) abre a.txt, b.txt y src/c.txt como
pestañas permanentes desde la línea de comandos. La primera prueba de
preparación añadió también la carpeta. VS Code no confirmó a tiempo
c.txt en Xvfb ni en Sway. Para repetir en igualdad de condiciones, se
pasaron solo las tres rutas de archivo a todas las aplicaciones.

Se activa C y se avanza por índice dos veces para establecer el orden
de uso C → A → B. Desde B, avanzar por índice llevaría a C. Ctrl+Tab
debe recuperar A. Se comprueba que la ventana conserve el foco del
proceso y se libera Control incluso si falla la observación.

| Paso | Acción | Título esperado |
|---|---|---|
| C | Terminar de preparar las tres pestañas | c.txt |
| A | Ctrl+AvPág | a.txt |
| before | Ctrl+AvPág | b.txt |
| held | Pulsar Ctrl+Tab y mantener Control durante 600 ms | b.txt |
| released | Soltar Control | a.txt |
| held-again | Repetir sin soltar Control | a.txt |
| cancel | Escape y soltar Control | a.txt |
| undo | Escribir z, exigir cambios y deshacer | a.txt limpio |

Cada parada verifica las huellas de los tres documentos. Se vuelven
a comprobar después del cierre normal. El último paso comprueba que
se puede editar A tras cancelar. En macOS se conserva Control para el
selector y se usa ⌘+Mayús+] para avanzar por índice.

| Perfil de Linux x64 | VS Code 1.151.1 | Qt 6.8.2 | egui |
|---|---|---|---|
| Xvfb | [Referencia](xcb/code.json) | [Qt](xcb/qt.json) | [egui](xcb/egui.json) |
| Sway anidado sin XWayland | [Referencia](wayland/code.json) | [Qt](wayland/qt.json) | [egui](wayland/egui.json) |

En Linux x64, con los mismos binarios que P04, se repitió tres veces
cada combinación. En los 18 procesos se verificaron las ocho paradas.
Cada terna produjo informes idénticos byte a byte. Las seis secuencias
coincidieron en los documentos activos. Los archivos permanecieron
intactos tras cerrar.

Los pasos son controles lógicos adicionales al [recorrido gráfico](../../README.md#secuencia-p01p06).
El título por sí solo no acredita la visibilidad, el orden visual ni el
foco interno del selector. Se mantiene separado el [control con Orca](../cycle-reader/README.md).

## Repetición

Con los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11),
dbus-run-session y ejecutables Release, indicar salidas nuevas.

```sh
python3 parity/switch_trial.py target/qt/vrs-qt target/p03-qt.json
python3 parity/switch_trial.py target/release/vrs-desktop target/p03-egui.json
python3 parity/switch_trial.py "$CODE" target/p03-code.json --code
```

Para [Sway](../sway/README.md) añadir `--wayland`. En el contenedor
desechable del ensayo se usó `--container` solo con la referencia,
que ejecuta Electron sin sandbox. Omitir esa opción en equipos normales.

## Recorrido combinado

El [trabajo opcional de paquetes](../groups/README.md#ensayo-de-paquetes-en-ci)
comparte compilación y exige que coincidan las huellas de los binarios
y la plataforma gráfica entre P03, P04 y P05. En el control de Xvfb
con un índice simulado de 64 dígitos, coincidieron los 23 pasos por
editor con los ensayos separados. Las anotaciones midieron 1805 bytes
en Qt y 1783 en egui. Falta probar el conjunto en Windows 11 y macOS.
