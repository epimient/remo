# 🚀 Instalación

Dos partes: **tu computador** (donde corre REMO) y **la TV** (a la que hay que permitirle la depuración).
Las dos deben estar en la **misma red** (Wi-Fi o cable, el mismo router).

## 1. En tu computador

### Linux y macOS

```bash
git clone https://github.com/epimient/remo.git
cd remo
./install.sh
remo
```

`install.sh` crea un entorno propio en `~/.local/share/remo/venv` y el comando `remo` en `~/.local/bin`.
Si al terminar `remo` no se encuentra, añade esa carpeta al PATH:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc   # o ~/.zshrc en macOS
```

**Alternativa con pipx** (si ya lo usas):

```bash
pipx install git+https://github.com/epimient/remo.git
```

**Sin instalar nada** (para probar): `python3 -m venv .venv && .venv/bin/pip install -e . && ./remo.sh`

### Windows

1. Instala [Python 3.9+](https://www.python.org/downloads/) marcando **«Add python.exe to PATH»**.
2. Abre **Windows Terminal** (la consola clásica no muestra bien los colores) y ejecuta:

   ```powershell
   py -m pip install git+https://github.com/epimient/remo.git
   py -m remo
   ```

> La pestaña **LIMPIEZA** ejecuta scripts `bash` de CleanYourTV: en Windows necesita
> [Git Bash](https://git-scm.com/download/win) o WSL. El resto de REMO funciona igual.

### Requisitos

| | |
|---|---|
| Python | 3.9 o superior |
| Terminal | cualquiera con color verdadero: GNOME Terminal, Konsole, kitty, Alacritty, WezTerm, iTerm2, Windows Terminal |
| Tamaño | 120×36 o más se ve mejor (funciona desde ~100×30) |
| `adb` | **no hace falta**: REMO habla ADB por sí mismo |
| Para instalar el launcher (opcional) | JDK 17 y Android SDK 34 (ver [USO.md § Limpieza](USO.md#-f7--limpieza)) |

## 2. En la TV

La depuración ADB viene apagada. Se activa una vez y queda así.

### Android TV / Google TV (Xiaomi, Chromecast, TCL, Hisense, Sony, Philips, TV box…)

1. **Ajustes › Preferencias del dispositivo › Información** (en Google TV: **Ajustes › Sistema › Información**).
2. Baja hasta **Compilación** (o *Compilación del SO Android TV*) y pulsa **OK 7 veces** hasta ver
   «Ahora eres desarrollador».
3. Vuelve atrás: aparece **Opciones para desarrolladores**. Entra y activa **Depuración USB**.
4. Si existe, activa también **Depuración por red** / **ADB por red** / **Depuración ADB por Wi-Fi**.
5. Mira la IP de la TV en **Ajustes › Red › (tu Wi-Fi)**. No suele hacer falta: REMO la busca solo.

### Amazon Fire TV / Fire TV Stick

1. **Configuración › Mi Fire TV › Acerca de** → pulsa **7 veces** sobre el nombre del dispositivo.
2. **Mi Fire TV › Opciones para desarrolladores** → **Depuración ADB: Activado**.
3. La IP está en **Mi Fire TV › Acerca de › Red**.

### TV box genéricos (X96, H96, Tanix, MXQ…)

Igual que Android TV. En algunos el menú está en **Ajustes › Acerca de** y la opción se llama
**«Depuración USB»** aunque funcione por Wi-Fi. Muchos traen ADB por red activado de fábrica.

## 3. Primera conexión

```bash
remo
```

- La primera vez REMO abre la pestaña **TVs** y busca en tu red los equipos con ADB abierto (puerto 5555).
  Selecciona el tuyo y pulsa **Enter**, o escribe su IP abajo.
- En la TV aparece **«¿Permitir la depuración USB?»** con la huella de tu PC: marca
  **«Permitir siempre desde este equipo»** y acepta. Tienes 40 segundos.
- REMO recuerda la TV: la próxima vez abre directamente. `remo 192.168.1.50` abre una concreta.

¿No la encuentra? → [SOLUCION-DE-PROBLEMAS.md](SOLUCION-DE-PROBLEMAS.md#-remo-no-encuentra-mi-tv)

## Desinstalar

```bash
rm -rf ~/.local/share/remo ~/.local/bin/remo ~/.config/tv-remote
```

En la TV, apaga **Depuración USB** en Opciones para desarrolladores.
