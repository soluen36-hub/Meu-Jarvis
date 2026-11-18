#!/usr/bin/env bash
# ==========================================================
#  J.A.R.V.I.S. 5.0 - instalador portatil (Linux e macOS)
#  1) cria ou ativa a .venv  2) instala o requirements.txt
#  3) pergunta se quer baixar uma IA local leve (.gguf) para conversar offline
#  4) da as permissoes e cria atalhos com o logo
#  5) abre o Jarvis em segundo plano
#
#  Uso:   ./instalador_linux_mac.sh              (instala tudo)
#         ./instalador_linux_mac.sh --so-atalhos (so recria os atalhos)
#         ./instalador_linux_mac.sh --sem-ia | --ia=1 | --ia=2 | --ia=3   (sem perguntas)
#  Se der "permission denied":  bash instalador_linux_mac.sh
# ==========================================================
set -u
cd "$(dirname "$0")" || exit 1
DIR="$(pwd)"
PY_ALVO="3.14.8"
VENV="$DIR/.venv"
VPY="$VENV/bin/python"
SO="$(uname -s)"
SO_ATALHOS=0
[ "${1:-}" = "--so-atalhos" ] && SO_ATALHOS=1
IA_ARG="${1:-}"

atalho_linux() {
    local apps desk arq
    apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$apps"
    arq="$apps/jarvis.desktop"
    cat > "$arq" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Jarvis
Comment=J.A.R.V.I.S. - assistente virtual
Exec="$VPY" "$DIR/jarvis_gui.py"
Path=$DIR
Icon=$DIR/logo.png
Terminal=false
Categories=Utility;
StartupWMClass=jarvis
DESKTOP
    chmod +x "$arq"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$apps" >/dev/null 2>&1
    echo "Atalho no menu de aplicativos: $arq"
    desk="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    [ -z "$desk" ] && desk="$HOME/Desktop"
    if [ -d "$desk" ]; then
        cp "$arq" "$desk/Jarvis.desktop" && chmod +x "$desk/Jarvis.desktop"
        command -v gio >/dev/null 2>&1 && gio set "$desk/Jarvis.desktop" metadata::trusted true >/dev/null 2>&1
        echo "Atalho na Area de Trabalho: $desk/Jarvis.desktop"
    fi
}

atalho_mac() {
    local app icones n
    app="$HOME/Applications/Jarvis.app"
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
    cat > "$app/Contents/MacOS/Jarvis" <<LANCADOR
#!/bin/bash
cd "$DIR"
exec "$VPY" "$DIR/jarvis_gui.py"
LANCADOR
    chmod +x "$app/Contents/MacOS/Jarvis"
    cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Jarvis</string>
<key>CFBundleDisplayName</key><string>Jarvis</string>
<key>CFBundleExecutable</key><string>Jarvis</string>
<key>CFBundleIdentifier</key><string>com.jarvis.assistente</string>
<key>CFBundleIconFile</key><string>Jarvis</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSMicrophoneUsageDescription</key><string>O Jarvis precisa do microfone para ouvir seus comandos.</string>
</dict></plist>
PLIST
    # icone .icns feito a partir do logo.png
    if command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1 && [ -f "$DIR/logo.png" ]; then
        icones="$(mktemp -d)/Jarvis.iconset"
        mkdir -p "$icones"
        for n in 16 32 128 256 512; do
            sips -z "$n" "$n" "$DIR/logo.png" --out "$icones/icon_${n}x${n}.png" >/dev/null 2>&1
            sips -z $((n * 2)) $((n * 2)) "$DIR/logo.png" --out "$icones/icon_${n}x${n}@2x.png" >/dev/null 2>&1
        done
        iconutil -c icns "$icones" -o "$app/Contents/Resources/Jarvis.icns" >/dev/null 2>&1
    fi
    echo "Aplicativo criado: $app"
    if [ -d "$HOME/Desktop" ]; then
        ln -sfn "$app" "$HOME/Desktop/Jarvis.app" && echo "Atalho na Mesa: $HOME/Desktop/Jarvis.app"
    fi
}

criar_atalhos() {
    if [ "$SO" = "Darwin" ]; then atalho_mac; else atalho_linux; fi
}

# ---- permissoes ----
chmod +x "$0" 2>/dev/null || true

if [ ! -f "$DIR/jarvis_gui.py" ] || [ ! -f "$DIR/requirements.txt" ]; then
    echo "[ERRO] jarvis_gui.py e requirements.txt precisam estar nesta pasta. Extraia o pacote inteiro."
    exit 1
fi

if [ "$SO_ATALHOS" = "1" ]; then
    criar_atalhos
    exit 0
fi

# ---- .venv quebrada? recria ----
if [ -d "$VENV" ] && ! "$VPY" -c "import sys" >/dev/null 2>&1; then
    echo "A pasta .venv esta quebrada. Recriando..."
    rm -rf "$VENV"
fi

# ---- 1) Python + .venv ----
if [ ! -x "$VPY" ]; then
    PYEXE=""
    for cand in python3.14 python3 python; do
        if command -v "$cand" >/dev/null 2>&1 && \
           "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >/dev/null 2>&1; then
            PYEXE="$cand"
            break
        fi
    done
    if [ -z "$PYEXE" ]; then
        echo "Python 3.10+ nao encontrado. Recomendado: $PY_ALVO."
        echo "  Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"
        echo "  Mac:           brew install python@3.14   (ou https://www.python.org/downloads/)"
        exit 1
    fi
    PYVER="$("$PYEXE" -c 'import platform; print(platform.python_version())')"
    if [ "$PYVER" = "$PY_ALVO" ]; then
        echo "Python $PYVER encontrado."
    else
        echo "[AVISO] Encontrei o Python $PYVER (o recomendado e o $PY_ALVO). Vou usar mesmo assim."
    fi
    echo "Criando o ambiente virtual .venv ..."
    if ! "$PYEXE" -m venv "$VENV"; then
        echo "[ERRO] Nao consegui criar o .venv. No Ubuntu/Debian: sudo apt install python3-venv"
        exit 1
    fi
fi

# ---- 2) ativar a .venv e instalar o requirements.txt ----
# shellcheck disable=SC1091
. "$VENV/bin/activate"
echo "Instalando as dependencias (requirements.txt)..."
python -m pip install --upgrade pip
if ! python -m pip install -r "$DIR/requirements.txt"; then
    echo
    echo "[ERRO] Falha ao instalar as dependencias. Verifique a internet."
    echo "Se a mensagem citar PySide6 sem versao compativel, apague a pasta .venv"
    echo "e rode de novo com um Python mais antigo (ex.: 3.13)."
    exit 1
fi

if [ "$SO" = "Linux" ]; then
    command -v espeak-ng >/dev/null 2>&1 || command -v espeak >/dev/null 2>&1 || \
        echo "[DICA] Para a voz do Jarvis: sudo apt install espeak-ng"
    ldconfig -p 2>/dev/null | grep -q libportaudio || \
        echo "[DICA] Para o microfone: sudo apt install libportaudio2"
    ldconfig -p 2>/dev/null | grep -q libxcb-cursor || \
        echo "[DICA] Se a janela nao abrir: sudo apt install libxcb-cursor0"
fi

# ---- 3) IA local (opcional) ----
perguntar_ia() {
    local modelo="" escolha=""
    case "$IA_ARG" in
        --sem-ia) return 0 ;;
        --ia=1) modelo="qwen2.5-3b" ;;
        --ia=2) modelo="qwen2.5-1.5b" ;;
        --ia=3) modelo="gemma-3-4b" ;;
    esac
    if [ -z "$modelo" ]; then
        if ls "$DIR"/models/*.gguf >/dev/null 2>&1; then
            echo "Ja existe um modelo de IA local na pasta models. Pulando esta etapa."
            return 0
        fi
        if [ ! -t 0 ]; then
            echo "Sem terminal interativo: pulando a IA local (baixe depois pela Central Stark)."
            return 0
        fi
        echo
        echo "=========================================================="
        echo " INTELIGENCIA ARTIFICIAL LOCAL (opcional, funciona offline)"
        echo " Com um modelo leve o Jarvis ja sai conversando, ajudando a"
        echo " programar e respondendo sem internet e sem enviar nada a ninguem."
        echo
        echo "  [1] Qwen2.5-3B-Instruct   ~2,1 GB  recomendado (PC comum, ~4 GB de RAM livre)"
        echo "  [2] Qwen2.5-1.5B-Instruct ~1,1 GB  ultra leve (PC fraco)"
        echo "  [3] Gemma-3-4B            ~2,5 GB  conversa muito boa, mais pesado"
        echo "  [N] Nao agora (instala normalmente; baixe depois pela Central Stark)"
        echo "=========================================================="
        read -r -p "Escolha [1/2/3/N]: " escolha
        case "$escolha" in
            1) modelo="qwen2.5-3b" ;;
            2) modelo="qwen2.5-1.5b" ;;
            3) modelo="gemma-3-4b" ;;
            *) echo "Ok, sem IA local por enquanto."; return 0 ;;
        esac
    fi
    python "$DIR/scripts/instalar_ia_local.py" --modelo "$modelo"
    case $? in
        0) ;;
        2) echo "[AVISO] O modelo foi baixado, mas o motor local nao instalou. O Jarvis funciona; use o modo Online ou veja as dicas acima." ;;
        *) echo "[AVISO] Nao consegui baixar o modelo agora. Tente depois pela Central Stark (aba Inteligencia Artificial)." ;;
    esac
}
perguntar_ia

# ---- 4) atalhos ----
criar_atalhos

# ---- 5) abrir o Jarvis em segundo plano ----
nohup "$VPY" "$DIR/jarvis_gui.py" >/dev/null 2>&1 &
disown 2>/dev/null || true
echo "Pronto! Jarvis iniciado. Pode fechar este terminal."
