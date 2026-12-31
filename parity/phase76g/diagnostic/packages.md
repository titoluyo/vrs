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
