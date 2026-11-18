#!/usr/bin/env bash
# ==========================================================
#  J.A.R.V.I.S. 5.0 - gera o Jarvis-5.0-x86_64.AppImage (Linux)
#  Passos: PyInstaller (onedir) -> JARVIS.AppDir (AppRun, .desktop, icone) -> appimagetool.
#  Uso:  ./build_appimage.sh        (precisa de internet so na primeira vez: baixa o appimagetool)
#  Requisitos: Python 3.10+, curl. Em PCs sem FUSE o script usa --appimage-extract-and-run.
# ==========================================================
set -eu
cd "$(dirname "$0")"
DIR="$(pwd)"
VERSAO="5.0"
ARCH="$(uname -m)"
APPDIR="$DIR/JARVIS.AppDir"
VENV="$DIR/.venv-build"
FERRAMENTA="$DIR/build/appimagetool-$ARCH.AppImage"
SAIDA="$DIR/Jarvis-$VERSAO-$ARCH.AppImage"

[ -f "$DIR/jarvis_gui.py" ] || { echo "[ERRO] Rode dentro da pasta do Jarvis."; exit 1; }
[ "$(uname -s)" = "Linux" ] || { echo "[ERRO] O AppImage so pode ser gerado no Linux."; exit 1; }

# ---- 1) ambiente de build ----
PYEXE=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"; then
        PYEXE="$cand"; break
    fi
done
[ -n "$PYEXE" ] || { echo "[ERRO] Python 3.10+ nao encontrado."; exit 1; }
[ -x "$VENV/bin/python" ] || "$PYEXE" -m venv "$VENV"
# shellcheck disable=SC1091
. "$VENV/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r "$DIR/requirements.txt" pyinstaller

EXTRA=()
if python -c "import llama_cpp" >/dev/null 2>&1; then
    EXTRA+=(--collect-all llama_cpp)
    echo "llama-cpp-python encontrado: a IA local sera embutida."
else
    echo "[AVISO] Sem llama-cpp-python: o AppImage sai SEM IA local (o modo Online funciona)."
    echo "        Para incluir: python -m pip install --only-binary=:all: -r requirements-local.txt"
fi
for f in reator.webp reator.png fundo.png fundo_animado.gif; do
    [ -f "$DIR/$f" ] && EXTRA+=(--add-data "$f:.")
done

# ---- 2) PyInstaller ----
echo "Gerando o executavel (alguns minutos)..."
python -m PyInstaller --noconfirm --clean --onedir --name Jarvis \
    --add-data "logo.png:." --add-data "logo.ico:." \
    --collect-submodules jarvis \
    --collect-submodules pyttsx3 --collect-all speech_recognition --collect-all sounddevice \
    --exclude-module tkinter \
    "${EXTRA[@]}" \
    jarvis_gui.py

# ---- 3) JARVIS.AppDir ----
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
cp -r "$DIR/dist/Jarvis" "$APPDIR/usr/bin/Jarvis"
cp "$DIR/logo.png" "$APPDIR/jarvis.png"
cp "$DIR/logo.png" "$APPDIR/.DirIcon"

cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
# ponto de entrada do AppImage: roda o Jarvis empacotado, repassando os argumentos (--oculto, --falar ...)
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/bin/Jarvis:${LD_LIBRARY_PATH:-}"
exec "$HERE/usr/bin/Jarvis/Jarvis" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/jarvis.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Jarvis
Comment=J.A.R.V.I.S. - assistente virtual
Exec=AppRun
Icon=jarvis
Terminal=false
Categories=Utility;
StartupWMClass=jarvis
DESKTOP

# ---- 4) appimagetool ----
mkdir -p "$DIR/build"
if [ ! -x "$FERRAMENTA" ]; then
    echo "Baixando o appimagetool..."
    curl -L --fail -o "$FERRAMENTA" \
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage"
    chmod +x "$FERRAMENTA"
fi
export ARCH
if ! "$FERRAMENTA" "$APPDIR" "$SAIDA" 2>/dev/null; then
    "$FERRAMENTA" --appimage-extract-and-run "$APPDIR" "$SAIDA"      # sem FUSE
fi
chmod +x "$SAIDA"
echo
echo "=========================================================="
echo " Pronto: $SAIDA"
echo " Dados do usuario (config, comandos, models/): ~/.local/share/Jarvis"
echo "=========================================================="
