# 7.6G · Confirmar el cierre de archivos con el mismo nombre

Dos carpetas pueden contener un archivo llamado `same & name.txt`.
En `84d87c3` las preguntas de guardado eran idénticas. En la primera
corrección la ruta se veía en pantalla, pero Orca seguía anunciando
solo el título de la alerta al entrar en ella.

| Versión | Etiqueta de la pregunta | Nombre de la alerta en AT-SPI |
|---|---|---|
| Inicial | Nombre del archivo | Cambios sin guardar |
| Intermedia | Ruta completa | Cambios sin guardar |
| Actual | Ruta completa | Cambios sin guardar · ruta completa |

En los [resultados](results.json), `$HOME` representa la carpeta temporal
de cada prueba. Los tres controles iniciales corresponden a la primera
pregunta de cada binario. El campo `speech` registra el texto enviado por
Orca a síntesis. No mide si la voz llegó a completar la frase antes de
recibir otra orden.

## Identidad y protección de los datos

El [modelo](../../../crates/app/src/lib.rs) obtiene la ruta canónica del
documento de la pregunta pendiente. La usan egui y Qt. El [puente](../../../crates/qt-bridge/src/actions.rs)
verifica el identificador y el tipo de pregunta al pedir la ruta. La
respuesta sigue ligada a la vista y la revisión que originaron la pregunta.
Los documentos nuevos conservan su nombre numerado. El
[diálogo Qt](../../../qt/dialogs.cpp) presenta la ruta como texto plano
y la incluye en el nombre accesible de la alerta. Guardar sigue siendo la
opción predeterminada y Escape cancela el cierre.

La [prueba del puente](../../../crates/qt-bridge/src/tests.rs) comprueba
que una pregunta ya resuelta no puede consultar la ruta de la siguiente
ni guardar su documento. La [prueba de Qt](../../../qt/editing_test.cpp)
usa dos carpetas, incluida `東京`, y nombres con `&`. En Unix incluye
también `<b>` para detectar la interpretación como HTML. La prueba
fallaba en el primer nombre antes del cambio. Se descarta provisionalmente
el primer texto y se cancela en el segundo. Al intentar salir de nuevo
se comprueba el orden de las preguntas, se guarda el primero y se descarta
el segundo. El primer archivo contiene `xbase` y el otro conserva `base`,
ambos con CRLF.

## Prueba de Orca en Wayland

Seguir la [preparación de Sway sin X11](../orca/sway/README.md#repetición)
en una cuenta de prueba sin otro lector activo. Ejecutar en serie, una
vez por carpeta nueva.

```bash
out=$(mktemp -d)
for n in 1 2 3; do
    VRS_CONFIRM_PATHS=1 sh parity/orca_wayland.sh target/qt/vrs-qt "$out/$n" || break
done
sha256sum "$out"/*/confirm.json
```

El [lanzador](../../orca_wayland.sh) abre dos documentos temporales,
escribe `y` en el segundo, vuelve al primero, escribe `x` y pulsa Ctrl+Q.
La [sonda](../../atspi_confirm.py) exige la alerta del proceso de la prueba,
la ruta en la etiqueta y en el anuncio de Orca y el foco en Guardar.
Activa Descartar y después Cancelar mediante AT-SPI. Lee el texto del
editor enfocado en cada pestaña y el lanzador compara los bytes en disco.

En las tres ejecuciones los informes normalizados coincidieron. Se
conservaron `xbase` e `ybase` en memoria, con CRLF, y `base` con CRLF
en los dos archivos. La prueba habitual de cambio de pestañas con Orca
también pasó. Los ensayos preliminares mostraron que hay que confirmar
el selector con Intro al simular Control con wtype, y que dos instancias
simultáneas del lector pueden interferir entre sí.

## Cobertura y límites

Pasaron 227 pruebas del workspace con rust-analyzer, una del laboratorio
Rust, 294 de Python, 16 de CTest, formato, Clippy, arquitectura y actionlint.
Se repitieron edición, ventana, entrada y navegación en Xvfb y Weston.
Durante la compilación cruzada se añadió la aserción del nombre accesible
cuando MinGW ya había compilado el diálogo anterior. Esa combinación falló
en Wine. Al reconstruir el diálogo y volver a enlazar, pasaron los cuatro
casos con Wine y FreeType. Hubo avisos de winebth y winemenubuilder.

Los chequeos de Rust para Windows MSVC y los dos Mac excluyeron CXX.
Persiste el aviso de compatibilidad futura de block 0.1.6 en macOS.
Las pruebas de Qt desactivan los diálogos nativos. Faltan la verificación
en [Hyprland](../../../packaging/arch/README.md#distinguir-archivos-con-el-mismo-nombre),
X11 físico, los dos Mac con VoiceOver y Windows 11 con Narrador.
