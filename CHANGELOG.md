# Cambios

## 1.1.0 — 2026-12-17

- Perfiles y reproducción: `reproduce <título> en disney como <perfil>` (y `play disney "<título>" -u <perfil>`) elige el perfil, busca y reproduce, y confirma que el vídeo suena. Netflix: `como <perfil>`.
- `perfiles <app> A B C` guarda el orden de los perfiles por TV.
- Las secuencias de teclas van en una sola orden ADB (~1,6 s menos por tecla en TV sticks).

## 1.0.0 — 2026-12-17

Primera versión pública.

- 8 pestañas: control, monitor tipo htop, almacén, apps, diagnóstico, limpieza (CleanYourTV), fondos y TVs.
- Conexión a cualquier Android TV / Google TV / Fire TV / TV box por ADB, sin `adb` instalado; búsqueda en la red y varias TVs guardadas.
- Diagnóstico de reinicios por watchdog, RAM baja, procesos matados, disco lleno, caché y apps pesadas, con arreglo en un paso.
- Confirmación en todo lo que borra datos; apps críticas protegidas.
- Pruebas sin TV con una TV falsa basada en salidas reales.
