# vrs · Plan de paridad con VS Code de escritorio

**Objetivo final.** Ante el mismo proyecto, perfil, plataforma y secuencia de
acciones, vrs debe verse, manejarse y responder como VS Code. Esto incluye
los estados intermedios, los errores, la recuperación y lo que queda en disco.
Reproduciremos la conducta observable con una implementación idiomática en Rust.
La rapidez, el bajo consumo y la mantenibilidad son objetivos permanentes.

**Decisión aceptada.** Integrar Qt 6 Widgets con Rust en este repositorio.
La [fase 7.6](FASE76.md) conserva el núcleo y los servicios, extrae el modelo
compartido y reconstruye la ventana por etapas. egui sigue siendo la
interfaz predeterminada durante la validación. Tras aprobar Qt en los cinco
destinos, la [fase 7.6H](FASE76.md#paso-a-la-fase-8) retirará egui del producto.

## 1. Qué aprovechar

Situación tras la [fase 7](FASE7.md) y la [comparativa de la fase 7.5](FASE75.md).
El [plan inicial](PLAN-INICIAL.md) y los informes de las fases 1 a 5 conservan
las decisiones y mediciones del prototipo.

| Componente actual | Decisión y motivo | Prueba que condiciona su continuidad |
|---|---|---|
| [Documento e índice](crates/core/src/lib.rs), historial y guardado | Conservar la API útil y las pruebas de Unicode, CRLF y fallos de escritura. El texto es un `String` contiguo. Separar el contrato de edición del almacenamiento | Comparar edición al inicio de archivos grandes, múltiples cursores, deshacer agrupado y conversiones UTF-16. Probar un árbol de piezas o una cuerda si el coste del desplazamiento incumple el presupuesto |
| [Documentos y grupos](crates/workspace/src/lib.rs) y [editor](crates/editor/src/lib.rs) | Conservar el historial compartido, la selección por vista y los recientes por grupo. Reutilizar el registro de Rust al sustituir la interfaz | Dividir un archivo entre dos grupos, editar desde ambos y cerrar una vista sin perder cambios ni duplicar el historial |
| [Ventana](crates/desktop/src/main.rs), [vista](crates/desktop/src/view.rs) y [comandos](crates/commands/src/lib.rs) | Conectar el teclado a las reglas de Rust mediante un adaptador por interfaz. Implementar presentación, foco, eventos y dibujo en Qt Widgets | Repetir P01 a P06 y verificar portapapeles, IME, accesibilidad, escalado y rendimiento por destino |
| [Búsqueda](crates/services/src/search.rs), [LSP](crates/services/src/lsp/mod.rs) e [importación](crates/services/src/extensions.rs) | Reutilizar los servicios sin dependencias gráficas al integrar Qt. Hoy la búsqueda es literal, el servidor se inicia manualmente y las extensiones duran una sesión | Probar reemplazo, descartes de respuestas tardías, restauración y extensiones reales con el mismo proyecto |
| CLI, mediciones y [CI](.github/workflows/ci.yml) | Conservar como banco de pruebas y añadir comparaciones entre aplicaciones | Mantener las garantías del núcleo mientras se sustituye la interfaz |

Reiniciar todo obligaría a repetir el trabajo de Unicode, guardado, integración
y pruebas sin resolver la incertidumbre principal, que es la fidelidad del
escritorio. Ajustar únicamente el tema dejaría intactos los problemas de
foco y navegación. La migración por partes permite
comparar ambos caminos antes de retirar una pieza.

## 2. Referencia y definición de paridad

Se mantienen como referencia [VS Code 1.151.1](https://github.com/microsoft/vscode/releases/tag/1.151.1)
y su [revisión de código](https://github.com/microsoft/vscode/tree/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d).
La referencia observable es la aplicación de escritorio distribuida para cada
sistema. El repositorio y sus pruebas ayudan a explicar el comportamiento.
Guardar versión, commit de «Acerca de», perfil y procedencia de cada captura.
Si difieren, investigar antes de cambiar expectativas. Mantener esa versión
durante el ciclo y abrir una lista de diferencias al adoptar otra.

- **Visual.** Comparar la ventana completa y cada región, incluidos geometría,
  tipografía, iconos, separación, colores, bordes, foco, estados al pasar el
  puntero, menús, cursores, transiciones y escalado. Comparar Windows con
  Windows, macOS con macOS y cada escritorio Linux con su equivalente.
- **Manejo.** Repetir clic, doble clic, arrastre, teclado, secuencias de teclas,
  rueda, trackpad y composición. Registrar qué control tiene el foco, dónde
  termina el cursor, qué se selecciona y qué hacen Escape, cancelar y deshacer.
- **Funcional.** Comparar comandos disponibles, valores predeterminados,
  configuración, salida, archivos, cambios sin guardar, eventos de extensiones,
  restauración y errores. Verificar las variantes con teclado y ratón.
- **Cobertura.** Inventariar vistas, menús, comandos, atajos por plataforma,
  ajustes, API, extensiones integradas y servicios del producto. Publicar los
  casos aprobados sobre el total por área, versión y plataforma. Cada ausencia
  sigue visible como pendiente, incluso si depende de un proveedor externo.

Separar las condiciones de distribución de la evaluación técnica. Revisar la
[licencia del código](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/LICENSE.txt),
avisos, iconos, fuentes, marcas, extensiones, Marketplace y servicios por
separado. Mantener la identidad vrs y documentar las diferencias de marca o
acceso. La licencia MIT del repositorio no acredita acceso a servicios externos.

## 3. Arquitectura y decisión gráfica

La [ADR 0001](docs/adr/0001-responsabilidades.md) fija la responsabilidad
de cada componente y las dependencias permitidas. Aplicar responsabilidad
única, cohesión, encapsulación e inversión de dependencias. Mantener una
sola implementación de cada regla de negocio, interfaces pequeñas y pruebas
sin ventana. Justificar las abstracciones por necesidades actuales. Ver
[AGENTS.md](AGENTS.md#arquitectura-y-mantenibilidad) para las reglas de revisión.

1. Un registro de documentos por identidad de recurso (URI) conserva contenido,
   versión, historial y estado de guardado. Cada vista tiene su identificador,
   selecciones, desplazamiento, pliegues y foco. Un grupo ordena vistas y
   recuerda la vista previa y el orden de uso. Una ventana organiza grupos,
   paneles y barras. Probar primero estas transiciones sin interfaz gráfica.
2. Un registro de comandos con identificadores compatibles resuelve condiciones
   de contexto, atajos por sistema y secuencias. Menús, paleta, teclado y
   extensiones invocan la misma operación. Separar entrada física, texto
   confirmado por IME y acciones del portapapeles antes de despachar.
3. Separar los servicios de archivos, ajustes, búsqueda, lenguaje y extensiones
   de las vistas. Usar mensajes cancelables, versiones de documento y
   adaptadores de plataforma. Mantener el modelo libre de tipos de egui y Qt.
4. Aplicar la [decisión de Qt 6 Widgets](FASE76.md) tras comparar
   [seis adaptadores](FASE75.md). Mantener egui como control y conservar
   los resultados de la prueba winit de la fase 7.
5. Usar CXX para comunicar una sesión Rust con una capa C++ limitada a la
   interfaz de Qt. Validar primero edición compartida y guardado en dos
   grupos. Completar la matriz de la fase 7.6 antes de cambiar el ejecutable
   predeterminado y ampliar el escritorio.

## 4. Orden de ejecución

Las fases continúan la numeración histórica. Cada fila describe la primera
prueba de aceptación de esa área. La cobertura completa se controla mediante
el inventario, que crecerá más allá de los casos iniciales.

| Fase | Trabajo | Resultado demostrable |
|---|---|---|
| 6. Referencia reproducible | Congelar binarios y perfiles, crear proyecto de prueba, inventario y comparador de capturas, eventos y archivos | Dos repeticiones de VS Code establecen el ruido por plataforma. Publicar el primer informe VS Code frente a vrs |
| 7. Ventana y arquitectura | Separar documentos, vistas, grupos y comandos. Probar las dos rutas gráficas con barra de título, actividad, explorador, pestañas, editor, panel y estado | Ejecutar P01 a P06 de extremo a extremo. Documentar elección gráfica y diferencias por sistema |
| 7.5. Decisión gráfica | Medir una escena común con el núcleo de VRS en seis adaptadores | Matriz de fidelidad, adecuación a un IDE, madurez, memoria y velocidad con evidencia por plataforma |
| [7.6A. Mantenibilidad](FASE76.md#fase-76a) | A.1 arquitectura, A.2 edición, A.3 documentos y grupos, A.4 comandos, A.5 servicios, [A.6 aplicación](FASE76.md#coordinación-de-documentos) y [A.7 validación](parity/phase76a/README.md) | Modelo independiente de la interfaz, dependencias verificadas automáticamente y egui operativo con las reglas extraídas |
| [7.6B a G. Integración de Qt Widgets](FASE76.md#etapas-y-criterios-de-salida) | Conectar Qt al modelo compartido y recuperar las funciones existentes | Repetir P01 a P06, validar accesibilidad, consumo y distribución en los cinco destinos y documentar la transición desde egui |
| [7.6H. Retirada de egui](FASE76.md#paso-a-la-fase-8) | Retirar el ejecutable anterior, sus dependencias y la CI específica de egui tras validar la transición | Qt es la única interfaz de escritorio del producto. El modelo se sigue probando sin SDK gráfico y se conserva una versión anterior recuperable |
| 8. Escritorio y proyectos | Menús y contextos, barras configurables, acceso rápido, paleta, panel auxiliar, grupos, arrastre, múltiples ventanas y raíces, perfiles, ajustes y atajos editables | Abrir dos carpetas, reorganizar grupos, cambiar ajustes de proyecto y restaurar la sesión y el foco |
| 9. Edición y archivos | Selección múltiple y rectangular, navegación, pares, tabulación, sangría, plegado, ajuste de línea, minimapa, rutas de navegación, codificaciones, guardado automático, vigilancia y recuperación | Repetir edición multisitio con Unicode, deshacer, guardar, modificar externamente y recuperar tras cierre inesperado |
| 10. Navegación y búsqueda | Buscar y reemplazar local y global, expresiones regulares, exclusiones, historial, símbolos, comparación y vista previa de cambios | Aplicar el mismo reemplazo en archivos abiertos y cerrados, comparar bytes y revertir. Cancelar sin resultados posteriores |
| 11. Lenguajes y personalización | Gramáticas, tokens semánticos, temas, iconos, fragmentos interactivos, sugerencias, información al pasar el puntero, referencias, renombrado, formato, acciones y problemas | Completar, navegar y renombrar en varios archivos. Comparar ediciones, errores y experiencia visual con proveedores equivalentes |
| 12. Herramientas de desarrollo | Terminal y pseudoterminal por sistema, tareas, salida, Git, cambios, conflictos, depuración DAP y pruebas | Ejecutar una tarea, preparar y revertir un cambio, detenerse en un punto de interrupción, inspeccionar variables y ejecutar una prueba |
| 13. Compatibilidad de extensiones | Instalación y actualización, VSIX, API `vscode` versionada, eventos, activación, permisos, aislamiento, vistas web y extensiones integradas | Ejecutar una colección fijada de extensiones sin modificar. Comparar comandos, resultados, eventos y recuperación tras fallo |
| 14. Cobertura del producto | Cuadernos, desarrollo remoto, contenedores, cuentas, sincronización, colaboración, chat y agentes, actualizaciones, instaladores y demás entradas del inventario | Verificar flujos conectados y sin conexión, autenticación, instalación y actualización en cada destino. Registrar dependencias y bloqueos |
| 15. Validación de versión | Auditoría completa de regresiones visuales, funcionales, accesibilidad, consumo y distribución | Publicar la matriz de resultados y diferencias reproducibles. Declarar paridad total solo si no quedan diferencias pendientes en la referencia |

**Riesgo que se investiga desde la fase 7.** La compatibilidad de extensiones
afecta al diseño de comandos y documentos. Probar temprano una extensión de
comandos sin modificar, con un anfitrión JavaScript aislado y un puente mínimo
a Rust. Evaluar Node.js para extensiones de escritorio y un entorno web para
las de navegador. Rust sigue siendo el lenguaje de la aplicación. Si se exige
también que todo complemento sea Rust, registrar la incompatibilidad con las
extensiones existentes. Wasm sigue siendo una opción para complementos nuevos.
Probar del mismo modo el acceso autorizado a servicios antes de depender de él.

## 5. Entrega y control de calidad

- Mantener Linux X11 y Wayland, macOS Intel y Apple Silicon y Windows 11.
  Validar cada cierre de etapa en Linux, macOS x64, macOS arm64 y Windows
  según la [política de CI](FASE76.md#integración-continua). Comprobar en sesiones gráficas reales
  teclado, IME, lectores de pantalla, escalado, portapapeles y menús. En Windows
  y macOS se admite el recorrido automatizado de la
  [ADR 0002](docs/adr/0002-acreditacion-automatizada.md). Registrar
  por separado las combinaciones sin máquina de prueba.
- Seguir [AGENTS.md](AGENTS.md). Conservar pruebas de seguridad de datos y
  reemplazar las expectativas propias del prototipo cuando contradigan la
  referencia, con un caso comparativo que justifique cada cambio.
- Medir en release con archivos Unicode de 100 KiB, 1 MiB y 10 MiB y líneas
  largas. Registrar equipo, revisión, repeticiones, tiempo hasta poder editar,
  latencia p95 de tecla a repintado y memoria residente máxima del árbol de
  procesos. Comparar con vrs actual y VS Code en el mismo equipo, con y sin
  extensiones. Fijar presupuestos tras la línea base de la fase 6.
- Por etapa entregar código, pruebas e informe de diferencias, hacer commit y
  push a `main`, comprobar el SHA remoto y revisar CI. Estimar el trabajo
  restante después de la primera ventana comparable y la prueba del anfitrión
  de extensiones. Hasta entonces el coste de esas dos decisiones es incierto.
