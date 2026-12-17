# 🛠️ Solución de problemas

## 🔍 REMO no encuentra mi TV

1. **¿Misma red?** El computador y la TV deben estar en el mismo router (no en la red de invitados).
2. **¿Depuración activada?** Ver [INSTALACION.md § En la TV](INSTALACION.md#2-en-la-tv). Tras reiniciar,
   algunas TVs la apagan: revisa que siga activa.
3. **Escribe la IP a mano** en la pestaña TVs (F9). La ves en Ajustes › Red de la TV.
4. El escaneo revisa solo tu red `/24` (p. ej. `192.168.1.x`). Si la TV está en otra subred, usa la IP.
5. Algunas TVs usan otro puerto: escribe `IP:PUERTO`.

## ⛔ «no contesta» / «SIN SEÑAL»

- La TV está apagada del todo o en reposo profundo: enciéndela con el mando.
- Nunca aceptaste el aviso de depuración, o lo rechazaste: desconecta y conecta de nuevo (F9 → Enter) y
  mira la pantalla de la TV. Si marcaste «rechazar», en Opciones para desarrolladores usa
  **Revocar autorizaciones de depuración USB** y vuelve a intentarlo.
- Un antivirus o firewall del PC bloquea conexiones salientes al puerto 5555.

## 🔄 Mi TV se reinicia sola al abrir Netflix / Disney+ / Prime Video

**Caso real con el que nació REMO** (Xiaomi Mi TV Stick, 1 GB de RAM):

1. **Síntoma**: al abrir Netflix o Disney+ la pantalla se congela unos segundos y la TV se reinicia.
2. **Evidencia** (pestaña DIAGNÓSTICO): `reboot_mode=watchdog_reboot`. No fue un apagado normal:
   el sistema se colgó y su perro guardián lo reinició.
3. **Causa** en el registro del sistema: con varias apps corriendo de fondo (Spotify, Pluto TV,
   Stremio, Play Store actualizando…) quedaban < 100 MB libres. Al arrancar el **decodificador de vídeo
   protegido (DRM)**, que necesita un bloque de memoria reservado, no había de dónde sacarlo y el equipo
   se congeló 1,5 s después.
4. **Arreglo** (todo reversible):
   - Pestaña **MONITOR** o **APPS** → `b` sobre las apps que se relanzan solas (Spotify, Stremio…):
     siguen funcionando cuando las abres, pero ya no ocupan RAM de fondo.
   - Pestaña **LIMPIEZA** → `k`: una actualización de Play Store había **reactivado Pluto TV**. `x` lo
     vuelve a desactivar.
   - Pestaña **DIAGNÓSTICO** → caché recuperable → `f`.
5. **Resultado**: Netflix y Disney+ reproducen sin reiniciarse, con ~180–320 MB libres.

> El almacenamiento casi lleno **no** causa este reinicio (el swap de estas TVs es RAM comprimida, no
> disco), pero sí vuelve lento el sistema: libéralo igualmente.

## 🐢 La TV va lenta

Pestaña **DIAGNÓSTICO** (F6) primero. Lo más habitual:

- Poca RAM → quita el segundo plano a lo que no uses (`b`), y desactiva bloatware (LIMPIEZA).
- Disco > 85 % → libera caché (ALMACÉN, `t`) y borra datos de apps desactivadas que no usas (`c`).
- Muchos procesos matados por memoria → lo mismo que poca RAM.

## 🏠 Después de limpiar, el botón Inicio no responde

Algunos mandos (Xiaomi, por ejemplo) mandan *Todas las apps* en lugar de *Inicio*. El launcher de
CleanYourTV trae un servicio de accesibilidad para eso; si se desactivó:
**Ajustes › Accesibilidad › Botón Inicio › Activar** (en inglés: *Home button*). O deshaz la limpieza (LIMPIEZA → `u`).

## 🧹 La limpieza falla o se salta paquetes

- La consola de la pestaña muestra la salida completa del script: lee la última línea.
- «Skipping …setupwraith»: es intencionado. Ese paquete es dueño de tu red Wi-Fi guardada y
  desactivarlo te dejaría sin conexión. Olvida la red en la TV, vuelve a conectarte y repite.
- «Cannot disable a protected package»: el fabricante lo protege (frecuente en Fire TV). Normal.

## 🧱 Instalar el launcher falla al compilar

Necesita **JDK 17** (no 21) y **Android SDK 34**. Define las rutas y repite:

```bash
export JAVA_HOME=/ruta/a/jdk-17
export ANDROID_HOME=~/Android/Sdk
```

Si la TV es anterior a Android 7 el script avisa antes de compilar: ese launcher no es compatible.

## 🎨 Se ve mal / caracteres raros

- Usa un terminal con color verdadero (ver [INSTALACION.md](INSTALACION.md#requisitos)).
- Si los kanji del encabezado salen como cuadros, instala una fuente con soporte japonés
  (p. ej. *Noto Sans CJK*). No afecta al funcionamiento.
- Ventana muy pequeña: agrándala a 120×36 o más.

## 🐞 Informar un error

Abre un *issue* con: modelo de la TV (lo muestra la pestaña TVs), versión de Android, qué pulsaste y la
última línea del registro (pestaña CONTROL).
