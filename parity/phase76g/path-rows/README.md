# 7.6G · Carpeta y nombre en Ctrl+P

La consulta `scope.rs` en el [proyecto de P04](../quick-files/initial.json)
tiene tres resultados en VS Code 1.151.1. La primera opción es el nombre
exacto y la segunda contiene la consulta entera. La tercera combina las
letras **s** y **c** de la carpeta `src` con **ope** y **.rs** del nombre
`quick_open.rs`. En [db3a141](before.json) dos pulsaciones de ↓ volvían a la
primera opción. Las otras cuatro consultas dejaban abierto ese archivo.

| Entrada en Ctrl+P | Fila elegida | Archivo esperado | Texto copiado |
|---|---:|---|---|
| `scope.rs` y ↓ dos veces | 3 | `src/quick_open.rs` | quick |
| `tqbp` | 1 | `tools/QueryBitmapParser.rs` | parser |
| `dlvt` | 1 | `docs/log-view.ts` | log |
| `scldr` | 1 | `src/café-loader.rs` | loader |
| `sqop` | 1 | `src/quick_open.rs` | quick |

## Responsabilidades y límites

El servicio en Rust acepta secuencias sobre la ruta relativa sin exigir
que se escriba el separador. Un nombre coincidente sigue precediendo
a una coincidencia que necesita la carpeta. En una ruta absoluta se
conserva el requisito del separador para abreviar entre componentes.
Así se evita que las iniciales de carpetas ajenas al proyecto hagan
aparecer un documento abierto como coincidencia.

El servicio calcula los rangos UTF-16 sobre la etiqueta original para las
filas devueltas por el filtro. Qt muestra el nombre y la carpeta en dos
estilos, conserva la ruta completa como texto accesible y emergente y
devuelve al puente el índice y la generación de la lista. La apertura
usa la ruta nativa que conserva Rust. El nombre no se reconstruye a partir
de los fragmentos pintados. La paleta y el salto de línea usan otro
delegado. La prueba de navegación comprueba los tres resultados, el texto
accesible, el cambio de filtro, la apertura y el retorno del foco.

Quedan diferencias en la puntuación de otras consultas, el resaltado cuando
hay varias subsecuencias posibles, los iconos, la tipografía, los rótulos
de categoría y, en esta revisión, la [acción de abrir a un lado](../quick-side/README.md)
que se implementó después. Exponer el texto a Qt deja
pendiente comprobar los anuncios con lectores de pantalla reales.

## Reproducción

Preparar el [entorno Linux](../../README.md). Repetir en un directorio
nuevo por perfil y añadir `--wayland` al final de cada invocación de
`quick_files.py` para Sway anidado. En un contenedor aislado que lo
requiera, añadir `--container` solo a las ejecuciones de Code. Usar
el binario anterior compilado en otra carpeta para evitar cambiar la
revisión del árbol de trabajo.

```bash
sonda() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --paths "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
  sonda code "$CODE" "$out/ref$n" || break
done
sonda qt "$QT_ANTERIOR" "$out/before"
sonda qt target/qt/vrs-qt "$out/after"
python3 parity/quick_regions.py "$out/before" "$out/after" "$out"/ref{1,2,3}
```

La versión anterior debe fallar la validación después de guardar su
traza. La [comparación](../../quick_regions.py) exige que los archivos
iniciales coincidan y valida las aperturas, foco y portapapeles de los
controles y la versión nueva. Repetir la [prueba de seis aperturas](../quick-files/README.md)
sin `--paths`. En el escritorio real se puede usar el
[ejemplo para Omarchy](../../../packaging/arch/README.md#probar-ctrlp-en-hyprland).

## Resultados

En Xvfb y Sway anidado sin XWayland, las cinco consultas pasaron de
0/5 a 5/5. Para cada versión se conserva una traza común a ambos perfiles.
Comparar [Qt](qt.json) con [Code](code.json) y las capturas de la
tercera fila en [db3a141](before.png), [Qt](qt.png) y [Code](code.png).
Las seis consultas anteriores conservaron la traza de db3a141. Los
hashes finales del proyecto coincidieron con los iniciales.

En el selector de 602 × 115 píxeles con la tercera opción activa, la
diferencia de píxeles RGB frente al primer control bajó del 50,79734 %
al 7,36675 % en Xvfb y del 50,77423 % al 7,34364 % en Sway. Se comparan las mismas coordenadas en
los tres programas. Las [medidas X11](x11.csv) y [Wayland](wayland.csv)
también incluyen las consultas de una fila sobre 602 × 71 píxeles y
la mayor diferencia entre las tres repeticiones de Code por perfil.

En P04 habitual, el primer intento con `c.txt` pasó del 15,66375 % al
17,00903 % de diferencia dentro del selector. El mínimo de altura de la
lista desplazaba la fila tres píxeles hacia arriba. Después de ajustar
la política de tamaño y los márgenes, el resultado fue 5,49343 % tanto
al cancelar como al aceptar. La selección empieza en y = 47 y termina
en y = 68 al mostrar una o tres filas en el perfil de 1280 × 800.

Se comprobaron los 46 pasos contra cada una de las tres referencias
por perfil. En la comparación de ventana completa solo variaron las dos
capturas con el filtro de archivos abierto. `query-open` pasó del 12,70283 %
al 12,27832 % en Xvfb y del 12,76475 % al 12,34023 % en Sway. En Xvfb
la diferencia queda dentro de la variabilidad de los controles de ventana
completa.

| Perfil | Estados de P04 | Captura | 46 pasos | Regiones |
|---|---|---|---|---|
| Xvfb | [Traza](x11/trace.json) | [Consulta](x11/query-open.png) | [CSV](x11/results.csv) | [CSV](x11/regions.csv) |
| Sway | [Traza](wayland/trace.json) | [Consulta](wayland/query-open.png) | [CSV](wayland/results.csv) | [CSV](wayland/regions.csv) |

### Variación de la referencia

Durante la preparación, un control de Wayland mostró el cuadro vacío
a los 950 ms aunque las teclas posteriores sí abrieron el archivo esperado.
En dos intentos adicionales de X11 con compilaciones en curso, Code
conservó `log-view.ts` al buscar `scldr` en uno y abrió `scope.rs` en
lugar de la tercera opción en otro. La validación rechazó ambos intentos.
Se amplió la espera en Code a 2,5 s antes de capturar el primer filtro
en Sway y todos los filtros en Xvfb. La sonda final aplica los 2,5 s
a todos los filtros de `--paths` en Code. En la última ejecución de Xvfb
apareció un aviso BadWindow durante la detección inicial de la ventana.
Las tres ejecuciones finales por perfil completaron todas las capturas
y produjeron el mismo JSON de estados. La variación máxima en Sway fue
del 5,43494 % para `scldr`. Los tiempos de espera solo sincronizan la
sonda. Los CSV comparan imágenes, sin medir latencia.

### Plataformas

Pasaron 181 pruebas de Rust del workspace con las opcionales, las 178
pruebas de Python y las 15 de CTest en Linux x64. En la primera ejecución
con prioridad reducida y compilaciones concurrentes, la integración
de rust-analyzer con el puente agotó los 40 s. Al repetir el conjunto
a prioridad normal pasó con el mismo límite. También se verificaron el
arranque de la instalación temporal y la navegación gráfica con xcb
en Xvfb y con Wayland en Weston anidado.

Pasaron las comprobaciones de Rust sin el puente para macOS x64, macOS
arm64 y Windows MSVC x64. Cargo mantiene el aviso de incompatibilidad
futura de `block 0.1.6`. Se comprobó la instalación cruzada de MinGW x64.
La navegación pasó en Wine con FreeType, con avisos de Wine sobre su
creador de menús y el controlador Bluetooth. Queda pendiente la ejecución
nativa en macOS y Windows 11 y la validación de escritorio real en todos
los destinos. Se conserva egui para recuperación.
