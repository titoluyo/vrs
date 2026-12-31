# 7.6G · Pestañas y foco al dividir

En el control `a9a5273`, al dividir el editor con Ctrl+\, Orca anunciaba
la pestaña de la nueva vista. Qt marcaba como enfocada la pestaña
seleccionada de cada grupo. Además, al añadir la primera pestaña se
emitía un evento de selección antes de asociarla con una vista.

El [adaptador de accesibilidad](../../../../qt/accessible_tabs.cpp)
expone la barra cuando su primera pestaña ya tiene identidad. Distingue
la selección en cada grupo del foco del teclado en el editor. Cada
pestaña conserva el identificador de su vista al cambiar de posición.
La acción de activar pasa por el mismo comando que el clic. Los botones
de cierre siguen siendo controles independientes.

## Medición

Se repitió el [recorrido de dos grupos](../sway/README.md) en el mismo
entorno con Sway virtual, Qt 6.8.2 y Orca 51.2, ambos en Wayland. Se
reutilizaron los seis registros finales de ese ensayo como control.

| Pausa antes de ↓ | Foco en pestaña antes | Foco en pestaña después | Nueve mensajes completos antes | Nueve mensajes completos después |
|---|---:|---:|---:|---:|
| 300 ms | 3/3 | 0/3 | 1/3 | 2/3 |
| 2300 ms | 3/3 | 0/3 | 3/3 | 3/3 |

En los [resultados](runs.json), `selection` cuenta los eventos procesados
por Orca para la barra, `focus` las líneas de registro que sitúan el foco
en la pestaña y `speech` los anuncios solicitados de «reader.txt page tab».
Varias líneas pueden describir el mismo foco. Los números en `interrupted`
son posiciones desde 1 en la [secuencia de voz](../sway/runs.json).
El lector interrumpió la presentación del segundo grupo en una de las
pruebas rápidas con el cambio. La sonda devolvió error en esa ejecución.
La carga del equipo varió durante las pruebas. Falta evaluar la experiencia
de escucha en un escritorio real.

Los seis recorridos conservaron el foco directo al volver de Atajos y las
cinco huellas de la prueba anterior, incluidas las coordenadas del texto.
En tres recorridos adicionales, la [sonda AT-SPI](../../../atspi_tabs.py)
creó un documento con Ctrl+N y activó `reader.txt` mediante `Press`.
Los [tres resultados](action.json) fueron idénticos. Las tres acciones
de cierre eran visibles en el árbol antes y después. El grupo original
recuperó la selección de `one` con el cursor en 3 y el segundo conservó el
cursor en 8. El archivo permaneció intacto.

En el control, AT-SPI daba a cada barra el nombre de su pestaña activa
y marcaba dos pestañas como enfocadas además del editor. La sonda se
detuvo antes de `Press` al buscar las barras por su nombre. Con el cambio
se resolvieron ambas barras. En las tres activaciones se observó otro
problema al sustituir la vista de `Untitled-1`. Orca registró un paso
por el botón de posición antes de enfocar el texto. La comprobación
de `tabs.json` solo verifica el destino final de esa activación.

## Retorno al editor

En `d8b4e6a`, ocultar la vista de `Untitled-1` hacía que Qt eligiera el
siguiente control antes de que se mostrara la nueva vista. El
[editor](../../../../qt/editor.cpp) ahora libera el foco al retirarse.
El grupo conserva su propia selección. El primer intento, condicionado a
`hasFocus()`, falló en Weston. Durante la activación, la ventana podía
recordar el editor aunque este todavía no tuviera el foco de la aplicación.
Se limpian ambos estados antes de ocultar la vista.

El modo `VRS_TABS=1` ahora comprueba también el recorrido de Orca y deja
un informe en `report.json`. En las [tres activaciones de control y las
tres finales](return.json), la huella de `tabs.json` coincide. Cada control
registró dos líneas de foco en el botón de posición y una solicitud de
voz para ese botón. En las repeticiones finales ambos contadores quedaron
a cero y Orca recuperó la selección. No se cuentan como desvío las líneas
de texto sin nombre de la vista retirada. La prueba Qt vigila también
cada destino de teclado durante la activación y la vuelta. Se repitió
seis veces más en Weston, con resultado correcto en todas. La medición
de solicitudes de voz no prueba la audición de frases completas.

## Repetición

Usar las [dependencias y el aislamiento](../sway/README.md#repetición)
del ensayo anterior y directorios nuevos en cada repetición.

```sh
sh parity/orca_wayland.sh target/qt/vrs-qt target/tabs-rapido
VRS_SPLIT_DELAY=2300 sh parity/orca_wayland.sh target/qt/vrs-qt target/tabs-pausa
VRS_TABS=1 sh parity/orca_wayland.sh target/qt/vrs-qt target/tabs-accion
```

La [prueba de Qt](../../../../qt/drop_test.cpp) falló en el control al
consultar el foco. Ahora verifica también área, texto Unicode, acción,
selección, cambios sin guardar e identidad al cerrar la primera pestaña.
Pasaron los 16 casos de CTest en Linux. Se repitieron arrastre, entrada,
edición y navegación en Xvfb y Weston anidado. Los 46 pasos por perfil
coincidieron en estado con las tres referencias y se conservaron las
[mediciones visuales con sus diferencias](../../convert/README.md).

MinGW compiló el puente y pasó la inspección de la instalación. Los mismos
cuatro casos pasaron en Wine con FreeType, con avisos de winemenubuilder
y winebth. La comprobación cruzada de Rust para Windows MSVC y ambos
macOS excluyó el puente CXX. Sigue el aviso de compatibilidad futura de
block 0.1.6. Quedan pendientes las sesiones físicas, UI Automation y
VoiceOver, además de la [prueba en Hyprland](../../../../packaging/arch/README.md#comprobar-el-retorno-del-foco-en-hyprland).
