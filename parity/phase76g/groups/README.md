# P05 con comprobación del cursor por teclado

En Linux x64 con Xvfb privado a 96 ppp, [Qt](qt.json) y [egui](egui.json)
coincidieron con los siete estados de la [referencia Linux](../../linux/ref1/P05/trace.json)
en el indicador de cambios y el SHA-256 de a.txt. Las posiciones esperadas
se leyeron en la barra de estado de las capturas de esa referencia.

| Paso | Línea | Columna | Cambios sin guardar |
|---|---:|---:|---|
| A | 1 | 1 | No |
| split | 1 | 1 | No |
| jump | 150 | 1 | No |
| edited | 1 | 2 | Sí |
| undo | 1 | 1 | No |
| closed | 1 | 2 | Sí |
| save | 1 | 2 | No |

Se abre a.txt directamente y se aplica la secuencia de grupos de
[scenarios.py](../../scenarios.py). En cada parada se comprueba el foco
del proceso, se copia el carácter de la izquierda cuando lo hay (z o y),
el primer dígito a la derecha y después los tres dígitos. Cada selección
se contrae hacia su origen antes de continuar. Así una copia omitida
dejaría un valor diferente en el portapapeles. Se comprueban todos los
archivos tras cada operación y de nuevo al salir. Al deshacer en el
segundo grupo la posición activa vuelve a la primera línea.

Estas sondas alteran la selección y el portapapeles. Complementan el
recorrido gráfico original de 46 pasos. Quedan por validar la identidad
de la vista inactiva, las capturas y la ejecución en otros sistemas.
Usar los [requisitos de X11](../../README.md#captura-y-medida-en-linux-x11)
con dbus-run-session, xclip y rutas de salida nuevas.

```sh
python3 parity/group_trial.py target/qt/vrs-qt target/grupos-qt.json
python3 parity/group_trial.py target/release/vrs-desktop target/grupos-egui.json
```
