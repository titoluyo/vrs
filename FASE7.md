# Fase 7 · Ventana y edición en grupos

**Decisión provisional.** Mantener eframe con Glow como ruta predeterminada.
El experimento con winit y wgpu conserva la misma composición y los mismos
controles de egui. Permite interceptar el teclado antes de que el adaptador
convierta una pulsación en una operación del portapapeles. Añade un bucle de
eventos propio, gestión de ventana, repintado, cierre y conexión a AccessKit.
En la escena probada no aporta una mejora visual que justifique mantener dos
rutas en producción. Sigue disponible mediante la opción de compilación
`native-probe`. Sigue pendiente evaluar controles completamente independientes
de egui si la edición accesible o el IME lo requieren.

## Modelo y garantías

- El [registro](crates/workspace/src/lib.rs) resuelve las rutas canónicas
  una sola vez por documento abierto. Cada grupo ordena sus vistas, mantiene
  una vista previa y recuerda el uso reciente. Cada vista tiene una identidad estable durante su vida,
  asociada a su documento y grupo. La interfaz guarda su
  desplazamiento por separado.
- El [editor](crates/editor/src/lib.rs) conserva una selección y columna
  preferida por vista. El núcleo comunica los intervalos modificados en bytes.
  Se trasladan las anclas de las demás vistas y se resuelven de nuevo en
  límites de grafema. Guardar y deshacer afectan al documento compartido.
  El cierre de la última vista protege los cambios pendientes.
- El [registro de comandos](crates/commands/src/registry.rs) permite buscar
  por identificador, por ejemplo `workbench.action.splitEditor`. Los menús,
  la paleta y el teclado comparten el despacho. Ctrl+P busca por ruta y nombre
  en segundo plano. Ctrl+Mayús+X abre el gestor declarativo. Ctrl+K Ctrl+S
  muestra los atajos. Se distingue la selección de texto de las entradas
  de navegación y se respeta la composición pendiente.
- Las consultas LSP comprueban el grupo, documento, selección, revisión y
  versión. Si el servidor responde ContentModified a una consulta aún válida,
  se reintenta hasta dos veces dentro del tiempo de espera original.

## Comparación reproducible

Se usó el binario de **3372058** en Linux x86_64, X11 virtual con llvmpipe,
teclado US, escala 100 %, sin extensiones de usuario. La referencia se mantiene
en [VS Code 1.151.1](parity/reference.json), con sus tres ejecuciones de la
[fase 6](parity/RESULTADOS.md). Se usó el mismo equipo y el mismo binario en
las dos rutas. Los perfiles y proyectos son independientes. El perfil de vrs
está en español y el de VS Code en inglés.

[CSV Glow](parity/phase7/glow/results.csv) ·
[CSV wgpu](parity/phase7/wgpu/results.csv) ·
[Referencia](parity/linux/ref1)

Los enlaces de cada fila permiten comparar el mismo paso. Cada carpeta incluye
la secuencia completa, su traza y la diferencia RGB del paso enlazado frente a
la primera referencia. Los porcentajes expresan píxeles diferentes en toda
la captura. No equivalen a cobertura funcional.

| Caso | Referencia | Glow | wgpu |
|---|---|---:|---:|
| P01 · Ventana | [VS Code](parity/linux/ref1/P01/A.png) | [32,39121 %](parity/phase7/glow/P01/A.png) | [32,3915 %](parity/phase7/wgpu/P01/A.png) |
| P02 · Vista previa | [VS Code](parity/linux/ref1/P02/edited.png) | [32,41436 %](parity/phase7/glow/P02/edited.png) | [32,41475 %](parity/phase7/wgpu/P02/edited.png) |
| P03 · Recientes | [VS Code](parity/linux/ref1/P03/held.png) | [32,74238 %](parity/phase7/glow/P03/held.png) | [32,7418 %](parity/phase7/wgpu/P03/held.png) |
| P04 · Acceso rápido | [VS Code](parity/linux/ref1/P04/query-open.png) | [34,65381 %](parity/phase7/glow/P04/query-open.png) | [34,65352 %](parity/phase7/wgpu/P04/query-open.png) |
| P05 · Grupos | [VS Code](parity/linux/ref1/P05/split.png) | [35,28027 %](parity/phase7/glow/P05/split.png) | [35,27998 %](parity/phase7/wgpu/P05/split.png) |
| P06 · Extensiones | [VS Code](parity/linux/ref1/P06/extensions.png) | [33,15557 %](parity/phase7/glow/P06/extensions.png) | [33,15576 %](parity/phase7/wgpu/P06/extensions.png) |

La mediana sobre los 46 pasos es 32,40 % en ambas rutas. En P01/A baja de
99,99873 % a 32,39 %. La coincidencia del fondo del editor explica parte de
esta reducción. En P06 la lista de atajos aún difiere en casi el 82 % de los
píxeles.

**Resultado funcional parcial.** Los 46 pasos de cada ruta coinciden con
la referencia en documento activo inferido del título, indicador de cambios,
foco externo de ventana, hashes de archivos y muestras de portapapeles.
El [verificador](parity/check_state.py) contempla tres ajustes de entrada
para este perfil. En P02 cambia la coordenada del doble clic, en P04 se
filtra la paleta en español y en P06 se cierra la lista con Escape.

- P01 recupera espacio al ocultar la barra. Ctrl+J muestra Salida. Falta el
  terminal integrado de la referencia. También faltan su barra auxiliar
  de chat, varios menús, iconos y detalles de la barra de título.
- P02 reemplaza la vista previa y conserva C al fijarla antes de editar A.
  P03 mantiene B mientras se sostiene Ctrl, cambia a A al soltarlo y conserva
  A al cancelar el segundo ciclo.
- P04 conserva A sin modificar al cancelar y abre C al confirmar. La búsqueda
  usa coincidencias parciales y carece del ranking completo de VS Code.
- P05 mantiene la segunda vista en la línea 150 al editar la primera.
  Deshacer en la segunda, volver a editar, cerrar la primera y guardar deja
  exactamente los bytes de la referencia. En la fase 6 faltaban cinco pasos.
- P06 conserva BASE al abrir Extensiones. El corte explícito posterior copia
  001 y deshacer restaura A. La vista lateral muestra extensiones locales
  y se cierra al volver al editor con Ctrl+1. El catálogo y el editor de
  métodos abreviados siguen incompletos.

**Ningún caso alcanza todavía paridad completa.** La prueba de AccessKit
comprueba que dos grupos exponen dos campos editables. Falta contrastar el
árbol y el foco de cada control con un lector real. El intento de composición
con Multi_key no certifica IME. Quedan pendientes la presentación y latencias
en GPU física, escalado, Wayland, macOS Intel y Apple Silicon y Windows 11.
La CI compila ambas rutas con Clippy en los cuatro destinos y ejecuta las
pruebas del editor. Las capturas corresponden únicamente a X11.

## Repetir desde la raíz

Preparar los [requisitos de X11](parity/README.md). Usar directorios nuevos.

```sh
cargo build --release --locked -p vrs-desktop --features native-probe
bin=target/release/vrs-desktop
python3 parity/x11.py vrs "$bin" glow
VRS_NATIVE_PROBE=1 WGPU_BACKEND=gl python3 parity/x11.py vrs "$bin" wgpu
for ruta in glow wgpu; do
  python3 parity/check_state.py "$ruta" parity/linux/ref1 || exit 1
  python3 parity/compare.py "diff-$ruta" "$ruta" parity/linux/ref1 parity/linux/ref2 parity/linux/ref3 || exit 1
done
```

En otros sistemas usar el selector de adaptador predeterminado de wgpu.
Para iniciar el prototipo definir VRS_NATIVE_PROBE=1 en el proceso del editor
compilado con native-probe. Eliminar la variable permite iniciar Glow.
