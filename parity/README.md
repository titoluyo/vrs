# Referencia de escritorio

`reference.json` fija la revisión, el paquete oficial Linux x64 y los ajustes
del perfil de prueba. Verificar su SHA-256 con el índice de paquetes de
Microsoft. El ejecutable extraído informó 1.151.1, commit 5333c1d y x64.
`builtin-linux.json` identifica los manifiestos de extensiones integradas por
su SHA-256. No se distribuye el binario.

En cualquier plataforma con Python 3.10 o superior, ejecutar desde la raíz

```sh
python3 parity/fixture.py destino-nuevo --resources /ruta/a/resources/app
```

En macOS usar Contents/Resources/app dentro de la aplicación. Se rechaza una
versión o revisión distinta. Sin --resources solo se genera el proyecto.
Cada ejecución exige un destino nuevo. El subdirectorio project contiene
los tres archivos de [PARIDAD.md](../PARIDAD.md), initial.json sus hashes y
profile los ajustes para --user-data-dir. Usar una carpeta vacía aparte para
--extensions-dir y registrar los manifiestos específicos de cada plataforma.

## Captura y medida en Linux X11

Usar Python 3.12 con Pillow 12 o 13 (soporte XCB) y psutil 7, Xvfb,
xvfb-run, xauth, xdotool, setxkbmap, xclip, fontconfig y DejaVu Sans Mono.
CODE apunta al ejecutable real situado junto a resources, fuera de PATH si
es necesario. El lanzador crea una pantalla privada por caso y envía teclado
y ratón solo allí. Trabajar en una cuenta de prueba sin datos ni credenciales.
Se desactiva la confirmación de confianza para la carpeta sintética.
Solo en un contenedor desechable aislado que requiera desactivar el sandbox
de Chromium se puede añadir `--container` a los comandos de Code.

```sh
cargo build --locked --release -p vrs-desktop
python3 -m unittest discover -s parity
python3 parity/inventory.py "$(dirname "$CODE")/resources/app" > inventory.json
for n in 1 2 3; do
  python3 parity/x11.py code "$CODE" "ref$n" || exit 1
done
python3 parity/x11.py vrs target/release/vrs-desktop actual
python3 parity/compare.py diffs actual ref1 ref2 ref3
python3 parity/perf.py vrs target/release/vrs-desktop tiempo-vrs
python3 parity/perf.py code "$CODE" tiempo-code
```

Usar destinos nuevos. Para repetir un subconjunto añadir por ejemplo
`--cases P02 P06` a x11.py en los cuatro recorridos. Revisar los títulos y
capturas de cada paso antes de aceptar los clics por coordenadas. Los tiempos
de espera dependen de la carga. Si el explorador aún no responde, descartar la
ejecución y ajustar la espera. La sonda perf.py genera seis documentos en
perfiles independientes, comprueba una edición guardada y escribe perf.json
en cada destino. No publicar home, profile, addons, registros ni credenciales.

## Captura en Wayland anidado

El [recorrido con Sway](phase76g/sway/README.md) usa clientes Wayland
nativos, entradas en una pantalla privada, capturas con grim y el
portapapeles del compositor. El comparador comprueba también los campos
`compositor` y `config` para separar los perfiles de Linux. Los controles
históricos de X11 carecen de esos campos.

## Formato común

En Wayland, Windows 11 y macOS (Intel y Apple Silicon), generar el proyecto
con fixture.py y repetir las acciones de PARIDAD.md con los atajos nativos.
Capturar a resolución física sin reescalar. Comparar solo el mismo entorno,
una carpeta por ejecución. El comparador y las pruebas unitarias son portables.

- meta.json lleva platform, binary (SHA-256), revision, font y, para la
  referencia, builtin. Usar un valor distinto de platform por sistema,
  arquitectura, pantalla, escala, compositor y perfil.
- Cada Pnn contiene initial.json, trace.json y un PNG RGB por nombre de paso.
  La traza es una lista ordenada con step, inputs (acciones), title, focus
  (ventana activa), clipboard (null si no se midió) y files (hashes relativos).
  La extracción de documento desde el título reconoce los formatos de esta
  primera muestra. Adaptarla al comparar otros formatos de título.
- results.csv usa el porcentaje de píxeles con algún canal distinto frente a
  la primera referencia y el máximo entre los tres pares de referencia.
  Las imágenes de diferencia contienen el valor absoluto por canal.
  No hay máscaras. size indica dimensiones incompatibles y missing un paso
  ausente. changed y unstable enumeran campos distintos y variaciones entre
  referencias. inputs incluye diferencias de coordenadas e idioma previstas.
  Revisar también el orden de acciones y los títulos originales. El resultado
  exige revisión humana y nunca aprueba automáticamente un caso.
