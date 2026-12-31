# 7.6G · Continuar la sangría con Intro en P06

El [modelo de edición](../../../crates/editor/src/indent.rs) usa la
sangría que precede al cursor o al inicio de la selección. Calcula su
columna con las paradas del documento y escribe el prefijo de la línea
nueva en el modo elegido. Por ejemplo, con cuatro espacios por nivel,
dos espacios y un tabulador alcanzan la columna cuatro. La línea original
mantiene esos tres caracteres. El salto y el prefijo se deshacen juntos.

Solo se inspecciona la sangría hasta el primer grafema de contenido o
el punto de inserción. Se conserva el texto a la derecha. Si se pulsa
Intro después de dos de los cuatro espacios iniciales, la nueva línea
contiene dos espacios nuevos y los dos restantes. El cursor queda entre
ambos pares. La regla se aplica al comando de edición de Qt y egui. Pegar
texto conserva el tratamiento de pegado.

## Repetición

Con el [entorno de paridad](../../README.md) y el [binario de
Qt](../../../qt/README.md#construcción-nativa), usar Bash y un directorio
nuevo por ejecución. Para la referencia sustituir `qt target/qt/vrs-qt`
por `code "$CODE"` y añadir `--container` solo en un contenedor aislado
que lo requiera.

```bash
out=$(mktemp -d)
export VRS_PRIVATE_XVFB=1
for mode in x11 wayland; do
    args=()
    if [[ $mode == wayland ]]; then args+=(--wayland); fi
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py qt target/qt/vrs-qt "$out/$mode" --enter "${args[@]}" &&
        cmp parity/phase76g/enter/code.json "$out/$mode/states.json" || exit 1
done
```

El [recorrido](../../indent.py) usa un archivo de texto plano UTF-8 con
CRLF. Cubre final, mitad e inicio de línea, interior de la sangría, dos
tabuladores, prefijo mixto, nivel incompleto, línea de espacios y selección
invertida. Guarda después de Intro y tras escribir una `x` para ubicar el
cursor. Guarda después de cada uno de los dos pasos de deshacer y exige
recuperar primero el estado tras Intro y luego los bytes originales.
En [Omarchy](../../../packaging/arch/README.md#continuar-la-sangría-con-intro-en-hyprland)
se puede repetir el caso mixto con el paquete extraído.

## Evidencia

En Linux x64 con Qt 6.8.2 se comparó el [control de 9089d37](before.json)
con la [referencia de VS Code 1.151.1](code.json). Cada perfil de Linux
cuenta con tres sesiones completas de referencia. Se descartó un intento
en Sway que no registró la marca del primer caso en disco y se repitió
en una sesión nueva.

| Perfil | Casos idénticos antes | Casos idénticos después |
|---|---:|---:|
| X11 en Xvfb | 1/9 | 9/9 |
| Wayland en Sway anidado | 1/9 | 9/9 |

El control solo coincidía al pulsar Intro al principio de la línea. Ahora
coinciden los nueve pares de estados y las dos restauraciones por caso.
El SHA-256 del ejecutable Qt de Linux es
`14583f8b90fb29c9dd292f7b04ad51f57abdf4d1b6eefd93cb326d01758b0f3a`.
También se repitió la [conversión](../convert/README.md) en ambos perfiles
con la comprobación de guardado compartida. Se conservaron el texto y las
selecciones de referencia en los seis pasos.

Las [pruebas de Rust](../../../crates/editor/tests/indent.rs) cubren
ambos modos de sangría, CR, LF y CRLF, una marca combinante, dos vistas
con selección multilínea invertida, deshacer y rehacer y un sufijo de
100 000 líneas Unicode que sigue sin indexarse por completo.
La [prueba de Qt](../../../qt/editing_test.cpp) comprueba el cursor y los
bytes tras Intro y deshacer. Pasaron los 16 casos de CTest en Linux y
las pruebas de edición y navegación en Xvfb y Weston anidado. MinGW
compiló con CXX y superó la inspección de instalación. Edición y navegación
pasaron en Wine con FreeType, con avisos de winemenubuilder y winebth.

En cada perfil se comprobaron los 46 pasos de estado frente a las tres
referencias. Las medidas por ventana y región se mantuvieron idénticas
a las del [control de conversión](../convert/README.md#paridad-visual-y-límites).
Persisten las diferencias visuales de ese control.

La comprobación cruzada de Rust para MSVC y macOS Intel y Apple Silicon
excluye el puente CXX. Persiste el aviso de compatibilidad futura de
`block 0.1.6`. Quedan pendientes las sesiones gráficas en equipos reales,
la sangría basada en la sintaxis y las preferencias de limpieza de espacios.
Esta comparación de texto plano cubre una parte de P06.
