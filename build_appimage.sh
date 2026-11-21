#!/usr/bin/env bash
# ==========================================================
#  J.A.R.V.I.S. 5.0 - gera o Jarvis-5.0-<arch>.AppImage (Linux) COM a IA local embutida
#  Passos: .venv-build (+ llama-cpp-python OBRIGATORIO) -> PyInstaller (onedir) -> JARVIS.AppDir -> appimagetool.
#  Uso:  ./build_appimage.sh        (precisa de internet: pacotes pip e, na 1a vez, o appimagetool)
#  Requisitos: Python 3.10+ (de preferencia 3.12 ou 3.11: tem mais rodas pre-compiladas), curl.
#  O llama-cpp-python entra SO por roda pre-compilada oficial (sem compilador C++, sem travar).
#  Se nao houver roda para o seu Python/sistema, o script PARA com uma mensagem clara.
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
INDICE_LLAMA="https://abetlen.github.io/llama-cpp-python/whl/cpu"

die() { echo; echo "[ERRO] $*" >&2; exit 1; }

[ -f "$DIR/jarvis_gui.py" ] || die "Rode dentro da pasta do Jarvis."
[ "$(uname -s)" = "Linux" ] || die "O AppImage so pode ser gerado no Linux."

grep -q -- "--verificar-ia" "$DIR/jarvis_gui.py" && grep -q "llama_erro" "$DIR/jarvis/ia/conversa.py" \
    || die "Arquivos ANTIGOS nesta pasta (sem o suporte ao motor local embutido). Extraia o Jarvis-v5.0.zip mais recente por inteiro."

# ---- 1) ambiente de build (prefere 3.12/3.11/3.13, que costumam ter roda do llama-cpp-python) ----
PYEXE=""
for cand in python3.12 python3.11 python3.13 python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >/dev/null 2>&1; then
        PYEXE="$cand"; break
    fi
done
[ -n "$PYEXE" ] || die "Python 3.10+ nao encontrado."
echo "Usando $PYEXE ($("$PYEXE" -c 'import platform; print(platform.python_version())'))"
if [ -x "$VENV/bin/python" ] && ! "$VENV/bin/python" -c "import sys" >/dev/null 2>&1; then
    rm -rf "$VENV"
fi
[ -x "$VENV/bin/python" ] || "$PYEXE" -m venv "$VENV" || die "Nao consegui criar a .venv-build (Ubuntu/Debian: sudo apt install python3-venv)."
# shellcheck disable=SC1091
. "$VENV/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r "$DIR/requirements.txt" pyinstaller || die "Falha ao instalar as dependencias."

# ---- 1b) llama-cpp-python OBRIGATORIO: so roda pre-compilada (nunca compila) ----
echo "Instalando o llama-cpp-python (roda pre-compilada)..."
if ! python -m pip install --only-binary=:all: --upgrade llama-cpp-python --extra-index-url "$INDICE_LLAMA"; then
    die "Nao ha roda pre-compilada do llama-cpp-python para este Python/sistema ($(python -V 2>&1), $ARCH).
       O AppImage NAO sera gerado sem a IA local. O que fazer:
         - apague a pasta .venv-build e rode de novo com o Python 3.12 ou 3.11 (sudo apt install python3.12 python3.12-venv);
         - ou instale as ferramentas de compilacao (build-essential cmake) e rode:
             . .venv-build/bin/activate && python -m pip install llama-cpp-python"
fi
python -c "import llama_cpp; print('llama-cpp-python', llama_cpp.__version__, 'carregou OK')" \
    || die "O llama-cpp-python foi instalado, mas nao carrega neste sistema (faltam bibliotecas nativas?)."

EXTRA=()
for f in reator.webp reator.png fundo.png fundo_animado.gif; do
    [ -f "$DIR/$f" ] && EXTRA+=(--add-data "$f:.")
done

# ---- 2) PyInstaller (embute o llama_cpp com todas as .so) ----
echo "Gerando o executavel (alguns minutos)..."
python -m PyInstaller --noconfirm --clean --onedir --name Jarvis \
    --add-data "logo.png:." --add-data "logo.ico:." \
    --collect-submodules jarvis \
    --collect-submodules pyttsx3 --collect-all speech_recognition --collect-all sounddevice \
    --hidden-import llama_cpp --collect-all llama_cpp \
    --exclude-module tkinter \
    ${EXTRA[@]+"${EXTRA[@]}"} \
    jarvis_gui.py || die "O PyInstaller falhou. Veja as mensagens acima."

# ---- 2b) confere se as bibliotecas nativas realmente entraram no bundle ----
if ! find "$DIR/dist/Jarvis" \( -name 'libllama*' -o -name 'libggml*' \) 2>/dev/null | grep -q .; then
    die "As bibliotecas nativas do llama.cpp (libllama*.so / libggml*.so) NAO foram para dist/Jarvis."
fi
echo "Bibliotecas nativas do llama.cpp encontradas no bundle."
"$DIR/dist/Jarvis/Jarvis" --verificar-ia || die "O executavel gerado nao conseguiu carregar o llama_cpp."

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
export LD_LIBRARY_PATH="$HERE/usr/bin/Jarvis:$HERE/usr/bin/Jarvis/_internal/llama_cpp/lib:${LD_LIBRARY_PATH:-}"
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
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage" \
        || die "Nao consegui baixar o appimagetool."
    chmod +x "$FERRAMENTA"
fi
export ARCH
if ! "$FERRAMENTA" "$APPDIR" "$SAIDA" 2>/dev/null; then
    "$FERRAMENTA" --appimage-extract-and-run "$APPDIR" "$SAIDA" || die "O appimagetool falhou."     # sem FUSE
fi
chmod +x "$SAIDA"
echo
echo "=========================================================="
echo " Pronto: $SAIDA"
echo " IA local (llama-cpp-python) ja vem embutida: nao precisa instalar nada depois."
echo " Falta so um modelo .gguf (Central Stark > Inteligencia Artificial > Baixar Modelo)."
echo " Dados do usuario (config, comandos, models/): ~/.local/share/Jarvis"
echo "=========================================================="
