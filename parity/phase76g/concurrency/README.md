# 7.6G · Guardados simultáneos del mismo archivo

Dos procesos que guardaban la misma ruta podían validar los mismos bytes
antes de reemplazarlos. En 34 de 48 pares de la revisión `dbcacfe` ambos
indicaron éxito, aunque se perdió una de las dos versiones en disco.

El [núcleo](../../../crates/core/src/storage/guard.rs) reserva el destino
durante la verificación y el reemplazo. Si ya está ocupado devuelve
`SaveBusy`. Si la escritura anterior ya terminó y cambió los bytes devuelve
`ExternalChange`. La segunda ventana conserva el texto pendiente y puede
guardarlo en otra ruta. La CLI permite recuperarlo con `print`.

## Dos procesos independientes

El [ensayo](../../concurrent_save.py) crea `同時.txt` con líneas de 16 bytes
de UTF-8 y CRLF. Cada proceso inserta una letra distinta al principio.
Se espera a que ambos impriman su edición antes de enviar los dos comandos
de guardado. Se alterna qué proceso recibe primero la orden. Se verifican
los bytes de ambas copias antes y después, la versión persistida, los
diagnósticos, los códigos de salida y la ausencia de residuos.

| Sistema y compilación | MiB | Dos éxitos | Error de permisos | Ocupado | Cambio externo |
|---|---:|---:|---:|---:|---:|
| [Linux anterior](release-old.json) | 1 | 12 | 0 | 0 | 0 |
| Linux anterior | 10 | 12 | 0 | 0 | 0 |
| [Linux con reserva](release-new.json) | 1 | 0 | 0 | 11 | 1 |
| Linux con reserva | 10 | 0 | 0 | 12 | 0 |
| [Wine anterior](win-old.json) | 1 | 6 | 5 | 0 | 1 |
| Wine anterior | 10 | 4 | 7 | 0 | 1 |
| [Wine con reserva](win-new.json) | 1 | 0 | 0 | 11 | 1 |
| Wine con reserva | 10 | 0 | 0 | 11 | 1 |

Los 48 pares del candidato terminaron con un único éxito y un conflicto
recuperable. El orden efectivo depende del planificador. Las pruebas del
núcleo fuerzan también la reserva ocupada, el reintento y la recuperación
de la otra versión en un segundo archivo.

### Reproducción

Compilar en directorios de destino separados para cada revisión. Ejecutar
el ensayo actual sobre cada binario y usar `--control` solo con el anterior.
Se necesitan nombres de salida nuevos.

```sh
cargo build --locked --release -p vrs -p vrs-core --bin vrs --example measure_save
python3 parity/concurrent_save.py target/release/vrs resultado.json
for size in 1 10 50; do target/release/examples/measure_save "$size"; done
```

Para repetir con [MinGW](../mingw/README.md), usar el binario de
`cargo build --locked --release -p vrs --target x86_64-pc-windows-gnu`
y añadir `--wine wine64` al ensayo. Se usó Wine 10 con `WINEDEBUG=-all`
y un prefijo privado con acceso al directorio temporal mediante Z:.

## Coste en Linux x64

Debian 13, AMD EPYC 9V45 virtualizado, Rust 1.101.0, release. Se ejecutó
[measure_save](../../../crates/core/examples/measure_save.rs) en la CPU 2
con `taskset -c 2`, alternando el orden entre revisiones. Se descartó
una ronda de calentamiento por tamaño. Medianas de once procesos y
extremos del guardado en milisegundos. [Datos en microsegundos](save.csv).

| MiB | Abrir antes | Abrir ahora | Guardar antes (mín.–máx.) | Guardar ahora (mín.–máx.) |
|---:|---:|---:|---:|---:|
| 1 | 1,139 | 1,021 | 1,957 (1,827–2,084) | 2,034 (1,909–2,770) |
| 10 | 11,229 | 10,703 | 14,831 (14,308–17,577) | 14,760 (14,460–22,571) |
| 50 | 57,422 | 55,340 | 72,383 (68,221–223,286) | 72,624 (66,411–84,380) |

Los intervalos se solapan. En 50 MiB la mediana del guardado síncrono
sigue superando cuatro fotogramas a 60 Hz. Queda por medir en otros discos
y en las sesiones gráficas de destino.

## Límites y validación

- La reserva coordina instancias de VRS que guardan la misma ruta asociada.
  Un programa que ignore el protocolo puede intervenir tras la lectura.
  Guardar como sobre otro archivo existente sigue siendo una sustitución
  explícita. Crear uno nuevo usa `persist_noclobber`.
- En Unix se requiere que el sistema de archivos admita el bloqueo.
  En Windows una reserva preexistente se respeta aunque sea un residuo
  tras un fallo del sistema. Queda pendiente validar unidades de red.
- Linux completó las pruebas del workspace con rust-analyzer, Clippy con
  las características opcionales, CTest (15/15) y las pruebas de eventos
  y escalado en Xvfb y Wayland anidado.
- En Wine pasaron dos pruebas de reserva, tres de almacenamiento y seis de
  documentos. El [ensayo con Qt](wine.json) pasó 23 pruebas del puente,
  14 de Qt y tres recorridos Qt → egui → Qt. Falta la ejecución nativa en
  Windows 11 y macOS Intel y Apple Silicon. El chequeo cruzado MSVC y
  macOS excluye el puente. Sigue el aviso de compatibilidad futura de
  `block 0.1.6` en macOS.

Los 46 pasos de Qt coincidieron con las señales de cada una de las tres
referencias por perfil. Las tablas de píxeles y regiones de [Xvfb](../units/x11/results.csv)
y [Sway anidado](../units/wayland/results.csv) fueron idénticas a las
de la medición anterior. Los seis casos conservan diferencias visuales.

## Recuperación en Debian sin SDK

Se empaquetaron dos veces los mismos ejecutables de `4a26e3b`. Los dos
archivos comprimidos y el [índice](packages.json) coincidieron byte por
byte entre ambos intentos. Se registraron avisos para 67 dependencias de
Rust de Qt y 268 de egui. Sigue pendiente la revisión de distribución.

El [ensayo en Debian 13.8](debian13.json) usó el [procedimiento aislado](../debian13/README.md)
sin SDK, con raíz de solo lectura, sin conectividad exterior y con UID 65534.
Pasaron los tres arranques desde otra ubicación. En Xvfb y Weston anidado
se repitió el ciclo Qt → egui → Qt. Los seis procesos salieron con código
cero y ambas rutas restauraron los mismos 6 786 bytes de la primera edición.
