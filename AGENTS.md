# Reglas de desarrollo en Rust

- Propagar errores con `?` y tipos explícitos. Preferir `thiserror` en bibliotecas
  y `anyhow` en ejecutables. Evitar `.unwrap()` y `.expect()` en producción y
  bibliotecas salvo que una invariante demostrable garantice el resultado.
- Empezar con `#![forbid(unsafe_code)]` en las crates propias. Nunca usar
  `unsafe` para eludir el comprobador de préstamos, falsear tiempos de vida o
  crear referencias mutables solapadas. Si resulta imprescindible, aislarlo
  en una crate mínima con API segura, pruebas y comentarios `// SAFETY:` que
  justifiquen cada precondición.
- Para memoria sin inicializar usar `MaybeUninit<T>`. No asumir que un patrón
  de ceros es válido para cualquier tipo ni leer datos antes de inicializarlos.
- Tratar cada `Result` explícitamente. Evitar `let _ = ...` para descartar errores
  o guardas RAII. Usar un nombre como `_guard` y delimitar su alcance.
- Revisar la propiedad y la duración de los préstamos antes de recurrir a
  `.clone()`, `Arc<Mutex<T>>` o `RefCell`. Justificar las copias y la sincronización.
- Recorrer texto con `.chars()`, `.char_indices()` o `.split()`. Evitar cortes
  directos por índices de bytes y conversiones innecesarias a `Vec<char>`.
  Para mover el cursor, respetar los límites de grafemas.
- Evitar estructuras autorreferenciales. Preferir índices, identificadores o
  estructuras separadas. Reservar `Pin` para invariantes que lo exijan.
- Resolver los avisos de Clippy. Documentar cualquier excepción local y evitar
  supresiones generales con `#[allow(...)]`.

Ejecutar desde la raíz del workspace de Cargo antes de integrar
cambios en Rust.

```sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

## Arquitectura y mantenibilidad

Aplicar la [ADR 0001](docs/adr/0001-responsabilidades.md) y el
[plan de extracción](FASE76.md#fase-76a) en cada entrega.

- **Responsabilidad única (SRP) y cohesión.** Identificar qué decisión protege cada
  componente y qué cambio lo obligaría a modificarse. Separar reglas de
  edición, coordinación, servicios y presentación. Reservar `main.rs` para
  arranque y composición. Evitar ampliar un objeto central con estado ajeno.
- **Encapsulación y bajo acoplamiento.** Mantener privados los campos por
  defecto. Preferir operaciones específicas y la menor visibilidad necesaria
  (`pub(crate)` cuando baste). Usar identificadores estables entre módulos.
  Evitar ciclos y dependencias implícitas en estados globales.
- **Inversión de dependencias.** Los casos de uso definen los contratos
  que necesitan. Aislar Qt, egui y las API del sistema en sus adaptadores.
  Mantener fuera del modelo los tipos de ventana, repintado y portapapeles.
  Probar sus reglas sin interfaz gráfica ni SDK de Qt.
- **DRY, KISS y YAGNI.** Mantener una sola implementación de cada regla de
  negocio. Preferir módulos, datos explícitos, préstamos y despacho estático.
  Justificar nuevos traits, crates, capas y dependencias por una necesidad
  concreta. Evitar copias completas de documentos y medir las rutas críticas.
- **Cambios de arquitectura.** Registrar las decisiones significativas en
  `docs/adr/` con contexto, alternativas, decisión, consecuencias y pruebas.
  Al cambiar límites de crates, actualizar la matriz de dependencias,
  el verificador y sus pruebas. Revisar también los límites entre módulos.
- **Portabilidad.** Mantener Linux X11 y Wayland, macOS Intel y Apple Silicon
  y Windows 11. Distinguir comprobación cruzada, ejecución nativa y sesión
  gráfica. Registrar la evidencia disponible y las pruebas pendientes.

## Comprobaciones adicionales

Desde la raíz, usar Python 3.12 (en Windows puede llamarse `python`).

```sh
python3 scripts/check_architecture.py
python3 -m unittest discover -s scripts
python3 -m unittest discover -s parity
python3 -m unittest discover -s lab75
```

Antes de cerrar una etapa, comprobar también las características opcionales
y la integración de lenguaje con rust-analyzer y rust-src instalados.

```sh
cargo clippy --locked --workspace --all-features --all-targets -- -D warnings
cargo test --locked --workspace -- --include-ignored
```

Para cambios del puente o del adaptador Qt ejecutar también las
[pruebas de compilación nativa y CTest](qt/README.md#construcción-nativa).
Conservar el modelo comprobable sin Qt. Aplicar el contrato de propiedad
de la [ADR 0001](docs/adr/0001-responsabilidades.md#aplicación-en-76b).

Publicar por etapa según [PLAN.md](PLAN.md#5-entrega-y-control-de-calidad).

## Privacidad al publicar

Antes del primer commit de una sesión, comprobar que tanto el autor como
el confirmador usan la dirección `noreply` de su cuenta de GitHub. En una
copia nueva, la configuración global puede volver a exponer un correo
personal. Para las entregas de Codex en nombre del propietario de
`titoluyo/vrs`, la dirección verificada es
`1097731+titoluyo@users.noreply.github.com`. Limitar el ajuste a esta copia
con `git config --local user.email`. Cada colaborador usa su propia identidad.

Comprobar los campos con `git var GIT_AUTHOR_IDENT` y
`git var GIT_COMMITTER_IDENT` sin publicar las salidas si contienen datos
personales. Antes del push revisar ambos correos en los commits salientes.
