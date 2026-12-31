# 7.6G · Recorrer pestañas por orden visible

En `83e14fa`, con A, B y D abiertas, seleccionar A y después B dejaba B
activa al pulsar Ctrl+Av Pág. En VS Code 1.151.1 se activaba D. Ctrl+Tab
volvía a B por el historial del grupo. La [sonda de P03 y P05](../../tab_keys.py)
comprueba ambas operaciones y el paso entre grupos en una ventana de 1280 × 800.

## Acciones y destino

| Acción en Go → Switch Editor | Linux y Windows | macOS |
|---|---|---|
| Next Editor | Ctrl+Av Pág | ⌘+⌥+→ |
| Previous Editor | Ctrl+Re Pág | ⌘+⌥+← |
| Next Editor in Group | Ctrl+K Ctrl+Av Pág | ⌘+K ⌘+⌥+→ |
| Previous Editor in Group | Ctrl+K Ctrl+Re Pág | ⌘+K ⌘+⌥+← |

Los identificadores son `workbench.action.nextEditor`,
`workbench.action.previousEditor`, `workbench.action.nextEditorInGroup`
y `workbench.action.previousEditorInGroup`. La paleta y Keyboard Shortcuts
consultan el mismo registro. En el editor, Ctrl+K espera la segunda tecla
hasta cuatro segundos. Ctrl+K Ctrl+S sigue abriendo Keyboard Shortcuts.
La grabadora puede buscar cualquiera de las tres secuencias. Las teclas
de página sin modificadores conservan el desplazamiento del cursor.

El [registro de vistas](../../../crates/workspace/src/lib.rs) recorre
el orden de la barra activa. Al llegar al límite, continúa por el grupo
vecino o por el extremo opuesto del mismo grupo según el comando.
Solo activar la vista de destino actualiza su historial. Las pruebas
de Rust distinguen dos selecciones del mismo archivo y conservan la
vista previa. El ensayo de Qt comprueba el desplazamiento al regresar.

## Evidencia

Se hicieron tres recorridos de referencia por perfil en Xvfb y Sway
anidado. Cada paso comprueba el título, el foco de la ventana y la primera
línea copiada tras renovar el portapapeles. Se compararon las huellas de
los archivos antes y después. Las [trazas](sessions.json) conservan las
huellas de binarios, observaciones y capturas. Los títulos incluyen el
nombre de cada producto.

| Pasos desde B en el grupo A B D | Referencia, Qt y egui de recuperación |
|---|---|
| Avanzar, Ctrl+Tab, retroceder dos veces y avanzar | D B A D A |
| Dividir A y abrir E con doble clic | A E en el grupo derecho |
| Avanzar y retroceder dentro del grupo | A E a la derecha |
| Avanzar cinco veces en toda la ventana | A B D a la izquierda, A E a la derecha |
| Retroceder dos veces y Ctrl+Tab | A a la derecha, D B a la izquierda |

Con el Qt anterior, el primer atajo dejó B activa en ambos perfiles.
Las acciones siguientes partieron de estados distintos. En el paso
`to-left`, [la referencia](x11-code.png) y [Qt corregido](x11-qt.png)
muestran D a la izquierda. [Qt anterior](x11-old.png) seguía en E.
Véanse también las capturas de Wayland de [VS Code](wayland-code.png),
[Qt anterior](wayland-old.png) y [Qt corregido](wayland-qt.png).

## Diferencias de imagen

Los CSV de [Xvfb](x11.csv) y [Sway](wayland.csv) miden la franja de
pestañas de 628 × 32 desde (352, 35) frente al primer control del perfil.
En ambos, la mediana de píxeles RGB distintos en los 17 pasos pasó del
32,20 % al 12,42 %. Persisten diferencias de ancho, iconos, botones y
marcas del grupo activo. En `next` el segundo control de Xvfb aún mostraba B
al capturar, antes de leer D en el título y el portapapeles. Se conserva
esa variación del 27,07 % entre controles. La mediana describe este
recorrido, sin acreditar paridad visual ni medir latencia.

La prueba general de 46 pasos se comparó con tres controles por perfil.
Respecto a `83e14fa`, los CSV generales y por regiones cambiaron solo en
`P06/chord`. Al abrir Keyboard Shortcuts la tabla tiene cuatro acciones
más. Los píxeles modificados se limitan al indicador de desplazamiento
en (1142, 405) a (1151, 430), con el extremo final excluido.

## Verificación y límites

Pasaron formato, Clippy, 248 pruebas del workspace contando las de
integración con rust-analyzer, la prueba de Rust del laboratorio, el
verificador de arquitectura, 349 pruebas Python y las 16 pruebas CTest. Ventana, entrada,
navegación y edición pasaron también con XCB y accesibilidad activada,
Wayland en Weston anidado y Wine con FreeType tras compilar con MinGW
y CXX e inspeccionar la instalación. Se observaron avisos de vigilancia de
rust-analyzer, compatibilidad futura de `block 0.1.6` y servicios winebth
y winemenubuilder. Para MSVC y ambos Mac se comprobó Rust sin el puente.

Quedan pendientes la ejecución nativa en Windows 11 y ambos Mac, los
cinco escritorios físicos. Los [atajos alternativos de macOS con corchetes](../tab-mac/README.md)
se incorporaron después de este ensayo. Las secuencias se inician con foco en el editor.
Los atajos globales de avance y retroceso también funcionan en el
contexto del explorador de VRS. Otros focos requieren pruebas específicas.

## Reproducción

Usar el [entorno de Linux](../../README.md) y los binarios release.
Ejecutar en Bash con `perfil=()` para X11 y repetir con
`perfil=(--wayland)` para Sway en un directorio nuevo. Añadir `--container`
a Code solo si es necesario en un contenedor aislado.

```bash
perfil=()
out=$(mktemp -d)
probar_teclas() {
  VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96 -noreset' \
    python3 parity/quick_files.py --tab-keys "${perfil[@]}" "$@"
}
for n in 1 2 3; do
  probar_teclas code "$CODE" "$out/ref$n" || break
done
probar_teclas qt "$QT_ANTERIOR" "$out/old"
probar_teclas qt target/qt/vrs-qt "$out/qt"
probar_teclas vrs target/release/vrs-desktop "$out/rescue"
python3 parity/quick_regions.py --tab-keys "$out/old" "$out/qt" "$out"/ref{1,2,3}
```

Se espera que el control anterior falle en `next` después de escribir
los estados. La [prueba para Omarchy](../../../packaging/arch/README.md#recorrer-pestañas-con-el-teclado)
usa una carpeta temporal.
