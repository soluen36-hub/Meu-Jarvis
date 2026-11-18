"""Cria os atalhos do Jarvis (Area de Trabalho e Menu Iniciar) no Windows.

Chamado pelo instalador_windows.bat com o Python da .venv. Pode ser rodado de novo
a qualquer momento (recria os atalhos e atualiza o icone se o logo.png mudou).
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PNG = os.path.join(RAIZ, "logo.png")
ICO = os.path.join(RAIZ, "logo.ico")
SCRIPT = os.path.join(RAIZ, "jarvis_gui.py")
NOME = "Jarvis.lnk"
DESCRICAO = "J.A.R.V.I.S. - assistente virtual"


def gerar_ico():
    """Atalhos do Windows precisam de .ico: converte o logo.png (usa o logo.ico se ja estiver em dia)."""
    if not os.path.exists(PNG):
        return os.path.exists(ICO)
    if os.path.exists(ICO) and os.path.getmtime(ICO) >= os.path.getmtime(PNG):
        return True
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        lado = 256
        img = QImage(PNG).scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        tela = QImage(lado, lado, QImage.Format_ARGB32)
        tela.fill(0)
        p = QPainter(tela)
        p.drawImage((lado - img.width()) // 2, (lado - img.height()) // 2, img)
        p.end()
        return tela.save(ICO, "ICO") or os.path.exists(ICO)
    except Exception as erro:                       # sem icone o atalho ainda funciona
        print(f"[AVISO] Nao consegui converter o logo.png em .ico: {erro}")
        return os.path.exists(ICO)


def executavel():
    """pythonw.exe da .venv (abre o Jarvis sem janela de terminal)."""
    pyw = os.path.join(RAIZ, ".venv", "Scripts", "pythonw.exe")
    if os.path.exists(pyw):
        return pyw
    atual = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return atual if os.path.exists(atual) else sys.executable


def criar_atalhos():
    import winshell
    icone = (ICO, 0) if gerar_ico() else ("", 0)
    alvo = executavel()
    pastas = [winshell.desktop(), winshell.programs()]     # Area de Trabalho e Menu Iniciar
    criados = []
    for pasta in pastas:
        caminho = os.path.join(pasta, NOME)
        winshell.CreateShortcut(Path=caminho, Target=alvo, Arguments=f'"{SCRIPT}"',
                                StartIn=RAIZ, Icon=icone, Description=DESCRICAO)
        criados.append(caminho)
    return criados


if __name__ == "__main__":
    if os.name != "nt":
        print("Este script e so para Windows. No Linux/Mac use o instalador_linux_mac.sh.")
        sys.exit(1)
    for c in criar_atalhos():
        print("Atalho criado:", c)
