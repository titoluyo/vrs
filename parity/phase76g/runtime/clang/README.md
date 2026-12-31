# Restauración de Qt en Linux con Clang

Se compiló [`1e23520`](https://github.com/titoluyo/vrs/commit/1e235209faf77b61ae650880e3a62f7133c5a9bb)
en Debian 13 x64 con Clang 19.1.7, CMake 3.31.6 y el SDK de Qt 6.8.2.
Se comprobó la identificación del compilador en los objetos del puente
generado por CXX y de la prueba de ventana. La [corrección de las copias
de metadatos](../README.md#metadatos-de-qt-en-linux) se aplicó tanto
a los ejecutables de prueba como al editor.

| Prueba del mismo ejecutable | Qt 6.8.2 | Qt 6.10.3 |
|---|---:|---:|
| CTest en Release, incluidos lenguaje y reubicaciones | 19/19 | 19/19 |
| Ventana y lector en Xvfb y Weston anidado | 4/4 | 4/4 |
| Arranque después de instalar con CMake | Pasó | Pasó |

Se comprobaron formato, Clippy con todas las características, arquitectura
y actionlint. Pasaron las 258 pruebas del workspace con rust-analyzer,
una del laboratorio Rust y las 417 de Python. Aparecieron avisos de
`notify` sobre rutas inexistentes en las pruebas del servidor de lenguaje.

## Paridad visual y funcional

En Xvfb y en Sway 1.10.1 anidado, se repitieron los 46 pasos con tres
configuraciones del mismo código. En cada una, las comprobaciones de
estado pasaron frente a las tres referencias de VS Code del perfil.
Las diferencias visuales superaron el ruido de referencia en los 46
pasos. Los seis casos siguen parciales.

| Comparación | Xvfb | Sway anidado |
|---|---|---|
| GCC 14.2 y Clang 19.1.7 con Qt 6.8.2 | 46 imágenes iguales | 46 imágenes iguales |
| Clang con Qt 6.8.2 y 6.10.3 | 6 iguales, 40 más alejadas de VS Code | 6 iguales, 40 más alejadas de VS Code |

El [registro](visual.csv) muestra los porcentajes de píxeles diferentes
frente a VS Code. La última columna indica el número de píxeles RGB que
cambiaron al sustituir las bibliotecas. Para los dos compiladores con Qt
6.8.2 también coincidieron los CSV de 324 regiones en cada perfil.

En cada perfil, 39 de las 40 imágenes distintas cambiaron como máximo
168 píxeles. En P01 al abrir A, la × de cierre se desplazó cuatro
píxeles a la derecha. En P02, tras editar, el indicador de cambios
pendientes se desplazó lo mismo. El mayor cambio se produjo en P06 al
pulsar Ctrl+K Ctrl+S, con 42 007 píxeles distintos al abrir la tabla de
atajos. La diferencia global frente a VS Code aumentó en 0,26621 puntos
porcentuales. Se mantiene Qt 6.8.2 como referencia de las pruebas.

| Compilación | SHA-256 de VRS Qt |
|---|---|
| GCC | `246c938dacf448e50be7a8297cdcdc4afcb1fd4116ebb75b7926eed22c9113b1` |
| Clang | `3493769e30822f8ef9dd123c12c4fab36509d2c8c82aa4f48149e3121b1f81fb` |

## Comprobar la sustitución y la vuelta al sistema

El [comparador](../../../../scripts/check_qt_swap.py) lee en orden tres
informes de [recuperación](../../../../scripts/check_recovery.py) obtenidos
en directorios distintos. Cada informe cubre tres ventanas. La primera
sustituye un grafema por `x` en Qt. La segunda antepone una `r` desde egui.
La tercera la borra en Qt. Se comprueban las huellas inicial y final
de cada paso contra el [caso Unicode](../../../../scripts/native_cases.py),
la longitud en bytes y la salida normal de los tres procesos.

Se exige el mismo ejecutable de Qt antes y después de cada paso por egui,
el mismo perfil gráfico y el mismo control de egui en las tres ejecuciones.
La variante debe cambiar el contenido de al menos uno de los módulos
Core, Gui o Widgets. Cambiar solo el nombre del archivo resulta
insuficiente. La última ejecución debe reproducir el informe inicial
completo, incluidos los complementos observados tras guardar.

El control detecta rutas repetidas, enlaces al mismo informe, módulos
ausentes o duplicados y cambios de plataforma. Requiere informes propios
de confianza. Una copia de un informe en un archivo nuevo es indistinguible
de una repetición idéntica. La [sonda](../../../../scripts/qt_runtime.py)
comprueba las bibliotecas que observa en cada proceso en Linux. El
comparador puede ejecutarse en otro equipo sin abrir el editor.

## Resultados de recuperación

Se generaron dos veces los [paquetes internos](packages.json) de la
compilación con Clang y del editor de recuperación con las mismas
entradas. Los dos pares de archivos comprimidos y sus índices
coincidieron byte a byte. Se hicieron seis recorridos independientes.

| Perfil | Qt 6.8.2 | Qt 6.10.3 | Vuelta a Qt 6.8.2 |
|---|---|---|---|
| Xvfb | [Control](x11-control.json) | [Cambio](x11-modified.json) | [Restauración](x11-restored.json) |
| Weston anidado | [Control](wayland-control.json) | [Cambio](wayland-modified.json) | [Restauración](wayland-restored.json) |

En los dos perfiles cambiaron las huellas de Core, Gui y Widgets.
El informe de restauración coincidió byte a byte con el control.
Los 18 guardados conservaron las secuencias Unicode y los saltos
CRLF esperados. En los seis recorridos se leyeron 6786, 6787 y
6786 bytes después de los respectivos guardados y los tres procesos
terminaron normalmente.

Para comprobar los informes publicados desde la raíz del repositorio

```sh
dir=parity/phase76g/runtime/clang
for profile in x11 wayland
do
    python3 scripts/check_qt_swap.py linux "$dir/$profile-control.json" \
        "$dir/$profile-modified.json" "$dir/$profile-restored.json"
done
```

## Repetición en Debian

Preparar el [entorno de compilación y prueba](../../README.md#repetición-en-debian-13-x64)
y las [bibliotecas alternativas verificadas](../README.md#repetición).
Usar un directorio de compilación nuevo para evitar reutilizar el
compilador guardado por CMake. Ajustar `CC` y `CXX` a los nombres locales.

```sh
out=$(mktemp -d)
qt="$PWD/target/prueba-qt/PySide6/Qt"
(
set -eu
export CC=clang-19 CXX=clang++-19
cmake -S qt -B "$out/build" -DCMAKE_BUILD_TYPE=Release -DVRS_TEST_RUST_ANALYZER=ON
cmake --build "$out/build" --parallel 2
ctest --test-dir "$out/build" -C Release --output-on-failure
LD_LIBRARY_PATH="$qt/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" QT_PLUGIN_PATH="$qt/plugins" \
    ctest --test-dir "$out/build" -C Release --output-on-failure
cmake --install "$out/build" --config Release --prefix "$out/install"
python3 scripts/check_install.py "$out/install"
)
(
set -eu
cargo build --release --locked -p vrs-desktop
for name in first second
do
    python3 scripts/linux_candidate.py "$out/install" target/release/vrs-desktop "$out/$name"
done
diff -qr "$out/first" "$out/second"
)
```

En la misma terminal, con los complementos de plataforma del sistema
instalados, comprobar las dos sesiones virtuales. Cada orden de
recuperación abre un Xvfb privado. El perfil Wayland inicia Weston
dentro de esa pantalla y retira `DISPLAY` de los editores.

```sh
(
set -eu
for profile in x11 wayland
do
    set --
    if test "$profile" = wayland
    then
        set -- --weston "$(command -v weston)"
    fi
    base="$out/$profile"
    python3 scripts/check_recovery.py "$out/first" "$base-control" "$@"
    python3 scripts/check_recovery.py "$out/first" "$base-modified" "$@" --qt-runtime "$qt"
    python3 scripts/check_recovery.py "$out/first" "$base-restored" "$@"
    python3 scripts/check_qt_swap.py linux "$base-control/recovery.json" \
        "$base-modified/recovery.json" "$base-restored/recovery.json"
done
)
```

Si el complemento Wayland del sistema está en una ruta separada, añadir
`--plugins` con ese directorio solo al control y a la restauración de
Wayland. Los paquetes son internos. Siguen pendientes las pruebas
físicas y la revisión de licencias para distribución.
