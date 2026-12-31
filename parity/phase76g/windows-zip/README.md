# 7.6G · Paquetes portátiles de Windows x64 y recuperación

Los dos ZIP internos se extraen en carpetas independientes. Para probar
Qt se usa `vrs-qt/bin/vrs-qt.exe` con sus bibliotecas dinámicas. Se conserva
`vrs-desktop/bin/vrs-desktop.exe` para reabrir documentos guardados. El
[empaquetador](../../../scripts/windows_candidate.py) funciona localmente.
No requiere Actions, privilegios de instalación ni publicar una Release.

## Windows 11 x64 con MSVC

En PowerShell, seguir la [compilación nativa](../windows/README.md#ejecución-pendiente-en-windows-11)
hasta verificar el arranque de la instalación en `$destino`. Usar Python
3.12, el mismo checkout limpio y Rust estable MSVC x64. Ajustar
`$licencias` al directorio LICENSES de las fuentes de qtbase usadas por
el SDK. Conservar los textos originales GPL-3.0-only.txt y
LGPL-3.0-only.txt. Detenerse si un comando falla.

```powershell
$licencias = "C:\Qt\6.8.2\Src\qtbase\LICENSES"
$paquetes = "target\zip-msvc"
cargo build --locked --release --target x86_64-pc-windows-msvc -p vrs-desktop
$anterior = "target\x86_64-pc-windows-msvc\release\vrs-desktop.exe"
python -X utf8 scripts/windows_candidate.py build $destino $anterior $licencias $paquetes
Get-FileHash "$paquetes\packages.json" -Algorithm SHA256
```

Conservar la huella del índice por separado. En un equipo Windows 11
x64 sin SDK, usar Python 3.12, el redistribuible de Visual C++ x64 y los
scripts del mismo checkout. Copiar ambos ZIP y el índice en una carpeta.
Comprobar la procedencia y la huella del índice antes de extraer. Una
suma incluida con un archivo no acredita quién lo creó.

```powershell
$indice = "target\zip-msvc\packages.json"
Get-FileHash $indice -Algorithm SHA256
```

Una vez verificada la huella, elegir rutas cortas nuevas y seguir las
instrucciones de la [prueba guiada](../guided/README.md#windows-11-x64).

```powershell
$prueba = "target\VRS edición 東京"
python -X utf8 scripts/windows_candidate.py unpack $indice $prueba
python -X utf8 scripts/smoke_install.py "$prueba\vrs-qt" --expected-arch x86_64
python -X utf8 scripts/native_recovery.py "$prueba\vrs-qt" "$prueba\vrs-desktop\bin\vrs-desktop.exe" target\sesion-win11
python -X utf8 scripts/windows_candidate.py verify $indice $prueba
```

El índice identifica las sumas de los ZIP, manifiestos y ejecutables,
el destino solicitado y la revisión usada para inventariar dependencias.
No certifica el origen de un binario anterior al empaquetado. El chequeo
PE verifica x64. El diagnóstico de Qt confirma la ABI en ejecución.
Se requiere el mismo destino de Cargo al construir el editor de recuperación.

La [prueba entre revisiones](../rollback/README.md#windows-11-y-macos)
extrae los dos juegos de paquetes en carpetas independientes. Comprueba
de nuevo los índices y los directorios al finalizar.

## Ensayo en Linux

En Debian x64 usar la [instalación de MinGW](../mingw/README.md#construir-vrs)
y las [dependencias de Wine](../wine/README.md#repetición). Emplear solo
binarios locales de confianza. Wine tiene acceso al sistema de archivos.
Ajustar `QTBASE` a las fuentes de la compilación dinámica.

```bash
export CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc
export CARGO_TARGET_DIR="$PWD/target/qt-win/cargo"
cargo build --locked --release --target x86_64-pc-windows-gnu -p vrs-desktop
egui="$CARGO_TARGET_DIR/x86_64-pc-windows-gnu/release/vrs-desktop.exe"
for serie in primera segunda
do
  python3 scripts/windows_candidate.py --mingw-cross build target/install-win \
    "$egui" "$QTBASE/LICENSES" "target/$serie" || exit 1
done
diff -qr target/primera target/segunda
(ulimit -v 16777216 && VRS_PRIVATE_XVFB=1 xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -noreset' \
  python3 scripts/check_wine_zip.py target/segunda/packages.json target/ensayo-zip)
```

## Alcance de la evidencia

En el ensayo cruzado se usaron los binarios de `b8dcc87`, Qt 6.8.2 y
Python 3.12.14. Dos empaquetados de los mismos binarios produjeron ZIP e
índices idénticos, incluidos los avisos. La prueba de determinismo de ZIP
no comprende dos reconstrucciones del código ni otras versiones de zlib.

| Producto | Bytes ZIP | Dependencias normales de Rust |
|---|---:|---:|
| Qt | 24 677 971 | 78 |
| Recuperación | 8 240 765 | 207 |

El [índice GNU](packages.json) contiene los SHA-256. Se excluyen los
ejecutables y ZIP del repositorio. Las [pruebas sin SDK](../../../scripts/test_windows_candidate.py)
cubren mezclas de runtimes, alteraciones, rutas incompatibles, avisos
ausentes, colisiones de nombres y el rechazo de un destino ya existente.
Con cabeceras PE de prueba y el grafo real de MSVC se empaquetaron también
los avisos de 78 y 206 dependencias respectivamente. Falta comprobar los
binarios MSVC reales en Windows 11. Quedan pendientes la revisión de
[licencias y fuentes](../../../qt/windows/DISTRIBUCION.md), la firma y las
pruebas de escritorio. Estos archivos son de uso interno.

## Recuperación desde el ZIP

El [ensayo automático](../../../scripts/check_wine_zip.py) utiliza un
perfil temporal de Wine y una pantalla privada. Comprueba ambas sumas
antes de extraer el par de ZIP a una ruta con espacios, acentos y
caracteres japoneses. Vuelve a comprobar los manifiestos y todos los
archivos al terminar. Tras tres arranques de diagnóstico se repitió tres
veces la secuencia Qt → egui → Qt en Wine 10 con FreeType. Los nueve
procesos terminaron con código cero. Los bytes coincidieron después de
cada edición del documento con Unicode y 400 finales de línea CRLF.

El [informe](wine.json) vincula el índice y ambos ejecutables con las
nueve comparaciones. Los tiempos hasta el foco incluyen la preparación
de Wine. En el arranque del perfil hubo mensajes de servicios de Wine,
Bluetooth y componentes de 32 bits. En un ensayo preliminar faltó Xlib
en la ruta de Python del lanzador. Se corrigió esa ruta y se repitió el
ensayo completo desde otro directorio. El resultado no acredita una
sesión nativa de Windows.
