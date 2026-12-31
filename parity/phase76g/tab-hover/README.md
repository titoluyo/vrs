# P02 y P03 · Cerrar una pestaña inactiva

En VS Code 1.151.1, al apuntar al nombre de A con D activa, aparece
la × de A. En Qt `8f09bd9` había que encontrar primero el botón invisible.
Ahora se ilumina la pestaña y aparece la × al entrar en ella. Si hay
cambios pendientes, el punto persiste sobre el nombre y se transforma
en × sobre el botón. Al salir vuelve el punto.

La [barra](../../../qt/tabs.cpp) consulta la pestaña bajo el puntero al
pintar. Identifica su botón por objeto, aunque cambie el orden. El botón
mantiene el comportamiento de cierre por identidad de vista y su nombre
accesible. Ningún movimiento del puntero ejecuta un comando. En la prueba
de ventana, abrir dos documentos antes de mostrarla podía dejar la barra
con altura cero durante el primer ciclo de eventos. Ahora toma la altura
del contenedor de 32 píxeles lógicos. La prueba comprueba los límites
del botón, su dibujo al entrar y salir y la conservación del foco interno.

## Ensayo con tres pestañas

Se hicieron tres recorridos con perfiles limpios de VS Code y uno con
cada Qt en Xvfb y Sway anidado. Las [trazas](sessions.json) registran
los binarios, los archivos y el título y foco de ventana en cada paso.
La sonda abre A, B y D con doble clic, pasa por el nombre y el botón de
A, modifica A sin guardar y vuelve a D. Después cierra B con un clic
en su ×. Se comprobó el contenido por portapapeles en VS Code y en
las dos versiones de Qt.

| Acción | Pestaña activa | Primera línea |
|---|---|---|
| Cerrar B | D | `d` |
| Ctrl+Re Pág | A con cambios | `xa` |
| Ctrl+Z | A sin cambios pendientes | `a` |

En ambas sesiones las huellas de los archivos siguieron intactas. La
diferencia inicial era visual. El mismo clic ya cerraba B en Qt anterior.

## Comparación visual

Las láminas de [X11](x11.png) y [Wayland](wayland.png) contienen los 16
estados en el orden de los CSV de [X11](x11.csv) y [Wayland](wayland.csv).
De izquierda a derecha se ven el primer control, Qt anterior, Qt actual
y la diferencia RGB absoluta entre el control y Qt actual. La región
mide 264 × 32 desde (352, 35) en una ventana de 1280 × 800 a escala 1.
La sonda distingue el fondo, los trazos de la × y el diámetro del punto
por el máximo de píxeles claros en una fila del indicador de A. La prueba
de las láminas reproduce el fallo anterior al entrar en el nombre.

| Píxeles distintos en la región | X11 anterior → actual | Wayland anterior → actual |
|---|---:|---:|
| Nombre de A | 43,00 → 16,94 % | 43,00 → 16,94 % |
| Botón de A | 42,99 → 21,31 % | 42,98 → 21,29 % |
| Nombre de A con cambios | 43,00 → 17,06 % | 43,00 → 17,06 % |
| Botón de A con cambios | 43,00 → 21,32 % | 42,99 → 21,31 % |
| Mediana de los 16 pasos | 36,84 → 16,93 % | 36,81 → 17,28 % |

En los cuatro pasos individuales de la tabla, la diferencia máxima
entre controles fue inferior al 0,08 %. En transiciones entre pestañas
llegó al 28,33 %. Se incluyen todos los pasos y se evita atribuir a Qt
las fluctuaciones dentro de ese margen. Persisten diferencias de texto,
iconos, bordes y posición de los botones. Se descartó una variante que
ensanchaba las pestañas y cambiaba los trazos en reposo. Aunque bajaba
la diferencia sobre el nombre al 14,02 %, empeoraba la región de pestañas
en 29 de los 46 pasos generales de cada perfil.

## Reproducción

Usar el [entorno de Linux](../../README.md) con el binario anterior en
`QT_ANTERIOR`. Repetir en Bash con `perfil=(--wayland)` para Sway, en una
carpeta distinta. Usar `--container` para Code solo cuando lo exija un
contenedor aislado.

```bash
perfil=()
out=$(mktemp -d)
probar_puntero() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --tab-hover "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_puntero code "$CODE" "$out/ref$n" || break
done
probar_puntero qt "$QT_ANTERIOR" "$out/old"
probar_puntero qt target/qt/vrs-qt "$out/qt"
python3 parity/quick_regions.py --tab-hover "$out/old" "$out/qt" "$out"/ref{1,2,3}
```

En [Omarchy](../../../packaging/arch/README.md#cerrar-una-pestaña-inactiva)
se usa una carpeta temporal. Para el recorrido manual en macOS,
sustituir Ctrl+Re Pág por ⌘+⌥+← y Ctrl+Z por ⌘+Z.

## Comprobaciones de integración

Los 46 pasos de P01 a P06 conservaron el estado esperado frente a tres
controles de cada perfil. Los CSV generales y por región coincidieron
byte a byte con los de `8f09bd9` en Xvfb y en Sway anidado. Esto conserva
también las diferencias anteriores respecto a VS Code. Se repitieron
los recorridos de pestañas con nombres iguales, apertura junto a la
activa y cierre con botón central.

Pasaron formato, Clippy, arquitectura, actionlint, 252 pruebas de Rust
del workspace con rust-analyzer, una de Rust del laboratorio, 355 de
Python y las 16 de CTest en Linux. Se ejecutaron las pruebas de ventana,
entrada, navegación y edición en XCB con accesibilidad, Weston anidado
y Wine con FreeType. La instalación para Windows x64 se compiló e
inspeccionó con MinGW y CXX. Para MSVC y macOS Intel y Apple Silicon
se comprobó Rust sin el puente. Persisten avisos del observador de
rust-analyzer, de compatibilidad futura de `block 0.1.6` y de Wine.

Entrega intermedia verificada en el workspace con `[skip ci]`. Siguen
pendientes la ejecución nativa de esta revisión en los dos Mac y Windows
11 y las validaciones de G en equipos físicos.
