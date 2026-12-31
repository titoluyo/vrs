# 7.6G · Ctrl+P con Orca

En [0d6d46b](before.json) las flechas cambiaban la fila seleccionada
en AT-SPI. Como el foco de teclado seguía en el filtro, Orca leía las
teclas y omitía el resultado. Al buscar dos archivos llamados `nota.txt`
era necesario abrirlos para saber cuál se había elegido.

## Prueba de selección y apertura lateral

La [sonda](../../atspi_files.py) crea dos archivos de prueba mediante el
[lanzador de Orca](../../orca.sh) y consulta desde otro proceso el texto
del filtro, la fila seleccionada, el foco y el contenido del editor.
Verifica el orden y el número de anuncios recibidos por Orca y el texto
que este prepara para el sintetizador. Los pasos se realizan con pausas
para distinguir los cambios.

| Entrada | Selección | Texto de Orca con Qt 6.8.2 |
|---|---|---|
| Ctrl+P y `nota` | a/nota.txt | 1 of 2, a/nota.txt |
| ↓ | b/nota.txt | 2 of 2, b/nota.txt |
| Añadir `z` | Ninguna | No matching files |
| Retroceso | a/nota.txt | 1 of 2, a/nota.txt |
| ↓ | b/nota.txt | 2 of 2, b/nota.txt |
| Ctrl+Intro | Editor derecho | dos |
| Ctrl+P y Escape seguidos | Vuelve al mismo editor | Sin anuncios de filas posteriores al cierre |

Tres repeticiones con xcb en Xvfb y tres con el cliente Qt Wayland en
Weston anidado dieron el mismo [resultado](qt.json). Los anuncios del
selector pasaron de 0 a 5 por ejecución. El lector identifica también
el atajo de apertura lateral en la descripción del filtro. Se conservan
[huellas, avisos y entradas del protocolo](runs.json) de las doce pruebas.
Los JSON de cada versión coinciden byte a byte entre perfiles.

## Implementación y límites

- El [adaptador](../../../qt/picker_feedback.cpp) espera 160 ms para agrupar
  cambios de fila y del índice. Solo anuncia un resultado distinto con
  el filtro enfocado y visible. Cancela al salir o cambiar de modo.
  Espera al último lote para anunciar que no hubo coincidencias.
- Una primera prueba actualizaba la descripción y enviaba un anuncio.
  Orca preparaba dos lecturas de cada ruta. A partir de Qt 6.8 se usa
  `QAccessibleAnnouncementEvent` y la descripción solo informa del atajo.
  Qt 6.5–6.7 usa la descripción como alternativa, aún sin validar con lector.
- Las [filas](../../../qt/file_rows.cpp) se reutilizan y se cancelan
  pulsaciones pendientes al sustituir los resultados. CTest comprueba
  que un cambio de resaltado conserva el índice y que cambiar de archivo
  entre pulsar y soltar el botón no abre otra ruta.
- Los avisos de Qt por rutas accesibles caducadas pasaron de 392–530 a
  179 por ejecución. También se observaron avisos de `indexOfChild` y
  `Window:Destroy`. No se detectaron eventos de texto para interfaces
  inválidas. En los registros de apertura puede aparecer el botón de
  búsqueda y la pestaña además del editor. La prueba comprueba el foco
  del campo y del editor en cada consulta, sin exigir silencio durante
  todas las transiciones.
- Se usaron Orca 48.1 y AT-SPI 2.56.2 en Debian 13 x64. La opción de voz
  se activó con un socket privado sin servidor. La evidencia corresponde
  al texto de `SPEECH OUTPUT`. Quedan pendientes audio, braille, una
  sesión completa de Wayland, VoiceOver, Narrador y la comparación con
  lectores en VS Code. Orca y la entrada de teclado se ejecutaron en X11.

La [comprobación posterior del botón](CONTROLES.md) registra el
resultado de corregir las referencias a filas caducadas y el acceso
a la acción de apertura lateral desde el árbol de AT-SPI.

## Reproducción

Preparar el [entorno aislado de Orca](../orca/README.md#reproducción).
El cliente Wayland se inicia sin DISPLAY ni XAUTHORITY. Para repetir
el control usar el ejecutable de 0d6d46b con la sonda nueva. Se espera
que la validación falle después de escribir `files.json` en ese control.

```sh
for n in 1 2 3; do
  VRS_FILES=1 sh parity/orca.sh target/qt/vrs-qt "target/lector-x11-$n"
  VRS_FILES=1 VRS_WESTON=weston sh parity/orca.sh target/qt/vrs-qt "target/lector-wayland-$n"
done
python3 -m unittest discover -s parity -p test_atspi_files.py
```

Para escuchar el resultado en un equipo con Hyprland, usar la
[prueba de Omarchy](../../../packaging/arch/README.md#comprobar-ctrlp-con-orca).

## Regresión y portabilidad

En Xvfb y Sway sin XWayland se verificaron los 46 estados con las tres
referencias de cada perfil. Los CSV de ventana y regiones coinciden con
los de [0d6d46b](../quick-side/README.md). También coincidieron las seis
consultas de abreviaturas, las cinco de rutas y los siete estados de la
apertura lateral. La igualdad de estas mediciones conserva las diferencias
visuales previas respecto a Code.

El recorrido anterior de [dos grupos y atajos](../orca/README.md) se
repitió una vez por perfil con los dos binarios. Los cinco JSON de
selección, tabla y geometría coinciden entre versiones en ambos perfiles.
El primer carácter del grupo derecho en Xvfb se ubica en x=586 y vuelve
en x=736. El desplazamiento de dos píxeles respecto a la medición de
d195ade ya estaba presente en 0d6d46b.

Pasaron 185 pruebas del workspace Rust con las opcionales, 186 de Python
y 15 de CTest. Se probaron el arranque reubicado en Linux, la navegación
en Xvfb y Weston y la compilación cruzada con MinGW x64 y navegación en
Wine. Persisten avisos de Wine sobre el creador de menús y Bluetooth.
La comprobación cruzada de Rust para Windows MSVC y ambos macOS excluye
el puente. Se mantiene el aviso de compatibilidad futura de `block 0.1.6`.
Falta ejecución nativa en Windows 11 y ambos macOS.
