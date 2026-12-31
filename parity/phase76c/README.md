# 7.6C · Edición en dos grupos

Se ejecutó P05 con el editor de Qt sobre Linux x64, Qt 6.8.2, CXX 1.0.206
y Rust 1.101.0. El [metadato](x11/meta.json) identifica el binario por su
SHA-256. La revisión registrada es la base `457763c` sobre la que se
construyó C. Los siete pasos de X11 se verificaron frente a las tres
referencias de VS Code. [Capturas](x11/P05), [traza](x11/P05/trace.json)
y [diferencias por paso](results.csv).

| Paso | Evidencia | Píxeles diferentes |
|---|---|---:|
| [A](x11/P05/A.png) | Abrir a.txt, 200 líneas con CRLF, acento combinado y emoji | 56,70 % |
| [División](x11/P05/split.png) | Dos vistas del mismo documento | 60,47 % |
| [Salto](x11/P05/jump.png) | Ctrl+G y línea 150 en la segunda vista | 60,83 % |
| [Edición](x11/P05/edited.png) | Insertar z en la primera. La línea 150 continúa visible en la segunda | 60,67 % |
| [Deshacer](x11/P05/undo.png) | Ctrl+Z desde la segunda recupera el estado limpio | 60,44 % |
| [Cerrar](x11/P05/closed.png) | Insertar y en la primera y cerrarla. La segunda conserva el cambio | 56,73 % |
| [Guardar](x11/P05/save.png) | Ctrl+S guarda los bytes esperados y quita el indicador de cambios | 56,75 % |

Las trazas verifican ventana enfocada, título normalizado e indicador,
entradas y hashes de los archivos. En P05 no hay operaciones de portapapeles.
El archivo en disco se mantuvo intacto hasta Guardar. El SHA-256 final
`c8de9083115cc51a0a1e7c87a9620d907515140743d82dabae463533e6478119`
coincide con VS Code. [CTest](../../qt/editing_test.cpp) verifica además el
cursor y el desplazamiento de la segunda vista tras editar en la primera.

**Diferencias de perfil.** En C el archivo se pasa por argumento. Se omite
el clic inicial en el explorador hasta D. Ctrl+G abre un diálogo numérico
de Qt. Xvfb sin gestor de ventanas requiere dirigirle el foco y devolverlo
al editor. Se separan las teclas de apertura y las de entrada del número.
El comparador conserva ambas diferencias en el CSV. El verificador solo
aplica estos dos ajustes al seleccionar `--qt-groups`. La ventana aún
carece del marco de trabajo, explorador y pestañas de D y del acceso rápido
de E. El desplazamiento, los colores y las fuentes también afectan las
imágenes. Las diferencias superan el ruido entre referencias en cada paso.

**Wayland.** Se repitieron los gestos de P05 mediante teclado con Weston
anidado sobre Xvfb. El cliente usó el complemento wayland sin DISPLAY.
Se comprobó el mismo hash final. También pasaron las dos pruebas de
ventana en xcb, Wayland anidado y offscreen. Las pruebas de sesión real
y de accesibilidad en Wayland, macOS Intel, Apple Silicon y Windows 11
siguen pendientes. Una ejecución de CTest en CI usa offscreen.

## Reproducir en Linux

En la revisión `d59d99c` con los [requisitos de X11](../README.md) y el [ejecutable compilado](../../qt/README.md),
desde la raíz y con directorios de salida nuevos

```sh
python3 parity/x11.py qt target/qt/vrs-qt target/grupos --cases P05
for n in 1 2 3; do
  python3 parity/check_state.py target/grupos parity/linux/ref$n --qt-groups
done
python3 parity/compare.py target/diff-grupos target/grupos parity/linux/ref1 parity/linux/ref2 parity/linux/ref3 --case P05
```

También se pueden comprobar las capturas de esta entrega sustituyendo
`target/grupos` por `parity/phase76c/x11` en los dos últimos comandos.
