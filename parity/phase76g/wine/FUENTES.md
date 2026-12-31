# 7.6G · Memoria de la caché de glifos en Wine

La primera serie de recuperación con Windows GNU terminó sin detectar
un problema de memoria. Al repetirla con otro prefijo, el arranque
`--check-install` de Qt bajo Wine 10 llegó a 15 153 384 KiB de RSS en
50 s con un documento de 37 bytes. Se detuvo el proceso. En lanzamientos
posteriores se limitó el espacio virtual de cada proceso a 16 GiB en
una subshell de Bash. Evitar reproducir la configuración sin límite.

## Diagnóstico

La traza de Wine con `WINEDEBUG=-all,err+all,+virtual` mostró una
reserva de 32 TiB más 64 KiB. Con el límite, se rechazó la reserva y
Qt siguió ejecutándose. Que el guardado y el cierre devuelvan éxito
es insuficiente para detectar este fallo. Al seguir la asignación
desde Qt6Gui se identificó `QImageData::create`.

En una copia temporal del SDK de laboratorio se registraron las
dimensiones solicitadas a QImage por encima de 128 MiB y la familia y el
índice de los glifos con ancho o alto fuera de 0 a 512 píxeles. Se
observó el siguiente recorrido en la primera imagen desproporcionada.

```text
Editor::paintEvent
LineLayout::draw
QTextLayout::draw
QTextLine::draw_internal
QPainterPrivate::drawTextItem
QRasterPaintEngine::drawTextItem
QRasterPaintEngine::drawCachedGlyphs
QTextureGlyphCache::fillInPendingGlyphs
QImageTextureGlyphCache::createTextureData
QImage::QImage
QImageData::create
```

El tamaño anómalo varió entre procesos. En un caso se solicitaron
16 777 216 × 67 108 864 píxeles. En otro, el glifo 3 de Noto Color
Emoji devolvió 265 985 × 29 151 567 píxeles y se intentó crear una
imagen de 524 288 × 67 108 864. Retirar Noto Color Emoji de la lista
explícita de familias no impidió la sustitución automática. La medición
del avance de 🌍 por sí sola no detecta este problema con otros glifos.

## Comparación

Se repitió el arranque con el ejecutable y Qt6Gui originales. Las
[nueve muestras](memory.json) identifican ambos por SHA-256. Se alternaron
las tres configuraciones en el mismo prefijo con virtualización de
pantalla Xvfb. Se consultó VmHWM del proceso iniciado mediante wine64
cada 25 ms y se anotaron las reservas rechazadas por Wine. Se mantuvo
el mismo límite virtual en las nueve ejecuciones. El pico observado
corresponde al proceso en Linux bajo ese límite. No es una medición del
árbol completo ni del rendimiento de Windows.

| Motor de Qt en Wine | Salidas con código cero | Reservas rechazadas | Pico observado en KiB |
|---|---:|---:|---:|
| Predeterminado | 3 | 6 | 183 856 a 184 044 |
| GDI | 3 | 0 | 181 368 a 182 636 |
| FreeType | 3 | 0 | 175 084 a 179 564 |

La prueba de composición de líneas largas produjo un fallo de acceso
en Wine tanto con `windows:fontengine=gdi` como con
`windows:nodirectwrite`. Con `windows:fontengine=freetype` terminó
con éxito. Por ello [el lanzador](../../../scripts/check_wine.py)
solicita FreeType al complemento qwindows en todas las pruebas gráficas
y el [procedimiento](README.md#repetición) limita el espacio virtual.
El SDK cruzado requiere soporte de FreeType.

Las modificaciones de diagnóstico al SDK quedaron fuera del producto
y de las mediciones finales. Se conserva el motor predeterminado en
Windows. Antes de cambiar de interfaz hay que repetir la prueba de
memoria y la de composición con MSVC en Windows 11, tanto con las fuentes
del sistema como con Noto Color Emoji instalada. La prueba de Wine no
permite atribuir el problema a Windows nativo.


Para observar las reservas en el perfil de Wine ya creado, usar
`WINEPREFIX` con la ruta absoluta de ese prefijo y una pantalla Xvfb
privada. El bucle usa un directorio nuevo para los registros y mantiene
activo el límite incluso si cambia el motor.

```bash
(
    set -eu
    ulimit -v 16777216
    logs=$(mktemp -d)
    echo "$logs"
    for n in 1 2 3
    do
        for engine in default gdi freetype
        do
            args=()
            if [[ $engine != default ]]; then
                args=(-platform "windows:fontengine=$engine")
            fi
            WINEDEBUG=-all,err+all,+virtual wine64 target/install-win/bin/vrs-qt.exe \
                "${args[@]}" --check-install 2>"$logs/$engine-$n.log"
        done
    done
)
```

Buscar `out of memory for allocation` en los registros. El límite es
una medida de laboratorio para este diagnóstico. No se aplica en VRS.
