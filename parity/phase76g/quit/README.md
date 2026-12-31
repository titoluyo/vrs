# 7.6G · Salir con cambios pendientes

En la [prueba de líneas largas](../rows/README.md#corrección-y-cobertura)
de 31e97c1 histórico `31e97c1`
Ctrl+Q dejaba la ventana abierta en Wayland. El [registro de comandos](../../../crates/commands/src/registry.rs)
solo incluía el cierre del editor y el de la ventana. Faltaban la acción
`workbench.action.quit` y la traducción de la tecla Q a través del puente.

## Comandos y plataformas

| Acción | Linux | macOS | Windows 11 |
|---|---|---|---|
| Cerrar el editor activo | Ctrl+W | ⌘W | Ctrl+W |
| Cerrar la ventana | Ctrl+Mayús+W | ⌘Mayús+W | Ctrl+Mayús+W |
| Salir | Ctrl+Q | ⌘Q | Sin combinación asignada |

La tabla describe las combinaciones registradas en VRS. Se revisaron las
reglas de `workbench.action.quit` y `workbench.action.quickOpenView` en
`out/vs/workbench/workbench.desktop.main.js` de la [referencia 1.151.1](../../reference.json).
En Windows Ctrl+Q se reserva para Quick Open View, aún pendiente. En los
tres perfiles de Qt se puede usar File → Exit y buscar el ID de la acción
en la paleta. La tabla de atajos deja vacíos la combinación y el contexto
de salida en Windows.

El atajo se admite en el editor, el campo de búsqueda, el explorador,
el panel y las extensiones. Queda fuera del selector de pestañas y de los
diálogos. En el editor, una secuencia pendiente iniciada por Ctrl+K
consume Ctrl+Q y se cancela. Durante la composición del editor se mantiene
la preedición. La [prueba de entrada](../../../qt/input_test.cpp) comprueba
la reserva de la tecla frente a los atajos de Qt y que la ventana sigue
abierta con la composición activa.

El producto abre una ventana por proceso. El [despacho de Rust](../../../crates/app/src/actions.rs)
dirige Salir y Cerrar ventana a la misma confirmación de cambios. Cada
documento modificado requiere una decisión, incluidas las pestañas que
no están en primer plano. Un descarte es provisional hasta terminar el
cierre. Si se cancela la segunda confirmación se conservan ambos textos
y se vuelve a preguntar por los dos en el próximo intento. Los cambios
ya guardados en disco permanecen guardados.

## Comparación de salida en Linux x64

Se realizaron tres ensayos por aplicación y perfil en pantallas privadas
a 96 ppp con Qt 6.8.2 y VS Code 1.151.1. El [programa de prueba](../../quit.py)
crea un perfil nuevo por proceso y un documento de 200 líneas con CRLF,
acento combinado y emoji. Comprueba el foco, envía Ctrl+Inicio, escribe
`x` y pulsa Ctrl+S. Comprueba todos los bytes y el foco antes de pulsar
Ctrl+Q. Exige que el proceso termine con código cero en 15 segundos y
que el contenido siga intacto. Una terminación forzada durante la
limpieza de la prueba queda fuera de los resultados válidos.

| Perfil | VS Code | VRS Qt |
|---|---|---|
| X11 en Xvfb | [3 de 3](x11-code.json) | [3 de 3](x11-qt.json) |
| Wayland en Sway anidado sin XWayland | [3 de 3](wayland-code.json) | [3 de 3](wayland-qt.json) |

Los doce archivos guardados coinciden con la huella SHA-256 del texto
esperado. Los primeros intentos simultáneos con las compilaciones
agotaron los 30 segundos de espera de la ventana de VS Code en ambos
perfiles. Se repitió cada perfil por separado con el mismo límite.
El ensayo compara el cierre tras guardar. El comportamiento de VS Code
con restauración automática de cambios pendientes queda fuera de la
comparación.

Para repetir, preparar el [entorno de paridad](../../README.md) y
ejecutar desde la raíz con la ruta del ejecutable de referencia en
`CODE`. Usar `--container` solo con Code si lo exige un contenedor
aislado.

```bash
out=$(mktemp -d)
python3 parity/quit.py code "$CODE" "$out/x11-code.json"
python3 parity/quit.py qt target/qt/vrs-qt "$out/x11-qt.json"
python3 parity/quit.py code "$CODE" "$out/wayland-code.json" --wayland
python3 parity/quit.py qt target/qt/vrs-qt "$out/wayland-qt.json" --wayland
```

En una sesión real de Omarchy también se puede [cancelar la salida con
dos documentos de prueba](../../../packaging/arch/README.md#cancelar-la-salida-sin-perder-documentos).

## Regresión de los flujos

Se recorrieron los 46 pasos en cada perfil y se verificó su estado con
las tres referencias correspondientes. Frente al ejecutable anterior,
44 capturas de cada perfil coincidieron píxel por píxel. En P04 cambió
una zona de 14 × 5 píxeles de la barra de desplazamiento de la paleta
al crecer la lista. El porcentaje de diferencia frente a la referencia
se mantuvo con cinco decimales en esa captura. En P06 la tabla de atajos
muestra ahora la fila Exit. La diferencia de esa captura aumentó 0,05078
puntos porcentuales en ambos perfiles.

| Perfil | Capturas | Traza y comparación | Diferencia de P06 al abrir los atajos |
|---|---|---|---:|
| [X11](x11-meta.json) | [P04](x11-palette.png) y [P06](x11-chord.png) | [Entradas](x11-P06.json), [ventana](x11-flows.csv), [regiones](x11-regions.csv) | 22,41035 % → 22,46113 % |
| [Wayland](wayland-meta.json) | [P04](wayland-palette.png) y [P06](wayland-chord.png) | [Entradas](wayland-P06.json), [ventana](wayland-flows.csv), [regiones](wayland-regions.csv) | 22,47217 % → 22,52295 % |

Los metadatos indican la revisión de partida y la huella del ejecutable
con los cambios. La [serie anterior](../priority/README.md#regresión)
conserva los porcentajes previos. Los seis casos siguen abiertos en
la matriz de paridad.

Se repitió además el [recorrido de 10 MiB](../rows/README.md#corrección-y-cobertura)
en Sway. Tras alternar Fin e Inicio tres veces, pulsar AvPág, volver al
principio y guardar, Ctrl+Q cerró la ventana con código cero. Se recuperó
la misma franja de la primera fila y se verificaron los 10 485 761 bytes
tras el cierre.

## Pruebas y límites

Pasaron 210 pruebas de Rust del workspace con integración, una del
laboratorio, 237 de Python y 16 de CTest en Linux. También pasaron
formato, Clippy, arquitectura y actionlint. La primera prueba de entrada
esperaba dos filas al buscar `searchInputFocus`. Se actualizó para
comprobar los nombres completos de las acciones, incluido el prefijo
de Search: Find in Files, y la presencia de Exit según la plataforma.
Se repitieron composición, edición, entrada, navegación y extensiones en
xcb y Weston anidado. Tras dos fallos al conectar con pantallas Xvfb
independientes se usó un servidor privado con comprobación de disponibilidad
antes de la primera ventana.

La compilación cruzada MinGW superó la inspección de dependencias.
En Wine con FreeType pasaron composición, ventana, edición, entrada y
navegación. La prueba de entrada se recompiló y repitió con las
aserciones finales. Persisten avisos de menús y Bluetooth de Wine.
Las comprobaciones cruzadas de Cargo para MSVC y macOS Intel y Apple
Silicon excluyen CXX. Persiste el aviso de compatibilidad futura de
`block 0.1.6`. Quedan pendientes las sesiones físicas, la integración
con el menú de macOS y la comprobación nativa de Windows 11.
