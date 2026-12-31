# 7.6G · Resultados en Omarchy

Ensayos del 31 de diciembre de 2026 en un portátil x86_64 con Omarchy,
Hyprland 0.57.2 y Qt 6.12.1 de Arch. Intel Core i7-1370P, gráficos Iris Xe
y RTX A500, corriente conectada y perfil de energía de rendimiento. Pantalla
interna de 1920 × 1200 a escala 1,25. El propietario pidió continuar sin
adjuntar la ficha de [OMARCHY.md](../../../OMARCHY.md#7-qué-compartir), así
que aquí solo consta lo que se ejecutó desde esta copia.

## Qué acredita cada prueba

| Prueba | SHA | Sesión | Entrada | Resultado |
|---|---|---|---|---|
| `navigation-test` con factores 1, 1.25 y 2 | `98c0ae8` | Hyprland físico | Eventos de Qt simulados | Salida 0 en los tres |
| [Edición y desplazamiento](steady.json), 36 procesos | `98c0ae8` | Hyprland físico | Simulada | Completa |
| [Avance por páginas](avance.json), 12 procesos | `98c0ae8` | Hyprland físico | Simulada | Completa |
| [Ida y vuelta entre dos monitores](monitores.jsonl), dos veces | `0db6420` | Hyprland físico | Ventana movida con hyprctl | Escalas 1,25, 1 y 1,25, sin errores de cursor |
| [15 grupos con Orca 51](../tab-reader/GRUPOS.md#quince-grupos-abiertos-a-la-vez) | `7057f47` | Xvfb y Weston anidado | Simulada | Correcta, sin voz |
| Composición con la [sonda de text-input-v3](../composition/README.md), normal, `--vertical` y `--edge` | `98c0ae8` | Sway anidado | Simulada | Salida 0 en las tres |
| [Recuperación y portapapeles](recuperacion.json) Qt → egui → Qt | `98c0ae8` | Xvfb y Weston anidado | Simulada | 12 procesos con salida 0 y bytes originales |
| Navegación, ventana, entrada y búsqueda de MinGW | `7057f47` | Wine 11 con `offscreen` | Simulada | Salida 0 |

La recuperación usó una copia de laboratorio de los guiones. La preparación
de paquetes espera las licencias en las rutas de Debian y la comprobación de
bibliotecas rechaza `/etc/ld.so.cache`, que la glibc de Arch mantiene abierta.
No acredita el paquete de Arch ni el recorrido guiado.

## Hallazgos en Hyprland

- `manyGroups` falló al principio en las tres escalas. Hyprland envía otro
  tamaño unos 25 ms después de mostrar la ventana y la prueba había anotado
  el primero. Ahora espera a que se estabilice. La ventana mantuvo su tamaño
  con los 15 grupos.
- **Pendiente.** En medio mosaico con factor 2, 2,5 de escala efectiva,
  Hyprland asigna 375 puntos y VRS pide 513 con dos grupos. La ventana
  sobresale 138 puntos del mosaico. No se cierra ni sigue creciendo. En esas
  condiciones `primarySide` falla porque presupone más ancho. Las tres
  escalas pasan con un espacio de trabajo completo, tres veces cada una.
- `commandHistory` falló una vez con factor 1 y pasó en los 12 intentos
  siguientes. No se identificó la causa.

- **Corregido.** Tras cambiar de pestaña el método de entrada quedaba inactivo
  hasta la siguiente edición. [Causa y prueba](../ime-tabs/README.md).
- **Recorrido guiado incompleto.** Con teclado físico pasaron los tres pasos de
  palabras. El de pestañas se detuvo en cuatro sesiones con el archivo
  intacto y sin escribir `report.json`. En la última, con registro del
  protocolo, el primer paso pasó y en el segundo VRS no recibió la letra `y`
  entre soltar Ctrl y guardar. La guía mostraba «→ y →», que se puede leer
  como conjunción, y ahora nombra la letra. No hay registro de las sesiones
  anteriores, por lo que su causa no está confirmada.

## Rendimiento de Qt

Ventana de 1512 × 910 puntos, impuesta por el mosaico. El protocolo pide
1280 × 800, por lo que las cifras no se comparan con las series anteriores.

| Documento | Primera edición | Tecla p95 | Página p95 | RSS del árbol |
|---|---:|---:|---:|---:|
| 100 KiB, líneas de 128 bytes | 141 ms | 2,8 ms | 2,8 ms | 94 MiB |
| 1 MiB, líneas de 128 bytes | 143 ms | 2,6 ms | 2,8 ms | 95 MiB |
| 10 MiB, líneas de 128 bytes | 153 ms | 4,5 ms | 2,7 ms | 120 MiB |
| 10 MiB, líneas de 64 KiB | 143 ms | 4,1 ms | 6,3 ms | 119 MiB |

Al avanzar por páginas nuevas de 10 MiB, el p95 fue de 4,4 ms con líneas de
128 bytes y de 11,4 ms con líneas de 64 KiB. Todas las filas usan el tema
base. Falta medir egui y VS Code en este equipo con el mismo método, por lo
que no se evalúa el presupuesto de rendimiento.

## Pendiente en este equipo

Requiere a una persona ante el teclado.

- Recorrido guiado de recuperación, conflicto y entrada completa.
- Composición real de 日 con Mozc, que ya está instalado.
- Orca con voz en el escritorio y grupos a mano según OMARCHY.md.
- Traslado entre monitores arrastrando la ventana.
- Sesión X11 nativa. `xcb` dentro de Hyprland usa XWayland y no la acredita.
