# 7.6G · Confirmaciones consecutivas en Wayland

La [sonda anterior](../textv3/README.md) detectó que el editor enviaba
el texto actualizado pero el compositor aún mostraba el contexto anterior
al método de entrada. Repetimos la consulta 250 ms después de cada
confirmación en Sway 1.10.1 anidado sin XWayland ni IBus. Enviamos una
segunda confirmación sin intercalar teclas ni guardados y después deshicimos
cada edición por separado.

## Contexto observado por el método de entrada

Las posiciones de cursor y ancla se miden en bytes UTF-8. Las tres
configuraciones se ensayaron cuatro veces y los [informes de cada
configuración](runs.json) se repitieron byte por byte.

| Acción | [Control e16a472 con Qt 6.8.2](control.json) | Candidato con [6.8.2](new.json) y [6.10.3](other.json) |
|---|---|---|
| Componer 日 y confirmar 曰 sobre foo | foo café 🌍 · 3, 0 | 曰 café 🌍 · 3, 3 |
| Confirmar otra vez | 曰曰 café 🌍 · 6, 6 | 曰曰 café 🌍 · 6, 6 |
| Deshacer la segunda edición | 曰 café 🌍 · 3, 3 | 曰 café 🌍 · 3, 3 |
| Deshacer la primera | foo café 🌍 · 3, 0 | foo café 🌍 · 3, 0 |
| Ir al final y sustituir 🌍 por 月 | foo café 🌍 · 14, 14 | foo café 月 · 13, 13 |
| Confirmar 曰 | foo café 月曰 · 16, 16 | foo café 月曰 · 16, 16 |
| Deshacer la segunda edición | foo café 月 · 13, 13 | foo café 月 · 13, 13 |
| Deshacer la primera | foo café 🌍 · 14, 10 | foo café 🌍 · 14, 10 |

La sonda envía letras fijas. El control acertaba en los siete guardados
de cada ejecución, incluidos los CRLF y la segunda fila de 8004 bytes.
El riesgo era que una sugerencia basada en el contexto usara palabras o
posiciones antiguas. La [comprobación](../../wayland_ime.py) falla si se
recibe el contexto incorrecto, aunque el archivo sea correcto.

## Correcciones en el adaptador Qt

- El cursor de composición se pinta con ancho 1 y el normal con ancho 2
  en coordenadas lógicas. La consulta del método de entrada devolvía
  siempre 1. La geometría usa ahora las mismas constantes que el dibujo.
  Al cambiar de composición a edición se comunica el cambio real de ancho
  incluso si la posición no cambia.
- En una sustitución con borrado, Qt Wayland puede omitir el envío de
  `commit` al actualizar texto y rectángulo a la vez. Durante la aplicación
  del reemplazo se envía primero el contexto. Cuando termina el evento se
  comunica la geometría definitiva. Se conservan las API públicas de Qt,
  el modelo de Rust y el comportamiento de los otros complementos.

Estos ensayos cubren el paso de composición a cursor normal y un reemplazo
con cambio de posición. El [ensayo siguiente](../stationary/README.md)
reprodujo y corrigió el desfase con el cursor inmóvil. Siguen pendientes
las sesiones de escritorio reales y los IME de cada destino.

## Regresiones y alcance

- En [Xvfb](ibus-qt.json) y [Weston anidado](ibus-wayland.json) se repitió
  tres veces Cangjie 5 con IBus. Coincidieron los cinco estados del archivo
  y los píxeles de las regiones del sufijo y de la selección al cancelar.
  Los recuentos de diferencias de la captura completa frente al ensayo
  histórico se incluyen en [runs.json](runs.json).
- Los [46 pasos](checks.json) coincidieron con las señales de las tres
  referencias de Xvfb y las tres de Sway. Se conservaron las tablas de
  diferencias globales y por región. Los seis casos siguen parciales.
  Orca y AT-SPI conservaron [foco y selección](scroll.json) al desplazar
  texto en Xvfb y Weston.
- Pasaron 145 pruebas de Rust con rust-analyzer, 113 de Python, 15 de CTest,
  las pruebas de eventos y cuatro escalas en Linux. El chequeo de Rust
  para macOS Intel, Apple Silicon y Windows MSVC excluyó el puente.
  MinGW x64 incluyó CXX y Qt. En [Wine 10](wine.json) pasaron 23 pruebas
  del puente, 14 de Qt y tres recuperaciones. Persisten avisos de rutas
  temporales de rust-analyzer, de NTLM en Wine y de compatibilidad futura
  de `block 0.1.6` en macOS. Falta ejecutar en Windows 11 y ambos macOS.

## Repetición

Seguir la [preparación de la sonda](../textv3/README.md#repetición)
y usar el arnés de esta revisión en las tres configuraciones. Repetir
cuatro veces en destinos nuevos. Para el ejecutable anterior añadir
`--control`. Para la segunda versión de Qt usar el mismo candidato con
`--qt` y la ruta del directorio que contiene sus bibliotecas y complementos.

```sh
for n in 1 2 3 4; do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/wayland_ime.py target/qt/vrs-qt \
        "$CARGO_TARGET_DIR/debug/vrs-ime-probe" "target/composicion-$n"
done
python3 -m unittest discover -s parity -p test_wayland_ime.py
```
