# Ensayo de paquetes nativos de 7.6G

En la [ejecución 52895619580](https://github.com/titoluyo/vrs/actions/runs/52895619580)
de `a4931d6` pasaron nueve de los diez trabajos. Se probaron Rust y Qt
en los cuatro destinos de CI, incluida la instalación por CMake y el
arranque reubicado de Qt en macOS y Windows. El ensayo adicional de
empaquetado pasó en los dos Mac y falló en Windows. Los diez trabajos
consumieron 36 minutos redondeados de cómputo estándar gratuito.

| Destino | Trabajo | SHA-256 del índice repetido |
|---|---|---|
| macOS Apple Silicon | [163758177225](https://github.com/titoluyo/vrs/actions/runs/52895619580/job/163758177225) | `4edf87d472cb767b20c80d5dc4dac77d6992ae056ff2a24aaf04030c697370a4` |
| macOS Intel | [163758177168](https://github.com/titoluyo/vrs/actions/runs/52895619580/job/163758177168) | `7b61408a065dc9f9bf231b2231801d0c3073f7bdbdfb94781d731b0d48115798` |
| Windows MSVC x64 | [163758177240](https://github.com/titoluyo/vrs/actions/runs/52895619580/job/163758177240) | Sin acreditar. Falló el paso 16 con código 1 |

Cada Mac empaquetó dos veces los mismos binarios de Qt y egui. Se cotejaron
ambos índices y los archivos extraídos. El diagnóstico de Qt 6.8.2 pasó
al ejecutar una copia procedente del segundo par. La prueba valida el
empaquetado a partir de entradas idénticas. Sigue pendiente repetir la
compilación completa en equipos independientes, revisar licencias, firma
y distribución y verificar la recuperación interactiva en el escritorio.

La anotación de Windows solo indicó el código de salida. GitHub devolvió
403 al solicitar los registros desde el laboratorio. Se añadió al
[lanzador](../../../scripts/ci_packages.py) una anotación que recoge
el tipo de error, los códigos del sistema y los puntos de llamada.
Excluye los mensajes, argumentos y directorios de la máquina.

Por separado, en Linux, pasaron las 16 pruebas iniciales de ZIP con Python
de Windows 3.12.10 en Wine. Se leyó con ese intérprete el inventario MSVC
generado por Cargo en Linux, con 78 dependencias para Qt y 206 para egui
sin avisos ausentes según el verificador. Los dos ZIP de cada editor
generados con los binarios de MinGW también coincidieron. Son controles
de formato y de inventario. Falta la comprobación nativa del paquete MSVC.

Para repetir el ensayo, consultar la [matriz y los requisitos](../../../FASE76.md#integración-continua).
Los paquetes se eliminan al completar el ensayo. Ninguna de las ejecuciones
publica binarios ni crea una Release.

## Error al comprobar los nombres del ZIP

En la [segunda matriz con paquetes](https://github.com/titoluyo/vrs/actions/runs/52897748255),
revisión `15c105f`, volvieron a pasar nueve trabajos. El cómputo estándar
público sumó 39 minutos redondeados. Los dos Mac repitieron el empaquetado
con los nuevos ejecutables y arrancaron desde el segundo par.

| Arquitectura | SHA-256 de packages.json |
|---|---|
| [Apple Silicon](https://github.com/titoluyo/vrs/actions/runs/52897748255/job/163765016651) | `cd31ae6cd2d9a8b8b1e1e501a4b76d66df21bc92a0def25cd88b0858908c0fca` |
| [Intel](https://github.com/titoluyo/vrs/actions/runs/52897748255/job/163765016468) | `40dd48e963b7de18c32aa92fb9815a9b864f9e92a637ed51543f87b1b1a13c96` |

La [anotación del trabajo MSVC](https://github.com/titoluyo/vrs/actions/runs/52897748255/job/163765016499)
localizó un `AttributeError` en la línea 44 de `windows_candidate.py`
al validar la primera ruta. La instalación de Qt puede activar otro
Python después de configurar 3.12. En Wine con Python x64 3.15.1 para
Windows se reprodujo la misma excepción con `vrs-qt/bin/vrs-qt.exe`.
Ese intérprete ya carece de `PureWindowsPath.is_reserved()`.

El [empaquetador](../../../scripts/windows_candidate.py) usa
`ntpath.isreserved` cuando está disponible, también en las compilaciones
cruzadas. En Python 3.12 mantiene el método original. Se conservan las
restricciones sobre nombres de dispositivo, caracteres de control,
separadores, rutas relativas y duplicados sin distinguir mayúsculas.
Pasaron las 17 pruebas en Wine con los intérpretes x64 de Windows 3.12.10
y 3.15.1. Actions repite las pruebas de ZIP con el intérprete activo
después de instalar Qt y antes de compilar el paquete.
