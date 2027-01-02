# Contorno de la barra de actividad

En la [referencia de X11](../../../linux/ref1/P01/start.png), la barra
ocupa 44 puntos desde x=4. El borde de un punto tiene color `#252526`.
Las esquinas exteriores son redondeadas. Las interiores quedan rectas
mientras está abierta la vista lateral y se redondean al ocultarla.

[ActivityBar](../../../../qt/activity.cpp) dibuja el borde por dentro para
mantener el espacio de los botones. Al mover la vista al lado derecho
invierte el dibujo. [Navegación](../../../../qt/navigation_test.cpp)
comprueba ambas posiciones, el ancho, los bordes y la posición del botón
al ocultar y restaurar la vista.

## Medición

Linux x64, Qt 6.8.2 Release. El ejecutable de control de `7e3c3ec` tiene
SHA-256 `a695374068f929f461766977581360ccaedccc7ab7d70d3ef4c0fcd8fa5dcbf5`.
La variante con el contorno tiene SHA-256
`efe1a3eaa9c6c296323bf178e280928eacd93fc14d41708fff1330196155c23f`.

Las tablas muestran el porcentaje de píxeles RGB distintos frente a la
primera de tres referencias de cada perfil, sin máscaras, en la región
`activity` de [regions.py](../../../regions.py). El ruido es el máximo
entre parejas de referencias. Las cuatro últimas columnas delimitan la
diferencia entre los dos ejecutables de VRS en la ventana completa.
Las coordenadas finales son exclusivas.

| Perfil | Mediana anterior | Mediana actual | P01 inicial | Diferencia con VS Code |
|---|---:|---:|---|---|
| [Xvfb](x11-outline.csv) | 9,456 % | 5,133 % | [Antes](x11-before.png) · [Después](x11-after.png) | [Diferencia](x11-diff.png) |
| [Sway anidado](wayland-outline.csv) | 10,053 % | 5,730 % | [Antes](wayland-before.png) · [Después](wayland-after.png) | [Diferencia](wayland-diff.png) |

Mejoraron los 46 pasos de cada perfil. No cambió ningún píxel fuera de
la barra entre versiones de VRS. Coincidieron las doce trazas. Pasaron
los controles de estado contra las tres referencias de cada perfil,
los 19 CTest con Qt 6.8.2 y 6.10.3, navegación en Xvfb y Weston con
factores 1, 1.25 y 2 y Weston a 375 × 455. Siguen existiendo diferencias
en los iconos y el resto de la ventana. P01–P06 continúan parciales.

Reproducción con la [guía X11](../../../README.md) y la
[guía de Sway](../../sway/README.md). Generar `regions.csv` con el mismo
perfil para cada versión y unir las filas de `activity` por caso y paso.
Para verificar los límites del cambio usar `ImageChops.difference` de
Pillow sobre cada pareja de capturas de VRS en RGB y consultar
`getbbox()` en la diferencia.
