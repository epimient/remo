#!/usr/bin/env bash
# REMO installer (Linux / macOS): own virtualenv in ~/.local/share/remo/venv and a `remo` command in ~/.local/bin.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
VENV="${REMO_VENV:-$HOME/.local/share/remo/venv}"
BIN="$HOME/.local/bin"

command -v python3 >/dev/null || { echo "Necesitas Python 3.9 o superior (python3)." >&2; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9+ requerido." >&2; exit 1; }

echo "▸ creando entorno en $VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
echo "▸ instalando REMO y dependencias"
"$VENV/bin/pip" install --quiet "$SRC"

mkdir -p "$BIN"
ln -sf "$VENV/bin/remo" "$BIN/remo"
echo "✓ listo: escribe  remo"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "  (añade $BIN a tu PATH, p. ej.: echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc)";; esac
