# Compatibilidad

REMO habla **ADB**, el puente de depuración de Android. Funciona con todo lo que corra Android
(versión 7 o superior) y permita activar la depuración.

## Qué funciona en cada plataforma

| Función | Android TV / Google TV | TV box Android | Fire TV |
|---|:---:|:---:|:---:|
| Mando, volumen, encendido | Sí | Sí | Sí |
| Abrir apps / comandos | Sí | Sí | Sí |
| Monitor, almacén, diagnóstico | Sí | Sí | Sí |
| Desactivar / desinstalar / instalar APK | Sí | Sí | Sí (algunas apps de Amazon están protegidas) |
| Limpieza de bloatware (CleanYourTV) | Sí | Sí | Sí |
| Launcher estilo Apple TV y fondos | Sí | Sí | No: Fire OS no cede el Home |

Probado a fondo en un **Xiaomi Mi TV Stick (MiTV-AESP0, Android 9, 1 GB)**. CleanYourTV trae listas
probadas para más de 200 modelos: Xiaomi, Chromecast con Google TV, Fire TV, TCL, Hisense, Philips,
Sony, Nokia, Onn, Realme, Thomson, Toshiba, Xgimi, proyectores y muchos más.

### Límites conocidos

- **Google TV / Android 11+ con solo «Depuración inalámbrica»** (emparejamiento con código): REMO aún no
  sabe emparejar así. Solución: empareja una vez con el `adb` oficial y abre el puerto clásico:
  `adb pair IP:PUERTO` → `adb connect IP:PUERTO` → `adb tcpip 5555`. Después REMO conecta normal.
  En la mayoría de TVs basta con **Depuración USB**, que abre el puerto 5555.
- Algunas funciones dependen del fabricante: el volumen (`media volume`) o el estado de reproducción
  pueden no mostrarse en firmwares muy modificados; el resto sigue funcionando.
- Sin root no se pueden leer la temperatura ni algunos registros del sistema.

## ¿Y Roku?

**Hoy no.** Roku, igual que Samsung (Tizen), LG (webOS) y Apple TV, **no es Android**: no tiene ADB,
así que no hay forma de ver procesos, memoria, almacenamiento, desinstalar o limpiar bloatware.

Lo que **sí sería posible** en Roku es la parte de **mando**: Roku expone una API en tu red local
(*External Control Protocol*, puerto 8060) que permite:

| En Roku por ECP | |
|---|---|
| Pulsar teclas del mando, escribir texto | Sí |
| Listar canales instalados y abrirlos | Sí |
| Ver qué app está abierta e info del equipo | Sí |
| Monitor / almacén / limpieza / instalar apps | No: el sistema no lo permite |

Es una ampliación prevista (un «modo Roku» con las pestañas CONTROL y TVs). Samsung y LG también tienen
APIs de mando por red, con las mismas limitaciones. Si te interesa, abre un *issue*.

Requisito en Roku cuando exista: **Configuración › Sistema › Configuración avanzada del sistema ›
Control por apps móviles › Acceso a la red: Predeterminado**.
