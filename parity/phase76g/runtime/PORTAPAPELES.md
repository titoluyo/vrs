# 7.6G · Recuperación al cambiar de versión de Qt

Se empaquetó dos veces la revisión `93fa2da740bd88bc9c225b9ca654b3acda4e2306`.
Los dos tar.gz y el índice de la pareja resultaron idénticos. La prueba
abarca el empaquetado de los mismos binarios. El índice de la versión
de reserva de egui se verificó contra [el de 17f3617](../guided/CONFLICTO.md#ejecución-del-laboratorio).

El [comparador](../../../scripts/check_qt_swap.py) admite `linux --clipboard`.
Lee el informe de recuperación y el de portapapeles de cada instalación.
Verifica ambos contra los documentos sintéticos originales, incluso si se
repite el mismo error en las tres instalaciones. Exige los mismos binarios
y todas las bibliotecas observadas en cada ventana equivalente. Rechaza
los archivos de informe ausentes y la reutilización de un mismo archivo
por otra ruta o un enlace. El contenido debe coincidir tras restaurar Qt.

## Repetir en Linux x64

Seguir la [preparación de Qt 6.10.3](README.md) y usar una pareja de
paquetes internos de confianza. Desde la raíz, con Xvfb y xdotool

```bash
set -e
qt="$PWD/target/prueba-qt/PySide6/Qt"
out=$(mktemp -d)
for profile in x11 wayland; do
    options=()
    if [[ "$profile" == wayland ]]; then
        options+=(--weston "$(command -v weston)")
    fi
    for phase in control cambio vuelta; do
        extra=()
        if [[ "$phase" == cambio ]]; then
            extra+=(--qt-runtime "$qt")
        fi
        python3 scripts/check_recovery.py target/candidatos "$out/$profile-$phase" \
            --clipboard "${options[@]}" "${extra[@]}"
    done
    python3 scripts/check_qt_swap.py linux --clipboard \
        "$out/$profile-control/recovery.json" "$out/$profile-cambio/recovery.json" \
        "$out/$profile-vuelta/recovery.json"
done
```

## Evidencia

En Debian 13 x64 se usó Xvfb y, para los clientes Wayland, Weston
anidado sin DISPLAY en los editores. El laboratorio usó `--plugins` para
localizar los complementos Wayland de Qt 6.8.2 en el control y al volver.
La variante usó las bibliotecas y complementos de Qt 6.10.3. Se repitió
cada perfil con el mismo Qt de VRS y dos versiones de egui en instalaciones
separadas. El portapapeles pertenecía a la pantalla privada.

El [registro](selector.json) contiene los índices y las huellas SHA-256
de los informes de cada recorrido. El inventario de bibliotecas coincidió
con [las cuatro muestras de sustitución](README.md). El control y la
restauración se ejecutaron en procesos y directorios nuevos.

El ensayo de portapapeles dio 51, 37 y 36 bytes en cada perfil. El de
recuperación dio 6786, 6787 y 6786. Las tres bibliotecas Core, Gui y
Widgets cambiaron en la sustitución. Se mantuvieron las huellas de los
ejecutables y los documentos, y los 72 cierres devolvieron cero.

En esa revisión, CTest pasó 19 de 19 pruebas con 6.8.2 y 18 de 19 con
6.10.3. El lector exponía un extremo cero al pedir el elemento anterior
desde dentro de la primera unidad de texto. La [corrección del lector](../reader-lines/words.md#antes-de-la-primera-unidad-de-texto)
se comprobó después con las dos versiones de Qt. Siguen pendientes las sesiones
físicas y la revisión de la versión de Qt para distribución.

## Validación nativa de 93fa2da

La [ejecución 52982056742](https://github.com/titoluyo/vrs/actions/runs/52982056742)
incluyó los cambios de búsqueda y la protección del acceso rápido.
Pasaron los diez trabajos, con Rust y Qt en Linux, Windows MSVC y macOS
Intel y Apple Silicon. Tras completarse, `python3 scripts/ci_usage.py 52982056742`
registró 29 minutos redondeados y 0 USD de cómputo en runners estándar del
repositorio público. El comparador ampliado se probó después en Linux.
