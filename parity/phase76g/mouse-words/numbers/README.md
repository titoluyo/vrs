# P06 · Selección desde los números de línea

En `c621da7`, pulsar un número dejaba el cursor en el texto. Ctrl+C
copiaba la línea automáticamente, por lo que el portapapeles por sí
solo ocultaba la diferencia. Al pulsar Supr se podía eliminar un único
grafema en vez de la línea. Ahora un clic en el número selecciona la
fila con su terminador, si lo tiene.

## Resultados de Linux x64

La [sonda](../../../line_numbers.py) registra el foco de la ventana, el
texto real del portapapeles y qué filas están resaltadas. Usa un proyecto
temporal con CRLF, emoji, caracteres combinados y texto japonés. Verifica
que el contenido del proyecto quede intacto. Las tres repeticiones de
VS Code 1.151.1 por perfil y la ejecución de Qt 6.8.2 producen la
[misma traza](reference.json) de once gestos en Xvfb y en Sway anidado
sin XWayland. Se conserva también el [control anterior](before.json).

| Gesto | Resultado |
|---|---|
| Clic y doble clic en el número 1 | Primera fila con CRLF, resaltada en ambos casos |
| Arrastrar de 1 a 3 y de 3 a 1 entrando en el texto | Las tres filas completas, con el último CRLF |
| Pulsar 2, luego Mayús+clic en 3, 1 y 3 | Filas 2–3, 1–2 y 2–3. Se conserva el origen al copiar |
| Desde la derecha de `dos`, Mayús+clic en 3 y en 1 | Desde el espacio hasta el final de la tercera y luego desde el inicio de la primera hasta `dos` |
| Desde la derecha de `dos`, Mayús+clic en 2 | Sin selección. Ctrl+C copia la segunda línea |
| Clic en 3 y Mayús+clic en 1 | Las tres líneas, con el cursor al inicio |

[Captura de referencia](ref1.png) · [Antes](before.png) ·
[Después](after.png) · [Diferencia RGB de la zona](diff.png) ·
[Mediciones y huellas](sessions.json)

La región de 300 × 58 píxeles desde (70, 90) incluye la numeración y
el principio de las tres filas en una ventana de 1280 × 800 a 96 ppp.
Porcentaje de píxeles distintos tras el primer clic, respecto del
primer control del mismo perfil, sin máscaras y con renderizado por software.

| Perfil | Otros dos controles | Qt anterior | Qt actual |
|---|---:|---:|---:|
| Xvfb | 2,59 % y 2,59 % | 32,71 % | 16,11 % |
| Sway | 0 % y 0 % | 32,71 % | 14,45 % |

**Paridad visual parcial.** Persisten diferencias de glifos, espacios
visibles, cursor y resaltado. Durante la calibración una captura de
referencia precedió al resaltado. Se amplió la espera y se repitieron los
tres controles. La primera versión del gesto en Qt copiaba el texto
correcto, pero la fuente del emoji extendía el fondo de la segunda fila
hasta la tercera. El [editor](../../../../qt/editor.cpp) limita el dibujo
a la cuadrícula que usa para localizar el puntero y el cursor accesible.

El [adaptador](../../../../qt/mouse.cpp) distingue el área de numeración
del espacio libre y del texto. Conserva la fila de origen incluso al
invertir la dirección y evita desplazar horizontalmente durante el
arrastre por filas. [Rust](../../../../crates/editor/src/navigation.rs)
resuelve las posiciones en grafemas y el final de la línea. El
[puente](../../../../crates/qt-bridge/src/panes.rs) distingue palabras,
filas y extensión desde un punto de texto antes de cambiar de vista.
La [prueba de Qt](../../../../qt/editing_test.cpp) consulta la selección
accesible, elimina la primera fila y deshace el cambio. También incluye
una última línea sin salto.

## Repetir

Usar el [entorno de paridad](../../../README.md) con la referencia en
`CODE`. Ejecutar en Bash una vez con `perfil=()` y otra con
`perfil=(--wayland)`. Usar `--container` solo si la referencia lo requiere
en un contenedor aislado.

```bash
perfil=()
out=$(mktemp -d)
probar_numeracion() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --line-numbers "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_numeracion code "$CODE" "$out/ref$n" || break
done
probar_numeracion qt target/qt/vrs-qt "$out/qt"
```

En un escritorio real, usa el [archivo de prueba](../README.md#prueba-en-el-escritorio)
y repite la tabla en Linux X11 y Wayland, macOS Intel y Apple Silicon y
Windows 11. Comprueba el texto al pegar con Ctrl+V o ⌘V en una pestaña
vacía, el anuncio del lector y la selección al cambiar de monitor.
Faltan esas comprobaciones físicas.

## Regresión

Con el mismo ejecutable de Qt se verificaron los doce gestos de
[palabra y línea](../README.md) y los 46 pasos de estado de P01 a P06
contra cada control de Xvfb y Sway. Pasaron las 19 pruebas de CTest en
Linux, incluyendo las cuatro escalas. Se repitió la de edición en Xvfb
con accesibilidad habilitada y en Weston anidado. Estas comprobaciones
de estado dejan los seis casos visuales abiertos.
