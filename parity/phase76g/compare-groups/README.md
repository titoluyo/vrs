# Piloto de escritura tras los cambios de grupos

La [matriz posterior](MATRIZ.md) incluye los seis archivos y ambos temas en Xvfb y Sway anidado.

La [repetición con contadores del hilo principal](pauses/README.md)
registra 240 teclas más con el mismo ejecutable de Qt.

[Resultados por arranque](TABLA.md) con los ejecutables Release disponibles
al verificar `b1e03a2`. Las huellas de los tres binarios, la referencia
1.151.1 de Code y las sondas coinciden entre [Xvfb](xcb/metadata.json) y
[Sway](wayland/metadata.json). Los ejecutables locales no identifican los
paquetes de recuperación anteriores. Se usó Qt 6.8.2 en Linux x64 con
renderizado por software y cuatro CPU de cuota.

Se tomó una sola ronda de la [prueba externa](../RENDIMIENTO.md#diseño-previo-a-la-comparación)
con Aurora, 10 MiB de texto Unicode y filas de 64 KiB. En cada escritorio
se ejecutaron egui, VS Code y Qt en ese orden, con perfil nuevo y después
reutilizado. Se midieron en ms la primera edición, veinte pulsaciones y
el primer cambio visible al avanzar una página. El p95 es el segundo
tiempo más alto. La columna de posición numera las pulsaciones desde 1.
El pico de RSS suma procesos del árbol y puede contar páginas compartidas
varias veces. El 100 % de CPU corresponde a un núcleo durante la ventana
de observación. Un cero indica que la sonda no detectó consumo en ese
intervalo.

- La mediana de tecla de Qt fue 10,20–10,88 ms en Xvfb y 27,96–36,82 ms
  en Sway. El pico de RSS fue 51,81–63,00 MiB frente a 555,80–573,84
  de egui y 2019,75–2152,10 de Code. Con perfil reutilizado en Xvfb,
  egui alcanzó la primera edición en 427,22 ms y Qt en 457,29 ms.
- El máximo de Qt en Xvfb fue 232,99 y 340,36 ms en las teclas 10 y 9.
  En Sway fue 84,36 y 175,73 ms en las teclas 18 y 12. Conservar estos
  máximos al investigar las pausas durante el arranque. Esta sonda no
  identifica qué tarea ocupó el hilo ni el estado del índice.
- X11 registró un aviso BadWindow al buscar la ventana de Code. En Sway
  el primer intento de Code con perfil reutilizado agotó los 30 s del
  guardado exacto. Se descartó la pareja incompleta y se retomó el
  mismo directorio. Los doce arranques aceptados verificaron el tema y
  el contenido guardado byte a byte. El reintento no explica el fallo.

El orden fijo y una observación por perfil impiden extrapolar a la matriz
de G. Faltan las rondas alternadas, otros tamaños, el tema base y los
escritorios reales. El informe de la matriz sigue rechazando pilotos.

## Reproducción

Con los [prerrequisitos de la serie](../RENDIMIENTO.md#reproducción)
y Sway 1.10.1 para Wayland, ejecutar desde la raíz en una cuenta aislada.
Aquí se usó además `--container` dentro del contenedor desechable con
solo datos sintéticos. Omitir esa opción en un escritorio normal.

```sh
python3 parity/transition.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/piloto-xcb --pilot 65536 10240
python3 parity/transition.py target/release/vrs-desktop "$CODE" target/qt/vrs-qt target/piloto-sway --pilot 65536 10240 --wayland
```

Para recalcular las tablas guardadas sin iniciar editores

```sh
python3 parity/transition_pilot.py parity/phase76g/compare-groups/xcb
python3 parity/transition_pilot.py parity/phase76g/compare-groups/wayland
```
