# Piloto de edición y guardado con entrada del sistema

La [prueba](../../../scripts/save_trial.py) observa una operación externa
común a egui, VS Code y Qt. Se abre un archivo de 100 KiB con líneas
Unicode de 128 bytes y CRLF en un proceso nuevo. Se repite en otro
proceso con el mismo perfil, restaurando el archivo original. Solo se
utilizan datos sintéticos y el tema base. El orden es fijo en este piloto.

Se mide hasta que la ventana en primer plano identifica el archivo
(`ready_ms`). Tras un segundo de margen y el atajo de inicio de documento,
se inserta X minúscula, se borra con Retroceso y se inserta Z minúscula.
Se comprueba el foco antes de cada tecla. Cada cambio se guarda y se espera
a que coincida **todo** el archivo antes de la siguiente edición.
Se verifican el cierre normal y los bytes finales. La prueba se interrumpe
ante pérdida de foco, cierre prematuro o divergencia del contenido.

- `first_save_ms` incluye arranque, foco, margen, posicionamiento,
  primera edición y verificación del primer guardado.
- `saves_ms` conserva tres intervalos desde la comprobación de foco previa
  a la tecla hasta la lectura correcta tras guardar. Incluyen la inyección
  nativa, la comprobación de foco del atajo de guardado y las lecturas.
  No miden el repintado ni la persistencia ante un corte de energía.
- `peak_kib` suma el RSS observado del árbol. `samples` y `gap_ms` indican
  el número de lecturas y el mayor intervalo. `idle_pct` mide un segundo
  sin entrada y puede incluir trabajo de inicialización. El 100 % equivale
  a un núcleo. Comparar solo dentro de la misma sesión de prueba.

## Repetición manual en CI

Verificar primero rama, SHA y presupuesto. La opción `compare` activa
el empaquetado, las pruebas de entrada y el piloto. No se activa en
pushes o PR. Cada runner usa el [ZIP con huella fijada](../../README.md#verificar-los-zip-de-macos-y-windows)
y coteja los manifiestos de nuevo después de extraerlo. No se distribuyen
los programas. En Windows se utiliza OpenGL por software para egui en una
copia de prueba. En Windows 11 se utiliza un escritorio temporal y x64
emulado. En macOS se usa la arquitectura nativa del runner.

```sh
gh workflow run ci.yml --ref main -f compare=true
gh workflow run windows11.yml --ref main -f compare=true
```

Para repetir solo un destino de la primera matriz, añadir
`-f retry_package=macos-15`, `-f retry_package=macos-15-intel` o
`-f retry_package=windows-latest`. Cada pareja válida emite una
anotación `VRS save` con las medidas y las huellas de los ejecutables,
del índice de paquetes y de la referencia.

Este piloto no cubre aún el presupuesto de rendimiento de G. Hacen
falta rondas alternadas, los demás tamaños y temas y una medición
común de tecla a repintado y de desplazamiento.
