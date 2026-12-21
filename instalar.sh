#!/usr/bin/env bash
# Instalador de la skill de edición de video de Next Step (Mac; también sirve en Linux).
# Un solo comando:
#   curl -fsSL https://raw.githubusercontent.com/carlosdarainfo/skill-next-step-edicion-video/main/instalar.sh | bash
# Revisa qué ya está instalado (Python, Whisper, ffmpeg...) y solo instala lo que falta. Se puede correr las veces que sea.
set -u
REPO="https://github.com/carlosdarainfo/skill-next-step-edicion-video.git"
DEST="$HOME/.claude/skills/next-step-edicion-video"

verde() { printf "\033[32m%s\033[0m\n" "$*"; }
azul() { printf "\033[34m==> %s\033[0m\n" "$*"; }
rojo() { printf "\033[31m%s\033[0m\n" "$*"; }

azul "1/5 Descargando la skill en $DEST"
if ! command -v git >/dev/null 2>&1; then
  rojo "Falta git. En Mac corre:  xcode-select --install   (acepta la ventana) y vuelve a correr este comando."
  exit 1
fi
mkdir -p "$HOME/.claude/skills"
if [ -d "$DEST/.git" ]; then
  git -C "$DEST" pull --ff-only || rojo "No pude actualizar (¿cambios locales?). Sigo con la versión que hay."
else
  git clone --depth 1 "$REPO" "$DEST" || { rojo "No pude descargar el repositorio."; exit 1; }
fi

azul "2/5 Buscando Python"
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -z "$PY" ]; then
  rojo "Falta Python 3.9 o más nuevo. Instálalo con:  brew install python   y vuelve a correr este comando."
  exit 1
fi
verde "Python: $PY ($("$PY" --version 2>&1))"

azul "3/5 Preparando el entorno de la skill (.venv, reutiliza lo que ya tienes instalado)"
vpy() { for p in "$DEST/.venv/bin/python" "$DEST/.venv/Scripts/python.exe"; do [ -x "$p" ] && { echo "$p"; return; }; done; }
if [ -z "$(vpy)" ]; then
  "$PY" -m venv --system-site-packages "$DEST/.venv" || { rojo "No pude crear el entorno de Python."; exit 1; }
fi
VPY="$(vpy)"
[ -n "$VPY" ] || { rojo "No encuentro el Python del entorno en $DEST/.venv"; exit 1; }
"$VPY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true

azul "4/5 Revisando qué falta"
cd "$DEST/edicion"
JSON="$("$VPY" verificar.py --json 2>/dev/null | tail -1)"
FALTA_PIP="$(printf '%s' "$JSON" | "$VPY" -c 'import sys,json; print(" ".join(json.load(sys.stdin)["falta_pip"]))' 2>/dev/null)"
FALTA_BREW="$(printf '%s' "$JSON" | "$VPY" -c 'import sys,json; print(" ".join(json.load(sys.stdin)["falta_brew"]))' 2>/dev/null)"

if [ -n "$FALTA_BREW" ]; then
  if command -v brew >/dev/null 2>&1; then
    azul "Instalando con Homebrew: $FALTA_BREW (puede tardar unos minutos)"
    brew install $FALTA_BREW
  else
    rojo "Falta ffmpeg y no está Homebrew. Instala Homebrew (pide la clave del Mac):"
    echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
    rojo "y luego vuelve a correr este mismo comando."
  fi
fi
if [ -n "$FALTA_PIP" ]; then
  azul "Instalando paquetes de Python: $FALTA_PIP"
  "$VPY" -m pip install $FALTA_PIP
fi
# Recorte de persona: probar Apple Vision; si no funciona, instalar rembg como respaldo
if ! "$VPY" -c 'import segmentar; segmentar.motor()' >/dev/null 2>&1; then
  azul "Instalando el recorte de persona de respaldo (rembg)"
  "$VPY" -m pip install rembg onnxruntime
fi

azul "5/5 Verificación final"
"$VPY" verificar.py || { rojo "Algo quedó pendiente: mira las líneas FALTA de arriba."; exit 1; }

cat <<'EOF'

------------------------------------------------------------------
Listo. Cómo usarla: abre Claude (pestaña Code) en tu carpeta de Next Step y dile, por ejemplo:
  "Edita el video de la carpeta Contenido/Malta precios"
  "Dame 10 ideas de reels sobre vivir en Malta, investiga en Reddit"

Para conectar Perplexity (ideas desde Reddit), corre en la Terminal:
  claude mcp add --scope user --transport http perplexity https://api.perplexity.ai/mcp
y después en Claude escribe /mcp -> perplexity -> Authenticate (inicias sesión en Perplexity).

Para actualizar la skill más adelante, vuelve a correr el mismo comando de instalación.
------------------------------------------------------------------
EOF
