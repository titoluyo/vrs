# 7.6G · Selección y borrado por palabra

El [recorrido](../../words.py) abre un proyecto temporal con
[estos archivos](initial.json). El texto de `alpha.txt` es
`uno  café.foo_bar + e\u0301\r\n  fin`. Hay dos espacios tras `uno` y dos
antes de `fin`. El primer acento es precompuesto y el segundo combinado.
En cada observación se comprueba también que la ventana conserva el foco
y que el título indica el archivo guardado.

| Observación | [ba79987](before.json) | Qt actual | [VS Code 1.151.1](reference.json) |
|---|---:|---:|---:|
| Ctrl+Mayús+→ desde el principio, copiar tras cada paso | 4/8 | 8/8 | 8/8 |
| Ctrl+Mayús+← desde el final, copiar tras cada paso | 0/8 | 8/8 | 8/8 |
| Ctrl+Supr desde el principio, guardar y leer los bytes | 0/7 | 7/7 | 7/7 |
| Ctrl+Retroceso desde el final, guardar y leer los bytes | 0/7 | 7/7 | 7/7 |
| Siete veces Deshacer y guardar tras cada serie de borrados | 2/2 | 2/2 | 2/2 |

Las dos coincidencias de deshacer del control anterior se deben a que no
había borrado nada. Los resultados son iguales en Xvfb y Sway anidado.
Las [sumas de las trazas](samples.csv) permiten compartir la misma traza
para Qt y la referencia. En la tercera muestra X11 de Code, el título
todavía indicaba cambios tras el primer retroceso. Los bytes ya eran
correctos. Se añadió una espera acotada para el título y se repitió.
Se conservan las cuatro mediciones.

## Alcance

El modelo recorre grafemas desde el cursor sin crear una lista de
caracteres. La selección hacia la derecha incluye el punto con
`foo_bar`. El borrado hacia adelante elimina el punto por separado.
Con una selección activa se borra solo el rango y Deshacer recupera
la orientación. La prueba de Rust de 100 000 líneas comprueba el
desplazamiento de una segunda vista y que el índice continúa parcial.
Se usan separadores fijos. Queda por contrastar la configuración de
separadores, la segmentación por idioma y los teclados físicos.

Los metadatos de [X11](x11-meta.json) y [Sway](wayland-meta.json)
indican la revisión base del árbol de trabajo. El campo `binary` identifica
la compilación con los cambios. En ambos perfiles se comprobaron los 46 pasos contra los tres controles
de cada perfil. Los porcentajes por ventana y región coinciden con los
de [ba79987](../priority/README.md#regresión). Persisten las diferencias
visuales de P06.

En [X11](x11-orca.txt) y [Weston anidado](wayland-orca.txt) Orca sin
voz registró el cursor de la segunda vista en 8, el foco en la tabla de
atajos y el regreso a la selección `one`. AT-SPI informó del mismo
[estado de las dos vistas](views.json) antes y después. En Weston el
[cliente Qt usó Wayland](protocol.txt) y la entrada simulada y el lector
permanecieron en X11. Un ensayo agotó el tiempo al esperar el cierre del
lector. Otro recuperó el cursor desde AT-SPI sin registrarlo en Orca.
Ahora se cierra el editor de prueba antes de esperar al lector y se da
tiempo al lector para consultar el cursor antes de cambiar de grupo.
Ejecutar los perfiles del [lector](../orca/README.md#reproducción) en
serie porque Orca rechaza una segunda instancia en la sesión.

Pasaron formato, Clippy, arquitectura, 204 pruebas Rust del workspace
con integración, una del laboratorio, 228 de Python y 16 pruebas Qt en
Linux x64. La comprobación cruzada de Rust para Windows MSVC y macOS
Intel y Apple Silicon excluyó CXX. Sigue el aviso de compatibilidad
futura de `block 0.1.6`. La instalación cruzada MinGW superó la inspección
y se ejecutaron las pruebas de ventana, entrada y navegación bajo Wine,
con avisos de menús y Bluetooth. Faltan las ejecuciones nativas de
Windows 11 y macOS.

## Repetición

Preparar el [entorno Linux](../../README.md). Reservar `--container`
para Code dentro de un contenedor aislado. Para Sway repetir en otro
directorio añadiendo `--wayland`. El binario de ba79987 en
`QT_ANTERIOR` debe fallar en el segundo paso al comparar la traza.

```bash
probar_palabras() {
    VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
        python3 parity/quick_files.py --words "$@"
}
out=$(mktemp -d)
for n in 1 2 3; do
    probar_palabras code "$CODE" "$out/ref$n" || break
done
probar_palabras qt target/qt/vrs-qt "$out/after"
probar_palabras qt "$QT_ANTERIOR" "$out/before"
```

[Prueba manual en Omarchy](../../../packaging/arch/README.md#seleccionar-y-borrar-por-palabra).
