# Fase 6 · Primera comparación de escritorio

**Linux X11 virtual, 0 de 6 casos aprobados.** Los seis tienen diferencias
reproducibles. P04 y P06 requieren atención prioritaria porque una acción de
navegación puede modificar texto. El siguiente paso de la fase 7 es probar
el enrutamiento de teclado y el modelo de vistas con estas secuencias antes
de decidir la tecnología gráfica.

[Protocolo](../PARIDAD.md) · [Ejecución](README.md) ·
[CSV por paso](linux/diff/results.csv) · [Inventario](linux/inventory.json)

## Qué se observó

Los enlaces de cada fila muestran el mismo paso en las dos aplicaciones y
la diferencia RGB. En las carpetas de [VS Code](linux/ref1) y [vrs](linux/vrs)
están los estados anteriores y posteriores y trace.json con las entradas,
el título de ventana, el foco externo, el portapapeles de P06 y los hashes.
Las otras dos repeticiones están en [ref2](linux/ref2) y [ref3](linux/ref3).

| Caso | Estado | VS Code 1.151.1 | vrs | Diferencia |
|---|---|---|---|---|
| P01 | Parcial | [Ctrl+J abre el panel inferior](linux/ref1/P01/panel.png). Ctrl+B oculta y restaura la barra lateral | [Permanecen los botones y el árbol](linux/vrs/P01/panel.png). Faltan los paneles equivalentes | [Panel](linux/diff/P01/panel.png) |
| P02 | Parcial | [C sustituye a B](linux/ref1/P02/C.png). Tras fijar C y editar A quedan C y A con A modificada | [Desde el primer recorrido quedan A, B y C](linux/vrs/P02/C.png). La edición sí indica cambios | [Vista previa](linux/diff/P02/C.png) |
| P03 | Parcial | [Ctrl sostenido muestra el selector](linux/ref1/P03/held.png). Al soltarlo pasa de B a A. Escape conserva A | [C se activa de inmediato](linux/vrs/P03/held.png). La segunda pulsación llega a A incluso al cancelar | [Selector](linux/diff/P03/held.png) |
| P04 | Bloqueado | [La consulta aparece en acceso rápido](linux/ref1/P04/query-cancel.png). Escape conserva A sin cambios y Enter abre C. F1 permite ocultar la barra lateral | [La consulta se escribe en A](linux/vrs/P04/query-cancel.png). Escape deja cambios pendientes. Se probó F1 con «explorador» | [Consulta](linux/diff/P04/query-cancel.png) |
| P05 | Bloqueado | [Dos vistas de A](linux/ref1/P05/split.png). La segunda llega a la línea 150. Editar, deshacer desde la segunda, insertar y, cerrar la primera y guardar conserva solo el prefijo y | [Una vista](linux/vrs/P05/split.png). Se detuvo la secuencia al faltar el segundo grupo. Quedan cinco pasos sin contraparte | [División](linux/diff/P05/split.png) |
| P06 | Bloqueado | [Extensiones conserva BASE](linux/ref1/P06/extensions.png). Al volver y cortar se copia 001. Ctrl+K Ctrl+S abre los atajos | [El atajo de Extensiones corta 0](linux/vrs/P06/extensions.png). La selección inicial ya era distinta. Tras deshacer, la secuencia de atajos muestra Guardado | [Extensiones](linux/diff/P06/extensions.png) |

Se aisló cada caso en un proyecto nuevo. En P02 se enfocó explícitamente el
editor antes de teclear. En P06 se intentó composición con Multi_key,
apóstrofo y e. Esa secuencia no certifica un IME. El servicio de catálogo
no fue necesario para comprobar la apertura de Extensiones.

## Alcance y variación

- [Paquete oficial de VS Code](reference.json) fijado por versión
  y revisión, perfil de ensayo generado, interfaz inglesa, Dark Modern,
  Seti y DejaVu Sans Mono 2.37. vrs release en 57840ce con sus valores
  predeterminados, interfaz española. Sin extensiones de usuario. El inventario
  cubre 96 manifiestos integrados con 518 declaraciones de comandos, 754
  ajustes y 105 atajos. Falta ampliar a las contribuciones internas del
  producto, los servicios y las API. Los recuentos incluyen duplicados.
- Linux 6.18.64 x86_64, Xvfb sin compositor ni marco nativo, renderizado por
  software, teclado US, 96 DPI, zoom 0, cliente de 1280 × 800. P01 incluye
  820 × 600, 1440 × 960 y restauración. El máximo simula el tamaño de la
  pantalla. El entorno aislado requirió --container.
- Se repitieron los casos de referencia tres veces y vrs una vez. Se
  descartaron intentos con clics prematuros y se ampliaron las esperas.
  Las rutas absolutas temporales cambian entre ejecuciones, lo que afecta
  al prompt del terminal. No se enmascaró ningún píxel.
- En P01/A el área de edición empieza en x=348 frente a x=242. El fondo
  principal mide RGB (31,31,31) frente a (20,24,33). Las filas sucesivas de
  texto se separan 19 y 24 píxeles respectivamente. El fondo explica que
  casi todos los píxeles difieran. Ese porcentaje no mide funcionalidad.
- Pendientes en Linux X11 el árbol accesible, foco interno instrumentado,
  extracción sistemática de selección, desplazamiento y métricas de glifos,
  transiciones, marco nativo, IME real, idiomas y escalas equivalentes y
  variantes de tema. Linux Wayland, macOS Intel y Apple Silicon y Windows 11
  siguen pendientes de ensayo gráfico en sus escritorios. La CI prueba el
  código y el comparador. No proporciona esas sesiones.

De 46 pasos de referencia, 41 tienen captura en ambas aplicaciones.
El ruido máximo entre pares de referencia fue del 4,96572 % en P05/split.
No variaron entradas, títulos, foco de ventana, portapapeles ni hashes en
los pasos comparados de referencia. El ruido incluye estados transitorios
y avisos de la aplicación. No usar ese máximo como tolerancia general.

## Primera medición de escritorio

[Datos y muestras](linux/perf.json). Cada celda indica **VS Code / vrs**.
El tiempo de edición va desde el doble clic con la ventana abierta hasta
que el título confirma cambios. El p95 mide desde el envío de tecla hasta
detectar un cambio de píxeles en la primera línea. La RSS suma el árbol
de procesos cada 50 ms y puede contar páginas compartidas varias veces.

| Archivo | Bytes por línea | Edición (ms) | p95 (ms) | Pico RSS (KiB) |
|---|---:|---:|---:|---:|
| 100 KiB | 128 | 974,1 / 342,6 | 247,9 / 109,0 | 2015264 / 96852 |
| 1 MiB | 128 | 1751,9 / 303,5 | 185,2 / 230,2 | 1879012 / 98208 |
| 10 MiB | 128 | 2137,4 / 415,6 | 147,2 / 144,9 | 2177160 / 106828 |
| 100 KiB | 65536 | 1210,1 / 378,9 | 549,0 / 172,8 | 1927784 / 123956 |
| 1 MiB | 65536 | 1792,8 / 395,0 | 200,0 / 670,6 | 1928976 / 222876 |
| 10 MiB | 65536 | 1361,6 / 470,9 | 149,0 / 792,7 | 2117988 / 286368 |

AMD EPYC 9V45, cuota de cuatro CPU y 32 GiB. Una apertura por combinación,
20 pulsaciones alternando insertar y borrar. Se verificaron los doce archivos
finales completos. Se repitió la muestra de VS Code de 10 MiB y filas de
128 bytes porque la primera espera interrumpió la escritura al detectar
solo el prefijo esperado.

Las líneas largas son el primer candidato para perfilar en vrs. Las pruebas
compartieron CPU con otras capturas y la sonda incluye el coste de X11.
Antes de fijar presupuestos hay que repetir en condiciones aisladas, medir
presentación real y arranque en frío, y añadir perfiles con extensiones.
