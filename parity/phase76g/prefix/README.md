# P04 · Prefijos de acceso rápido y panel maximizado

En [VS Code 1.151.1](../../reference.json) el prefijo del cuadro determina
la operación. En Qt ahora se puede escribir `>` para buscar un comando,
`:` para ir a una línea o borrar el prefijo para volver a los archivos.
Ctrl+P, F1 y Ctrl+G eligen el contenido inicial.

[Referencia](reference.png) · [Qt anterior](before.png) ·
[Qt actual](panel.png) · [Maximizado](visible.png) · [Restaurado](restored.png)

En Xvfb las tres referencias ([1](ref1.json), [2](ref2.json), [3](ref3.json))
dieron los mismos resultados. Coincidieron 3 de 18 observaciones en
[0462aa2](before.json) y 18 de 18 en el [ejecutable actual](after.json).
Son observaciones encadenadas. Un salto fallido modifica el portapapeles
en los pasos posteriores. Los tres archivos mantuvieron sus hashes.

| Entrada en el cuadro | Resultado observado |
|---|---|
| Ctrl+P, `:150:5`, Escape | Se resalta el destino y se recupera la selección original `01` |
| Ctrl+P, `:150:5`, Enter | Al seleccionar hasta el fin de línea se copia `texto` |
| F1, retroceso, `b.txt` | Se abre el segundo archivo |
| Ctrl+P, `>Toggle Primary Side Bar Visibility` | Se oculta la barra lateral |
| Ctrl+G, retroceso, `c.txt` | Se abre `src/c.txt` |
| Ctrl+P, `>Toggle Panel` | La primera opción maximiza el panel |
| F1, `Toggle Panel` | El panel vuelve a la parte inferior |
| Ctrl+P, `>`, retroceso, `a.txt` | Se vuelve al primer documento con el panel visible |

La [prueba](../../quick_modes.py) comprueba el foco de la ventana, el
nombre del documento y el portapapeles. En el perfil oscuro de 1280 × 800
muestrea el resaltado en x=622 entre y=434 e y=446. Comprueba el fondo
en (731, 661), (622, 438) y (220, 300) para distinguir el panel inferior,
la maximización y la barra lateral. El contenido del panel difiere.
VS Code abre la terminal y VRS presenta Problemas.

Las [pruebas de Rust](../../../crates/qt-bridge/src/tests.rs) verifican
la invalidación de filas antiguas y el orden de las coincidencias exactas
y recientes. La [prueba de navegación](../../../qt/navigation_test.cpp)
elige la segunda fila con la flecha y verifica el atajo accesible.
Al maximizar con dos grupos se conservan ambas vistas, el cursor y la
altura previa del panel. Se reprodujo una pérdida de foco al cancelar
la paleta sobre el panel maximizado. Tras corregirla, Escape devuelve el
foco al panel y las teclas de edición dejan intacto el documento oculto.

## Reproducción

Usar el [entorno de paridad](../../README.md), CODE con la ruta del
ejecutable de referencia y directorios nuevos. Añadir `--container`
solo para VS Code en un contenedor aislado.

```sh
for n in 1 2 3
do
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
        python3 parity/quick_modes.py code "$CODE" "target/prefix/ref$n"
done
VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' \
    python3 parity/quick_modes.py qt target/qt/vrs-qt target/prefix/qt
```

## Regresión y diferencias visuales

En X11 y Wayland pasaron las comprobaciones de estado de los 46 pasos
frente a las tres referencias de cada perfil. Se repitieron los recorridos
ampliados de P02, P03 y P05 en X11. Los metadatos identifican la revisión
de partida `0462aa2` y el hash del binario ensayado.

Porcentaje de píxeles distintos en toda la ventana frente a la referencia.
Se compara con la [medición anterior](../jump/README.md).

| Perfil y paso | Antes | Ahora | Variación máxima de los controles | Evidencia |
|---|---:|---:|---:|---|
| Xvfb, apertura | 16,277 % | 17,311 % | 2,891 % | [Captura](x11/palette.png), [diferencia](x11/diff-palette.png) |
| Xvfb, filtrado | 16,903 % | 16,963 % | 2,894 % | [Captura](x11/filtered.png), [diferencia](x11/diff-filtered.png) |
| Sway anidado, apertura | 16,339 % | 17,373 % | 0,000 % | [Captura](wayland/palette.png), [diferencia](wayland/diff-palette.png) |
| Sway anidado, filtrado | 16,965 % | 17,025 % | 1,296 % | [Captura](wayland/filtered.png), [diferencia](wayland/diff-filtered.png) |

Al abrir la paleta sin filtro, la diferencia aumenta 1,03 puntos en los
dos perfiles. En Sway los controles fueron idénticos. VRS muestra los
atajos de su catálogo más reducido y en otro orden. La referencia empieza
con las cuentas y tiene menos filas con atajos visibles. También difieren
los iconos de configuración, la altura de fila y el resaltado de las
coincidencias discontinuas. Los seis casos mantienen el estado parcial.

- X11 en Xvfb · [Traza](x11/trace.json), [regiones](x11/regions.csv),
  [46 pasos](x11/results.csv), [entorno](x11/meta.json).
- Wayland en Sway anidado · [Traza](wayland/trace.json),
  [regiones](wayland/regions.csv), [46 pasos](wayland/results.csv),
  [entorno](wayland/meta.json).

Pasaron formato, Clippy, arquitectura, actionlint, 136 pruebas de Rust
con rust-analyzer, una del laboratorio, 95 de Python y 15 de CTest.
Se comprobaron diez pruebas Qt y cuatro escalas por perfil en Xvfb y
Weston anidado. Para macOS Intel y Apple Silicon y Windows MSVC se
comprobó Rust sin CXX desde Linux. Persiste el aviso de compatibilidad
futura de block 0.1.6 en macOS.

La compilación cruzada de Windows x64 con MinGW incluye CXX y Qt. En
[Wine 10](wine.json) pasaron 21 pruebas del puente y 14 de Qt, con
nueve cierres normales en tres recuperaciones. Hubo avisos de servicios
de Wine y vigilancia de rutas temporales. Quedan pendientes las pruebas
nativas en Windows 11 con MSVC y macOS en ambas arquitecturas, así como
la validación gráfica en los escritorios físicos.
