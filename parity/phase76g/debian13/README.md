# 7.6G · Instalación en Debian sin SDK

La [prueba tras los cambios de grupos](groups/README.md) compara el egui
actual con el paquete conservado de una revisión anterior.

Se probaron los dos [candidatos internos](packages.json) de
`16e84ae8689e895f5b8f06d2dc5cabc7bd529c4a`. El anfitrión de compilación
usa Debian 13.7 x64. El destino fue un sistema de archivos nuevo de
Debian 13.8 x64 en Docker sin privilegios. El contenedor comparte el
núcleo del anfitrión. Esta prueba cubre las dependencias de ejecución
en un sistema limpio y deja pendiente la validación en otro equipo.

## Aislamiento

- La [imagen](../../../packaging/debian13/Dockerfile) parte de la imagen
  oficial de Debian trixie-slim fijada por digest. APT instala el entorno
  de escritorio necesario para las pruebas. Descarga las actualizaciones
  disponibles de Debian durante la construcción. Las versiones pueden
  variar al reconstruir la imagen sin caché.
- El [lanzador](../../../packaging/debian13/check.sh) usa un contenedor
  nuevo por repetición. Le transmite por la entrada estándar seis guiones
  de prueba, los dos paquetes y el índice. No monta el repositorio, las
  bibliotecas del anfitrión ni el perfil del usuario.
- El contenedor usa UID 65534, raíz de solo lectura, un sistema de
  archivos temporal en memoria para el trabajo y red desactivada. El
  [verificador](../../../scripts/debian_runtime.py) comprueba la interfaz
  local, los permisos de la raíz, los paquetes instalados y el PATH. Se
  rechazan paquetes de desarrollo, compiladores, Cargo y herramientas de
  construcción de Qt. La versión de Python del contenedor es la de Debian.
- Se verifican los archivos comprimidos y sus manifiestos. Para comparar
  las dos interfaces de esta revisión se exige el mismo commit y el mismo
  hash de Cargo.lock. El ensayo general de recuperación conserva la
  posibilidad de comparar versiones distintas.

## Resultados

Los mismos ejecutables se empaquetaron dos veces. Los dos directorios
resultaron idénticos al compararlos con `diff -qr`. El paquete de Qt
ocupó 2 669 862 bytes y el de recuperación 6 945 780 bytes. La prueba
de reproducibilidad abarca el empaquetado de esos binarios. No se volvió
a compilar el proyecto entero desde dos entornos independientes.

Cada contenedor extrajo los paquetes en rutas nuevas. El diagnóstico
`--check-install` trasladó Qt a una ruta con espacios y caracteres
Unicode y verificó una edición, guardado y cierre. Los recorridos de
recuperación usaron perfiles distintos para cada proceso y compararon
los bytes en disco después de cada guardado y de cada cierre.

| Perfil | Arranques reubicados | Recorridos Qt → egui → Qt | Cierres normales en recuperación |
|---|---:|---:|---:|
| Offscreen | 3 | Sin interacción | — |
| X11 en Xvfb | 3 | 3 | 9 |
| Wayland en Weston anidado | 3 | 3 | 9 |

Los tres contenedores produjeron el mismo [informe](report.json) byte
por byte. Se conserva una copia con SHA-256
`d8da5abc27660b32f8ee5fafa1555b8db11fd093a9bfae82365a32d9643e9a82`.
El informe identifica el índice y las bibliotecas de cada proceso.

Se usaron Qt 6.8.2 de Debian y los complementos del sistema. El editor
Wayland recibió el socket del compositor sin DISPLAY ni XAUTHORITY.
Las bibliotecas cargadas, los binarios y los hashes de cada guardado
coincidieron con las pruebas del anfitrión en [X11](../wine/x11.json)
y [Weston](../wine/wayland.json). El archivo intermedio de egui medía
6 787 bytes. Al regresar a Qt se recuperaron exactamente los 6 786 bytes
del primer guardado, incluidos los 400 finales CRLF.

En la primera prueba el guion reutilizó por error la variable de texto
esperado para la salida JSON del diagnóstico. El archivo guardado tenía
6 786 bytes y se comparaba con un informe de 146 caracteres. Se separó
la reubicación del recorrido de edición y se repitieron las pruebas.
El complemento offscreen emitió los avisos habituales de propagateSizeHints.

## Repetición

Preparar los paquetes según la [receta de compilación](../README.md#repetición-en-debian-13-x64)
y usar Docker para Linux x64 con imágenes locales de confianza. Se
necesita red al construir la imagen por primera vez. No publicar los
paquetes. Los comandos se ejecutan desde la raíz del repositorio.

```bash
set -e
out=$(mktemp -d)
for n in 1 2 3
do
    bash packaging/debian13/check.sh target/candidatos >"$out/$n.json"
done
sha256sum "$out"/*.json
diff -u "$out/1.json" "$out/2.json"
diff -u "$out/1.json" "$out/3.json"
```

En el anfitrión pasaron formato, Clippy, arquitectura, actionlint, las
121 pruebas del workspace de Rust con rust-analyzer, una de Rust del
laboratorio, 92 de Python 3.12 y 15 de CTest. Se registraron avisos
de vigilancia de rutas de rust-analyzer y el de compatibilidad futura de
block 0.1.6 para macOS. Los controles cruzados de Rust para Windows MSVC
y macOS Intel y Apple Silicon excluyeron el puente CXX.

Este ensayo usa renderizado por software y pantallas virtuales. No evalúa
la GPU del equipo de destino, la integración con lectores de pantalla,
los servicios opcionales de lenguaje en el contenedor, la distribución
a terceros ni las instalaciones de macOS y Windows.
