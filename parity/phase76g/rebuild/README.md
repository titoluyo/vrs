# 7.6G · Dos compilaciones limpias en Debian x64

Se reconstruyeron ambas interfaces desde dos copias de
`2ba6c653a60cdea81d181f9c4685ae372c0c9770`. Se usaron directorios de
orígenes, compilación e instalación distintos, en secuencia. Se eliminó
el primer árbol temporal antes de empezar el segundo. Las dos compilaciones
compartieron equipo, versiones de herramientas, bibliotecas del sistema y
fuentes de dependencias de Cargo ya descargadas.

## Resultado

El índice y los dos archivos tar.gz fueron idénticos byte a byte entre
compilaciones. El [índice](packages.json) incluye los hashes SHA-256 de
los ejecutables, archivos comprimidos y manifiestos.

| Paquete interno | Bytes comprimidos | Entradas de avisos de Rust | SHA-256 del archivo |
|---|---:|---:|---|
| Qt | 2 838 282 | 67 | `4c02fa789ff388d6d3d1793e24e6863749108a0c93d83d5e0fc4b6f191574feb` |
| egui para recuperación | 6 995 790 | 268 | `3a0dd131c52496b7957bfd7c39520ac37233ed84b2dcda38ab220cc2fe8d5d22` |

Cada juego de paquetes se probó en un contenedor nuevo de
[Debian 13.8 sin SDK](../debian13/README.md). Ambos produjeron el mismo
[informe](debian.json) con SHA-256
`d4cf6123d8d35240071212cf8d5553baf69424649119751c808de69c3dc7064f`.
Se comprobó el arranque reubicado y se completaron cuatro recuperaciones
Qt → egui → Qt, dos en Xvfb y dos con Weston anidado. Las doce aperturas
con edición conservaron los bytes previstos y cerraron con código cero.
Los [controles](../../../scripts/test_linux_rebuild.py) contrastan cada
transición del archivo con los datos sintéticos y el ejecutable del índice.

## Rutas y alcance

En los binarios de desarrollo en modo release se encontraron prefijos
locales de Cargo, del directorio de herramientas de Rust y de la raíz de
compilación. Al contar las apariciones de esos prefijos seguidos de una
barra, Qt pasó de 54, 24 y 0 a cero en los tres casos. egui pasó de 640,
39 y 3 a cero. El [ensayo](../../../scripts/linux_rebuild.py) usa alias
estables en los diagnósticos integrados en el código y rechaza rastros
de las rutas de origen examinadas. No inspecciona datos privados arbitrarios.

Se usaron Debian 13.7, GCC 14.2.0, CMake 3.31.6, Rust y Cargo 1.101.0,
Qt 6.8.2, CXX 1.0.206 y Python 3.12.14. El SHA-256 de Cargo.lock fue
`bdfb7100b5b70c6bfc599ad446abf9b61c5b7b5b4e71ee94e05c78cd8969f5a0`.
Pasaron 172 pruebas del workspace con integración, 168 de Python y
15 de CTest. Falta repetir en equipos independientes, comprobar las
sesiones físicas y completar la revisión de distribución y licencias.

## Reproducción

Desde la raíz de una copia de confianza, preparar el [SDK](../../../qt/README.md)
y las [dependencias de ejecución](../../../qt/DISTRIBUCION.md). Usar Git,
file, binutils y una caché de Cargo con las fuentes bloqueadas para Linux.
El comando usa el HEAD local, excluye cambios sin commit y exige un destino
nuevo. Fija SOURCE_DATE_EPOCH a la fecha del commit y compila sin red de Cargo.
La descarga inicial de la imagen de Docker y sus paquetes puede requerir red.

```sh
CARGO_BUILD_JOBS=4 python3 scripts/linux_rebuild.py target/rebuild
bash packaging/debian13/check.sh target/rebuild/one > target/rebuild/one.json
bash packaging/debian13/check.sh target/rebuild/two > target/rebuild/two.json
cmp target/rebuild/one.json target/rebuild/two.json
```

Cada revisión se identifica en sus manifiestos. Si cambia el commit o se
actualiza la imagen de Debian hay que registrar los nuevos hashes y versiones.
