# Documentos sin ruta en los grupos de P02, P03 y P05

En la [prueba del menú](../header/README.md) el primer documento nuevo
aparecía como «Sin título-3» tras abrir un archivo. VRS usaba el identificador
interno, que también avanzaba al crear grupos. Ahora el [registro en
Rust](../../../crates/workspace/src/lib.rs) asigna el primer número positivo
libre entre los documentos sin ruta. El número se mantiene en todas las
vistas. Se libera al guardar correctamente o cerrar la última vista. Un
evento pendiente sigue identificado por la vista original. El número de
presentación puede repetirse sin que se reutilice la identidad.

Al solicitar un documento nuevo con el área inicial intacta se activa
esa única pestaña. El siguiente archivo abierto la conserva. Al cerrar
la última pestaña queda otra vez un área vacía. Las pruebas que necesitan
varias pestañas crean explícitamente la primera. Se comprobó que un
conflicto al guardar conserva tanto el número como el texto.

## Reproducción en X11

Usar el [proyecto de paridad](../../README.md) con un perfil independiente
por ejecución y Xvfb a 1280 × 800 puntos de área cliente, 96 ppp en Debian
13 x64. Abrir a.txt y hacer clic en el editor. Ejecutar los atajos con
85 ms entre teclas y leer el título tras cada paso. La [traza](actions.json)
contiene los siete recorridos y el SHA-256 de cada ejecutable.

| Acción | Número visible |
|---|---|
| Ctrl+N tres veces | 1, 2, 3 |
| Ctrl+Tab, Ctrl+W | 2, 3 |
| Ctrl+N, Ctrl+barra inversa, Ctrl+N | 2, 2, 4 |
| Ctrl+W dos veces, Ctrl+N | 2, 2, 4 |

Los once números coincidieron en tres ejecuciones de [VS Code 1.151.1](ref.png),
tres de [Qt](qt.png) y una de [egui](egui.png). Se conservaron los hashes de
los archivos iniciales. Qt usa el prefijo inglés Untitled- y egui conserva
el rótulo en español. Quedan diferencias en el sufijo de la ventana y la
presentación del documento vacío. La prueba se limita a documentos sin
ruta y no cubre nombres de archivo que coincidan con esas etiquetas.

## Regresión

En [X11](x11.json) y [Sway anidado](wayland.json) se repitieron los 46
pasos de Qt con los tres controles de cada perfil. Las imágenes, las trazas,
las métricas por región y los resultados coinciden con los de la
[barra adaptable](../header/README.md). Solo cambian los metadatos
de revisión de partida y ejecutable. Los seis casos siguen parciales.

Pasaron 118 pruebas Rust del workspace con rust-analyzer, una de Rust del
laboratorio, 69 de Python y 14 de Qt por configuración (offscreen, Xvfb
y Weston anidado). Formato, Clippy y arquitectura verificados. En los dos
destinos macOS y Windows MSVC se comprobó Rust en cruzado sin CXX. Siguen
pendientes las pruebas nativas y gráficas allí.
