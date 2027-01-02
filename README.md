# vrs

El objetivo de vrs es reproducir en Rust la apariencia, el manejo y las
funciones de [Visual Studio Code de escritorio](https://github.com/microsoft/vscode).
Una persona que cambie de editor debería poder seguir usando los mismos gestos,
atajos y secuencias de trabajo, con los mismos resultados en cada plataforma.
La implementación seguirá las prácticas de Rust y mediremos su latencia y memoria.

**Estado actual.** Hay un editor funcional con interfaz propia. Las cinco
primeras fases validaron componentes. La paridad con VS Code sigue pendiente.
Se eligió Qt 6 Widgets con Rust para la siguiente interfaz. El editor actual
sigue usando egui mientras se valida la migración. Ya se puede
[compilar el editor de Qt](qt/README.md), abrir carpetas y recorrer
[pestañas y recientes](parity/phase76d/README.md). Dos grupos pueden editar
y guardar el mismo archivo UTF-8. Qt incluye acceso rápido, paleta de
comandos y [entrada y accesibilidad](qt/README.md#entrada-y-accesibilidad).
También integra [búsqueda, rust-analyzer y recursos de extensiones locales](qt/README.md#servicios).
En [Omarchy y Arch Linux](packaging/arch/README.md) se puede compilar y
crear un paquete local de prueba para pacman sin ejecutar GitHub Actions.
También puedes [probar los atajos sin instalar el paquete](packaging/arch/README.md#probar-los-atajos-sin-instalar).
La [comparación de servicios con egui](parity/phase76f/README.md) documenta
las diferencias y las plataformas pendientes.

- [Plan de paridad y decisiones de arquitectura](PLAN.md)
- [Casos iniciales de comparación](PARIDAD.md)
- [Fase 7 y comparación gráfica](FASE7.md)
- [Fase 7.5 y evaluación de seis bibliotecas gráficas](FASE75.md)
- [Validación de la transición y recuperación por plataforma](parity/phase76g/README.md)
- [Fase 7.6 y plan de integración de Qt 6 Widgets con Rust](FASE76.md)
- [Plan inicial de las fases 1 a 5](PLAN-INICIAL.md)
- [Arquitectura y dependencias permitidas](docs/adr/0001-responsabilidades.md)
- [Reglas de desarrollo en Rust](AGENTS.md)

## Probar el núcleo

Con Rust estable (edición 2024), desde la raíz del workspace:

```sh
cargo test --workspace
archivo=$(mktemp)
printf 'Hola 🌍\r\n' > "$archivo"
printf 'replace 5 6 Rust\nundo\nredo\nsave\nprint\n' | cargo run -q -p vrs -- "$archivo"
```

La CLI acepta un comando por línea. Las posiciones cuentan grafemas desde cero.
El extremo superior queda excluido. Se admiten `insert POS TEXTO`,
`delete INICIO FIN`, `replace INICIO FIN TEXTO`, `undo`, `redo`, `print` y `save`.
Solo `save` escribe en disco. Tras un fallo se puede reintentar o usar `print`
antes de cerrar la entrada.

[Decisiones y mediciones del núcleo](FASE1.md)

## Editor de escritorio

```sh
cargo run --locked -p vrs-desktop -- README.md
```

Omite la ruta para empezar en blanco. Abre archivos con Ctrl+O o arrastrándolos
a la ventana. Guarda con Ctrl+S y usa Ctrl+Mayús+S para elegir otro destino.
Deshaz con Ctrl+Z y rehace con Ctrl+Mayús+Z. En macOS usa ⌘ en lugar de Ctrl.
Ctrl+P busca archivos, Ctrl+Mayús+X abre Extensiones y Ctrl+K seguido de Ctrl+S muestra los atajos. Ctrl+G va a una línea (también con Control en macOS).

**Precaución en egui sobre Linux.** Con texto seleccionado, abre
Extensiones con F1, escribe `extensiones` y pulsa Enter. Al soltar
Mayús antes de X, [Ctrl+Mayús+X puede cortar la selección](parity/phase76g/release-order/README.md).
Si ocurre, deshaz el corte antes de guardar y revisa el portapapeles.

Puedes abrir una carpeta y varios archivos desde la línea de comandos o por arrastre.
Cada documento conserva un historial compartido por sus vistas. En Linux se necesita X11 o Wayland con OpenGL.

[Explorador, pestañas, paleta, atajos y búsqueda](FASE3.md)

[Comparación de bibliotecas y validación de escritorio](FASE2.md)

[Herramientas de lenguaje](FASE4.md)

[Migración de extensiones y compatibilidad](FASE5.md)

### Vistas y grupos

En el explorador, un clic abre una vista previa y un doble clic la fija.
Editar la vista previa también la fija. Ctrl+Tab muestra los archivos del
grupo por uso reciente. Suelta Control para elegir o pulsa Escape para cancelar.
Usa `Ctrl+\` para dividir, Ctrl+1 o Ctrl+2 para cambiar de grupo y Ctrl+W para
cerrar la vista. En macOS usa ⌘ salvo para Control+Tab. Cada vista conserva
su selección y desplazamiento. El texto, el historial y el guardado se comparten.
