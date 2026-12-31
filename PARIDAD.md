# Primeras pruebas de paridad

[Primer informe de la fase 6](parity/RESULTADOS.md) ·
[Reproducir las pruebas](parity/README.md) ·
[Resultados por paso](parity/linux/diff/results.csv)

La referencia de escritorio es VS Code 1.151.1. Las seis secuencias tienen
una primera comparación parcial en Linux X11. La tabla conserva las
hipótesis anteriores al ensayo para contrastarlas con el informe.

En la [fase 7](FASE7.md) ya se ejercitan los 46 pasos en ambas rutas de
vrs. La situación de la tabla corresponde al prototipo anterior.

## Revisiones y resultados históricos

La historia pública empieza con una instantánea de la fase 7.6G. Las
referencias anteriores de las comparaciones identifican revisiones del
archivo privado de desarrollo. Esas revisiones no están incluidas en el
clon público. Los procedimientos que usan una de ellas requieren una
copia local de ese historial. Las pruebas de la versión actual se pueden
ejecutar desde este repositorio.

Antes de separar los repositorios se comprobó que la actualización de la
autoría de las 186 revisiones originales conservaba cada árbol de archivos.
Los informes históricos usan los identificadores equivalentes de ese
historial, incluido el sufijo de versión del paquete de Arch. Se actualizaron
los índices JSON y las sumas de esos índices. Las huellas de los binarios
y paquetes siguen siendo las obtenidas al medirlos. Al reconstruir un
archivo que incorpora el identificador de Git pueden cambiar sus bytes.

Las ejecuciones históricas de Actions se retiraron. Para validar una
revisión nueva, registrar por separado sus propias pruebas.

## Preparación repetible

- Usar VS Code 1.151.1 y registrar versión de vrs. Partir de un perfil limpio
  sin extensiones de usuario. Registrar también las integradas, idioma, tema,
  iconos, fuente y versión, mapa de teclado, ajustes, zoom, DPI, sistema,
  arquitectura, compositor y modo de barra de título. Mantener perfiles y
  copias del proyecto independientes. Repetir después en claro, oscuro, alto
  contraste, español e inglés.
- Empezar con un área cliente de 1280 × 800 puntos lógicos a escala 100 %.
  Repetir en ventana estrecha, maximizada y con escalado fraccional o Retina.
  Conservar por separado una captura completa que incluya el marco nativo.
- Crear una carpeta de confianza de prueba con `a.txt` (200 líneas numeradas,
  con `café`, `e` + U+0301 y 🌍 en la primera, CRLF), `b.txt` (dos líneas, LF)
  y `src/c.txt` (vacío). Guardar los bytes iniciales y restablecerlos antes de
  cada caso. Usar nombres y rutas iguales en ambas ejecuciones.
- Para cada paso guardar captura, comando, objetivo, foco, selección, orden
  de pestañas, desplazamiento, cambios pendientes y archivos finales. Comparar
  en reposo y durante la interacción. Registrar también el árbol accesible,
  la latencia y toda acción inesperada aunque el estado final coincida.

## Seis casos prioritarios

| ID | Secuencia y resultado a comprobar en la referencia | Situación de vrs en c270c2e |
|---|---|---|
| P01 · Ventana | Abrir la carpeta, mostrar el explorador, abrir `a.txt`, alternar barra lateral y panel, redimensionar y restaurar. Comparar regiones, bordes, texto, iconos, foco y espacio recuperado | Barra de herramientas propia. Faltan la barra de actividad y el sistema de paneles de VS Code |
| P02 · Vista previa | Con vista previa habilitada, abrir A, B y C con clic simple. Debe quedar una vista previa de C. Doble clic en su pestaña, abrir A y editarla. Comprobar que C permanece, A deja de ser provisional y el indicador de cambios aparece | Las pestañas se conservan desde el primer clic |
| P03 · Teclado | Abrir A, B y C como permanentes, mantener ese orden y activar C, A y B. Pulsar Ctrl+Tab, mantener Ctrl, observar el selector y soltar. Debe volver a A. Repetir cancelando con Escape y comprobar el foco | Desde B se avanza a C por índice, sin selector. El ejemplo distingue los dos algoritmos |
| P04 · Acceso rápido | Con el foco en el editor, pulsar Ctrl+P o ⌘P, buscar `c.txt`, cancelar, volver a abrir y confirmar. Abrir la paleta y ejecutar una acción. Comparar ubicación, ancho, resultados, historial y retorno del foco | Existe una paleta modal centrada. Falta la apertura rápida por nombre |
| P05 · Grupos | Dividir A en dos grupos. Desplazar la segunda vista hasta la línea 150 y editar la primera. Comprobar que ambas ven el cambio y conservan sus posiciones relativas. Deshacer desde la segunda, editar otra vez, cerrar un grupo y guardar desde el restante | El modelo busca una sola pestaña por ruta. Faltan grupos y vistas de un documento compartido |
| P06 · Entrada | Seleccionar texto en A. Abrir Extensiones con Ctrl+Mayús+X o ⌘+Mayús+X. Verificar vista, foco, selección y portapapeles. Volver al editor, probar Cortar y deshacer. Repetir una secuencia de dos atajos y una composición IME | El gestor usa Ctrl+Mayús+E. En Linux el adaptador actual puede interpretar la combinación de VS Code como Cortar |

## Cómo decidir si pasa

1. Repetir cada secuencia tres veces en la referencia. Registrar variación
   real. Si hay resultados distintos, estabilizar perfil, datos o tiempos.
2. Comparar imágenes a la misma escala. Medir por región desplazamiento de
   límites, altura de línea, línea base, ancho de texto, color y píxeles
   distintos. Objetivo de cero diferencias sistemáticas. Aceptar variación de
   rasterizado solo dentro del ruido observado y revisado por plataforma.
   Enmascarar únicamente elementos volátiles documentados, como el parpadeo
   del cursor, y comprobar el cursor visible en una captura separada.
3. Exigir coincidencia exacta de acciones relevantes, foco, selección,
   accesibilidad observable y datos persistidos. Un cambio de archivo,
   una pérdida de texto o un comando inesperado bloquean el caso aunque la
   captura coincida. Si una regla de seguridad entra en conflicto, conservar
   la protección y registrar la diferencia.
4. Informar por caso, plataforma y perfil con estado pendiente, reproducido
   en referencia, parcial, aprobado o bloqueado. Adjuntar pasos, revisiones,
   capturas antes y después, imagen de diferencias y resultado del estado.
   Un caso sin evidencia en ambas aplicaciones sigue pendiente.

## Evidencia de partida

- [Distribución de la ventana](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/layout.ts),
  [barra de actividad](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/parts/activitybar/activitybarPart.ts#L48-L57)
  y [barra de estado](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/parts/statusbar/statusbarPart.ts#L124-L146).
  El código distingue anchos de 48 y 36 para actividad normal y compacta,
  además de variantes flotantes. Comprobar la configuración efectiva.
- [Prueba de sustitución de la vista previa](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/test/browser/parts/editor/editorGroupModel.test.ts#L1145-L1177)
  y [doble clic en pestaña](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/parts/editor/multiEditorTabsControl.ts#L1274-L1300).
- [Orden de uso reciente por grupo](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/parts/editor/editorActions.ts#L1881-L1899),
  [acceso rápido](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/browser/actions/quickAccessActions.ts#L25-L29),
  [atajo de Extensiones](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/contrib/extensions/browser/extensions.contribution.ts#L113-L122)
  y [resolución de atajos por contexto](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/platform/keybinding/common/keybindingResolver.ts).
