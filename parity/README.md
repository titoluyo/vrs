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

## Secuencia P01–P06

[scenarios.py](scenarios.py) define los 46 pasos, sus pausas, las acciones
y las diferencias deliberadas de egui. No importa Pillow ni herramientas
del sistema. [LinuxScenario](x11.py) resuelve las coordenadas, la inyección
y el registro mediante el escritorio X11 o [Sway anidado](sway_flow.py).
El nombre de una tecla sigue la notación del guion de Linux. Cada
adaptador debe resolver los atajos, la composición y la geometría nativos.
El [control sin escritorio](test_scenarios.py) verifica el orden de las
acciones contra tres referencias y dos aplicaciones por escritorio.

Con los ejecutables de [4c826fd](phase76g/debian13/groups/packages.json)
se repitieron los dos perfiles el 2 de enero de 2027. Qt pasó los 46 pasos
de estado frente a cada referencia y coincidió en las 92 capturas RGB
con el control del mismo binario anterior a la extracción del guion.
En egui se produjo un [corte inesperado en P06](phase76g/release-order/README.md)
en Xvfb. En la repetición pasaron los 46 pasos por perfil. Al encolar
las liberaciones se reprodujo el corte en Xvfb y Sway anidado. Frente al
lanzador previo con el mismo ejecutable, las diferencias de captura se
concentraron en P01/panel y P06/extensions en ambos escritorios y
P04/palette en Sway. Las ventanas de diferencia en los dos últimos casos
midieron 2 × 16 píxeles. Estas comprobaciones de regresión no acreditan
la paridad visual con VS Code ni la ejecución en Windows o macOS.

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

## Verificar los ZIP de macOS y Windows

Se mantienen la versión y el commit de [reference.json](reference.json).
Las [huellas de los ZIP](reference_archives.json) proceden de las revisiones
de Homebrew para Monterey y posteriores y de Scoop para Windows x64.
En Windows se verifica el ZIP portátil, que tiene un SHA-256 diferente
del instalador. El cliente Windows 11 ARM64 usa el ejecutable x64 emulado,
igual que VRS en ese destino.

Con Python 3.12, elegir `darwin` para Intel, `darwin-arm64` para Apple
Silicon o `win32-x64-archive` para Windows. La URL apunta al servidor oficial.
Este ejemplo usa Bash y una carpeta nueva.

```sh
set -eu
target=darwin-arm64
out=$(mktemp -d)
url=$(python3 -S parity/reference_archive.py "$target")
curl --proto '=https' --proto-redir '=https' -fsSL "$url" -o "$out/code.zip"
python3 -S parity/reference_archive.py "$target" "$out/code.zip" > "$out/inventory.json"
```

El [verificador](reference_archive.py) calcula el SHA-256 antes de leer
el índice ZIP. Exige una única raíz de recursos y coteja versión y commit
con el mismo código que verifica una copia instalada. No extrae archivos
ni ejecuta la aplicación. El inventario incluye las huellas de los
manifiestos integrados en cada plataforma. Verificar de nuevo los recursos
extraídos con `fixture.py` antes de iniciar un ensayo.

Cuando la red del laboratorio impide consultar el servidor oficial,
el [flujo manual de referencias](../.github/workflows/references.yml)
comprueba los tres ZIP en un único runner Linux. No sube los archivos.
La anotación contiene los cambios respecto de [builtin-linux.json](builtin-linux.json),
con `null` para las bajas, y la huella del inventario completo serializado
con `json.dumps(manifests, sort_keys=True).encode()`. Esta validación de
los medios de instalación no acredita una sesión gráfica.

### Resultado de las referencias 1.151.1

El [trabajo de verificación](https://github.com/titoluyo/vrs/actions/runs/53271931949)
sobre `ffb713f` cotejó los tres ZIP oficiales. El laboratorio local recibió
HTTP 403 al consultar el servidor de actualizaciones. El runner de Ubuntu
completó las descargas y el análisis en un trabajo de 11 segundos.
Las [anotaciones de los ZIP](phase76g/reference-job.json) coinciden en
versión, revisión y los 96 manifiestos de [Linux](builtin-linux.json).
La [prueba de integridad](test_reference_archive.py) recalcula la huella
del inventario Linux y la contrasta con cada destino.

| Destino | Directorio de recursos dentro del ZIP |
|---|---|
| macOS x64 y ARM64 | `Visual Studio Code.app/Contents/Resources/app` |
| Windows x64 | `5333c1dd67/resources/app` |

La ruta de Windows incluye un prefijo de la revisión. Consultar el campo
`resources` antes de buscar los manifiestos en una versión posterior.
