# Núcleo de edición

Reconstrucción de la fase 1 según el código y las pruebas de la conversación.
La referencia estudiada fue [VS Code cf7f2fc](https://github.com/microsoft/vscode/tree/cf7f2fc413db5784bb4b103ada8fa7b27cc3fbfb/src/vs/editor).
En `common/model/textModel.ts` deshacer y rehacer intercambian fragmentos
sobre rangos. En vrs cada cambio guarda sus dos fragmentos y el byte inicial.
Así incluso insertar un acento que se une al grafema anterior es reversible.
El caso `multiline text` de `test/common/model/textModel.test.ts` detecta CRLF
en texto mixto. vrs mantiene cada separador, el BOM y los bytes UTF-8 originales.

La API pública cuenta grafemas extendidos. Ofrece conversión a bytes y línea
y columna UTF-16. El almacenamiento contiguo permite exponer un préstamo de
texto. Insertar desplaza el sufijo. Los bloques relativos de unos 4 KiB
resumen bytes, grafemas, saltos y columna final UTF-16. Solo se segmenta el
prefijo necesario. Las ediciones reparan desde un límite anterior al cambio
hasta un límite de grafema y bloque común con el sufijo. La ruta rápida ASCII
comprueba el siguiente byte para evitar separar una marca combinante.

`advance_index(8)` adelanta como máximo ocho bloques y devuelve los bytes
indexados. Cero consulta el progreso. Un grafema puede exceder un bloque.
Los saltos lejanos pueden esperar por el prefijo pendiente.

El límite por documento es 8 MiB entre deshacer y rehacer. `history_bytes()`
cuenta nodos y fragmentos, sin gastos del asignador. `set_history_limit(bytes)`
descarta cambios antiguos y después el futuro más distante. Cero desactiva el
historial. Una edición que sola supere el límite se aplica y vacía el historial.
El estado guardado sigue la rama y se invalida si deja de ser alcanzable.

Guardamos mediante un temporal sincronizado en el mismo directorio. El destino
se sustituye al final, conservando permisos básicos. Se rechazan enlaces
simbólicos y archivos de solo lectura. No se conservan enlaces duros ni
atributos extendidos. Desde [7.6G](parity/phase76g/conflicts/README.md) se
comprueba el contenido en disco antes de reemplazar el original. La lectura
de comprobación y el reemplazo siguen siendo dos operaciones separadas.

## Medición reproducible

En Linux, con Python 3, desde la raíz:

```sh
cargo build --locked --release --example measure
python3 scripts/measure.py
```

[Índice](benchmarks/index.csv) e [historial](benchmarks/history.csv) se midieron
de nuevo en AMD EPYC 9V45, Linux x86_64, Rust 1.101.0. Tres procesos por caso.
Los archivos ASCII con LF usan 100 inserciones centrales con deshacer inmediato.
Unicode incluye CRLF, acentos combinados, japonés, árabe, emoji y banderas.
Se realizan 20 inserciones centrales consecutivas y 20 dispersas, y después
se deshacen todas y se verifica el contenido. Se excluye el recuento inicial
de grafemas para elegir posiciones. VmHWM mide el pico residente del proceso.

Para 10 MiB Unicode con líneas de 128 bytes, la mediana de apertura bajo demanda
fue 5,636 ms. La primera inserción central tardó 22,479 ms y el p95 fue 4,748 ms.
Con 44,387 ms de preparación por tandas antes de editar, el p95 fue 0,132 ms.
En 80 reemplazos de 256 KiB el límite redujo el pico mediano de 43512 a 9628 KiB
y las operaciones reversibles de 80 a 15. Las mediciones son orientativas.
