# Fase 7.5 · Prueba comparativa

Cada ejecutable usa la misma escena en Rust y un único Document. Solo cambia el
adaptador gráfico. Los workspaces independientes mantienen las dependencias de
evaluación fuera del editor. El proceso recibe VRS_FILE con la ruta UTF-8 del
documento. A escala 100 %, dibuja 1280 × 800 con la geometría de P01.
Se indexan ocho bloques al abrir. X inserta x al inicio, Z deshace, B alterna
el explorador y J el panel. Son señales de laboratorio. Las demás etiquetas,
incluido el chat, son estáticas. No se escribe en el archivo.

## Criterios previos a la medición

Cada eje pesa 20 %. Valorar potencial de fidelidad (geometría, texto y
personalización), adecuación a un IDE (foco, IME, accesibilidad, ventanas,
listas virtuales), madurez (API, despliegue y mantenimiento en los destinos),
memoria residente en reposo y velocidad (arranque y respuesta visible al editar).
Reportar diferencias visuales frente a la misma referencia. Separar juicio
técnico de mediciones, indicar backend y conservar muestras. Una prueba
incompleta queda pendiente, nunca recibe cero. Antes de migrar se exige validar
P01 a P06, teclado, IME, lector de pantalla y escalado en Linux X11 y Wayland,
macOS Intel y Apple Silicon y Windows 11.

## Construir Qt

Instalar Rust estable, un compilador de C++17, CMake, Qt 6.5 o posterior con
Widgets, Quick, sus complementos de plataforma y el módulo QML QtQuick. Usar el
mismo ABI en Rust y Qt (MSVC en Windows). Desde la raíz ejecutar

```sh
cmake -S lab75/qt -B target/qt75 -DCMAKE_BUILD_TYPE=Release
cmake --build target/qt75 --config Release
```

Usar el prefijo de la instalación Qt en CMAKE_PREFIX_PATH si hace falta. Reunir
lab-widgets, lab-quick y Scene.qml en el directorio de los demás ejecutables.
En Windows usar windeployqt con el directorio QML y en macOS ejecutar con las
bibliotecas del SDK disponibles. Qt se enlaza dinámicamente. El modelo se
compila como biblioteca estática Rust. En Qt el permiso local para código
inseguro se limita a la interfaz generada por CXX, que requiere exportar
símbolos de ABI C. No hay bloques unsafe escritos a mano. C++ conserva la caja
de Rust y recibe instantáneas propias, sin guardar referencias al documento.

## Medición X11

Instalar Pillow, psutil, python-xlib, Xvfb, xauth, dbus y DejaVu Sans y Mono.
Cerrar otras cargas y ejecutar desde la raíz con un destino de resultados nuevo.

```sh
export LIBGL_ALWAYS_SOFTWARE=true LP_NUM_THREADS=2 QT_QUICK_BACKEND=software GSETTINGS_BACKEND=memory
dbus-run-session -- xvfb-run -a -s '-screen 0 1280x800x24 -dpi 96' \
  python3 lab75/run.py target/lab75/release target/resultados75
```

Para la prueba de Qt añadir `--apps widgets quick --pairs 2 --rounds 1`.
El servidor debe ser privado. Se inyecta teclado con XTEST. Se verifica
pintado de dos fondos, aparición y retirada del explorador y del panel,
cambio de la primera línea junto con la marca de edición y restauración
exacta de los píxeles de esa línea al deshacer. Los plazos de 15 segundos
detectan bloqueos. Un fallo interrumpe la ejecución. El medidor X11 también se
usa como pantalla anfitriona de Weston. En otros sistemas abrir cada binario con VRS_FILE y repetir
B B J J X Z antes de las pruebas nativas de paridad.

## Wayland y cálculo

Para medir clientes Wayland instalar también Weston con kiosco, backend
X11 y Pixman. Eliminar DISPLAY solo en las aplicaciones obliga a usar el
socket Wayland. Weston recibe las teclas de XTEST en una pantalla privada.

```sh
dbus-run-session -- xvfb-run -a -s '-screen 0 1280x800x24 -dpi 96' \
  bash lab75/wayland.sh target/lab75/release target/w75
python3 -m unittest discover -s lab75
python3 lab75/report.py target/resultados75/samples.jsonl
```

El informe exige un calentamiento descartado seguido de seis rondas por
archivo, con diez pares de edición y deshacer registrados en cada ronda.
La posición de cada aplicación rota. La medición de memoria usa RSS del
proceso después de 350 ms y al acabar. El inicio incluye crear el proceso,
cargar el archivo y observar los fondos del título y editor. La latencia
incluye inyección, redibujado y observación mediante sondeo cada 1 ms más
el coste de leer píxeles. Los percentiles p95 se calculan por rango más
próximo superior sobre 60 operaciones. Los tiempos de Wayland incluyen Weston.
El porcentaje visual utiliza A.png de P01 en X11 como ancla única.

Cada valor de memoria y tiempo obtiene `max(1, 5 - log2(valor / mínimo))`
dentro de su archivo y sistema. El mejor recibe cinco y cada duplicación
resta un punto. Promediar ambos tamaños. Dentro de cada tamaño, memoria
pondera por igual ambas lecturas. Velocidad pondera 50 % arranque, 25 %
p95 de inserción y 25 % p95 de deshacer. La mediana de inserción es
descriptiva. Las tres notas técnicas quedan explícitas en report.py.

## Compilación nativa de los seis adaptadores

Desde la raíz, con Rust estable (incluidos rustfmt y Clippy), Python 3.12,
CMake, Qt y las herramientas de escritorio del sistema en el PATH, ejecutar

```sh
python3 lab75/build.py
python3 parity/fixture.py target/entrada75
```

El primer comando aplica formato en modo comprobación, compila en release
con los archivos de bloqueo, ejecuta pruebas y trata los avisos como errores.
Los binarios se reúnen en target/lab75/release. Para seleccionar un subconjunto
se admite por ejemplo `--apps gpui fast`. El segundo comando necesita Pillow y
un directorio de destino nuevo. Definir VRS_FILE con la ruta absoluta a
target/entrada75/project/a.txt y arrancar cada ejecutable por separado.

| Plataforma | Preparación y comprobación |
|---|---|
| Linux X11 y Wayland | pkg-config, compilador C++, cabeceras de X11, XCB, xkbcommon y xkbcommon-x11, Wayland, fontconfig, freetype, GL y Vulkan. Instalar los complementos Qt para ambos sistemas. Verificar cada sesión por separado |
| macOS x64 y arm64 | Xcode y SDK de Qt para macOS. Repetir en hardware Intel y Apple Silicon con el toolchain Rust nativo, Metal y teclado local. Comprobar el tipo del binario con file |
| Windows 11 x64 | Terminal de desarrollo de Visual Studio, SDK de Windows, Rust MSVC y Qt MSVC en PATH. Ejecutar python y los .exe desde PowerShell. Comprobar el teclado, DPI y Narrador en Windows 11 |

Para las capturas instalar DejaVu Sans y DejaVu Sans Mono. egui emplea las
fuentes incluidas por defecto. Repetir a escala 100 % y registrar los cambios
con HiDPI por separado. Las pruebas del modelo y del informe corren en la CI
general. La compilación de los prototipos gráficos se mantiene independiente.

La otra excepción de generación está en slint/src/lib.rs. El generador de
Slint marca su tabla virtual con un permiso local incompatible con forbid.
Esa biblioteca contiene solo la declaración de la vista y usa deny. El
ejecutable, el núcleo de edición y el resto de adaptadores Rust ajenos a
la generación usan forbid. No hay bloques unsafe escritos a mano.
