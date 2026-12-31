# 7.6G · Abrir un archivo en una posición desde Ctrl+P

Con el [mismo proyecto](initial.json) en Xvfb y Sway anidado, la
[versión fcfc7c3](before.json) dejó el editor vacío en las seis consultas.
[Qt](qt.json) coincide ahora con las tres repeticiones de [VS Code
1.151.1](reference.json) en cada perfil al comprobar archivo activo,
foco de ventana y texto copiado. Las trazas de cada programa fueron
idénticas en ambos perfiles. El título conserva la marca de cada editor.
Los archivos mantuvieron sus hashes.

| Consulta | Acción | Texto tras Mayús+Fin y Ctrl+C |
|---|---|---|
| `alpha.txt:2` | Abrir con Intro en un archivo CRLF | `segunda` |
| `bravo.txt:3:4` | Ir a la cuarta columna | `meta` |
| `src/uni:2:4` | Pasar el emoji y la A de `🌍Afin` | `fin` |
| `alpha.txt:3,3` | Volver al archivo con otro separador | `tres` |
| `bravo.txt:999` | Llegar al final del documento | `ultima` seguido de LF |
| `alpha.txt:1:3` | Abrir a la derecha con Ctrl+Intro | `inicio` |

La columna se especifica desde uno en unidades UTF-16. En la fila del
emoji, los dos editores indican `Ln 2, Col 3` en la barra. En el caso
fuera de rango ambos indican `Ln 4, Col 7`. Al estar el cursor al final,
Mayús+Fin deja la selección vacía y Ctrl+C copia la línea completa.
Al abrir a la derecha, ambos
indican CRLF y el archivo conserva los saltos de línea originales.

## Índice y vistas

El servicio separa el sufijo numérico antes de buscar y resaltar.
Conserva la ruta nativa del resultado, incluida la unidad de Windows.
Se admiten posiciones absolutas. Una terminación literal como `:12`
en un nombre Unix se interpreta como posición. El modelo reutiliza la
resolución de Ctrl+G y ajusta al límite de grafema anterior. El puente
guarda la vista, revisión y selección del destino hasta que el índice
alcance la posición. Descarta el salto si han cambiado o si se cancela.
Qt vuelve a consultar las vistas sin otro lote de indexación al revelar
el cursor.

La prueba de navegación abre `large.txt:40000:4` con 50 000 líneas
Unicode CRLF. Comprueba que queda trabajo pendiente tras aceptar, espera
al temporizador normal y verifica posición, foco, desplazamiento y bytes.
Las pruebas de Rust cubren cambios sin guardar, selección independiente,
resultados caducados y entrada durante la espera.

## Comparación visual

Los CSV de [X11](x11.csv) y [Wayland](wayland.csv) expresan el porcentaje
de píxeles RGB distintos del primer control y la máxima variación entre
los tres controles. En ambos perfiles la diferencia del selector
(602 × 71) pasó de 34,67–34,90 % a 6,56–7,39 %. En pestañas y editor
(628 × 733), para `src/uni:2:4` bajó de 6,26 % a 1,93 %. Permanecen
diferencias de presentación. La apertura lateral en Sway varía hasta
5,85 % entre controles, por encima de la diferencia observada de 4,61 %.

Se comprobaron los 46 pasos P01–P06 frente a cada control por perfil.
Los CSV de ventana y regiones y las trazas de P04 son idénticos a los
del [ensayo lateral](../quick-side/README.md#resultados). Se conservaron
también las trazas de los siete pasos de apertura lateral y las
[cinco consultas por ruta](../path-rows/README.md).

## Reproducción

Preparar el [entorno Linux](../../README.md), el binario de fcfc7c3 en
`QT_ANTERIOR` y el control en `CODE`. Repetir con `--wayland` en la
invocación de `quick_files.py` y otro directorio temporal. Si hace falta
en un contenedor aislado, añadir `--container` solo al control.

```bash
sonda_posicion() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --location "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
  sonda_posicion code "$CODE" "$out/ref$n" || break
done
sonda_posicion qt "$QT_ANTERIOR" "$out/before"
sonda_posicion qt target/qt/vrs-qt "$out/after"
python3 parity/quick_regions.py --location "$out/before" "$out/after" "$out"/ref{1,2,3}
```

Se espera que el binario anterior falle al validar la primera apertura
después de guardar la traza. El comparador verifica los cuatro recorridos
nuevos y el proyecto de partida. También hay una [prueba en
Omarchy](../../../packaging/arch/README.md#abrir-en-una-línea-y-columna).

## Plataformas

En Linux x64 pasaron 191 pruebas del workspace con las opcionales, 195
de Python y 16 de CTest con Qt 6.8.2. La navegación pasó con xcb y Weston
anidado. El editor instalado arrancó sin rutas del SDK en [Xvfb](xcb.json)
y [Weston](weston.json). En el anfitrión faltaba el complemento Wayland
del sistema. Para esa prueba se usó la [imagen de ejecución Debian
13](../../../packaging/debian13/Dockerfile) con qt6-wayland instalado.

Pasaron las comprobaciones cruzadas de Rust sin el puente para macOS
Intel y Apple Silicon y Windows MSVC x64. Cargo conserva el aviso de
incompatibilidad futura de `block 0.1.6`. Se verificó la instalación
cruzada de Windows x64 con MinGW y la navegación en Wine con FreeType,
con avisos de menús y Bluetooth. Quedan pendientes las pruebas nativas
de macOS y Windows 11 y los escritorios físicos de los cinco destinos.
