# 7.6G · Notificaciones de edición a lectores de pantalla

En la versión de [consultas UTF-16](../units/README.md), el lector podía
pedir el contenido, el foco y las selecciones de las dos vistas. Al cambiar
el documento, Qt emitía un aviso general. [AT-SPI](control.json) devolvía
el texto actualizado pero ningún evento de inserción o borrado.

La [sonda](../../atspi_edits.py) abre el archivo sintético en dos grupos
y deja el cursor del segundo en la línea siguiente. En el primero selecciona
`one` y ejecuta cinco acciones de teclado. Se observa cada vista tras cada
acción y se cotejan los eventos recibidos por la sonda con el registro de Orca.

| Acción | Texto eliminado | Texto insertado | Cursor activo | Cursor del otro grupo |
|---|---|---|---:|---:|
| Escribir x | one | x | 1 | 6 |
| Deshacer | x | one | 3 | 8 |
| Rehacer | one | x | 1 | 6 |
| Retroceso | x | — | 0 | 5 |
| Deshacer | — | x | 1 | 6 |

Las tres sustituciones producen dos avisos cada una por vista. El borrado y
su inversa producen uno cada uno. Se comprueban la posición inicial, longitud,
contenido y orden por vista, además del foco, selección, cursor y documento
completo. [Los resultados](candidate.json) incluyen ocho eventos por grupo.
Se guardan [huellas, eventos de Orca y protocolo Wayland](runs.json).
En cada entorno se ejecutó una vez el control y tres la revisión nueva.
Orca recibió 0 y 16 eventos por ejecución respectivamente. Voz y braille
estaban desactivados. La prueba cubre las notificaciones de la aplicación
hasta el lector en Xvfb y Weston anidado, ambos con Qt 6.8.2. Se mantiene
el aviso del adaptador de Qt sobre la suscripción `Window:Destroy:`.

Para reproducir con las [dependencias de Orca](../orca/README.md), ejecutar
solo en una cuenta de pruebas. El script usa un Xvfb privado.

```sh
VRS_EDITS=control sh parity/orca.sh ../antes/target/qt/vrs-qt target/control
VRS_EDITS=detail sh parity/orca.sh target/qt/vrs-qt target/edicion
VRS_WESTON=weston VRS_EDITS=detail sh parity/orca.sh target/qt/vrs-qt target/edicion-wl
```

Las pruebas de Rust cubren además CRLF, emoji, marcas combinantes, la
expulsión del historial y las revisiones omitidas. Se usa el aviso general
si faltan fragmentos, si su tamaño supera 64 KiB o si la posición no cabe
en Qt. Queda pendiente verificar estos eventos con VoiceOver en macOS Intel
y Apple Silicon y con un lector nativo en Windows 11.

## Controles de regresión

Pasaron 141 pruebas del workspace con rust-analyzer, 15 de CTest y la
comprobación gráfica de geometría en cuatro escalas. Se repitieron los
[46 pasos y las comparaciones por región](checks.json) frente a tres
referencias por perfil. Coincidieron los porcentajes de diferencia con la
prueba de consultas UTF-16 en Xvfb y Sway anidado. Persisten las diferencias
visuales en los seis casos. La revisión de los metadatos es la base sobre
la que se compiló el ejecutable local identificado por su SHA-256.

La comprobación de Rust para macOS Intel y Apple Silicon y Windows MSVC
excluyó el puente. La dependencia transitiva de macOS `block 0.1.6` mantiene
un aviso de incompatibilidad futura. La compilación de Windows GNU x64
incluyó Qt y CXX. En [Wine 10](wine.json) con FreeType pasaron las 22
pruebas del puente con rust-analyzer, las 14 pruebas de Qt y tres ciclos
de recuperación Qt → egui → Qt. Se observaron avisos de NTLM en Wine y
de vigilancia de rutas temporales con rust-analyzer. No se probó una
sesión nativa de Windows 11 ni de macOS en esta entrega.
