# 7.6G · Cierre de una división con Ctrl+W

Con dos grupos sobre el mismo documento, al cerrar la última pestaña de
uno de ellos Rust eliminaba su vista. Qt ocultaba el grupo y aplazaba su
destrucción para terminar de procesar el atajo. Durante ese intervalo
el editor oculto seguía activo y ofrecía la interfaz de edición accesible.

En `7aee042` la [prueba Qt](../../../../qt/editing_test.cpp) conservó
la interfaz antes de pulsar Ctrl+W y solicitó después la inserción de
`late` en el desplazamiento 0. La revisión se mantuvo porque Rust rechazó
la operación. Falló la comprobación del mensaje de estado. También falló
la comprobación independiente de que la vista estuviese desactivada.

El [grupo](../../../../qt/group.cpp) ahora retira el editor antes de
ocultarse. Sigue el mismo procedimiento que el cambio de pestaña. Se
anulan el foco, las interfaces de texto y la composición, incluso si el
lector conserva una referencia. La prueba cierra ambos lados por turno,
comprueba los cambios de foco y guarda desde la vista que sobrevive.
El archivo conserva la edición anterior al cierre y sus 200 líneas CRLF.

## Prueba externa en Wayland

Se usó el [entorno de Sway y Orca sin X11](../sway/README.md#repetición)
con el mismo archivo y las [dos vistas](../views.json). Tras seleccionar
`one` en el primer grupo se cierra ese grupo o se pulsa Ctrl+2 para
cerrar el segundo. En una cuenta de pruebas aislada ejecutar desde la raíz
con una ruta nueva en cada ocasión.

```sh
VRS_CLOSE_GROUP=1 sh parity/orca_wayland.sh target/qt/vrs-qt target/cerrar-izq
VRS_CLOSE_GROUP=2 sh parity/orca_wayland.sh target/qt/vrs-qt target/cerrar-der
```

| Grupo cerrado | Único editor visible y enfocado | Cursor | Selección | Línea anunciada |
|---|---|---:|---|---|
| Primero | [Segundo](keep-2.json) | 8 | Vacía | hola café |
| Segundo | [Primero](keep-1.json) | 3 | one | one two |

En los [resultados](runs.json), el intento 0 de cada lado es el control
y los intentos 1 a 3 son las repeticiones finales. Se comparan los valores
de AT-SPI, el foco de Orca y sus solicitudes de voz para el editor y la
línea. El estado final coincide con el control. Solo la prueba dentro
del proceso fuerza una petición durante la retirada de la vista.
Orca registró avisos de que la aplicación no figuraba en el escritorio
accesible. Se conservan los recuentos. Falta comprobar la escucha física.

En Linux pasaron los 16 casos de CTest y se repitieron arrastre, entrada,
edición y navegación en Xvfb y Weston anidado. Los 46 pasos de cada perfil
coincidieron en estado con las tres referencias. Se mantuvieron las
[mediciones visuales](../../convert/README.md), incluidas sus diferencias.
MinGW compiló el puente y pasó la inspección de instalación. Los cuatro
casos pasaron en Wine con FreeType, con avisos de winemenubuilder y winebth.
Las comprobaciones cruzadas de Rust en Windows MSVC y ambos macOS excluyen
CXX. Persiste el aviso de compatibilidad futura de block 0.1.6. Faltan
las sesiones físicas en los cinco destinos.
