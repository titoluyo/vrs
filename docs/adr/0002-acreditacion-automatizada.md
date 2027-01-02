# ADR 0002 · Acreditar Windows y macOS con sesiones automatizadas

**Estado** · Aceptada el 31 de diciembre de 2026 para el cierre de
[7.6G](../../FASE76.md#matriz-de-validación).

## Contexto

El plan exigía sesiones físicas de Windows 11, macOS Intel y Apple Silicon.
El propietario trabaja en Linux, no tiene acceso a esos equipos y pidió una
solución automatizada. Con el criterio anterior 7.6G no podía cerrarse.
Las pruebas de CTest envían eventos dentro de Qt y omiten el tratamiento
previo del sistema operativo.

## Alternativas

| Opción | Valoración |
|---|---|
| Runners de GitHub con entrada del sistema | Gratuitos en el repositorio público, con sesión gráfica y MSVC, Cocoa y arquitecturas nativas. Elegida |
| `windows-11-arm` con el ejecutable x64 emulado | Windows 11 cliente real. Elegida como complemento mediante [flujo propio](../../.github/workflows/windows11.yml) |
| Máquina virtual local de Windows 11 x64 | Añade una imagen grande, una licencia de evaluación que caduca y mantenimiento manual |
| Wine | Útil para depurar. No ejecuta MSVC ni el escritorio de Windows |
| macOS virtual fuera de equipos de Apple | Descartada. La licencia de macOS no lo permite |
| Alquilar equipos remotos | Coste recurrente y trabajo manual. Reservar para un fallo que CI no reproduzca |

## Decisión

Aceptar para Windows y macOS el [recorrido automatizado](../../scripts/ci_session.py)
en lugar de una sesión física. Debe cumplir estas condiciones.

- Usar los paquetes de MSVC o Cocoa verificados y extraídos en una ruta nueva.
- Enviar teclas y ratón por `SendInput` o CoreGraphics, comprobando antes de
  cada acción que VRS conserva el primer plano.
- Completar palabras, pestañas, ratón, portapapeles y Qt → egui → Qt, con los
  mismos bytes esperados que la guía manual.
- Registrar el sistema, la arquitectura y las ayudas de la prueba. El informe
  lleva `mode: automated` y no se presenta como sesión guiada o física.

Windows Server ejecuta el mismo paquete de MSVC, pero no acredita Windows 11.
Ese destino requiere además el recorrido en `windows-11-arm`.

Linux conserva sus pruebas físicas, porque hay un equipo disponible.

## Consecuencias

- Se detectan fallos que CTest no ve. El primer ensayo mostró que Ctrl+Tab
  nunca llegaba al editor en macOS.
- egui necesita OpenGL 2.0. En Windows se usa la biblioteca por software de Qt
  con suma fijada, solo durante la prueba.
- Quedan como riesgo conocido VoiceOver y Narrador escuchados por una persona,
  varias pantallas físicas con distinta escala y Windows 11 sobre x64 nativo.
- Falta automatizar el método de entrada del sistema en Windows y macOS y la
  comparación de rendimiento con egui en el mismo runner.
- Antes de 7.6H hay que conservar un paquete descargable de la última versión
  con egui. Un informe reproducible de pérdida de datos o de foco en estos
  sistemas detiene la retirada.

## Pruebas

[Resultados por sistema](../../parity/phase76g/sessions/README.md) y
[controles del recorrido](../../scripts/test_ci_session.py).
