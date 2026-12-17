# Manual de uso

REMO tiene 8 pestañas. Cambias con **F2–F9** o haciendo clic en ellas; cada una muestra sus teclas en la
barra inferior. **Esc** vuelve o cancela, **Ctrl+C** sale.

> Si tu terminal se queda con alguna tecla F (p. ej. F1 abre la ayuda del terminal), usa el ratón
> para las pestañas o desactiva ese atajo en las preferencias del terminal.

---

## F2 · Control

<img src="capturas/01-control.png" alt="Pestaña de control" width="760">

- **Panel de estado**: si la TV está encendida, qué app está en pantalla, cuál suena, volumen y **RAM libre**
  (roja bajo 120 MB: zona de cuelgues en equipos de 1 GB).
- **Mando**: haz clic en las teclas; la rueda del ratón sobre el mando sube y baja el volumen.
- **Apps**: las de *tu* TV, numeradas. Enter abre la seleccionada.
- **Línea de comandos** (en español, sin tildes también vale):

| Escribe | Hace |
|---|---|
| `abre netflix` · `abre youtube` · `abre ajustes` | abre la app |
| `abre stranger things` | busca el título y lo abre en Netflix |
| `reproduce bohemian rhapsody en spotify` | busca y reproduce |
| `reproduce gatos en youtube` | reproduce el primer resultado |
| `vol 12` · `vol +` · `vol -` · `mute` | volumen |
| `home` · `atras` · `power` · `encender` | navegación y encendido |
| `instala stremio` | abre la ficha en Play Store |
| `reproduce bluey en disney como Ana` | elige el perfil **Ana**, busca *Bluey* y lo reproduce |
| `abre stranger things en netflix como Luis` | lo abre en el perfil **Luis** |

**Estilo terminal**, si lo prefieres (mismo resultado):

```text
play disney "bluey" -u Ana        open netflix "stranger things" --perfil Luis        play spotify
```

### Perfiles (Disney+ y Netflix)

Disney+ no deja leer su pantalla de perfiles, así que REMO los elige por **posición**. Díselo una vez
por TV, en el orden en que aparecen de izquierda a derecha:

```text
perfiles disney Ana Luis Sofía
perfiles netflix Ana Niños
```

Se guardan en `~/.config/tv-remote/profiles.json`. Si añades o reordenas perfiles en la app, repítelo.
Sin `como …`, REMO entra en el último perfil usado. Vale con las primeras letras (`como so`) si no hay dudas.
En un TV stick de 1 GB el proceso completo tarda ~1 min y REMO confirma cuando el vídeo ya suena.

### Modo MANDO (F1)

<img src="capturas/02-modo-mando.png" alt="Modo mando" width="760">

La insignia pasa a verde (**MANDO**) y el teclado se convierte en el mando:

| Tecla | Mando |
|---|---|
| cruceta |
| Enter | OK |
| Retroceso | Atrás |
| `+` `-` | volumen |
| `m` | silencio |
| espacio | play / pausa |
| `p` | encender / apagar |
| `1`–`9` | abre la app con ese número |
| Esc o F1 | vuelve a la línea de comandos |

## F3 · Monitor

<img src="capturas/03-monitor.png" alt="Monitor" width="760">

Como `htop`, refresco cada 3 s: barras de **RAM, swap y CPU** y los procesos ordenados por memoria
(naranja > 60 MB, rojo > 120 MB).

| Tecla | |
|---|---|
| `k` | cierra la app seleccionada (forzar detención; no borra nada) |
| `b` | le quita el **segundo plano** y la cierra: sigue funcionando cuando la abres tú |
| `r` | refrescar ya |

Los procesos del sistema (no `u0_a…`) no se pueden cerrar desde aquí.

## F4 · Almacén

<img src="capturas/04-almacen.png" alt="Almacenamiento" width="760">

Uso de cada partición y tamaño de cada app: **APK**, **datos** y **caché**.

| Tecla | |
|---|---|
| `t` | libera la **caché de todas las apps** (no cierra sesiones ni borra ajustes) |
| `c` | **borra todos los datos** de la app seleccionada (sesión, perfiles, descargas). No se deshace |

> Una app **desactivada** sigue ocupando espacio con sus datos. Si no la vas a usar, `c` libera ese espacio.

## F5 · Apps

<img src="capturas/05-apps.png" alt="Apps" width="760">

Todas las apps: primero las tuyas, luego las del sistema con icono en la TV (▶), luego el resto.

| Tecla | |
|---|---|
| `/` | filtrar por nombre |
| `o` / Enter | abrir |
| `d` | desactivar / reactivar (reversible) |
| `u` | desinstalar (solo apps tuyas; las del sistema se desactivan) |
| `b` | bloquear / permitir segundo plano |
| `i` | **instalar un APK** de tu computador (o actualizarlo) |

Protegidas (no se pueden desactivar ni desinstalar): el Home actual, Ajustes, SystemUI, servicios de
Google Play, instalador de paquetes, Bluetooth y almacenamiento.

## F6 · Diagnóstico

<img src="capturas/06-diagnostico.png" alt="Diagnóstico" width="760">

Revisa en unos segundos:

| Detecta | Gravedad | Por qué importa |
|---|---|---|
| Reinicio forzado (`watchdog`, `kernel_panic`) | crítico | la TV se colgó y se reinició sola |
| Encendida hace pocos minutos | aviso | un reinicio reciente que quizá no hiciste tú |
| RAM libre baja | crítico o aviso | bajo ~120 MB el vídeo con DRM puede colgar la TV |
| Swap muy usada | aviso | todo va lento |
| Procesos matados por falta de memoria | aviso | la RAM no alcanza para lo que corre |
| Almacenamiento > 85 % | crítico o aviso | las apps no actualizan y el sistema se ralentiza |
| Caché recuperable > 100 MB | aviso | espacio gratis |
| App tuya > 80 MB en segundo plano | aviso | candidata a quitarle el segundo plano |

Los hallazgos con arreglo automático muestran la tecla `f`: la pulsas, ves el arreglo, pide confirmación y lo aplica.
`r` repite el diagnóstico.

## F7 · Limpieza

<img src="capturas/07-limpieza.png" alt="Limpieza" width="760">

Integra **[CleanYourTV](https://github.com/Gathin23/cleanyourtv)**: más de 200 listas de bloatware, una
por modelo de TV, probadas por su comunidad, y un launcher limpio de ~445 KB estilo Apple TV.

**La primera vez** pulsa `g`: descarga CleanYourTV con `git` en `~/.local/share/remo/cleanyourtv`.
Si ya lo tienes clonado, REMO lo usa desde `~/cleanyourtv` o desde la carpeta en `$REMO_CLEANYOURTV`.

REMO elige sola la lista de **tu modelo** y muestra cada paquete con su estado en la TV.

| Tecla | |
|---|---|
| `l` | elegir otra lista (si tu modelo exacto no está, prueba una de la misma marca o chip) |
| `a` | **limpiar**: desactiva la lista. Nada se desinstala; antes guarda un registro para deshacer |
| `i` | **instalar el launcher** estilo Apple TV (compila, instala, lo pone como Home) |
| `k` | **comprobar** si una actualización reactivó algo (solo lee) |
| `x` | volver a limpiar lo que regresó |
| `u` | **deshacer** todo: reactiva la lista y devuelve el Home de fábrica |

REMO no reimplementa nada: ejecuta los scripts de CleanYourTV (`tools/disable.sh`, `restore.sh`,
`check.py`, `launcher/build-and-install.sh`) y su salida aparece en la consola de la pestaña. Así
conservas sus protecciones: **nunca deja la TV sin Home** y **no desactiva el servicio dueño de tu red
Wi-Fi** (lo que te dejaría sin conexión).

**Para instalar el launcher** (`i`) hace falta **JDK 17** y el **Android SDK 34**
(`platforms;android-34` y `build-tools;34.0.0`). REMO los busca en `$JAVA_HOME`, `$ANDROID_HOME` y
`~/Android/Sdk`. En Fire TV no se puede cambiar el launcher.

## F8 · Fondo

<img src="capturas/08-fondos.png" alt="Fondos" width="760">

Solo con el launcher de CleanYourTV (los launchers de Google, Amazon o fabricantes no aceptan fondos por ADB).

| Tecla | |
|---|---|
| `a` | subir una imagen o **una carpeta entera** (se suben sin recomprimir) |
| `f` | fijar la imagen seleccionada como fondo |
| `o` | cambiar cada cuántos minutos rota (0 = fijo) |
| `x` | borrar la imagen de la TV (el original de tu PC no se toca) |

## F9 · TVs

<img src="capturas/09-tvs.png" alt="TVs" width="760">

| Tecla | |
|---|---|
| `s` | buscar TVs con ADB en tu red (~2 s) |
| Enter | conectar la seleccionada |
| (escribir IP) | conectar una nueva: `192.168.1.50` o `192.168.1.50:5555` |
| `x` | olvidar una TV guardada |

La lista se guarda en `~/.config/tv-remote/devices.json`.

## Confirmaciones

<img src="capturas/10-confirmacion.png" alt="Diálogo de confirmación" width="760">

Lo que borra datos abre un diálogo rojo; lo reversible, uno naranja. **Cancelar** está seleccionado por
defecto: `y` confirma, `Esc` o `n` cancela.
