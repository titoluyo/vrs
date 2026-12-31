# 7.6E · Entrada y accesibilidad

**Estado parcial en Linux x64.** En X11 a 96 ppp se ejecutaron los 46
pasos de P01 a P06 con Qt 6.8.2 y las mismas entradas que en VS Code
1.151.1. [Metadatos del binario](x11/meta.json) sobre la revisión base
`f61ed5b`, [capturas y trazas](x11), [diferencias RGB](diff),
[medidas por paso](results.csv) y [324 medidas regionales](regions.csv).
En el perfil `--qt-input` se conserva cada gesto y solo se normaliza el
identificador de la ventana al redimensionar. El verificador sigue
comparando documento e indicador, foco de la ventana, portapapeles y
hashes de los archivos. El contenido sin guardar y el foco de cada
control se comprueban por separado.

La mediana de píxeles RGB distintos frente a la primera referencia
fue del 11,14 %. En P04 con el filtro de comandos fue del 17,45 %.
La mayor diferencia corresponde a la [tabla de atajos](diff/P06/chord.png)
con un 78,49 % frente a un máximo del 0,92 % entre referencias. Aunque
el diálogo centrado mide 1024 × 614 a 1280 × 800, varían el sombreado
de toda la ventana, la tipografía, las etiquetas y las filas. La tabla
solo enumera los atajos de VRS. Los 46 estados coinciden en los campos
medidos por el verificador. Sigue pendiente la paridad visual.

## P04 · Acceso rápido

Ctrl+P encuentra [c.txt](x11/P04/query-cancel.png) en src aunque la
carpeta esté plegada. Escape conserva A y el segundo intento con Enter
[abre C](x11/P04/open.png). F1, el filtro
[Toggle Primary Side Bar Visibility](x11/P04/filtered.png) y Enter
[ocultan el explorador](x11/P04/action.png). La caja mide 602 px y se
sitúa arriba, centrada. El recorrido de archivos llega por lotes y se
cancela al cerrar. La coincidencia es por subcadena. Quedan diferencias
en el orden de los resultados, historial, búsqueda difusa, iconos y
catálogo de comandos. Ctrl+G también usa el selector. P05 recibe ahora
una sola secuencia para el salto a 150.

## P06 · Teclado y composición

1. Ctrl+Mayús+Derecha selecciona 001. Ctrl+Mayús+X abre
   [Extensiones](x11/P06/extensions.png), con foco en el filtro. Ctrl+1
   devuelve el foco al editor con la selección intacta. El portapapeles
   contiene BASE durante estos pasos. El panel local permanece abierto.
2. [Ctrl+X](x11/P06/cut.png) escribe 001 en el portapapeles y corta una
   vez. [Ctrl+Z](x11/P06/undo.png) restaura la selección y el estado
   limpio. Ctrl+K Ctrl+S muestra la [tabla de atajos](x11/P06/chord.png).
   Ctrl+W cierra la tabla. No guarda ni cierra el documento.
3. [Multi_key, apóstrofo y e](x11/P06/compose.png) reemplaza 001 por
   una é. La [captura de referencia](../linux/ref1/P06/compose.png)
   muestra e entre apóstrofos y una sugerencia. Los títulos y hashes
   coinciden porque el cambio sigue en memoria. Se registra la diferencia
   del texto. La entrega de teclas de composición depende del cliente
   gráfico y del método de entrada del sistema.

La [prueba de Qt](../../qt/input_test.cpp) inyecta QInputMethodEvent
para cancelar preedición, confirmar 仮名 una vez y reemplazar una unidad
anterior. Se comprueban selección y revisión, copia, corte, pegado,
deshacer, secuencias y el rechazo de una edición parcial de un emoji.
La [prueba del editor](../../crates/editor/tests/editing.rs) cubre la
selección inversa con CRLF, acento combinado y emoji. Faltan los IME
nativos de cada escritorio, el formato de atributos de preedición y las
demás modalidades del portapapeles, incluida la selección primaria de X11.

## Lector de pantalla

Con Orca 48.1 y AT-SPI 2.56.2 en Xvfb se dividió un archivo sintético,
se movió el segundo cursor y se seleccionó la primera palabra en el
primer grupo. [La sonda AT-SPI](../atspi_probe.py) comprobó
[dos vistas editables](access/views.json) del mismo texto con cursores
8 y 3. Solo la primera estaba enfocada, con la selección one de 0 a 3.
[Orca registró](access/observed.txt) el movimiento, la selección y el
foco. Voz y braille se desactivaron para la prueba. El lanzador temporal
de Orca omitió procesos zombis de una ejecución anterior al detectar
instancias. No se sustituyó ninguna sesión activa. Quedan por investigar
[avisos del complemento de Qt](access/qt.txt) durante la sesión sobre
Window:Destroy y un evento de texto para una interfaz inválida.

La prueba de accesibilidad de CTest usa dos instancias de QAccessible,
comprueba selección, edición, geometría y rechazo de posiciones inválidas.
Se repitieron los cuatro ejecutables de prueba en xcb sobre Xvfb y
Wayland con Weston anidado sin DISPLAY en el cliente. No se han validado
todavía escritorio físico, IME nativo con candidatos, salida hablada,
Orca sobre Wayland real, VoiceOver en las dos arquitecturas ni Narrador
en Windows 11.

## Reproducción

Con el [SDK de Qt](../../qt/README.md) y el [perfil X11](../README.md)
en una cuenta de prueba aislada, desde la raíz y con destinos nuevos.

```sh
python3 parity/x11.py qt target/qt/vrs-qt target/entrada
for n in 1 2 3; do
  python3 parity/check_state.py target/entrada parity/linux/ref$n --qt-input
done
python3 parity/compare.py target/diff-entrada target/entrada parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
python3 parity/regions.py target/regiones.csv target/entrada parity/linux/ref1 parity/linux/ref2 parity/linux/ref3
sh parity/orca.sh target/qt/vrs-qt target/lector
```

Para comprobar las evidencias guardadas usar `parity/phase76e/x11` en
lugar de `target/entrada` en la verificación y las comparaciones. El
[último script](../orca.sh) requiere Orca en inglés, D-Bus, AT-SPI y
PyGObject en Python del sistema. Ejecutarlo sin otro lector activo.
