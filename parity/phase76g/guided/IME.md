# 7.6G · Composición, cancelación y recuperación

`--ime` añade tres ventanas antes de la recuperación habitual. Usa esta
opción si ya tienes un método de entrada que permita componer y elegir
`日`. Si tu escritorio escribe directamente el carácter, sin mostrar
el texto provisional, omite la opción. Los otros recorridos funcionan
por separado. El documento de 200 filas y todos los perfiles son nuevos.

## Cómo repetirlo

En Omarchy x64, desde la raíz de una copia actualizada, sin sudo y en
una terminal de Hyprland, ejecuta

```bash
python3 scripts/arch_session.py --linux wayland --ime
```

Son nueve ventanas sucesivas. Puedes combinar `--ime` con `--full-input`
y `--conflict`. Usa la orden con `--repeat` que imprime el lanzador para
reutilizar los binarios. El cambio de vista durante la composición llegó
en `645fa05`. En una sesión X11 usa `--linux xcb`. Elegir xcb dentro de
Hyprland prueba XWayland.

Si usas una instalación local de CMake, añade `--ime` a la
[orden de tu sistema](README.md#preparar-el-equipo-de-destino).
Con los pares de paquetes locales de confianza, usa un directorio de
salida nuevo en cada equipo y el índice de su arquitectura.

```sh
# macOS Intel o Apple Silicon
python3 scripts/packaged_recovery.py actual/packages.json ensayo-ime --ime

# Windows 11 x64 con MSVC
python -X utf8 scripts/packaged_recovery.py actual/packages.json ensayo-ime --ime
```

## Qué observar

1. En la sección de composición de Qt, ve al inicio y selecciona `foo`
   con Mayús+Derecha tres veces. Desplázate con la rueda hasta ocultar la
   primera fila, sin cambiar la selección. Empieza a componer `日` sin
   pegar ni confirmar. Comprueba que la primera fila vuelve a verse con
   el texto provisional. Cancela la composición y comprueba que reaparecen
   las filas anteriores al gesto. Pulsa Supr (Fn+Retroceso en Mac), guarda
   y cierra. Debe desaparecer solo `foo`, conservando el espacio.
2. En la segunda ventana de Qt ve al inicio y oculta de nuevo la primera
   fila. Comprueba que la composición aparece allí y confirma `日`. Guarda
   y cierra. Con Cangjie 5 en el laboratorio se usó A para componer,
   Escape para cancelar y 1 para elegir el primer candidato.
3. En egui ve al inicio y borra `日` con Supr o Fn+Retroceso. Guarda y
   cierra. Vuelve al teclado habitual para las letras x y r de la
   [recuperación](README.md#criterios).

Después de cada ventana de Qt de esta sección, responde `s` en la
terminal solo si viste lo indicado. El lanzador verifica los bytes antes
de preguntar. Si falla un paso, conserva el número y el error. Un fallo
deja los archivos de prueba sin emitir un informe de éxito. Si termina,
comparte `report.json`, el método de entrada y dónde apareció el panel
de candidatos. Indica si usaste un escritorio físico, anidado o remoto.

Para cotejar dos revisiones, incluye la opción en ambos ensayos de
[recuperación](../../../scripts/compare_recovery.py), con y sin
`--fallback`. Se validan ambas respuestas, los gestos, las huellas y
las longitudes. El indicador `terminal` registra si la entrada estándar
era una terminal. Por sí solo no acredita intervención humana.

## Evidencia de laboratorio

[Informes de Xvfb y Weston](ime.json) en Debian 13 x64, Qt 6.8.2,
ejecutables de `645fa05`, ventanas de 1280 × 800 e IBus Cangjie 5.
Se repitió dos veces por perfil, con informes idénticos por perfil.

| Operación | Bytes en disco | Comprobación |
|---|---:|---|
| Cancelar en Qt y borrar la selección | 2.206 | Se conserva el espacio inicial, el acento combinado, el emoji y los CRLF |
| Confirmar 日 en Qt | 2.209 | Se añaden los tres bytes UTF-8 al principio |
| Reabrir en egui y borrar 日 | 2.206 | Coincide la huella del primer guardado |

El controlador externo envió las teclas y las dos respuestas por tubería
(`terminal: false`). En las capturas, la fila superior cambió de la 37
a la 1 y volvió a la 37 al cancelar. En X11 el panel apareció junto al
texto. En Weston el editor usó Wayland y el panel externo de IBus quedó
en la esquina superior izquierda de la pantalla X11. Queda por verificar
su posición en el escritorio de destino. La [comparación con VS Code y
la prueba de text-input-v3](../ime-scroll/VERTICAL.md) documentan por
qué VRS conserva la selección al cancelar.

El entorno de laboratorio tenía IBus fuera de las rutas del sistema.
Sin localizar `ibus-daemon`, Qt insertó una `a` literal y el control de
bytes rechazó el ensayo. El controlador expuso su directorio en PATH
para la prueba y el prefijo incluyó los complementos de Wayland. Se
probó tanto `IBUS_ADDRESS_FILE` explícito como la detección de un único
archivo de la pantalla en el directorio de configuración de pruebas.
El [lanzador Linux](../../../scripts/native_ime.py) conserva las rutas
de ejecución del sistema y limita la conexión al método de entrada a
esas dos ventanas de Qt. No incluye rutas ni direcciones del bus en
el informe. Sigue pendiente la validación en los cinco escritorios reales.
