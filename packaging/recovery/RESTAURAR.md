# Recuperar el editor egui sin el paquete de Qt

Guía para copias internas de confianza. Antes de cambiar la interfaz
conservar fuera del entorno de compilación los siguientes elementos.

- El `packages.json` original del par y el archivo de egui de esa compilación.
- El SHA-256 del índice obtenido por separado de una revisión o trabajo
  de confianza. Calcularlo a partir del propio archivo descargado no
  verifica su procedencia.
- Una copia de la revisión de VRS que contiene los scripts de restauración,
  la revisión de origen de los binarios y los avisos de distribución.

El comando requiere Python 3.12 con su biblioteca estándar y la carpeta
`scripts` de esa revisión. No necesita el paquete de Qt, Cargo, SDK,
una conexión de red ni permisos de administrador. Usar el sistema del
paquete y un directorio nuevo. Los requisitos gráficos de egui, entre
ellos OpenGL, siguen aplicando al arrancar.

| Destino para --target | Archivo al lado de packages.json |
|---|---|
| x86_64-unknown-linux-gnu | vrs-desktop.tar.gz |
| x86_64-pc-windows-msvc | vrs-desktop-x86_64-pc-windows-msvc.zip |
| x86_64-apple-darwin | vrs-desktop-x86_64-apple-darwin.tar.gz |
| aarch64-apple-darwin | vrs-desktop-aarch64-apple-darwin.tar.gz |

Ejemplo exclusivo del [índice de Debian de 4c826fd](../../parity/phase76g/debian13/groups/packages.json).
En otra compilación sustituir también la huella. En Windows usar
`python` y escribir todo el comando en una sola línea.

```sh
python3 -S scripts/restore_desktop.py respaldo/packages.json restaurado \
  --target x86_64-unknown-linux-gnu \
  --sha256 990d57fce717da8f0b1ce6abd9a8b2f52415667f426b6403d641dd1b81281ca5
```

Se comprueban el índice completo, el tamaño y la huella de una copia
temporal del archivo, el manifiesto y el contenido extraído. El script
solo deja el directorio vrs-desktop tras verificarlo. Imprime la ruta
del ejecutable sin abrirlo. Ante un error se puede conservar un directorio
vacío. No se admiten sondas estáticas de macOS ni compilaciones MinGW.

Para verificar una recuperación, trabajar con una copia temporal del
documento, cerrar la otra interfaz, abrir el archivo con el ejecutable
indicado y comparar los bytes antes de reemplazar el original.
En Linux usar F1 y buscar `extensiones` con texto seleccionado por
el [riesgo de corte involuntario](../../parity/phase76g/release-order/README.md).

El [ensayo de Linux](../../parity/phase76g/debian13/groups/standalone.json)
verificó los tres guardados Qt → egui → Qt en Xvfb. Solo el archivo
egui y el índice estaban en el directorio del respaldo. Se utilizó una
instalación independiente de Qt para abrir y cerrar el ciclo. La huella
final coincidió con la del primer guardado. En [Debian 13 sin SDK](../../parity/phase76g/debian13/groups/README.md#respaldo-anterior-sin-qt)
se probó también egui de una revisión anterior, tanto en Xvfb como en
Weston anidado, sin acceso al Qt de aquella revisión.

Los [trabajos de paquetes de cb67633](../../parity/phase76g/switch/README.md#dos-arquitecturas-de-macos-15)
en macOS 15 Intel y Apple Silicon y Windows 11 ARM64 con x64 emulado
usaron el archivo de egui del segundo empaquetado y la huella del índice
del primero. Pasaron los cinco recorridos de entrada del sistema, incluida
la recuperación. El [fallo posterior de P03 en Windows](../../parity/phase76g/switch/README.md#diagnóstico-de-windows-11)
impidió aprobar ese trabajo completo. La [repetición en Windows](../../parity/phase76g/switch/README.md#resultado-con-ambos-editores-en-windows-11)
con la referencia de su plataforma completó todos los controles.
En estos tres destinos Qt y egui
procedían de la misma revisión y el paquete de Qt seguía en el equipo.

La prueba no publica binarios ni acredita una descarga. Antes de H
falta conservar una copia descargable de la última versión, verificarla
desde un equipo limpio y cerrar la revisión de distribución.
