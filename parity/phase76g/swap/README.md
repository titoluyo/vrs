# 7.6G · Sustitución y restauración de Qt Core

Se prepararon dos paquetes internos de Windows GNU x64 a partir de
`91fd173`. El segundo incorpora una compilación propia de Qt Core con una
marca en la versión comunicada al proceso. La comprobación usa el mismo
ejecutable de VRS en las tres series. Se ensayó en Debian 13 con Wine 10,
Xvfb y el complemento qwindows con [FreeType](../wine/FUENTES.md).
El proceso comprobó las rutas de las cuatro bibliotecas cargadas en
cada arranque de diagnóstico.

| Paquete | Qt de compilación | Qt comunicado por el proceso | SHA-256 de Core, prefijo |
|---|---|---|---|
| [Control](control.json) | 6.8.2 | 6.8.2 | `353e1d528139` |
| [Modificado](modified.json) | 6.8.2 | 6.8.2-vrs-lab | `15511bd5426a` |
| [Restaurado](restored.json) | 6.8.2 | 6.8.2 | `353e1d528139` |

Cada serie parte de un prefijo de Wine nuevo y una copia en una ruta
Unicode. El editor y las bibliotecas Gui, Widgets y qwindows conservan
sus hashes. La [comparación](comparison.json) exige que se recupere el
hash inicial de Core y desaparezca la marca. El verificador contrasta
cada guardado con los bytes esperados para las 400 líneas CRLF del
[caso de recuperación](../../../scripts/check_recovery.py). Cambia el
primer grafema en Qt, añade un carácter con egui y lo elimina en Qt.

Cada una de las tres series completó tres diagnósticos de instalación,
21 pruebas del puente con rust-analyzer, 14 de Qt y tres recuperaciones
entre Qt y egui. Los 27 cierres de recuperación tuvieron código cero.
Coincidieron las mediciones de geometría en las cuatro escalas. Se
observaron avisos de vigilancia de rutas temporales y de servicios de
Wine. Durante la serie modificada Wine registró también
`sendmsg: Bad file descriptor`. En una [repetición independiente](repeat.json)
con la misma DLL modificada no apareció ese mensaje. Coincidieron los
hashes de las bibliotecas, las pruebas y los archivos recuperados.
El origen del mensaje sigue sin determinarse.

## Reproducción

1. Seguir la [compilación cruzada](../mingw/README.md) y preparar una
   segunda copia del paquete instalado. Conservar el original intacto.
2. En una copia del código fuente de qtbase 6.8.2 cambiar únicamente
   el valor devuelto por `qVersion()` en
   `src/corelib/global/qlibraryinfo.cpp`. Usar
   `return QT_VERSION_STR "-vrs-lab";` y mantener las cabeceras.
   Recompilar Core con el mismo compilador, ABI y opciones. En el ensayo
   se recompiló esa unidad y se volvió a enlazar la DLL con los demás
   objetos del mismo árbol de Ninja. Se usaron las opciones de release
   `-O3 -DNDEBUG`. Copiar solo la nueva `Qt6Core.dll` a `bin` de la
   variante. La marca identifica una modificación local del laboratorio.
3. Repetir la [prueba con rust-analyzer](../wine/LENGUAJE.md) en tres
   destinos nuevos. Usar primero el paquete de control, luego la variante
   y después otra copia de control. Mantener el límite de memoria de
   `ulimit -v 16777216` en la subshell de Wine.
4. Pasar los tres `report.json` al comparador en ese orden. Para repetir
   la verificación sobre los informes guardados, ejecutar desde la raíz.

```sh
p=parity/phase76g/swap
python3 scripts/check_qt_swap.py wine "$p/control.json" "$p/modified.json" "$p/restored.json"
```

## Alcance nativo

El [modo nativo](../../../scripts/check_qt_swap.py) recibe dos paquetes
ya preparados y los ejecuta desde directorios temporales. Verifica que
solo cambió Core entre los cuatro módulos medidos y conserva el hash del
ejecutable. El [diagnóstico](../../../qt/install_check.cpp) abre, edita,
guarda, relee y cierra un archivo de prueba en cada arranque. Rechaza
bibliotecas cargadas desde fuera de la copia. El modo nativo comprueba
la instalación. La recuperación con el otro editor requiere su propia
prueba gráfica.

En Windows usar el mismo compilador MSVC x64 para ambas bibliotecas y
verificar que el diagnóstico identifica Windows 11. En macOS preparar
dos aplicaciones válidas para la misma arquitectura, con la biblioteca
en `Contents/Frameworks/QtCore.framework`, sus enlaces relativos y las
firmas que correspondan. Verificar la app y los módulos antes del ensayo.
Si la firma exige modificar el ejecutable, registrar el impedimento y
revisar el empaquetado. Mantener las protecciones del sistema activas.

```sh
python3 scripts/check_qt_swap.py native target/install target/install-modified
```

Falta ejecutar esta secuencia en Windows 11 y ambos macOS. El ensayo
bajo Wine cubre una DLL concreta y una modificación identificable de
Qt Core. Quedan pendientes la prueba con el instalador final, la revisión
de las licencias, los mecanismos de firma y el acceso a las fuentes
correspondientes. Los paquetes siguen siendo internos.

## Regresión en Linux

Se ejecutó el [diagnóstico reubicado](linux.json) tres veces por perfil
en Debian 13 x64 con Qt 6.8.2. Pasaron offscreen, xcb con Xvfb y Wayland
con Weston anidado. Se excluyeron las rutas de desarrollo del proceso de
prueba. En Linux el campo `modules` queda vacío porque las bibliotecas
provienen del sistema. El [ensayo de recuperación](../runtime/README.md)
identifica las rutas cargadas mediante `/proc`.

Los [dos paquetes internos](packages.json) de la revisión de partida se
generaron dos veces. Cada par de archivos coincidió byte a byte. El
archivo de Qt ocupa 2 802 976 bytes y el de egui 6 981 921 bytes.

Se repitió la [instalación sin SDK](../debian13/README.md) en tres
contenedores nuevos de Debian 13.8 x64. El [informe](debian13.json)
fue idéntico en las tres ejecuciones. Los nueve diagnósticos de
instalación y los 18 cierres de recuperación dieron código cero. Los
archivos guardados en Xvfb y en Weston anidado coincidieron byte a
byte con los de las cuatro ejecuciones de Wine.

Pasaron formato, Clippy, arquitectura, actionlint, 136 pruebas de Rust
con rust-analyzer, una del laboratorio, 101 de Python y 15 de CTest.
Las comprobaciones cruzadas de Rust para macOS Intel y Apple Silicon y
Windows MSVC excluyen el puente. Persiste el aviso de compatibilidad
futura de block 0.1.6 en macOS.
