# VRS para macOS · Prueba interna

Estos paquetes se destinan a la validación en el laboratorio. No se ha
aprobado la distribución a terceros ni la licencia del código de VRS.
Los archivos con `static_probe` activo contienen sondas de análisis.
No ejecutar sus binarios como si fueran el editor.

Conservar el índice de confianza `packages.json` y verificar su procedencia
por separado. Extraer el par correspondiente a la arquitectura del Mac.
El paquete de Qt incluye `vrs-qt.app` con los frameworks y el complemento
Cocoa. Los directorios de avisos se encuentran fuera de la aplicación
para conservar el contenido del bundle.

VRS usa Qt Core, Gui y Widgets de The Qt Company y sus colaboradores,
con enlace dinámico bajo GNU LGPL versión 3. Los textos LGPLv3 y GPLv3
acompañan al paquete de Qt en `notices`. Se permite sustituir las
bibliotecas compatibles y realizar ingeniería inversa para depurar sus
modificaciones bajo LGPL. Cerrar VRS, trabajar en una copia, conservar los
enlaces de los frameworks y comprobar la firma de los componentes y del
bundle tras sustituirlos. Los hashes del original no se aplican a la copia
modificada. La verificación del manifiesto no constituye una firma.

`notices/dependencies.json` registra las bibliotecas de Rust del grafo
normal y `notices/rust` contiene los avisos disponibles. Consultar las
entradas `review` del manifiesto y del índice. El editor de recuperación
requiere revisar el texto y la atribución de dispatch y las referencias
de objc2 al SDK de Apple. También quedan pendientes las fuentes de Qt y
sus modificaciones, los módulos adicionales, componentes incorporados,
fuentes tipográficas, firma y notarización.

Para recuperar archivos, guardar los cambios y cerrar Qt. Abrir las
rutas guardadas con `vrs-desktop/bin/vrs-desktop`. Los cambios que solo
existen en memoria, el historial y las selecciones no se transfieren.
