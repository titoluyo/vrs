# 7.6G · Reemplazar texto sin desplazar el cursor

En la [prueba anterior](../composition/README.md) el emoji ocupaba un píxel
más que 月. Al sustituir 𠮷 por 月 en el mismo perfil de Sway anidado con
Noto CJK, los dos ideogramas ocuparon 14 píxeles. El primero usa cuatro
bytes UTF-8 y dos unidades UTF-16. El segundo usa tres bytes y una unidad.

Qt enviaba `set_surrounding_text` pero dejaba pendiente el cambio cuando el
rectángulo del cursor permanecía inmóvil. Los resultados describen el
contexto observado por el IME tras 250 ms. Las posiciones son cursor y ancla
en bytes desde el inicio de la fila.

| Operación | [Control 998790c](control.json) | [Candidato](new.json) |
|---|---|---|
| Ir al final | foo café 𠮷 · 14, 14 | foo café 𠮷 · 14, 14 |
| Sustituir el último carácter | foo café 𠮷 · 14, 14 | foo café 月 · 13, 13 |
| Insertar 曰 | foo café 月曰 · 16, 16 | foo café 月曰 · 16, 16 |
| Deshacer la inserción | foo café 月 · 13, 13 | foo café 月 · 13, 13 |
| Deshacer el reemplazo | foo café 月 · 13, 13 | foo café 𠮷 · 14, 10 |

La [vista Qt](../../../qt/ime.cpp) comunica el contexto al finalizar
el evento, cuando ya conoce la preedición siguiente. En Wayland solicita
la confirmación del nuevo contexto si hay un reemplazo o el rectángulo
no cambia. Se omite mientras haya composición provisional. Se evita la
notificación intermedia durante la actualización del modelo.

En las [tres repeticiones por configuración](trials.json), el control
con Qt 6.8.2 dejó pendientes los dos cambios. Con el mismo ejecutable
candidato se entregaron ambos en Qt 6.8.2 y 6.10.3. La traza de cada
reemplazo registra un `commit` sin cambiar el rectángulo. Se comprobaron
los siete guardados, incluido el último con la selección restaurada y
los dos CRLF. Los bytes coincidieron también en el control.

## Cómo repetir

Seguir el [ensayo de confirmaciones consecutivas](../composition/README.md#repetición)
con el [arnés actual](../../wayland_ime.py) y añadir `--ideograph`. La
prueba rechaza perfiles donde el reemplazo desplaza el cursor. Para el
control de `998790c` añadir además `--control`. Probar también el
candidato sin esos dos argumentos para repetir el caso del emoji.

## Otras comprobaciones

- Las tres repeticiones del emoji conservaron los registros anteriores.
  Pasaron tres sesiones de IBus Cangjie 5 por perfil en Xvfb y Weston,
  incluidas las regiones de selección y sufijo. Orca conservó [foco y
  selección](../composition/scroll.json) en los dos perfiles.
- Los [46 pasos](checks.json) de Xvfb y Sway anidado conservaron señales
  y diferencias visuales respecto de las tres referencias de cada perfil.
  Los seis casos siguen parciales.
- En Linux pasaron 145 pruebas de Rust, 114 de Python, 15 de CTest y los
  controles de entrada y escalado. Se comprobó Rust para macOS Intel y
  Apple Silicon y Windows MSVC sin el puente. Windows GNU x64 compiló con
  Qt y CXX. En [Wine 10](wine.json) pasaron 23 pruebas del puente, 14 de
  Qt y tres recorridos de recuperación. Persisten avisos de NTLM, rutas
  temporales de rust-analyzer y compatibilidad futura de `block 0.1.6`
  en macOS. Falta verificar los IME y lectores de pantalla en escritorios
  físicos de los cinco destinos.
