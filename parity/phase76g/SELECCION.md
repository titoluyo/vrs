# Selección primaria y foco en dos ventanas

Prueba funcional de Linux x64 en Xvfb a 96 ppp, con dos procesos de la
misma aplicación y perfiles separados. Cada proceso abre un archivo con
CRLF y una ventana de 1280 × 800. La sonda usa xdotool para enfocar,
escribir, arrastrar y pulsar el botón central. Lee PRIMARY y CLIPBOARD
con xclip. Solo se opera sobre una pantalla privada y archivos sintéticos.

## Recorrido

1. Copiar `destino` en la segunda ventana y volver a la primera. Arrastrar
   desde la primera columna para seleccionar `abc`. Comprobar que PRIMARY
   contiene `abc` y que CLIPBOARD conserva `destino`.
2. Volver a la segunda ventana. Pulsar el botón central al inicio, guardar
   y comprobar todos los bytes. CLIPBOARD debe conservar `destino`.
3. Copiar la selección de la primera ventana con Ctrl+C. Ir al inicio,
   escribir `z` y pulsar Ctrl+K. Dar el foco a la segunda ventana y
   recuperarlo. Ctrl+S debe guardar la primera. Verificar sus bytes.
4. Pegar con Ctrl+V al principio de la segunda ventana y guardar.
   Comprobar que el archivo contiene `abcabcdestino` y su CRLF.
5. En la primera ventana, seleccionar con Mayús+Fin la línea que contiene
   `zabc café 東京 🌍`. Comprobar PRIMARY antes y después de contraer
   la selección. CLIPBOARD debe seguir conteniendo `abc`.

La publicación automática sigue el límite de la referencia de VS Code
1.151.1 y espera 100 ms entre cambios. El puente consulta la selección de
la vista y comprueba su longitud UTF-16 antes de reservar la copia. Las
selecciones vacías y las mayores de 65 536 unidades conservan el contenido
anterior. El límite no se aplica a la copia explícita. Se evita publicar al
restaurar una pestaña o desde una vista oculta. Solo se acepta el pegado
con botón central cuando Qt ofrece ese canal y no se está componiendo texto.

## Resultados en X11

[Datos y hashes](seleccion.json) de VS Code 1.151.1 y de Qt 6.8.2. El
registro inicial de Qt en `f16748d` mostró que la copia explícita
funcionaba y la selección primaria estaba vacía. El botón central no
insertaba texto. Tras el cambio, los seis ensayos por aplicación
coinciden en selección por arrastre, pegado central y Ctrl+C/Ctrl+V.

| Cambio de foco | VS Code | Qt |
|---|---|---|
| 1100 ms | Tres guardados correctos, ambas selecciones y archivos coincidentes | Tres resultados idénticos a la referencia |
| 350 ms | Dos guardados correctos. En el tercero se conservó el archivo original y no se pudo seleccionar la línea editada | Tres guardados correctos y selección Unicode conservada |

Los tiempos indican la espera programada tras cambiar de ventana, más
el coste de la sonda. La referencia consulta el foco cada 500 ms con
un acorde pendiente. Un intervalo breve puede terminar antes del sondeo.
Qt cancela el acorde al recibir la desactivación para evitar ejecutar un
comando pendiente al volver. Esta diferencia queda registrada. La sonda
verifica el archivo en disco y la selección, sin observar el estado
interno del resolvedor de Code.

Pasaron las pruebas del límite UTF-16, la copia explícita y el rechazo
de identificadores de vista obsoletos en Rust. En xcb se probó también
el pegado sobre una selección, deshacer y la conservación de CLIPBOARD.
La primera ejecución usaba x=423 en Qt por el explorador visible al abrir
archivos sueltos. Después del [ajuste de pestañas](ARRASTRE.md#archivos-sueltos)
la [repetición de Qt](standalone/selection.json) usa x=123 como VS Code.
Se conservaron ambas selecciones y los hashes de los dos archivos.

En offscreen se simuló el botón central sin selección primaria.
Las ocho pruebas Qt pasaron con offscreen, xcb y Weston anidado.

## Wayland anidado

Se repitió el recorrido en Sway 1.10.1 sobre Xvfb con Pixman y XWayland
desactivado. Cada cliente usa un perfil nuevo y un espacio de trabajo
propio para conservar el tamaño y las coordenadas. El compositor
recibe los eventos de teclado y ratón simulados desde el servidor X11.
Los dos clientes se conectan directamente al socket Wayland del ensayo.
Se verifica el foco de la salida y de la superficie xdg_shell esperada
y su geometría de 1280 × 800 antes de interactuar tras cada cambio.
La selección y el portapapeles se leen por separado con wl-paste.

[Mediciones](seleccion-wayland.json) de tres repeticiones por aplicación
y por espera. En las seis ejecuciones de VRS, el botón central insertó
`abc` sin alterar `destino` y al volver a la primera ventana Ctrl+S
guardó el texto con la nueva `z`. Los dos archivos conservaron CRLF.
Se volvió a ejecutar el control de Qt en X11 y su informe fue idéntico
al [registro anterior](paste/delayed-x11.json). Las seis repeticiones
de VS Code 1.151.1 coincidieron con Qt en ambos archivos, la selección,
el portapapeles y la cancelación observada al cambiar de ventana. En esta
serie de Sway todos los cambios breves permitieron guardar el archivo.
El intervalo depende de la planificación del sistema y de la sonda.

Pasaron 172 pruebas del workspace con integración, 164 de Python y 15
de Qt. El control automático compara los dos hashes finales con los de
los bytes esperados y rechaza un cambio posterior al guardado.

## Reproducción

Usar los [requisitos de X11](../README.md) y los de
[la sonda de rendimiento](RENDIMIENTO.md#reproducción). En un contenedor
desechable que lo requiera se puede añadir `--container` a la orden
de Code. Para probar un cambio breve de foco añadir `--brief`. El programa
guarda el resultado antes de señalar las diferencias con una salida de error.

```sh
for n in 1 2 3; do
    python3 parity/two_windows.py code "$CODE" "target/seleccion/code-$n.json"
    python3 parity/two_windows.py qt target/qt/vrs-qt "target/seleccion/qt-$n.json"
done
```

Para Wayland añadir `--wayland` a las dos invocaciones con rutas de
salida nuevas. Se necesitan Sway, swaymsg y wl-paste en el PATH. Repetir
con `--brief` para la serie corta. La prueba de X11 prescinde del gestor
de ventanas. En Wayland el arnés usa espacios numerados de Sway.

El [arrastre de archivos](ARRASTRE.md) tiene una prueba independiente.
Quedan pendientes los cambios de foco y el intercambio entre dos pantallas
físicas, además de la validación en macOS y Windows. Las pruebas de Qt sin
selección primaria comprueban que el botón central conserva el portapapeles
normal sin pegar su contenido.
