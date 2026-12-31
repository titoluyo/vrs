# P06 · Portapapeles y recuperación en dos editores

El ensayo opcional `--clipboard` abre tres ventanas sucesivas antes de
la recuperación habitual. Permite comprobar que volver de Extensiones
conserva la selección y que el archivo con un emoji compuesto se puede
editar en ambas aplicaciones. El [lanzador](../../../scripts/native_recovery.py)
verifica los bytes tras cada cierre. Funciona también con `--conflict`,
`--full-input`, `--ime` o el ejecutable de egui elegido con `--fallback`.

**Esta prueba sustituye el contenido del portapapeles.** Guárdalo antes
si lo necesitas y copia una palabra de prueba. El lanzador solo muestra
las instrucciones. Si el corte falla, cierra sin pegar ni guardar.
Si aparece texto inesperado al pegar, cierra descartando los cambios.

## Ejecutar en un equipo real

Desde la raíz en Omarchy con Hyprland, tras [preparar el equipo](../../../packaging/arch/README.md#preparar-el-equipo)

```bash
python3 scripts/arch_session.py --linux wayland --clipboard
```

Para repetir con el mismo paquete, añade la opción al comando con
`--repeat` que imprimió la terminal. En X11 usa `--linux xcb`. Con
Hyprland, xcb suele usar XWayland. Desde otra distribución de Linux
con una instalación de prueba de CMake

```bash
python3 scripts/native_recovery.py target/install target/release/vrs-desktop ensayo --linux xcb --clipboard
```

En macOS Intel y Apple Silicon, en cada equipo con su pareja de paquetes
nativos de confianza

```bash
python3 scripts/packaged_recovery.py actual/packages.json ensayo --clipboard
```

En Windows 11 x64 con los paquetes MSVC

```powershell
python -X utf8 scripts/packaged_recovery.py actual/packages.json ensayo --clipboard
```

Elige una carpeta de ensayo nueva. Para cotejar el control y la vuelta a
una versión anterior, utiliza las mismas opciones en ambos recorridos.
Comparte solo el `report.json` de cada sesión y anota qué atajos interceptó
el escritorio. Distingue una sesión física de una remota o anidada.

## Qué observar

1. En Qt selecciona el primer grafema con Mayús+Derecha. Abre Extensiones
   y escribe `q` en el filtro. Vuelve al primer grupo y cancela Ctrl+K
   con Escape. El emoji debe seguir seleccionado. Corta, deshaz, ve al
   inicio y pega. Guarda únicamente si ves `👩🏽‍💻👩🏽‍💻a` en la primera línea.
2. En egui suprime el primer grafema completo, escribe `r` y guarda.
3. En Qt suprime la `r` inicial y guarda. El archivo debe coincidir con
   el original, incluidos el acento combinado, el texto japonés y CRLF.

Sigue las teclas de la terminal para cada plataforma. En macOS se usan
⌘+Arriba para ir al inicio y Fn+Retroceso para suprimir. El pegado se
hace mientras Qt sigue abierto. La reapertura entre procesos comprueba
la persistencia en disco. El informe registra las teclas propuestas y
los resultados en disco. El foco y la secuencia exacta que ejecutó una
persona requieren observación aparte.

## Evidencia local en Linux x64

[Cuatro recorridos](clipboard.json) con el ejecutable Qt de `d1adcf0`
y las dos versiones de egui. La anterior procede del paquete de
[`17f3617`](CONFLICTO.md#ejecución-del-laboratorio). Se verificaron su
manifiesto y las huellas del archivo y del binario antes de ejecutarlo.

| Sesión | egui | Qt tras pegar | egui tras editar | Qt al restaurar |
|---|---|---:|---:|---:|
| Xvfb | d1adcf0 | 51 B | 37 B | 36 B |
| Xvfb | 17f3617 | 51 B | 37 B | 36 B |
| Weston anidado | d1adcf0 | 51 B | 37 B | 36 B |
| Weston anidado | 17f3617 | 51 B | 37 B | 36 B |

Los cuatro ensayos incluyeron el [conflicto](CONFLICTO.md). Se verificó
que un guardado con cambios externos conservó el archivo escrito por egui.
Tras restaurar el original se obtuvieron 6786, 6787 y 6786 bytes en los
tres guardados de recuperación. El [control de informes](../../../scripts/test_compare_recovery.py)
recalcula las huellas de cada paso a partir del [caso](../../../scripts/native_cases.py).
Rechaza una variante ausente en un informe o dos resultados que coinciden
entre sí pero contienen un pegado incorrecto.

En el primer ensayo se usó Debian 13 del workspace con Qt 6.8.2, copias
reubicadas y perfiles separados. Para Wayland se añadieron a la copia
local los complementos `libqwayland-generic.so` y `libxdg-shell.so`.
Un controlador externo utilizó xdotool en Xvfb privado, con Weston
anidado para Wayland. Respondió por tubería al ensayo de conflicto,
de ahí `terminal: false`.

## Paquetes instalados sin SDK

Se empaquetaron dos veces los mismos ejecutables con el árbol de
`f81c113`. Los dos tar.gz y el [índice](clipboard-packages.json)
coincidieron byte por byte con `cmp`. Los ejecutables conservan las
huellas de `d1adcf0`. El cambio entre esas revisiones afectó al ensayo
y su documentación. Esta comparación solo mide el empaquetado.

Una vez recuperado espacio para la capa temporal de Docker, se repitieron
los cuatro recorridos con `--clipboard --conflict` en Debian 13.8 x64
sin SDK, compiladores ni acceso a la red externa. Se usaron la raíz
de solo lectura, UID 65534 y los complementos Qt 6.8.2 de la distribución.
Los cuatro informes JSON deserializados coincidieron íntegramente con
los del [ensayo inicial](clipboard.json), incluidos los dos guardados
externos. Se comprobaron los manifiestos antes y después del ensayo.

### Repetir automáticamente en Linux x64

Con Docker y dos parejas de [paquetes internos de confianza](../debian13/README.md),
desde la raíz del repositorio

```bash
bash packaging/debian13/check.sh actual --clipboard > actual.json
bash packaging/debian13/check.sh actual --clipboard --fallback anterior > anterior.json
```

Cada directorio de entrada contiene `packages.json`, `vrs-qt.tar.gz` y
`vrs-desktop.tar.gz`. Se conserva el Qt actual en las dos ejecuciones.
El [verificador](../../../scripts/check_recovery.py) abre una pantalla
privada para cada perfil y crea un archivo y directorios de usuario
independientes para cada caso. Comprueba las bibliotecas cargadas, el
contenido en disco antes y después del cierre y la salida de cada editor.
El ensayo automático incluye la recuperación ordinaria. El conflicto
simultáneo se comprueba por separado con el lanzador guiado.

En esta ejecución se reutilizó la imagen local `590cb898c17a` de
[Debian 13](../../../packaging/debian13/Dockerfile), omitiendo el paso
de construcción de la imagen. Se inició un contenedor nuevo por comando.
Los informes de la [pareja actual](clipboard-current.json) y de
[Qt con egui anterior](clipboard-fallback.json) detallan las bibliotecas
y sus huellas. Qt cargó `libqxcb.so` y `libqwayland-generic.so` en sus
respectivos perfiles. Bajo Weston, egui también cargó el cliente Wayland.
El [control de resultados](../../../scripts/test_debian_runtime.py)
coteja las 24 escrituras de los dos casos contra los informes guiados,
con el ejecutable, la salida, el tamaño y las dos huellas de cada paso.

La imagen incluye las bibliotecas de ejecución de Qt. Quedan pendientes
la revisión de licencias, la observación de los avisos y la validación
gráfica en los cinco destinos físicos.

## Matriz nativa

La [ejecución 52978556518](https://github.com/titoluyo/vrs/actions/runs/52978556518)
agrupó los cambios de foco, entrada de texto y Extensiones hasta
`f81c11381fea7ec15ab72566bdf671eee8a6629e`. Pasaron los diez trabajos,
incluidos Rust y Qt en Linux x64, Windows MSVC x64, macOS Intel y
macOS Apple Silicon. Tras el cierre, `python3 scripts/ci_usage.py 52978556518`
contabilizó 29 minutos redondeados y 0 USD de cómputo en runners estándar
del repositorio público. El empaquetado opcional de Actions quedó desactivado.

La ampliación de `check.sh` y los informes de Debian son posteriores a
esa matriz. Se verificaron en el laboratorio, con la suite de AGENTS.md
y las 19 pruebas de CTest. La ejecución de Actions no interactuó con
el portapapeles de un escritorio físico.
