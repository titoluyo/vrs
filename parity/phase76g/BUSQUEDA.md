# 7.6G · Foco al navegar por resultados parciales

El [servicio de Rust](../../crates/services/src/search.rs) procesa hasta
128 mensajes por sondeo. El [panel Qt](../../qt/search.cpp) conserva
la dirección solicitada y el control que tenía el teclado. Cuando se
reciben más filas comprueba que aún corresponde ejecutar ese salto.
Otra orden de navegación lo sustituye. Al cambiar el foco, la consulta
puede seguir mostrando coincidencias sin mover la selección del editor.

## Controles de regresión

La [prueba de ventana](../../qt/search_test.cpp) usa dos archivos
temporales, una ruta con tilde combinada, contenido Unicode y cambios
sin guardar. En Debian 13 x64 con Qt 6.8.2 se ejecutó cada control
con el complemento offscreen antes de corregir su comportamiento.

| Gesto | Fallo observado | Resultado exigido |
|---|---|---|
| En la búsqueda de carpeta, abrir la coincidencia de café en el segundo archivo. Enviar Intro a la lista anterior con la primera fila resaltada | Volvía a abrir el primer archivo | Permanecen el segundo archivo, la selección y el foco. Escape, texto y una confirmación IME tardía dirigidos al campo tampoco alteran la consulta |
| Pedir la última de 257 coincidencias con Mayús+Intro y volver al editor antes del siguiente sondeo | Al terminar, el campo recuperaba el foco y cambiaba la selección | Se muestran los 257 resultados sin mover el cursor. Al repetir la orden y permanecer en el campo se selecciona el último |
| En la última fila de un lote parcial pedir la siguiente coincidencia | La selección saltaba al principio | Espera la siguiente fila y selecciona su texto, aunque sustituya una orden anterior de ir al final |

La prueba de cancelación también comprueba que el primer Escape durante
la búsqueda conserva el foco en el campo. El segundo cierra el panel.
Se comprueban los bytes originales de los dos archivos al terminar.

## Repetición

Desde la raíz del proyecto, tras [preparar Qt](../../qt/README.md#construcción-nativa)

```sh
cmake -S qt -B target/qt -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build target/qt --target search-test --config Release --parallel 2
ctest --test-dir target/qt -C Release -R '^search$' --output-on-failure
```

CTest usa offscreen. Para ejecutar el caso con el complemento de una
sesión de escritorio, usar el comando correspondiente al equipo.

| Sesión | Comando |
|---|---|
| Linux X11 | `target/qt/search-test -platform xcb` |
| Linux Wayland, incluido Omarchy | `env -u DISPLAY target/qt/search-test -platform wayland` |
| macOS Intel o Apple Silicon con CMake de una configuración | `target/qt/search-test -platform cocoa` |
| Windows 11 con MSVC y Qt en PATH | `target\qt\Release\search-test.exe -platform windows` |

## Evidencia local

- Las ocho repeticiones finales en Xvfb y las ocho con Weston anidado
  sin DISPLAY en el cliente pasaron. En un intento previo Xvfb no aceptó
  la conexión inicial. Para la serie final de xcb se mantuvo una pantalla
  privada durante los ocho procesos. En X11 se observó además que depender
  solo de FocusOut dejaba pasar algún salto. Se comprueba también el foco
  interno de la ventana al recibir cada lote.
- La compilación cruzada para Windows x64 con MinGW pasó la prueba bajo
  Wine con el motor de fuentes FreeType. Wine avisó del menú de inicio y
  del controlador Bluetooth. Falta probar esta versión con MSVC en
  Windows 11 y en las dos arquitecturas de macOS.
- SHA-256 de search-test en Linux
  `9e5c6a18463f4cf2d0f9ba6b62f94795a45dc4629f1cc723d9f66f64bf45ccdf`.
  En la compilación cruzada
  `216abc88fe8e2b9721c620ac884af9d73ff1af0a5311a7c2430d56daa4dddf20`.

El caso envía eventos Qt directamente a los controles, incluidos los
que ya perdieron el foco. Sigue pendiente comprobar la interacción
física con el teclado, el IME y el lector de pantalla en cada destino.
La prueba cubre regresiones de navegación y conservación de datos.
La comparación visual con VS Code sigue abierta.
