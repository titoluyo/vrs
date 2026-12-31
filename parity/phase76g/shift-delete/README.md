# 7.6G · Cortar con Mayús+Supr en P06

En Linux y Windows el [resolutor de atajos](../../../crates/commands/src/lib.rs)
envía Mayús+Supr al mismo comando de corte que Ctrl+X cuando el foco está
en el editor. Antes se borraba un grafema o la selección y el portapapeles
conservaba su contenido anterior. En macOS se conserva el comportamiento
de Supr con Mayús y el corte con ⌘X.

[Qt](../../../qt/input.cpp) comprueba que el portapapeles haya aceptado
el texto. Antes de borrar, el [puente](../../../crates/qt-bridge/src/text.rs)
comprueba que la revisión, la vista y la selección siguen siendo válidas.
Las [pruebas del resolutor](../../../crates/commands/tests/shortcuts.rs)
cubren los modificadores adicionales, el cambio de contexto y la
cancelación de una secuencia pendiente. La [prueba de entrada de Qt](../../../qt/input_test.cpp)
comprueba el corte de línea y de selección y los dos pasos de deshacer.

## Repetición

El [recorrido](../../indent.py) usa un archivo con CRLF y sin salto al
final. Antes de cada caso, un proceso externo escribe `BASE` en el
portapapeles. Se guarda el archivo tras cortar y se lee el portapapeles.
Tras deshacer y guardar se exigen los bytes originales y el mismo
portapapeles que después de cortar. Se cubren la primera línea, una
intermedia, una vacía, la última, una selección invertida de un emoji
y otra que incluye CRLF y un carácter de la línea siguiente.

Con los [requisitos de paridad](../../README.md) y el [binario
Qt](../../../qt/README.md#construcción-nativa), ejecutar en Bash.
Para comparar con VS Code sustituir `qt target/qt/vrs-qt` por
`code "$CODE"`. Añadir `--container` solo en un contenedor aislado
que lo requiera.

```bash
out=$(mktemp -d)
export VRS_PRIVATE_XVFB=1
for mode in x11 wayland; do
    args=()
    if [[ $mode == wayland ]]; then args+=(--wayland); fi
    xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/indent.py qt target/qt/vrs-qt "$out/$mode" --shift-delete "${args[@]}" &&
        cmp parity/phase76g/shift-delete/code.json "$out/$mode/states.json" || exit 1
done
```

En [Omarchy](../../../packaging/arch/README.md#cortar-con-mayússupr-en-hyprland)
se pueden probar el corte de línea y el de selección con el paquete extraído.

## Resultados

Cada caso exige que coincidan tanto los bytes guardados como el contenido
del portapapeles. En Linux x64, las tres repeticiones de VS Code 1.151.1
en cada perfil produjeron la [misma referencia](code.json). El [control
de 5fe0239](before.json) conservó `BASE` en los seis cortes. En la fila
vacía y en las dos selecciones, mirar solo el archivo habría ocultado el
error. Al cortar la última línea, la referencia añade CRLF a `fin` en el
portapapeles aunque el archivo original no termine en salto de línea.

| Perfil | Antes | Después con Qt 6.8.2 |
|---|---:|---:|
| X11 en Xvfb | 0/6 | 6/6 |
| Wayland en Sway anidado | 0/6 | 6/6 |

El SHA-256 del binario de Linux pasó de
`14583f8b90fb29c9dd292f7b04ad51f57abdf4d1b6eefd93cb326d01758b0f3a` a
`3bab42ee1d16e044a7fe17b8baf103445aa96ddf126e70d3e30afef00d71a95b`.
Los 16 casos de CTest pasaron en Linux. Se repitieron las pruebas de
entrada, edición y navegación en Xvfb y en Weston anidado.

Se repitió el recorrido en Qt cambiando únicamente `shift+Delete` por
`ctrl+x` en la función `shift_delete`. Los resultados de los dos atajos
coincidieron en ambos perfiles. La compilación cruzada con MinGW y CXX
superó la verificación de instalación. En Wine con FreeType pasaron
entrada, edición y navegación, con avisos de winemenubuilder y winebth.

Los 46 pasos de estado pasaron frente a las tres referencias de cada
perfil. Las medidas por ventana y región coinciden con las del
[control de conversión](../convert/README.md#paridad-visual-y-límites).
Persisten las diferencias visuales del control. La comprobación cruzada
de Rust para Windows MSVC y ambos macOS excluyó el puente CXX. En macOS
persiste el aviso de compatibilidad futura de `block 0.1.6`. Quedan
pendientes las pruebas gráficas en los equipos reales.
