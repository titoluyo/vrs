# Plan de desarrollo de vrs

## Plataformas

Mantener Linux (X11 y Wayland), macOS x86_64 y arm64, y Windows 11.
Compilar y probar en los cuatro destinos. Verificar en escritorios reales
el teclado, los atajos nativos, el escalado, el portapapeles y el IME.
El ejecutor Windows de CI complementa las pruebas específicas de Windows 11.

## Método de trabajo

Para cada función, reproducir una acción en VS Code y consultar su código y sus
pruebas. Registrar la revisión consultada, las entradas, el resultado observable
y los casos límite. Convertirlos en pruebas propias y diseñar la solución en Rust.
Documentar cualquier diferencia deliberada.

## 1. Núcleo de edición sin interfaz gráfica

- Crear un workspace de Cargo con una biblioteca de edición y un ejecutable
  mínimo. Automatizar los controles de [AGENTS.md](AGENTS.md) en CI.
- Empezar por el [modelo de texto de VS Code](https://github.com/microsoft/vscode/tree/main/src/vs/editor/common/model).
  Definir documento, posición, selección y operación reversible. Distinguir
  desplazamientos UTF-8, grafemas visibles y posiciones de protocolo.
- Implementar apertura, inserción, borrado, deshacer, rehacer y guardado.
  Conservar los finales de línea y proteger el original si falla la escritura.

**Prueba de aceptación.** Abrir un archivo con CRLF, acentos combinados y emoji,
editar una selección, deshacer y guardar. Los bytes deben coincidir con el
original. Rehacer, guardar y reabrir debe recuperar la edición. Un fallo de
guardado debe conservar los cambios en memoria y mostrar el error.

## 2. Primer editor de escritorio

Comparar bibliotecas gráficas con un prototipo de texto, teclado, ratón,
portapapeles y entrada mediante IME. Elegir según accesibilidad, latencia y
memoria. Mantener la interfaz separada del documento y dibujar las líneas
visibles. Exponer las acciones como comandos reutilizables desde el principio.

**Prueba de aceptación.** Completar la prueba del núcleo desde una ventana,
desplazarse por un archivo grande y recibir un aviso al cerrar con cambios.

## 3. Trabajo con proyectos

Añadir carpetas, explorador, pestañas, paleta de comandos, atajos y búsqueda
cancelable en segundo plano. Probar que se puede seguir escribiendo durante
una búsqueda y que una operación cancelada deja de actualizar los resultados.

## 4. Herramientas de lenguaje

Incorporar resaltado incremental y un cliente del protocolo de servidores de
lenguaje (LSP). Validar diagnósticos, autocompletado e ir a definición con
rust-analyzer. Probar posiciones junto a emojis y la recuperación tras detener
el servidor sin perder el documento.

## 5. Migración de extensiones (exploración posterior)

Estudiar un tema, una colección de fragmentos y una extensión que ejecute
comandos. Clasificar qué aporta el manifiesto y qué depende de la API de VS Code
o de Node.js. Probar primero la importación declarativa. Para código ejecutable,
comparar procesos aislados y WebAssembly con permisos explícitos y una API
versionada. Evaluar Rust como lenguaje para extensiones.

**Resultado esperado.** Importar un ejemplo declarativo y publicar una tabla de
compatibilidad que indique qué se puede automatizar y qué requiere adaptación
manual. Decidir entonces si merece la pena construir un conversor.

## Rendimiento desde el primer hito

Medir en modo release con los mismos archivos UTF-8 de 100 KiB, 1 MiB y 10 MiB,
incluido un caso de líneas largas. Registrar máquina, revisión, tamaño y número
de repeticiones. Medir apertura, latencia de edición en el percentil 95 y memoria
residente máxima. Con la interfaz, añadir el tiempo hasta la primera edición
posible y la latencia desde la pulsación hasta el repintado.

Usar la primera medición reproducible como referencia para fijar presupuestos
de rendimiento. Comparar alternativas de almacenamiento de texto con la misma
secuencia de ediciones antes de adoptar una estructura más compleja.
