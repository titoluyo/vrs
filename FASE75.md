# Fase 7.5 · Selección de interfaz de escritorio

**Recomendación provisional.** Probar Qt 6 Widgets como siguiente adaptador
del editor conservando el núcleo Rust y la versión ejecutable en egui.
Widgets combina herramientas de escritorio maduras y una respuesta rápida
en esta escena. Qt Quick es la alternativa si el coste de reproducir la
composición visual en Widgets resulta demasiado alto. Slint merece otra
prueba si se privilegian memoria y ausencia de C++ escrito a mano.

Las cifras miden prototipos con una escena común frente a la captura P01 de
VS Code 1.151.1. El control egui también es un prototipo. Comparar el editor
completo de la fase 7 con las otras cinco ventanas habría atribuido el coste
de servicios y funciones adicionales a la biblioteca gráfica.

## Resultados de Linux X11

### 2,207 bytes

| Adaptador | RSS inicial MiB | RSS final MiB | Inicio ms | X p50 ms | X p95 ms | Z p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| egui | 79.40 | 79.47 | 259.83 | 59.45 | 86.82 | 81.54 |
| Qt Widgets | 25.00 | 25.05 | 132.37 | 2.90 | 15.11 | 14.22 |
| Qt Quick | 39.19 | 41.67 | 201.98 | 15.11 | 29.38 | 25.96 |
| GPUI | 117.23 | 121.41 | 444.03 | 31.83 | 70.44 | 54.82 |
| GPUI Fast | 127.28 | 131.87 | 672.54 | 31.24 | 78.64 | 73.86 |
| Slint | 20.24 | 20.32 | 141.06 | 18.71 | 37.12 | 35.25 |

### 10,483,914 bytes

| Adaptador | RSS inicial MiB | RSS final MiB | Inicio ms | X p50 ms | X p95 ms | Z p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| egui | 89.32 | 89.41 | 260.74 | 63.06 | 95.52 | 83.28 |
| Qt Widgets | 34.99 | 35.05 | 150.11 | 8.79 | 31.59 | 27.91 |
| Qt Quick | 49.22 | 51.70 | 211.68 | 17.84 | 34.65 | 35.47 |
| GPUI | 127.28 | 131.47 | 656.81 | 28.77 | 73.04 | 53.58 |
| GPUI Fast | 137.40 | 141.93 | 607.83 | 33.87 | 67.56 | 92.53 |
| Slint | 30.25 | 30.30 | 191.24 | 20.27 | 39.49 | 32.49 |

### Decisión provisional sobre cinco puntos

| Adaptador | Fidelidad | IDE | Madurez | Memoria | Velocidad | Media | Píxeles distintos P01 |
|---|---:|---:|---:|---:|---:|---:|---:|
| egui | 4 | 3 | 4 | 3.23 | 3.53 | 3.55 | 7.503 % |
| Qt Widgets | 4 | 5 | 5 | 4.74 | 5.00 | 4.75 | 6.621 % |
| Qt Quick | 5 | 4 | 5 | 4.13 | 4.44 | 4.51 | 6.618 % |
| GPUI | 5 | 5 | 3 | 2.67 | 3.24 | 3.78 | 8.047 % |
| GPUI Fast | 5 | 5 | 2 | 2.56 | 2.96 | 3.50 | 8.044 % |
| Slint | 4 | 3 | 4 | 5.00 | 4.50 | 4.10 | 6.862 % |

## Resultados de Linux Wayland anidado

### 2,207 bytes

| Adaptador | RSS inicial MiB | RSS final MiB | Inicio ms | X p50 ms | X p95 ms | Z p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| egui | 89.66 | 89.73 | 349.39 | 95.84 | 134.21 | 128.96 |
| Qt Widgets | 29.20 | 29.27 | 136.31 | 18.12 | 29.36 | 29.89 |
| Qt Quick | 43.55 | 45.86 | 207.28 | 30.05 | 47.19 | 49.41 |
| GPUI | 106.25 | 114.41 | 434.84 | 30.62 | 50.12 | 48.65 |
| GPUI Fast | 116.31 | 124.88 | 491.14 | 33.80 | 65.26 | 57.51 |
| Slint | 23.49 | 23.55 | 214.98 | 21.85 | 38.38 | 38.18 |

### 10,483,914 bytes

| Adaptador | RSS inicial MiB | RSS final MiB | Inicio ms | X p50 ms | X p95 ms | Z p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| egui | 99.66 | 99.73 | 354.78 | 94.25 | 180.38 | 114.77 |
| Qt Widgets | 39.25 | 39.28 | 172.77 | 18.57 | 28.20 | 34.23 |
| Qt Quick | 53.57 | 55.88 | 248.19 | 31.82 | 50.02 | 47.57 |
| GPUI | 116.07 | 124.38 | 493.29 | 32.51 | 62.18 | 52.95 |
| GPUI Fast | 126.74 | 135.22 | 573.04 | 31.38 | 44.87 | 52.61 |
| Slint | 33.55 | 33.62 | 217.96 | 21.54 | 44.87 | 50.40 |

### Decisión provisional sobre cinco puntos

| Adaptador | Fidelidad | IDE | Madurez | Memoria | Velocidad | Media | Píxeles distintos P01 |
|---|---:|---:|---:|---:|---:|---:|---:|
| egui | 4 | 3 | 4 | 3.25 | 3.31 | 3.51 | 7.523 % |
| Qt Widgets | 4 | 5 | 5 | 4.73 | 5.00 | 4.75 | 6.641 % |
| Qt Quick | 5 | 4 | 5 | 4.19 | 4.38 | 4.51 | 6.638 % |
| GPUI | 5 | 5 | 3 | 2.97 | 3.80 | 3.95 | 6.898 % |
| GPUI Fast | 5 | 5 | 2 | 2.84 | 3.68 | 3.70 | 6.891 % |
| Slint | 4 | 3 | 4 | 5.00 | 4.51 | 4.10 | 6.882 % |

## Lectura de los resultados

- Qt Widgets quedó primero en los dos entornos, con 4,75 frente a 4,51 de
  Quick. En el archivo grande consumió unos 54 MiB menos que egui en X11
  y 60 MiB menos en Wayland. El p95 de inserción bajó de 95,52 a 31,59 ms
  y de 180,38 a 28,20 ms respectivamente. X mide inserción y Z deshacer.
- Slint registró el RSS más bajo en las cuatro combinaciones, con unos
  5 a 6 MiB de ventaja inicial sobre Widgets. Es una alternativa si pesa
  más la memoria. El prototipo Slint se compiló con software y sin activar
  la característica opcional de accesibilidad. Validar ese coste por separado.
- GPUI Fast mejoró el p95 de inserción frente a GPUI en el archivo grande,
  pero gastó más memoria y su ventaja de velocidad cambió con la prueba.
  El resultado no justifica por sí solo adoptar la bifurcación.
- El parecido visual de ambas opciones Qt queda prácticamente empatado.
  La diferencia de potencial valora el trabajo para extender la composición.
  Una variación de un punto en un criterio cambia la media en 0,20. La
  ventaja de Widgets sobre Quick merece confirmación con controles reales.

## Cómo interpretar los cinco ejes

Cada criterio vale el 20 %. Los tres primeros son juicios técnicos sobre el
potencial de la biblioteca y sus costes de integración. Las dos últimas notas
se calculan a partir de muestras con el [protocolo](lab75/README.md). Un
punto de memoria o velocidad equivale a duplicar el coste relativo antes de
aplicar el mínimo. Una media alta orienta el siguiente experimento. La
aceptación del producto sigue dependiendo de [PARIDAD.md](PARIDAD.md).

Para fidelidad, 5 indica composición y estilizado propios integrados con la
distribución de controles. Un 4 indica que alguna parte importante exige
dibujo o infraestructura adicional. En adecuación, 5 requiere herramientas
de escritorio para un IDE o un editor complejo que ya use ese modelo,
4 exige diseñar el acoplamiento de paneles y 3 deja una parte mayor de la
integración al proyecto. En madurez, 5 reconoce un SDK de escritorio
consolidado, 4 una biblioteca publicada con integración multiplataforma,
3 una API de desarrollo activo anterior a 1.0 con uso en producción
y 2 la dependencia adicional de sincronizar una bifurcación.

| Adaptador | Fidelidad y texto | Adecuación a un IDE | Madurez y mantenimiento |
|---|---|---|---|
| [egui 0.31.1](https://docs.rs/egui/0.31.1/egui/) con Glow | 4 · Painter permite posicionamiento exacto. La composición tipográfica completa exige integración externa como cosmic-text en VRS | 3 · Hay entrada, ventanas y AccessKit. El despacho de teclado, los grupos y el foco del editor siguen a nuestro cargo | 4 · eframe ya funciona en el proyecto y tiene adaptadores de escritorio. Hay cambios de API entre versiones |
| [Qt Widgets 6.8.2](https://doc.qt.io/qt-6/qmainwindow.html) | 4 · QPainter permite controlar el área de texto. Las pestañas y marcos nativos necesitan estilos y dibujo propios | 5 · QMainWindow, QDockWidget, modelos de árbol, atajos, accesibilidad y métodos de entrada | 5 · SDK y herramientas de despliegue consolidadas. El puente Rust añade una segunda cadena de compilación |
| [Qt Quick 6.8.2](https://doc.qt.io/qt-6/qtquick-index.html) | 5 · QML ofrece geometría, recorte, capas, estados y delegados personalizables | 4 · TreeView, SplitView, foco y entrada. Hay que diseñar la gestión de paneles flotantes y el ciclo de vida de los modelos | 5 · Mismo SDK, con módulos QML y empaquetado adicional que verificar |
| [GPUI 0.3.0](https://docs.rs/crate/gpui/0.3.0/source/examples/) | 5 · Estilos, disposición, pintura de texto y componentes específicos en Rust | 5 · Modelo usado en Zed, con acciones, foco, listas virtuales, entrada personalizada y ejemplos de AccessKit | 3 · Uso real en editor y API en evolución. Exige comprobar controladores de GPU y soporte por sistema |
| [GPUI Fast 0.1.25](https://github.com/longbridge/gpui-fast) | 5 · Admite exactamente el mismo código de escena que GPUI | 5 · Conserva los mecanismos de interacción y virtualización del original | 2 · Hay que mantener compatibilidad con la rama derivada y seguir sus actualizaciones de plataforma. El nombre del proyecto no predice el rendimiento |
| [Slint 1.19.1](https://docs.rs/slint/1.19.1/slint/) | 4 · Controles declarativos y modelos desde Rust. La edición tipográfica avanzada requiere un componente especializado | 3 · ListView, FocusScope y TextInput sirven de base. Quedan acoplamiento, acciones por contexto y editor accesible | 4 · API 1.x y varios motores. Hay que comprobar la configuración de cada backend |

**Distribución.** Revisar los módulos concretos antes de empaquetar. Para
[Qt de código abierto](https://www.qt.io/licensing/open-source-lgpl-obligations)
es posible usar módulos LGPLv3 sin regalías si se cumplen sus obligaciones,
incluidas sustitución de bibliotecas, avisos y acceso al código correspondiente.
El enlace dinámico facilita parte del cumplimiento. Verificar también
licencias de dependencias, módulos GPL y condiciones de la tienda. Para
[Slint](https://slint.dev/pricing) revisar GPLv3, Royalty-Free y comercial
según la distribución. GPUI y GPUI Fast declaran Apache-2.0 y egui MIT o
Apache-2.0. Los experimentos no añaden dependencias a la distribución de VRS.

## Alcance de la evidencia

- Misma escena fija, con geometría aproximada de A en P01. Cada aplicación
  rasteriza texto y rectángulos. El explorador y el panel cambian de estado,
  las etiquetas restantes son estáticas. El porcentaje de píxeles distintos
  mezcla diferencias de contenido, fuentes, decoraciones y antialiasing.
  Los fondos comunes dominan el resultado. Un porcentaje bajo no certifica
  paridad funcional ni mide por sí solo la fidelidad potencial.
- Se abren 2 207 y 10 483 914 bytes con CRLF, acentos, un grafema compuesto
  y un emoji. El segundo archivo repite la muestra, sin generar bytes UTF-8
  truncados. Se editan al principio, se indexan ocho bloques y se redibuja
  la porción visible. Quedan fuera líneas gigantes, desplazamiento sostenido,
  indexación completa, extensiones, LSP, búsqueda y proyectos con miles de archivos.
- Los seis ejecutables usan el mismo modelo. Widgets pinta con QPainter.
  Quick reconstruye un modelo de delegados QML. Ambos pagan el paso por
  CXX. Slint sustituye el modelo de bloques, GPUI vuelve a crear elementos
  y egui emite primitivas. Estos costes dependen del adaptador. No se ha
  optimizado cada biblioteca hasta su límite ni se han usado seis motores
  de edición diferentes.
- En X11 las fuentes predeterminadas de egui muestran cuadrados en lugar de
  ≡ en el árbol y la pestaña. Slint muestra el globo en color, mientras que
  Widgets y GPUI lo presentan en monocromo. La posición del texto varía aun
  fijando las mismas cajas. En producción hay que validar fuentes de reserva,
  composición y línea base junto al texto, la selección y el cursor.
- Debian 13 x86_64, CPU virtual AMD EPYC 9V45, cuota de cuatro CPU, Rust
  1.101.0, perfil release con opt-level 1, C++17 GCC 14.2 mediante CMake,
  Qt 6.8.2. Xvfb privado a 96 dpi y 1280 × 800. En Wayland se anida Weston
  14.0.2 con Pixman y kiosco sobre Xvfb, sin DISPLAY en los clientes.
  Mesa por software, dos hilos en LLVMpipe, Vulkan con lavapipe, Quick y
  Slint por software. El coste de emular GPU afecta especialmente a egui y
  las dos variantes GPUI. Repetir en GPU física antes de extrapolar.
- La memoria RSS incluye páginas compartidas y omite el compositor y la
  memoria externa de la GPU. No determina el máximo, las asignaciones
  privadas ni el peso de la distribución. Las medidas proceden de la misma
  máquina virtual y pueden variar con la planificación del host. Los
  resultados de Wayland y X11 se presentan por separado.

## Evidencia y reproducción

Compilación de `3b51a76`.
Consultar el [procedimiento](lab75/README.md), las muestras
[X11](lab75/results/x11/samples.jsonl) y [Wayland](lab75/results/wayland/samples.jsonl)
y la [referencia del editor](parity/linux/ref1/P01/A.png).
Cada protocolo contiene 72 arranques medidos, 720 inserciones y 720 operaciones
de deshacer, además de los calentamientos descartados. El test de evidencia
recalcula las tablas y diferencias desde las muestras y las imágenes.

| Capturas | X11 | Wayland anidado |
|---|---|---|
| egui | [PNG](lab75/results/x11/egui.png) | [PNG](lab75/results/wayland/egui.png) |
| widgets | [PNG](lab75/results/x11/widgets.png) | [PNG](lab75/results/wayland/widgets.png) |
| quick | [PNG](lab75/results/x11/quick.png) | [PNG](lab75/results/wayland/quick.png) |
| gpui | [PNG](lab75/results/x11/gpui.png) | [PNG](lab75/results/wayland/gpui.png) |
| fast | [PNG](lab75/results/x11/fast.png) | [PNG](lab75/results/wayland/fast.png) |
| slint | [PNG](lab75/results/x11/slint.png) | [PNG](lab75/results/wayland/slint.png) |

## Qué se conserva y qué se valida antes de migrar

1. Conservar vrs-core, índices, historial, archivos, protocolos de lenguaje,
   importación declarativa y las pruebas. Mantener egui como editor ejecutable
   y control de regresiones. No hay motivo para reiniciar el repositorio.
2. Extraer de crates/desktop las transiciones de documentos, vistas, grupos
   y comandos todavía vinculadas al bucle de egui. Un solo propietario Rust
   decide el estado. Exponer por CXX órdenes y cambios visibles acotados.
   Evitar transferir el archivo completo o reconstruir el árbol al escribir.
3. Para la siguiente validación, usar QMainWindow para la ventana y paneles,
   modelos virtualizados para el explorador y una superficie propia para el
   editor con soporte de QInputMethodEvent, consultas IME y QAccessible.
   Cambiar de superficie tiene coste alto en la vista, la navegación por foco,
   ajustes de texto, cursores, selección y accesibilidad. Preservar en Rust
   la interpretación de comandos y los límites de grafema. Limitar C++ al
   adaptador de Qt y comprobar que su coste de mantenimiento es aceptable.
4. Ejecutar P01 a P06 con el editor integrado, comparar con la referencia
   nativa y la fase 7, comprobar IME, lectores de pantalla, atajos, arrastre,
   escalado y dos ventanas en X11, Wayland, macOS x64 y arm64 y Windows 11.
   Medir también GPU real, consumo en reposo, desplazamiento, memoria máxima,
   arranque en frío y edición sostenida. Verificar empaquetado y licencias.
   Decidir la sustitución después de esas pruebas, antes de extender la UI.

## Validación

Las pruebas locales cubren formato, Clippy sin avisos, las 57 pruebas del
workspace incluyendo las de rust-analyzer, cinco pruebas de paridad, el
recorrido Unicode del laboratorio, los seis ejecutables y cuatro pruebas del
informe. Las capturas de esta fase representan una escena parcial de P01.
El recorrido integral P01 a P06 de la fase 7 sigue siendo la referencia
funcional de VRS.

La CI previa del editor
pasó en Ubuntu, macOS Intel y Apple Silicon y Windows. A partir de c1dc47c
GitHub Actions bloqueó nuevos trabajos
por facturación o límite de gasto. La matriz habitual incluye ahora el modelo
y el informe. Los prototipos gráficos se validaron en Linux. Siguen pendientes
compilación y pruebas nativas de esos prototipos en ambas arquitecturas macOS
y Windows 11. Un runner windows-latest tampoco acredita una sesión de Windows 11.
