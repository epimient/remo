<div align="center">

```
██████╗ ███████╗███╗   ███╗ ██████╗
██╔══██╗██╔════╝████╗ ████║██╔═══██╗
██████╔╝█████╗  ██╔████╔██║██║   ██║
██╔══██╗██╔══╝  ██║╚██╔╝██║██║   ██║
██║  ██║███████╗██║ ╚═╝ ██║╚██████╔╝
╚═╝  ╚═╝╚══════╝╚═╝     ╚═╝ ╚═════╝
```

**遠隔操作端末 · Terminal de control universal para tu TV**

Versión 1.1.0 · Basado en [CleanYourTV](https://github.com/Gathin23/cleanyourtv) de Gathin23

Mando, monitor tipo htop, diagnóstico, limpieza de bloatware, gestor de apps y fondos de pantalla
para **Android TV, Google TV, Fire TV, TV sticks y TV box**, desde la terminal y por Wi-Fi.

![Versión 1.1.0](https://img.shields.io/badge/versión-1.1.0-ff6a00)
[![Basado en CleanYourTV](https://img.shields.io/badge/basado%20en-CleanYourTV-9d6bff)](https://github.com/Gathin23/cleanyourtv)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-ff6a00)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-9d6bff)
![Sin root](https://img.shields.io/badge/root-no%20necesario-3dff6e)

<img src="docs/capturas/01-control.png" alt="REMO: pestaña de control con el mando, apps y registro" width="860">

</div>

---

## Qué hace

| Pestaña | Para qué sirve |
|---|---|
| **CONTROL** (F2) | Mando completo con el teclado o el ratón, apps de la TV numeradas, comandos en español (`abre netflix`, `reproduce bluey en disney como Ana`, `vol 12`) o estilo terminal (`play disney "bluey" -u Ana`). |
| **MONITOR** (F3) | Como `htop`: RAM, swap y CPU con barras, procesos ordenados por memoria. Cierra apps o les quita el segundo plano. |
| **ALMACÉN** (F4) | Espacio libre, tamaño de cada app (APK, datos, caché). Libera la caché de todas las apps de un golpe. |
| **APPS** (F5) | Todas las apps: abrir, desactivar, desinstalar, bloquear segundo plano, **instalar APKs desde tu PC**. |
| **DIAGNÓSTICO** (F6) | Detecta reinicios forzados (watchdog), RAM baja, procesos matados por memoria, disco lleno, caché y apps pesadas. Propone el arreglo y lo aplica. |
| **LIMPIEZA** (F7) | Integra [CleanYourTV](https://github.com/Gathin23/cleanyourtv): elige la lista de bloatware de **tu modelo** (200+), desactiva telemetría y anuncios, instala un launcher limpio estilo Apple TV y lo deshace todo si quieres. |
| **FONDO** (F8) | Sube tus fotos como fondos rotativos del launcher, fija una o cambia el intervalo. |
| **TVs** (F9) | Busca TVs en tu red, guarda varias y cambia entre ellas. |

Todo lo que borra datos **pide confirmación** (el botón por defecto es *Cancelar*) y las apps críticas
del sistema están protegidas: REMO no te deja sin Home, sin ajustes ni sin servicios de Google.

<table>
  <tr>
    <td><img src="docs/capturas/03-monitor.png" alt="Monitor tipo htop" width="420"></td>
    <td><img src="docs/capturas/06-diagnostico.png" alt="Diagnóstico con hallazgos y arreglos" width="420"></td>
  </tr>
  <tr>
    <td align="center">Monitor de memoria y procesos</td>
    <td align="center">Diagnóstico con arreglo en un paso</td>
  </tr>
  <tr>
    <td><img src="docs/capturas/07-limpieza.png" alt="Limpieza de bloatware" width="420"></td>
    <td><img src="docs/capturas/04-almacen.png" alt="Almacenamiento por app" width="420"></td>
  </tr>
  <tr>
    <td align="center">Limpieza con la lista de tu modelo</td>
    <td align="center">Qué ocupa espacio y cuánta caché sobra</td>
  </tr>
</table>

## ¿Funciona con mi TV?

| Dispositivo | Soporte |
|---|---|
| Android TV / Google TV (Xiaomi Mi Box y Mi TV Stick, Chromecast con Google TV, Nvidia Shield, TCL, Hisense, Sony, Philips…) | Completo |
| TV box Android genéricos (X96, H96, Tanix, MXQ…) | Completo |
| Amazon Fire TV / Fire TV Stick | Todo menos cambiar el launcher (Fire OS no lo permite) |
| Roku, Samsung (Tizen), LG (webOS), Apple TV | No usan Android: no tienen ADB. Ver [¿Y Roku?](docs/COMPATIBILIDAD.md#y-roku) |

Detalle completo en **[docs/COMPATIBILIDAD.md](docs/COMPATIBILIDAD.md)**.

## Instalación rápida

Necesitas **Python 3.9+** en tu computador (Linux, macOS o Windows) y la TV en la **misma red Wi-Fi**.

```bash
git clone https://github.com/epimient/remo.git
cd remo
./install.sh        # crea su entorno y el comando `remo`
remo
```

Con [pipx](https://pipx.pypa.io): `pipx install git+https://github.com/epimient/remo.git`

**Windows:** `py -m pip install git+https://github.com/epimient/remo.git` y luego `py -m remo`
(usa Windows Terminal). Guía paso a paso, incluida la parte de la TV: **[docs/INSTALACION.md](docs/INSTALACION.md)**.

### En la TV (una sola vez)

1. **Ajustes › Preferencias del dispositivo › Información** → pulsa 7 veces **Compilación**.
2. **Opciones para desarrolladores** → activa **Depuración USB** (y **Depuración por red/ADB** si aparece).
3. Abre `remo`: busca tu TV solo. La primera vez, **acepta el aviso** «¿Permitir la depuración?» en la TV.

## Uso

```text
remo                   abre la última TV usada (o busca en tu red la primera vez)
remo 192.168.1.50      abre esa TV
remo --help
```

| Tecla | Acción |
|---|---|
| **F1** | Modo MANDO: flechas, Enter=OK, Retroceso=atrás, `+`/`-` volumen, `m` mute, espacio play/pausa, `1-9` abre apps |
| **F2 … F9** | Pestañas (también con el ratón) |
| **Esc** | Volver / cancelar |
| **Ctrl+C** | Salir |

Cada pestaña muestra sus teclas abajo. Manual completo: **[docs/USO.md](docs/USO.md)**.

## Un caso real

REMO nació diagnosticando un Xiaomi Mi TV Stick (1 GB de RAM) que **se reiniciaba al abrir Netflix
o Disney+**. El log mostró que al arrancar el decodificador de vídeo protegido (DRM) no quedaba
memoria y el *watchdog* reiniciaba el equipo. La pestaña DIAGNÓSTICO detecta exactamente eso.
Historia y arreglo: **[docs/SOLUCION-DE-PROBLEMAS.md](docs/SOLUCION-DE-PROBLEMAS.md)**.

## Seguridad

- REMO usa **ADB**, la depuración oficial de Android: sin root, sin apps instaladas en la TV.
- La clave de tu PC queda en `~/.android/adbkey` (la misma que usa `adb`); la TV la autoriza una vez.
- **Desactivar** es reversible; **desinstalar** y **borrar datos** no: por eso piden confirmación.
- Con la depuración activada, cualquiera en tu red que la TV autorice puede controlarla. Si no usas
  REMO durante un tiempo, apaga **Depuración USB** en la TV.

## Desarrollo

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python tests/test_system.py    # parsers y listas
.venv/bin/python tests/test_ui.py        # pulsa todo contra una TV falsa
.venv/bin/python tools/screenshots.py    # regenera docs/capturas (requiere ImageMagick)
```

Las pruebas no necesitan TV: `tests/fake_tv.py` responde con salidas reales capturadas de un Mi TV Stick.
Contribuciones bienvenidas: abre un *issue* con el modelo de tu TV si algo no funciona.

## Créditos

REMO está basado en **[CleanYourTV](https://github.com/Gathin23/cleanyourtv)**: nació como su interfaz
de terminal y reutiliza su trabajo para todo lo relacionado con limpiar la TV.

- **[CleanYourTV](https://github.com/Gathin23/cleanyourtv)** (MIT) por Gathin23 y su comunidad: las listas
  de bloatware por modelo, los scripts de limpieza con sus protecciones y el launcher. REMO los ejecuta,
  no los copia.
- [Textual](https://textual.textualize.io) para la interfaz y [adb-shell](https://github.com/JeffLIrion/adb_shell)
  para hablar con la TV sin instalar `adb`.

## Licencia

[MIT](LICENSE) © 2026 epimient. Android, Google TV, Fire TV, Roku, Netflix y Disney+ son marcas de sus
respectivos dueños; REMO no está afiliado a ninguno.
