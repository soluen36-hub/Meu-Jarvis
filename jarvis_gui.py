# -*- coding: utf-8 -*-
"""
J.A.R.V.I.S. 5.0 - Nucleos, IA local e online (PySide6)

- Fundo preto puro (#000000)
- Reator (reator.webp / reator.png) no centro + energia 100% por codigo (raios eletricos)
- Painel limpo: so o Reator + terminal (digitacao e logs) que some/aparece com fade conforme o mouse
- Central Stark (botao do topo): Obsidian, comandos, cores, skin, formatos do reator, estilo da energia
  (raios / plasma / fumaca), plano de fundo (preto / fundo.png / fundo_animado.gif) e chaves de IA
- Comandos que abrem links da internet (http / www) no navegador padrao
- Calibracao automatica do ouvido (ruido do ambiente) antes de cada comando
- Icone oficial (logo.png) na janela e na barra de tarefas; icone na bandeja do sistema com menu
- Inicio automatico oculto com o sistema (Registro do Windows / .desktop / LaunchAgent)
- Uma unica instancia por vez (abrir de novo traz a janela que ja esta aberta)
- Botao VINCULAR OBSIDIAN: escolhe o Vault visualmente e salva no config.json
- Escuta continua pelo microfone (SpeechRecognition + Google)
- Comandos dinamicos salvos em comandos.json
- Cerebro no Obsidian: notas Markdown criadas offline dentro do seu Vault
- Voz masculina via pyttsx3
- v5.0: 4 interfaces do nucleo (Reator, Nanites, Coracao, Universo), IA local (.gguf) e online (APIs),
  Central Stark em abas, modo projecao
"""

import sys
import os
import re
import json
import math
import time
import queue
import html
import difflib
import platform
import threading
import subprocess
import webbrowser
import plistlib
import unicodedata
from array import array
from collections import deque
from datetime import datetime

# =============================================================
# CONFIGURACAO - COLE AQUI O CAMINHO DO SEU VAULT DO OBSIDIAN
# (a pasta que voce abre no Obsidian). Exemplo:
#   CAMINHO_OBSIDIAN = r"C:\Users\SeuNome\Documents\MeuVault"
# O Jarvis cria dentro dela uma subpasta "Jarvis" com as notas.
# =============================================================
CAMINHO_OBSIDIAN = r"COLE_AQUI_O_CAMINHO_DO_SEU_VAULT"

CONGELADO = bool(getattr(sys, "frozen", False))           # True quando roda como .exe/AppImage (PyInstaller)
PASTA = getattr(sys, "_MEIPASS", None) if CONGELADO else os.path.dirname(os.path.abspath(__file__))
if not CONGELADO:
    sys.path.insert(0, PASTA)                              # garante o import do pacote "jarvis" ao lado deste arquivo
# Dados do usuario (config, comandos, modelos, log). Fora do .exe, ficam na propria pasta do Jarvis.
if CONGELADO:
    _base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    PASTA_DADOS = os.path.join(_base, "Jarvis")
else:
    PASTA_DADOS = PASTA
PASTA_MODELOS = os.path.join(PASTA_DADOS, "models")
try:
    os.makedirs(PASTA_DADOS, exist_ok=True)
except OSError:
    pass
ARQUIVO_COMANDOS = os.path.join(PASTA_DADOS, "comandos.json")

FRASE_OK = "Ordem executada com sucesso, senhor."
FRASE_MEMORIZADO = "Comando memorizado na base de dados, senhor."

# ---- ajustes finos ------------------------------------------------
IDIOMA = "pt-BR"
LIMIAR_COMANDO = 0.72     # 0 a 1: quao parecido com o comando salvo precisa ser
LIMIAR_MINIMO = 200       # volume minimo (RMS) para considerar que alguem falou
FATOR_RUIDO = 3.0         # a voz precisa ser X vezes mais alta que o ruido de fundo
SILENCIO_BLOCOS = 7       # blocos de 0,1 s de silencio para encerrar a frase
MAX_BLOCOS = 80           # frase mais longa aceita (8 s)
MIN_VOZ_BLOCOS = 3        # minimo de blocos com voz (0,3 s) para aceitar a frase
CALIBRAR_BLOCOS = 5        # 0,5 s de ruido de ambiente medidos antes de ouvir um comando
RUIDO_MAXIMO = 1000       # teto do ruido calibrado (evita calibrar em cima de uma voz)
FUNDO_ESCURECER = 90      # 0-255: quanto escurecer fotos/GIFs de fundo para o texto ler bem
RAIO_REATOR = 0.50        # raio do reator em relacao ao raio da area de desenho
ESCALA_ENERGIA = 1.0      # tamanho da esfera de energia (1.0 = ocupa toda a area do reator)


# =============================================================
# VOZ DO JARVIS (pyttsx3) - roda em um processo separado para nunca
# travar a interface nem conflitar com o Qt
# =============================================================
_VOZES_PT = ("daniel", "antonio", "felipe", "ricardo", "heitor")
_VOZES_EN = ("david", "mark", "george", "james", "richard")


def _escolher_voz_masculina(engine):
    vozes = engine.getProperty("voices")

    def nome(v):
        return (v.name or "").lower()

    def e_pt(v):
        texto = (nome(v) + " " + str(v.id)).lower()
        return "portugu" in texto or "brazil" in texto or "pt-br" in texto

    for v in vozes:
        if e_pt(v) and any(n in nome(v) for n in _VOZES_PT):
            return v.id
    for v in vozes:
        if any(n in nome(v) for n in _VOZES_PT + _VOZES_EN):
            return v.id
    return None


def falar_agora(texto):
    """Fala o texto e so retorna quando termina (usado pelo processo de voz)."""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voz = _escolher_voz_masculina(engine)
        if voz:
            engine.setProperty("voice", voz)
        engine.setProperty("rate", 165)
        engine.setProperty("volume", 1.0)
        engine.say(texto)
        engine.runAndWait()
        engine.stop()
    except Exception:
        pass


# Modo "verificar IA": usado pelos scripts de build para confirmar que o motor local foi embutido.
# Codigo de saida 0 = llama_cpp carregou do proprio pacote; 1 = nao carregou.
if __name__ == "__main__" and "--verificar-ia" in sys.argv[1:]:
    try:
        import llama_cpp
        _msg, _cod = f"llama_cpp {getattr(llama_cpp, '__version__', '?')} OK (carregado de {os.path.dirname(llama_cpp.__file__)})", 0
    except Exception as _erro:
        _msg, _cod = f"llama_cpp FALHOU: {type(_erro).__name__}: {_erro}", 1
    try:                                    # app "windowed" nao tem console: o resultado tambem vai para um arquivo
        with open(os.path.join(PASTA_DADOS, "verificar_ia.txt"), "w", encoding="utf-8") as _f:
            _f.write(_msg + "\n")
    except OSError:
        pass
    print(_msg)
    sys.exit(_cod)


# Modo "processo de voz": python jarvis_gui.py --falar "texto"
if __name__ == "__main__" and len(sys.argv) >= 3 and sys.argv[1] == "--falar":
    falar_agora(sys.argv[2])
    sys.exit(0)


from PySide6.QtCore import (Qt, QTimer, QThread, Signal, QPointF, QRectF, QRect,
                            QPropertyAnimation, QEasingCurve)
from PySide6.QtGui import (QMovie, QPainter, QPainterPath, QColor, QPen, QBrush,
                           QRadialGradient, QFont, QPixmap, QIcon, QCursor)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QWidget, QFrame, QMenu, QSystemTrayIcon, QVBoxLayout, QHBoxLayout,
                               QPushButton, QCheckBox, QButtonGroup, QLineEdit, QTextEdit, QLabel,
                               QDialog, QFileDialog, QColorDialog, QListWidget,
                               QMessageBox, QGraphicsOpacityEffect, QTabWidget, QScrollArea,
                               QComboBox, QProgressBar, QStackedWidget)

from jarvis import VERSAO
from jarvis.ia import conversa as ia_conversa, modelos as ia_modelos
from jarvis.ia.trabalhadores import (DownloadWorker, PipWorker, ConversaWorker, DesenhoWorker,
                                     CopiaWorker)
from jarvis.nucleos import projecao
from jarvis.nucleos.widgets import NUCLEOS, CLASSES_NUCLEO

PROVEDORES_IA = ia_conversa.PROVEDORES


# =============================================================
# UTILIDADES
# =============================================================
def normalizar(texto):
    """Minusculo, sem acentos, sem pontuacao e sem espacos duplicados."""
    t = unicodedata.normalize("NFKD", texto.lower().strip())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())


PALAVRAS_ATIVACAO = ("jarvis", "jarbas", "jarves", "garvis", "javis", "jarvi",
                     "charvis", "gervais", "jarvys", "jarvez")


def separar_ativacao(texto):
    """
    Se a frase comecar com 'Jarvis', retorna (True, resto). Ex:
    'Jarvis, abrir summa' -> (True, 'abrir summa'). O 'Jarvis' e opcional.
    """
    toks = normalizar(texto).split()
    if not toks:
        return False, ""
    candidatos = [(1, toks[0])]
    if len(toks) > 1:
        candidatos.append((2, toks[0] + toks[1]))
    for n, cand in candidatos:
        if cand in PALAVRAS_ATIVACAO or difflib.get_close_matches(
                cand, PALAVRAS_ATIVACAO, n=1, cutoff=0.75):
            return True, " ".join(toks[n:])
    return False, ""


# formatos de reator desenhados em codigo (usados quando a skin/foto esta desligada)
FORMATOS = (("pontilhado", "1  PONTILHADO"),
            ("concentrico", "2  CONCENTRICO"),
            ("mark6", "3  TRIANGULAR MK VI"))
FORMATO_PADRAO = "pontilhado"

# estilos da energia ao redor do nucleo
ENERGIAS = (("eletrico", "Eletrico"), ("plasma", "Plasma"), ("fumaca", "Fumaca"))
ENERGIA_PADRAO = "eletrico"

# planos de fundo da janela
FUNDOS = (("preto", "Preto"), ("foto", "Foto"), ("animado", "Animado"))
FUNDO_PADRAO = "preto"


def python_sem_console():
    """Prefere pythonw.exe (sem janela preta) quando existir."""
    exe = sys.executable
    if os.name == "nt":
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            return pyw
    return exe


def eh_url(texto):
    """True para links da internet: comecam com http://, https:// ou www."""
    t = str(texto).strip().lower()
    return t.startswith(("http://", "https://", "www.")) and len(t) > 4 and not any(c.isspace() for c in t)


def normalizar_url(texto):
    t = str(texto).strip()
    return t if t.lower().startswith(("http://", "https://")) else "https://" + t


def abrir_alvo(caminho):
    """Abre um link no navegador padrao, ou um programa/arquivo qualquer conforme a extensao."""
    if eh_url(caminho):
        if not webbrowser.open(normalizar_url(caminho)):
            raise OSError("nao consegui abrir o navegador padrao")
        return
    if not os.path.exists(caminho):
        raise FileNotFoundError(caminho)

    ext = os.path.splitext(caminho)[1].lower()
    pasta = os.path.dirname(caminho) or None

    if ext in (".exe", ".com"):
        subprocess.Popen([caminho], cwd=pasta)
    elif ext in (".bat", ".cmd"):
        subprocess.Popen(["cmd", "/c", caminho], cwd=pasta)
    elif ext in (".py", ".pyw"):
        subprocess.Popen([python_sem_console(), caminho], cwd=pasta)
    elif hasattr(os, "startfile"):
        os.startfile(caminho)  # PDFs, imagens, atalhos, pastas, etc.
    else:
        abridor = "open" if platform.system() == "Darwin" else "xdg-open"
        subprocess.Popen([abridor, caminho])


def achar_arquivo(*nomes):
    for nome in nomes:
        for pasta in (PASTA_DADOS, PASTA):                 # o que o usuario colocou vale mais que o embutido
            caminho = os.path.join(pasta, nome)
            if os.path.exists(caminho):
                return caminho
    return None


def nivel_rms(dados):
    """Volume (RMS) de um bloco de audio int16."""
    a = array("h")
    a.frombytes(dados)
    if not a:
        return 0.0
    return math.sqrt(sum(x * x for x in a) / len(a))


def bibliotecas_voz_ok():
    try:
        import speech_recognition  # noqa: F401
        import sounddevice  # noqa: F401
        return True
    except ImportError:
        return False


def carregar_icone():
    """Icone oficial (logo.png na pasta do Jarvis). Sem o arquivo, desenha um reator simples."""
    caminho = achar_arquivo("logo.png", "logo.ico")
    if caminho:
        icone = QIcon(caminho)
        if not icone.isNull():
            return icone
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(2, 12, 18))
    p.setPen(QPen(QColor(0, 229, 255), 3))
    p.drawEllipse(QPointF(32, 32), 28, 28)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 229, 255))
    p.drawEllipse(QPointF(32, 32), 9, 9)
    p.end()
    return QIcon(pix)


# ---- inicio automatico (oculto) com o sistema -----------------------
NOME_APP = "Jarvis"
CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
CASA = os.path.expanduser("~")
ARQ_AUTOSTART_LINUX = os.path.join(CASA, ".config", "autostart", "jarvis.desktop")
ARQ_AGENTE_MAC = os.path.join(CASA, "Library", "LaunchAgents", "com.jarvis.assistente.plist")


def sistema_atual():
    if os.name == "nt":
        return "windows"
    return "mac" if sys.platform == "darwin" else "linux"


def comando_inicio():
    """Comando registrado no sistema: [python sem console, jarvis_gui.py, --oculto]."""
    if CONGELADO:   # AppImage: o executavel real e o proprio .AppImage (o caminho interno e temporario)
        return [os.environ.get("APPIMAGE") or sys.executable, "--oculto"]
    return [python_sem_console(), os.path.abspath(__file__), "--oculto"]


def inicio_automatico_ativo():
    try:
        sis = sistema_atual()
        if sis == "windows":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
                winreg.QueryValueEx(chave, NOME_APP)
            return True
        return os.path.isfile(ARQ_AGENTE_MAC if sis == "mac" else ARQ_AUTOSTART_LINUX)
    except OSError:
        return False


def definir_inicio_automatico(ativar):
    """Liga/desliga o inicio do Jarvis (na bandeja, sem janela) junto com o sistema.
    Windows: Registro (HKCU ...\\Run). Linux: ~/.config/autostart/jarvis.desktop.
    Mac: ~/Library/LaunchAgents. Levanta OSError se nao conseguir."""
    sis = sistema_atual()
    cmd = comando_inicio()
    if sis == "windows":
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
            if ativar:
                winreg.SetValueEx(chave, NOME_APP, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
            else:
                try:
                    winreg.DeleteValue(chave, NOME_APP)
                except FileNotFoundError:
                    pass
        return
    arquivo = ARQ_AGENTE_MAC if sis == "mac" else ARQ_AUTOSTART_LINUX
    if not ativar:
        if os.path.exists(arquivo):
            os.remove(arquivo)
        return
    os.makedirs(os.path.dirname(arquivo), exist_ok=True)
    if sis == "mac":
        dados = {"Label": "com.jarvis.assistente", "ProgramArguments": cmd,
                 "RunAtLoad": True, "WorkingDirectory": PASTA_DADOS, "ProcessType": "Interactive"}
        with open(arquivo, "wb") as f:
            plistlib.dump(dados, f)
    else:
        def citar(a):
            return '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'
        icone = achar_arquivo("logo.png") or "utilities-terminal"
        with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Jarvis\n"
                    "Comment=J.A.R.V.I.S. - assistente virtual\n"
                    f"Exec={' '.join(citar(a) for a in cmd)}\n"
                    f"Path={PASTA_DADOS}\nIcon={icone}\nTerminal=false\n"
                    "X-GNOME-Autostart-enabled=true\n")


# ---- uma unica instancia ----------------------------------------------
NOME_SOCKET = "jarvis-assistente-instancia"


def avisar_instancia_existente():
    """Se ja ha um Jarvis aberto, pede para ele mostrar a janela e devolve True."""
    sock = QLocalSocket()
    sock.connectToServer(NOME_SOCKET)
    if sock.waitForConnected(300):
        sock.write(b"mostrar")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def abrir_servidor_instancia(janela):
    QLocalServer.removeServer(NOME_SOCKET)          # limpa socket velho (Linux/Mac)
    servidor = QLocalServer(janela)
    if not servidor.listen(NOME_SOCKET):
        return None

    def novo():
        conexao = servidor.nextPendingConnection()
        if conexao is not None:
            conexao.close()
        janela.mostrar_janela()
    servidor.newConnection.connect(novo)
    return servidor


# =============================================================
# BANCO DE COMANDOS (comandos.json)
# =============================================================
class BancoComandos:
    def __init__(self, caminho):
        self.caminho = caminho
        self.dados = {}
        self.aviso = ""
        self.carregar()

    def carregar(self):
        if not os.path.exists(self.caminho):
            return
        try:
            with open(self.caminho, "r", encoding="utf-8") as f:
                bruto = json.load(f)
            if isinstance(bruto, dict):
                self.dados = {str(k): str(v) for k, v in bruto.items()}
        except (json.JSONDecodeError, OSError):
            backup = self.caminho + ".bak"
            try:
                os.replace(self.caminho, backup)
                self.aviso = "comandos.json estava corrompido; copia salva como comandos.json.bak"
            except OSError:
                self.aviso = "Nao foi possivel ler o comandos.json"
            self.dados = {}

    def salvar(self):
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(self.dados, f, ensure_ascii=False, indent=2)

    def adicionar(self, palavra, caminho):
        self.dados[palavra.strip().lower()] = caminho
        self.salvar()

    def remover(self, palavra):
        if palavra in self.dados:
            del self.dados[palavra]
            self.salvar()

    def buscar(self, texto, cutoff=LIMIAR_COMANDO):
        """Acha o comando exato ou o mais parecido (tolera erro de digitacao/voz)."""
        alvo = normalizar(texto)
        mapa = {normalizar(k): k for k in self.dados}
        if alvo in mapa:
            chave = mapa[alvo]
            return chave, self.dados[chave]
        parecidos = difflib.get_close_matches(alvo, list(mapa), n=1, cutoff=cutoff)
        if parecidos:
            chave = mapa[parecidos[0]]
            return chave, self.dados[chave]
        return None, None


# =============================================================
# CEREBRO NO OBSIDIAN (notas Markdown criadas offline no Vault)
#
#   <Vault>/Jarvis/Jarvis.md              <- nucleo do cerebro (hub)
#   <Vault>/Jarvis/Comandos/<comando>.md  <- uma nota por comando
#   <Vault>/Jarvis/Diario/AAAA-MM-DD.md   <- o que ele fez em cada dia
#
# As notas se ligam com [[links]], formando o grafo do cerebro.
# =============================================================
class CerebroObsidian:
    def __init__(self, caminho_vault):
        self.vault = (caminho_vault or "").strip().strip('"')
        self.base = os.path.join(self.vault, "Jarvis")
        self.dir_comandos = os.path.join(self.base, "Comandos")
        self.dir_diario = os.path.join(self.base, "Diario")
        self.hub = os.path.join(self.base, "Jarvis.md")

    @property
    def ativo(self):
        return bool(self.vault) and os.path.isdir(self.vault)

    @staticmethod
    def nome_nota(texto):
        """Nome de arquivo seguro (sem caracteres proibidos no Windows/Obsidian)."""
        limpo = re.sub(r'[\\/:*?"<>|#^\[\]]', " ", texto)
        limpo = " ".join(limpo.split()).strip(". ")
        return (limpo or "comando")[:80]

    @staticmethod
    def _yaml(texto):
        return "'" + str(texto).replace("'", "''") + "'"

    @staticmethod
    def _ler(caminho):
        with open(caminho, "r", encoding="utf-8") as f:
            return f.read()

    @staticmethod
    def _gravar(caminho, texto):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)

    def _garantir_hub(self):
        if os.path.exists(self.hub):
            return
        self._gravar(self.hub,
                     "---\ntags: [jarvis, cerebro]\n---\n"
                     "# Jarvis\n\n"
                     "Nucleo do cerebro do Jarvis. Cada comando que ele aprende ou executa "
                     "vira uma nota ligada aqui.\n\n"
                     "## Comandos\n")

    def _ligar_no_hub(self, nome):
        self._garantir_hub()
        link = f"- [[{nome}]]"
        texto = self._ler(self.hub)
        if link not in texto.splitlines():
            self._gravar(self.hub, texto.rstrip("\n") + "\n" + link + "\n")

    def _caminho_comando(self, palavra):
        return os.path.join(self.dir_comandos, self.nome_nota(palavra) + ".md")

    def _criar_nota_comando(self, palavra, alvo, quando):
        nome = self.nome_nota(palavra)
        self._gravar(
            self._caminho_comando(palavra),
            "---\n"
            "tags: [jarvis, comando]\n"
            f"comando: {self._yaml(palavra)}\n"
            f"alvo: {self._yaml(alvo)}\n"
            f"criado: {quando:%Y-%m-%d %H:%M}\n"
            "execucoes: 0\n"
            "---\n"
            f"# {nome}\n\n"
            "Parte do cerebro do [[Jarvis]].\n\n"
            f"- **Comando:** `{palavra}`\n"
            f"- **Abre:** `{alvo}`\n\n"
            "## Historico\n")
        self._ligar_no_hub(nome)

    def registrar_comando(self, palavra, alvo):
        """Chamado ao cadastrar um comando. Retorna o nome da nota se ela foi criada."""
        if not self.ativo:
            return None
        quando = datetime.now()
        caminho = self._caminho_comando(palavra)
        if os.path.exists(caminho):
            return None
        self._criar_nota_comando(palavra, alvo, quando)
        self._anotar_diario(quando, f"cadastrou o comando [[{self.nome_nota(palavra)}]]")
        return self.nome_nota(palavra)

    def registrar_execucao(self, palavra, alvo, origem="voz", ouvido=""):
        """Chamado a cada ordem executada. Cria a nota do comando se for nova.
        Retorna o nome da nota se ela foi criada agora, senao None."""
        if not self.ativo:
            return None
        quando = datetime.now()
        nome = self.nome_nota(palavra)
        caminho = self._caminho_comando(palavra)
        nova = not os.path.exists(caminho)
        if nova:
            self._criar_nota_comando(palavra, alvo, quando)

        texto = self._ler(caminho)
        m = re.search(r"^execucoes: (\d+)$", texto, re.M)
        total = (int(m.group(1)) if m else 0) + 1
        if m:
            texto = texto[:m.start()] + f"execucoes: {total}" + texto[m.end():]
        ultima = f"ultima_execucao: {quando:%Y-%m-%d %H:%M}"
        if re.search(r"^ultima_execucao: .*$", texto, re.M):
            texto = re.sub(r"^ultima_execucao: .*$", ultima, texto, count=1, flags=re.M)
        else:
            texto = texto.replace(f"execucoes: {total}", f"execucoes: {total}\n{ultima}", 1)

        detalhe = f' (ouvido: "{ouvido}")' if ouvido and normalizar(ouvido) != normalizar(palavra) else ""
        texto = (texto.rstrip("\n") +
                 f"\n- {quando:%Y-%m-%d %H:%M} - executado por {origem}{detalhe} - "
                 f"[[{quando:%Y-%m-%d}]]\n")
        self._gravar(caminho, texto)
        self._anotar_diario(quando, f"executou [[{nome}]] por {origem}")
        return nome if nova else None

    def _anotar_diario(self, quando, linha):
        dia = f"{quando:%Y-%m-%d}"
        caminho = os.path.join(self.dir_diario, dia + ".md")
        if not os.path.exists(caminho):
            self._gravar(caminho,
                         f"---\ntags: [jarvis, diario]\n---\n# {dia}\n\n"
                         "Diario do [[Jarvis]].\n\n")
        with open(caminho, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"- {quando:%H:%M} - {linha}\n")


# =============================================================
# ESCUTA CONTINUA (microfone + Google via SpeechRecognition)
# =============================================================
class OuvinteGoogle(QThread):
    status = Signal(str)
    pronto = Signal(str)        # nome do microfone em uso
    voz_detectada = Signal()
    frases = Signal(object)     # lista de transcricoes alternativas
    nao_entendi = Signal()
    erro = Signal(str)          # erro fatal (parou de ouvir)
    erro_rede = Signal(str)     # falha ao falar com o Google (continua ouvindo)
    calibrado = Signal(float)   # ruido de ambiente medido (RMS) apos cada calibracao

    TAXA = 16000
    BLOCO = 1600                # 0,1 s por bloco

    def __init__(self, parent=None):
        super().__init__(parent)
        self._parar = False
        self.pausado = False     # usuario pausou o microfone
        self.descartar = False   # Jarvis esta falando: ignora o proprio audio

    def parar(self):
        self._parar = True

    def run(self):
        try:
            import sounddevice as sd
            import speech_recognition as sr
        except ImportError as e:
            self.erro.emit(f"biblioteca ausente: {e}")
            return

        try:
            nome_mic = str(sd.query_devices(kind="input")["name"])
        except Exception as e:
            self.erro.emit(f"nenhum microfone encontrado ({e})")
            return

        reconhecedor = sr.Recognizer()
        reconhecedor.operation_timeout = 12
        fila = queue.Queue(maxsize=300)

        def callback(indata, frames, tempo, st):
            try:
                fila.put_nowait(bytes(indata))
            except queue.Full:
                pass

        pre = deque(maxlen=4)    # 0,4 s antes da voz, para nao cortar o inicio
        buffer = []
        gravando = False
        acima = 0
        silencio = 0
        voz_blocos = 0
        ruido = None
        # Calibracao do ouvido: mede 0,5 s do ruido do ambiente (o mesmo que
        # recognizer.adjust_for_ambient_noise(source, duration=0.5) faz). Como o Jarvis
        # le o microfone com sounddevice, a medicao e feita aqui, no mesmo fluxo de audio.
        # Roda ao iniciar, ao retomar e toda vez que o Jarvis termina de falar,
        # ou seja, antes de cada novo comando.
        calibrar = True
        amostras = []
        primeira = True

        try:
            with sd.RawInputStream(samplerate=self.TAXA, blocksize=self.BLOCO,
                                   dtype="int16", channels=1, callback=callback):
                self.pronto.emit(nome_mic)
                while not self._parar:
                    try:
                        dados = fila.get(timeout=0.3)
                    except queue.Empty:
                        continue

                    if self.pausado or self.descartar:
                        gravando, buffer, acima, silencio = False, [], 0, 0
                        pre.clear()
                        calibrar, amostras = True, []     # volta a ouvir: calibra de novo
                        continue

                    nivel = nivel_rms(dados)
                    if calibrar:
                        if primeira and not amostras:
                            self.status.emit("CALIBRANDO O OUVIDO...")
                        amostras.append(nivel)
                        if len(amostras) >= CALIBRAR_BLOCOS:
                            amostras.sort()
                            ruido = min(float(amostras[len(amostras) // 2]), float(RUIDO_MAXIMO))
                            calibrar, amostras = False, []
                            self.calibrado.emit(ruido)
                            if primeira:
                                self.status.emit("OUVINDO...")
                                primeira = False
                        continue
                    if ruido is None:
                        ruido = nivel
                    limiar = max(LIMIAR_MINIMO, ruido * FATOR_RUIDO)

                    if not gravando:
                        pre.append(dados)
                        if nivel > limiar:
                            acima += 1
                            if acima >= 2:
                                gravando = True
                                buffer = list(pre)
                                silencio = 0
                                voz_blocos = acima
                                self.voz_detectada.emit()
                        else:
                            acima = 0
                            ruido = 0.95 * ruido + 0.05 * nivel  # acompanha o ruido de fundo
                        continue

                    buffer.append(dados)
                    if nivel > limiar * 0.6:
                        silencio = 0
                        voz_blocos += 1
                    else:
                        silencio += 1
                    if silencio >= SILENCIO_BLOCOS or len(buffer) >= MAX_BLOCOS:
                        audio = b"".join(buffer)
                        gravando, buffer, acima, silencio = False, [], 0, 0
                        pre.clear()
                        if voz_blocos >= MIN_VOZ_BLOCOS:
                            self.status.emit("RECONHECENDO...")
                            threading.Thread(target=self._reconhecer,
                                             args=(sr, reconhecedor, audio),
                                             daemon=True).start()
                        else:
                            self.status.emit("OUVINDO...")  # foi so um ruido curto
        except Exception as e:
            self.erro.emit(str(e))

    def _reconhecer(self, sr, reconhecedor, audio_bytes):
        """Envia o audio ao Google (em outra thread, sem travar a escuta)."""
        try:
            audio = sr.AudioData(audio_bytes, self.TAXA, 2)
            res = reconhecedor.recognize_google(audio, language=IDIOMA, show_all=True)
            alternativas = []
            if isinstance(res, dict):
                for alt in res.get("alternative", []):
                    texto = str(alt.get("transcript", "")).strip()
                    if texto:
                        alternativas.append(texto)
            if alternativas:
                self.frases.emit(alternativas)
            else:
                self.nao_entendi.emit()
        except sr.UnknownValueError:
            self.nao_entendi.emit()
        except Exception as e:
            self.erro_rede.emit(str(e))


# =============================================================
# WIDGET DO REATOR (imagem do reator + energia por codigo)
# =============================================================
def _preparar_reator(pix):
    """
    Recorta a foto em um quadrado ao redor do reator (ignorando o fundo preto) e
    deixa so o disco do reator opaco, com borda suave. Assim a energia
    aparece por tras e ao redor dele, e nunca por cima.
    """
    try:
        img = pix.toImage()
        w, h = img.width(), img.height()
        passo = max(1, min(w, h) // 200)
        minx, miny, maxx, maxy = w, h, -1, -1
        for y in range(0, h, passo):
            for x in range(0, w, passo):
                c = img.pixelColor(x, y)
                if c.alpha() > 40 and max(c.red(), c.green(), c.blue()) > 45:
                    minx, maxx = min(minx, x), max(maxx, x)
                    miny, maxy = min(miny, y), max(maxy, y)
        if maxx < 0:
            return pix
        lado = int(max(maxx - minx, maxy - miny) * 1.04) + 2 * passo
        cx, cy = (minx + maxx) // 2, (miny + maxy) // 2
        recorte = pix.copy(QRect(cx - lado // 2, cy - lado // 2, lado, lado))

        saida = QPixmap(lado, lado)
        saida.fill(Qt.transparent)
        pt = QPainter(saida)
        pt.setRenderHint(QPainter.Antialiasing)
        pt.drawPixmap(0, 0, recorte)
        pt.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        g = QRadialGradient(lado / 2, lado / 2, lado / 2)
        g.setColorAt(0.0, QColor(0, 0, 0, 255))
        g.setColorAt(0.93, QColor(0, 0, 0, 255))
        g.setColorAt(1.0, QColor(0, 0, 0, 0))
        pt.fillRect(saida.rect(), QBrush(g))
        pt.end()
        return saida
    except Exception:
        return pix


class ReatorArc(QWidget):
    clicado = Signal()

    # cores padrao (a cor escolhida em MUDAR COR sobrescreve estas, so nesta janela)
    CIANO = QColor(0, 229, 255)
    AZUL = QColor(0, 120, 255)
    falando = False
    TEX = 640   # lado (px) de cada textura de energia, gerada por codigo no inicio

    # Camadas da esfera de energia. Cada uma gira numa velocidade e sentido
    # diferentes e "respira" no proprio ritmo; juntas dao o aspecto organico.
    # (tipo, semente, giro em graus/s, respiracao em Hz, amplitude da respiracao, fase)
    CAMADAS = (
        ("nevoa",      11,  +5.0, 0.22, 0.040, 0.0),
        ("casca",      21, +12.0, 0.31, 0.030, 1.3),
        ("casca",      22,  -8.0, 0.27, 0.035, 3.1),
        ("filamentos", 31, -21.0, 0.43, 0.035, 2.1),
        ("filamentos", 32, +29.0, 0.37, 0.030, 4.0),
        ("filamentos", 33,  -9.0, 0.29, 0.040, 5.2),
    )

    def __init__(self, cor=None, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 300)
        self.setMouseTracking(True)
        self.angulo = 0.0
        self.ouvindo = False
        self.pausado = False
        self.flash = 0.0
        self.hover = False

        # paleta (CIANO, AZUL e tons derivados) -- vem do config.json, se houver
        cor_salva = QColor(cor) if isinstance(cor, str) else None
        self._aplicar_paleta(cor_salva if (cor_salva is not None and cor_salva.isValid()) else None)

        # imagem do reator (.webp; png/jpg antigos continuam valendo como reserva)
        self.imagem = None
        caminho = achar_arquivo("reator.webp", "reator.png", "reator.jpg",
                                "reator.jpeg", "reator.bmp")
        if caminho:
            pix = QPixmap(caminho)
            if not pix.isNull():
                self.imagem = _preparar_reator(pix)

        self.estilo_energia = ENERGIA_PADRAO   # eletrico (raios), plasma ou fumaca
        self.skin_ativa = True            # foto do reator visivel (se o arquivo existir)
        self.formato = FORMATO_PADRAO     # desenho em codigo quando a foto nao aparece

        # energia 100% por codigo: nenhuma imagem/GIF externo e necessario
        self.energia = True   # (mantido para o log da janela, que checa este campo)
        self._t_anim = 0.0
        self._ultimo_tick = time.time()
        self._camadas = self._gerar_energia()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    # ---- cores ---------------------------------------------------
    @staticmethod
    def _misturar(a, b, t):
        """Mistura duas cores: t=0 -> a, t=1 -> b."""
        return QColor(int(a.red() + (b.red() - a.red()) * t),
                      int(a.green() + (b.green() - a.green()) * t),
                      int(a.blue() + (b.blue() - a.blue()) * t))

    def _aplicar_paleta(self, cor=None):
        """Define CIANO (luz viva) e AZUL (tom mais profundo) a partir da cor escolhida
        e deriva dela todos os tons usados nos raios, na nevoa e no halo."""
        self.personalizada = cor is not None
        if cor is None:
            self.cor_base = QColor(0, 229, 255)
            self.CIANO = QColor(0, 229, 255)
            self.AZUL = QColor(0, 120, 255)
        else:
            self.cor_base = QColor(cor)
            h, s, v = max(cor.hue(), 0), cor.saturation(), cor.value()
            s2 = min(255, s + 25) if s > 20 else s     # cinza/branco continuam neutros
            self.CIANO = QColor.fromHsv(h, s, max(v, 230))               # nunca escura demais
            self.AZUL = QColor.fromHsv(h, s2, max(int(v * 0.8), 150))
        branco = QColor(255, 255, 255)
        self._tons = {
            "g1": QColor(self.AZUL),
            "g2": self._misturar(self.AZUL, self.CIANO, 0.30),
            "g3": self._misturar(self.AZUL, self.CIANO, 0.75),
            "nucleo": self._misturar(self.CIANO, branco, 0.62),
            "nuvem": self._misturar(self.AZUL, self.CIANO, 0.55),
            "halo": self._misturar(self.AZUL, self.CIANO, 0.45),
        }

    def definir_cor(self, cor):
        """Troca a cor de toda a energia em tempo real (raios, nevoa, halo e reator desenhado).
        Com cor=None volta ao azul-ciano padrao."""
        if cor is None:
            if not self.personalizada:
                return
            self._aplicar_paleta(None)
        else:
            cor = QColor(cor)
            if not cor.isValid() or cor.rgb() == self.cor_base.rgb():
                return
            self._aplicar_paleta(cor)
        self._camadas = self._gerar_energia()    # redesenha os raios na nova cor
        self.update()

    # ---- geracao da energia (roda na abertura e a cada troca de cor) ----
    @staticmethod
    def _pontos_casca(rng, c, u, n=220):
        """Contorno fechado e irregular da esfera de energia (raio ~0,6 de u)."""
        harm = [(k, rng.uniform(0.012, 0.05) / math.sqrt(k), rng.uniform(0, 2 * math.pi))
                for k in (2, 3, 4, 5, 7, 9)]
        base = rng.uniform(0.585, 0.64)
        pts = []
        for i in range(n):
            th = 2 * math.pi * i / n
            r = base + sum(a * math.sin(k * th + f) for k, a, f in harm)
            pts.append((c + r * u * math.cos(th), c + r * u * math.sin(th)))
        return pts

    @staticmethod
    def _pontos_filamento(rng, c, u, n=48):
        """Um filete de energia que serpenteia em volta do reator."""
        a0 = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.46, 0.74)
        giro = rng.uniform(0.8, 2.4) * rng.choice((-1, 1))
        k1, k2 = rng.uniform(0.8, 1.8), rng.uniform(2.2, 3.6)     # poucas ondulacoes = curvas suaves
        f1, f2 = rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi)
        a1, a2 = rng.uniform(0.05, 0.12), rng.uniform(0.006, 0.016)
        deriva = rng.uniform(-0.14, 0.20)
        pts = []
        for i in range(n + 1):
            s = i / n
            r = (r0 + deriva * s + a1 * math.sin(2 * math.pi * k1 * s + f1)
                 + a2 * math.sin(2 * math.pi * k2 * s + f2))
            r = max(0.30, min(r, 0.90))      # nunca encosta na borda da textura
            ang = a0 + giro * s
            pts.append((c + r * u * math.cos(ang), c + r * u * math.sin(ang)))
        return pts

    def _tracar(self, p, pts, larg, forca=1.0, fechado=False):
        """Traco luminoso: brilho largo e suave por fora, nucleo claro e fino por dentro."""
        caminho = QPainterPath()
        caminho.moveTo(pts[0][0], pts[0][1])
        for x, y in pts[1:]:
            caminho.lineTo(x, y)
        if fechado:
            caminho.closeSubpath()
        t = self._tons
        p.setBrush(Qt.NoBrush)
        for mult, alpha, cor in ((8.0, 30, t["g1"]), (4.0, 80, t["g2"]),
                                 (2.0, 150, t["g3"]), (1.0, 235, t["nucleo"])):
            pen = QPen(self._cor(cor, alpha * forca), larg * mult)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.drawPath(caminho)

    def _pintar_nevoa(self, p, rng, c, u):
        """Neblina colorida: anel difuso + nuvens irregulares em volta do reator."""
        t = self._tons
        p.setPen(Qt.NoPen)
        anel = QRadialGradient(QPointF(c, c), u)
        anel.setColorAt(0.00, self._cor(t["g1"], 0))
        anel.setColorAt(0.40, self._cor(t["g1"], 0))
        anel.setColorAt(0.62, self._cor(t["g2"], 120))
        anel.setColorAt(0.80, self._cor(t["g1"], 55))
        anel.setColorAt(1.00, self._cor(t["g1"], 0))
        p.setBrush(anel)
        p.drawEllipse(QPointF(c, c), u, u)
        for _ in range(22):
            ang = rng.uniform(0, 2 * math.pi)
            rr = rng.uniform(0.50, 0.74)
            cx, cy = c + rr * u * math.cos(ang), c + rr * u * math.sin(ang)
            raio = u * rng.uniform(0.16, 0.30)
            g = QRadialGradient(QPointF(cx, cy), raio)
            g.setColorAt(0.0, self._cor(t["nuvem"], rng.randint(70, 120)))
            g.setColorAt(1.0, self._cor(t["g1"], 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), raio, raio)

    def _gerar_energia(self):
        import random
        tex = self.TEX
        c = u = tex / 2.0
        camadas = []
        for tipo, semente, vel, freq, amp, fase in self.CAMADAS:
            rng = random.Random(semente)
            pix = QPixmap(tex, tex)
            pix.fill(QColor(0, 0, 0, 0))   # transparente
            p = QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            if tipo == "nevoa":
                self._pintar_nevoa(p, rng, c, u)
            elif tipo == "casca":
                self._tracar(p, self._pontos_casca(rng, c, u), tex * 0.0045, 1.0, fechado=True)
            else:
                for _ in range(15):
                    self._tracar(p, self._pontos_filamento(rng, c, u), tex * 0.0034,
                                 rng.uniform(0.55, 1.0))
            p.end()
            camadas.append({"pix": pix, "vel": vel, "freq": freq, "amp": amp, "fase": fase})
        return camadas

    # ---- animacao ------------------------------------------------
    def pulsar(self, forca=1.0):
        self.flash = max(self.flash, forca)

    def definir_falando(self, sim):
        self.falando = bool(sim)

    def showEvent(self, e):
        self._ultimo_tick = time.time()
        self._timer.start(33)
        super().showEvent(e)

    def hideEvent(self, e):
        self._timer.stop()                 # oculto (outro nucleo ou bandeja): zero CPU
        super().hideEvent(e)

    def _tick(self):
        agora = time.time()
        dt = min(agora - self._ultimo_tick, 0.1)
        self._ultimo_tick = agora
        # o "relogio" da energia acelera quando o Jarvis age e quase para na pausa;
        # como o angulo vem desse relogio acumulado, o giro nunca da trancos
        ritmo = 0.25 if self.pausado else 1.0 + 1.6 * self.flash
        self._t_anim += dt * ritmo
        self.angulo = (self.angulo + 0.8) % 360
        if self.falando and not self.pausado:      # pulsa acompanhando a voz do Jarvis
            self.flash = max(self.flash, 0.35 + 0.25 * math.sin(agora * 9.0))
        self.flash = max(0.0, self.flash - 0.025)
        self.update()

    def _geometria(self):
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 8
        return c, r

    def _no_reator(self, pos):
        c, r = self._geometria()
        return math.hypot(pos.x() - c.x(), pos.y() - c.y()) <= r * RAIO_REATOR

    def mouseMoveEvent(self, e):
        dentro = self._no_reator(e.position())
        if dentro != self.hover:
            self.hover = dentro
            self.setCursor(Qt.PointingHandCursor if dentro else Qt.ArrowCursor)

    def leaveEvent(self, e):
        self.hover = False
        self.setCursor(Qt.ArrowCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._no_reator(e.position()):
            self.clicado.emit()

    # ---- desenho ------------------------------------------------
    @staticmethod
    def _cor(base, alpha):
        c = QColor(base)
        c.setAlpha(max(0, min(255, int(alpha))))
        return c

    @property
    def skin_visivel(self):
        return self.skin_ativa and self.imagem is not None

    def definir_skin(self, ativa):
        self.skin_ativa = bool(ativa)
        self.update()

    def definir_estilo_energia(self, nome):
        if nome in dict(ENERGIAS):
            self.estilo_energia = nome
            self.update()

    def definir_formato(self, nome):
        if nome in dict(FORMATOS):
            self.formato = nome
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # (o fundo preto ou a foto/GIF e pintado pela janela principal, por tras do reator)
        c, R = self._geometria()

        pulso = 0.5 + 0.5 * math.sin(time.time() * 2.2)
        energia = 0.65 + 0.2 * pulso + 0.45 * self.flash
        if self.pausado:
            energia *= 0.35
        energia = min(1.0, energia)

        self._desenhar_brilho(p, c, R, energia)
        self._desenhar_particulas(p, c, R, energia)
        if self.skin_visivel:
            self._desenhar_imagem(p, c, R, pulso)
        else:
            self._desenhar_reserva(p, c, R, energia)
        if self.hover:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(self._cor(self.CIANO, 150), 2))
            p.drawEllipse(c, R * RAIO_REATOR, R * RAIO_REATOR)
        p.end()

    def _desenhar_brilho(self, p, c, R, energia):
        """Halo suave, na cor escolhida, que respira por tras de tudo."""
        p.setPen(Qt.NoPen)
        for raio, forca in ((1.0, 55), (0.62, 85)):
            rr = R * raio
            g = QRadialGradient(c, rr)
            g.setColorAt(0.0, self._cor(self._tons["halo"], forca * energia))
            g.setColorAt(0.6, self._cor(self.AZUL, forca * 0.4 * energia))
            g.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setBrush(g)
            p.drawEllipse(c, rr, rr)

    def _desenhar_particulas(self, p, c, R, energia):
        """Escolhe o estilo da energia ao redor do nucleo."""
        if self.estilo_energia == "plasma":
            self._energia_plasma(p, c, R, energia)
        elif self.estilo_energia == "fumaca":
            self._energia_fumaca(p, c, R, energia)
        else:
            self._desenhar_energia(p, c, R, energia)

    def _energia_plasma(self, p, c, R, energia):
        """Orbes de plasma: esferas luminosas que orbitam, flutuam e se expandem/encolhem."""
        t = self._t_anim
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Screen)
        p.setPen(Qt.NoPen)
        branco = QColor(255, 255, 255)
        for i in range(26):
            f = (i * 0.61803398875) % 1.0                       # espalhamento deterministico
            sentido = 1.0 if i % 2 == 0 else -1.0
            ang = math.radians(f * 360.0 + sentido * (12.0 + 20.0 * f) * t)
            raio = R * (RAIO_REATOR + 0.07 + 0.40 * ((f * 7.3) % 1.0))
            raio *= 1.0 + 0.06 * math.sin(0.9 * t + i)          # flutua para dentro e para fora
            x = c.x() + raio * math.cos(ang)
            y = c.y() + raio * math.sin(ang)
            pulso = 0.5 + 0.5 * math.sin(1.3 * t + i * 1.7)
            tam = R * (0.026 + 0.046 * ((f * 11.7) % 1.0)) * (0.6 + 0.9 * pulso)   # expande e encolhe
            brilho = (0.55 + 0.45 * pulso) * energia
            ponto = QPointF(x, y)
            halo = QRadialGradient(ponto, tam * 3.4)
            halo.setColorAt(0.0, self._cor(self._tons["g2"], 140 * brilho))
            halo.setColorAt(1.0, self._cor(self.AZUL, 0))
            p.setBrush(halo)
            p.drawEllipse(ponto, tam * 3.4, tam * 3.4)
            esfera = QRadialGradient(ponto, tam)
            esfera.setColorAt(0.0, self._misturar(self.CIANO, branco, 0.85))
            esfera.setColorAt(0.55, self._cor(self.CIANO, 60 + 190 * brilho))
            esfera.setColorAt(1.0, self._cor(self.AZUL, 0))
            p.setBrush(esfera)
            p.drawEllipse(ponto, tam, tam)
        p.restore()

    def _energia_fumaca(self, p, c, R, energia):
        """Nevoa de calor: baforadas macias e translucidas que nascem no reator,
        sobem para fora girando devagar, crescem e se dissolvem."""
        t = self._t_anim
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Screen)
        p.setPen(Qt.NoPen)
        r0 = R * RAIO_REATOR * 0.9
        for i in range(44):
            f = (i * 0.61803398875) % 1.0
            vida = 7.0 + 5.0 * ((f * 5.3) % 1.0)                # segundos de vida da baforada
            u = (t / vida + f) % 1.0                            # 0 = nasce, 1 = dissolve
            sentido = 1.0 if i % 2 == 0 else -1.0
            ang = math.radians(f * 360.0) + sentido * 0.7 * u + 0.25 * math.sin(0.35 * t + i)
            raio = (r0 + (R * 1.02 - r0) * (u ** 0.85)) * (1.0 + 0.03 * math.sin(0.8 * t + i))
            x = c.x() + raio * math.cos(ang)
            y = c.y() + raio * math.sin(ang)
            tam = R * (0.11 + 0.26 * u)
            alfa = (math.sin(math.pi * u) ** 1.4) * 120.0 * energia
            ponto = QPointF(x, y)
            g = QRadialGradient(ponto, tam)
            g.setColorAt(0.0, self._cor(self._tons["nuvem"], alfa))
            g.setColorAt(0.35, self._cor(self._tons["nuvem"], alfa * 0.75))
            g.setColorAt(0.7, self._cor(self._tons["nuvem"], alfa * 0.25))
            g.setColorAt(1.0, self._cor(self._tons["nuvem"], 0))
            p.setBrush(g)
            p.drawEllipse(ponto, tam, tam)
        p.restore()

    def _desenhar_energia(self, p, c, R, energia):
        """Esfera de energia: camadas girando em sentidos e velocidades diferentes,
        cada uma respirando (pulsando de tamanho) no proprio ritmo, somadas em modo Screen."""
        lado = 2 * R * ESCALA_ENERGIA
        t = self._t_anim
        opac = 0.3 if self.pausado else min(1.0, 0.78 + 0.22 * energia)
        destino = QRectF(-lado / 2, -lado / 2, lado, lado)
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_Screen)
        for cam in self._camadas:
            w = 2 * math.pi * cam["freq"] * t + cam["fase"]
            respira = 1.0 + cam["amp"] * math.sin(w) + 0.05 * self.flash
            sx = respira * (1.0 + 0.018 * math.sin(0.19 * 2 * math.pi * t + cam["fase"]))
            sy = respira * (1.0 + 0.018 * math.cos(0.23 * 2 * math.pi * t + cam["fase"]))
            p.save()
            p.translate(c)
            p.rotate(cam["vel"] * t + cam["fase"] * 40.0)
            p.scale(sx, sy)
            p.setOpacity(opac)
            p.drawPixmap(destino, cam["pix"], QRectF(0, 0, self.TEX, self.TEX))
            p.restore()
        p.restore()

    def _desenhar_imagem(self, p, c, R, pulso):
        pw, ph = self.imagem.width(), self.imagem.height()
        lado = 2 * R * RAIO_REATOR * (1.0 + 0.010 * pulso + 0.03 * self.flash)
        fator = min(lado / pw, lado / ph)
        w, h = pw * fator, ph * fator
        alvo = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
        p.save()
        p.setOpacity(0.5 if self.pausado else 1.0)
        p.drawPixmap(alvo, self.imagem, QRectF(0, 0, pw, ph))
        p.restore()

    def _desenhar_reserva(self, p, c, R, energia):
        """Reator desenhado em codigo, usado com a skin desligada ou sem reator.webp.
        Todos os formatos usam CIANO/AZUL, entao acompanham a cor escolhida."""
        if self.formato == "concentrico":
            self._formato_concentrico(p, c, R, energia)
        elif self.formato == "mark6":
            self._formato_mark6(p, c, R, energia)
        else:
            self._formato_pontilhado(p, c, R, energia)

    def _nucleo(self, p, c, raio):
        g = QRadialGradient(c, raio)
        g.setColorAt(0.0, self._misturar(self.CIANO, QColor(255, 255, 255), 0.9))
        g.setColorAt(0.6, self._cor(self.CIANO, 230))
        g.setColorAt(1.0, self._cor(self.AZUL, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(c, raio, raio)

    def _formato_concentrico(self, p, c, R, energia):
        """Opcao 2: linhas concentricas puras, com um anel tracejado girando."""
        rr = R * RAIO_REATOR
        p.setBrush(Qt.NoBrush)
        respira = 1.0 + 0.012 * math.sin(self._t_anim * 2.0)
        for frac, larg in ((1.00, 3.0), (0.86, 1.5), (0.72, 4.0), (0.58, 1.5), (0.44, 3.0)):
            r = rr * frac * respira
            for mult, alpha in ((4, 28), (2, 85), (1, 235)):
                a = alpha * (0.6 + 0.4 * energia)
                p.setPen(QPen(self._cor(self.CIANO, a), larg * mult * 0.6))
                p.drawEllipse(c, r, r)
        r = rr * 0.79
        pen = QPen(self._cor(self.CIANO, 170 + 70 * energia), 5.0)
        pen.setCapStyle(Qt.FlatCap)
        pen.setDashPattern([1.2, 2.6])
        pen.setDashOffset(-self.angulo * 0.35)
        p.setPen(pen)
        p.drawEllipse(c, r, r)
        self._nucleo(p, c, rr * 0.34)

    def _formato_mark6(self, p, c, R, energia):
        """Opcao 3: reator triangular classico da Mark VI (triangulo apontando para baixo)."""
        rr = R * RAIO_REATOR
        p.setBrush(Qt.NoBrush)
        for larg, alpha in ((9, 30), (4, 90), (2, 230)):          # anel externo
            p.setPen(QPen(self._cor(self.CIANO, alpha * (0.6 + 0.4 * energia)), larg))
            p.drawEllipse(c, rr, rr)
        p.setPen(QPen(self._cor(self.AZUL, 120), 1.2))            # anel fino interno
        p.drawEllipse(c, rr * 0.9, rr * 0.9)

        def triangulo(raio):
            t = QPainterPath()
            for k in range(3):
                a = math.radians(90 + 120 * k)
                pt = QPointF(c.x() + raio * math.cos(a), c.y() + raio * math.sin(a))
                t.moveTo(pt) if k == 0 else t.lineTo(pt)
            t.closeSubpath()
            return t

        for frac, larg in ((0.80, 1.0), (0.56, 1.0)):             # dois triangulos aninhados
            tri = triangulo(rr * frac)
            for mult, alpha in ((6, 30), (3, 90), (1, 235)):
                p.setPen(QPen(self._cor(self.CIANO, alpha * (0.6 + 0.4 * energia)),
                              larg * 2.2 * mult * 0.7))
                p.drawPath(tri)
        p.setPen(QPen(self._cor(self.AZUL, 150), 1.6))            # raios dos vertices ao anel
        for k in range(3):
            a = math.radians(90 + 120 * k)
            p.drawLine(QPointF(c.x() + rr * 0.80 * math.cos(a), c.y() + rr * 0.80 * math.sin(a)),
                       QPointF(c.x() + rr * 0.90 * math.cos(a), c.y() + rr * 0.90 * math.sin(a)))
        self._nucleo(p, c, rr * (0.26 + 0.015 * math.sin(self._t_anim * 3.0)))

    def _formato_pontilhado(self, p, c, R, energia):
        """Opcao 1 (classica): circulo com LEDs pontilhados e raios espessos."""
        rr = R * RAIO_REATOR
        p.setBrush(Qt.NoBrush)
        for larg, alpha in ((9, 30), (4, 90), (2, 230)):
            p.setPen(QPen(self._cor(self.CIANO, alpha * (0.6 + 0.4 * energia)), larg))
            p.drawEllipse(c, rr, rr)
        for k in range(10):
            ini = -self.angulo * 0.6 + k * 36
            rect = QRectF(c.x() - rr * 0.72, c.y() - rr * 0.72, rr * 1.44, rr * 1.44)
            pen = QPen(self._cor(self.CIANO, 140 + 100 * energia), rr * 0.11)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawArc(rect, int(ini * 16), int(24 * 16))
        nucleo = QRadialGradient(c, rr * 0.42)
        nucleo.setColorAt(0.0, self._misturar(self.CIANO, QColor(255, 255, 255), 0.9))
        nucleo.setColorAt(0.6, self._cor(self.CIANO, 230))
        nucleo.setColorAt(1.0, self._cor(self.AZUL, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(nucleo)
        p.drawEllipse(c, rr * 0.42, rr * 0.42)


# =============================================================
# DIALOGOS
# =============================================================
class DialogoAdicionar(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Adicionar Comando")
        self.setMinimumWidth(480)
        self.palavra = ""
        self.caminho = ""

        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        lay.addWidget(QLabel("Palavra-chave (ex: abrir summa):"))
        self.campo_palavra = QLineEdit()
        self.campo_palavra.setPlaceholderText("abrir summa")
        lay.addWidget(self.campo_palavra)

        lay.addWidget(QLabel("Programa a abrir (.exe, .bat ou qualquer arquivo):"))
        linha = QHBoxLayout()
        self.campo_caminho = QLineEdit()
        self.campo_caminho.setPlaceholderText(r"C:\Programas\Summa\summa.exe")
        btn = QPushButton("Procurar...")
        btn.clicked.connect(self.procurar)
        linha.addWidget(self.campo_caminho, 1)
        linha.addWidget(btn)
        lay.addLayout(linha)

        lay.addWidget(QLabel("Ou um link da internet (comeca com http ou www):"))
        self.campo_url = QLineEdit()
        self.campo_url.setPlaceholderText("https://www.youtube.com")
        lay.addWidget(self.campo_url)

        botoes = QHBoxLayout()
        botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        salvar = QPushButton("Salvar")
        salvar.setDefault(True)
        salvar.clicked.connect(self.salvar)
        botoes.addWidget(cancelar)
        botoes.addWidget(salvar)
        lay.addLayout(botoes)

    def procurar(self):
        arquivo, _ = QFileDialog.getOpenFileName(
            self, "Escolha o programa ou arquivo", "",
            "Programas (*.exe *.bat *.cmd *.py);;Todos os arquivos (*.*)")
        if arquivo:
            self.campo_caminho.setText(os.path.normpath(arquivo))
            if not self.campo_palavra.text().strip():
                nome = os.path.splitext(os.path.basename(arquivo))[0]
                self.campo_palavra.setText("abrir " + nome.lower())

    def salvar(self):
        palavra = self.campo_palavra.text().strip().lower()
        caminho = self.campo_caminho.text().strip().strip('"')
        url = self.campo_url.text().strip()
        if not palavra:
            QMessageBox.warning(self, "Jarvis", "Digite a palavra-chave do comando.")
            return
        if url and caminho:
            QMessageBox.warning(self, "Jarvis", "Preencha so um: o arquivo OU o link da internet.")
            return
        if url:
            if not eh_url(url):
                QMessageBox.warning(self, "Jarvis", "O link precisa comecar com http://, https:// ou www.")
                return
            self.palavra = palavra
            self.caminho = normalizar_url(url)
            self.accept()
            return
        if not caminho or not os.path.exists(caminho):
            QMessageBox.warning(self, "Jarvis", "Escolha um arquivo que exista no computador (ou digite um link).")
            return
        self.palavra = palavra
        self.caminho = os.path.normpath(caminho)
        self.accept()


class DialogoComandos(QDialog):
    def __init__(self, banco, aoremover, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Comandos memorizados")
        self.setMinimumSize(560, 340)
        self.banco = banco
        self.aoremover = aoremover

        lay = QVBoxLayout(self)
        self.lista = QListWidget()
        lay.addWidget(self.lista, 1)

        botoes = QHBoxLayout()
        botoes.addStretch(1)
        remover = QPushButton("Remover selecionado")
        remover.clicked.connect(self.remover)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        botoes.addWidget(remover)
        botoes.addWidget(fechar)
        lay.addLayout(botoes)
        self.atualizar()

    def atualizar(self):
        self.lista.clear()
        for palavra, caminho in sorted(self.banco.dados.items()):
            self.lista.addItem(f"{palavra}   ->   {caminho}")

    def remover(self):
        item = self.lista.currentItem()
        if not item:
            return
        palavra = item.text().split("   ->   ")[0]
        self.banco.remover(palavra)
        self.aoremover(palavra)
        self.atualizar()


# =============================================================
# JANELA PRINCIPAL
# =============================================================
ESTILO = """
QWidget { background-color: #000000; color: #bfefff; font-family: 'Segoe UI'; font-size: 13px; }
QLabel#status { color: #00e5ff; font-size: 14px; font-weight: 600; }
QLineEdit { background: #000000; border: 1px solid #0b4a66; border-radius: 6px;
            padding: 8px 10px; color: #e6fbff; selection-background-color: #00a5c4; }
QLineEdit:focus { border: 1px solid #00e5ff; }
QPushButton { background: #000000; border: 1px solid #00b8d9; border-radius: 6px;
              padding: 8px 14px; color: #00e5ff; font-weight: 600; }
QPushButton:hover { background: #06222e; border-color: #5df0ff; color: #ffffff; }
QPushButton:pressed { background: #00394d; }
QTextEdit { background: #000000; border: 1px solid #0b4a66; border-radius: 6px;
            font-family: Consolas, 'Courier New', monospace; font-size: 12px; padding: 4px; }
QListWidget { background: #000000; border: 1px solid #0b4a66; border-radius: 6px;
              font-family: Consolas, monospace; }
QListWidget::item:selected { background: #0a3347; color: #ffffff; }
QDialog { background-color: #000000; }
QMessageBox { background-color: #000000; }
QMenu { background-color: #02080c; border: 1px solid #00b8d9; padding: 4px; }
QMenu::item { padding: 6px 24px; color: #bfefff; background: transparent; }
QMenu::item:selected { background-color: #06303f; color: #ffffff; }
QMenu::separator { height: 1px; background: #0b4a66; margin: 4px 8px; }
QTabWidget::pane { border: 1px solid #0b4a66; border-radius: 6px; top: -1px; background: #02080c; }
QTabBar::tab { background: #000000; border: 1px solid #0b4a66; border-bottom: none; padding: 8px 12px;
               margin-right: 3px; color: #5fa8c0; font-size: 11px; font-weight: 600;
               border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:selected { background: #06303f; color: #ffffff; border-color: #00e5ff; }
QTabBar::tab:hover { color: #ffffff; }
QComboBox { background: #000000; border: 1px solid #0b4a66; border-radius: 6px; padding: 6px 10px; color: #e6fbff; }
QComboBox:focus { border: 1px solid #00e5ff; }
QComboBox QAbstractItemView { background: #02080c; color: #bfefff; border: 1px solid #00b8d9;
                              selection-background-color: #06303f; }
QProgressBar { border: 1px solid #0b4a66; border-radius: 4px; background: #000000; color: #e6fbff;
               text-align: center; font-size: 10px; }
QProgressBar::chunk { background: #00b8d9; border-radius: 3px; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: #000000; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #0b4a66; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""

CORES_LOG = {
    "info": "#7fdfff", "ok": "#00ffa3", "erro": "#ff5c7a",
    "voz": "#ffd166", "user": "#ffffff",
}


class CentralStark(QDialog):
    """Painel de controle flutuante (nao bloqueia a janela principal), organizado em 3 abas."""

    ESTILO_SECAO = "color: #2f7f99; font-size: 10px; letter-spacing: 3px; font-weight: 600;"
    ESTILO_BTN = "QPushButton { padding: 7px 12px; font-size: 11px; border-radius: 5px; }"
    ESTILO_OPCAO = ("QPushButton { padding: 6px 4px; font-size: 10px; border-radius: 5px; } "
                    "QPushButton:checked { background: #06303f; border: 1px solid #00e5ff; color: #ffffff; } "
                    "QPushButton:disabled { color: #3a5560; border-color: #123; }")
    ESTILO_CARTAO = ("QPushButton { padding: 10px 12px; font-size: 11px; border-radius: 6px; text-align: left; } "
                     "QPushButton:checked { background: #06303f; border: 1px solid #00e5ff; color: #ffffff; }")
    ESTILO_CHECK = "QCheckBox { color: #9fe8ff; font-size: 11px; background: transparent; padding: 4px 0px; }"
    ESTILO_NOTA = "color: #3f7288; font-size: 10px;"

    pedido_baixar = Signal(str)         # id do modelo do catalogo
    pedido_ativar = Signal(str)         # nome do arquivo .gguf
    pedido_cancelar = Signal()
    pedido_importar = Signal()
    pedido_instalar_motor = Signal()

    DESCRICAO_NUCLEO = {
        "simples": "Reator classico, leve. Libera skin, formatos, energia e fundo.",
        "nanites": "Milhares de nanoparticulas 3D. O mouse puxa, empurra e gira a nuvem. "
                   "Peca: \"Jarvis, projete um coracao\".",
        "coracao": "Esfera organica com batimento, orbes em orbita e pulso com a voz do Jarvis.",
        "universo": "Galaxia 3D com CPU, RAM, tarefas e notas recentes do Obsidian.",
    }

    def __init__(self, pai):
        super().__init__(pai)
        self.setObjectName("central")
        self.setWindowTitle("CENTRAL STARK")
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.resize(660, 740)
        self.setMinimumSize(580, 600)
        self.setStyleSheet("QDialog#central { background: #02080c; border: 1px solid #00b8d9; }")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(16, 14, 16, 14)
        raiz.setSpacing(8)
        titulo = QLabel("C E N T R A L   S T A R K")
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("color: #00e5ff; font-size: 16px; font-weight: 700;")
        raiz.addWidget(titulo)
        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        raiz.addWidget(self.abas, 1)

        self._montar_aba_sistema()
        self._montar_aba_nucleos()
        self._montar_aba_ia()

    # ---- pecas comuns --------------------------------------------
    def _pagina(self, rotulo):
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.NoFrame)
        corpo = QWidget()
        lay = QVBoxLayout(corpo)
        lay.setContentsMargins(10, 8, 10, 12)
        lay.setSpacing(8)
        rolagem.setWidget(corpo)
        self.abas.addTab(rolagem, rotulo)
        return lay

    def _secao(self, lay, texto):
        lbl = QLabel(texto)
        lbl.setStyleSheet(self.ESTILO_SECAO)
        lay.addSpacing(6)
        lay.addWidget(lbl)
        linha = QFrame()
        linha.setFixedHeight(1)
        linha.setStyleSheet("background: #0b4a66;")
        lay.addWidget(linha)

    def _botao(self, texto):
        b = QPushButton(texto)
        b.setStyleSheet(self.ESTILO_BTN)
        return b

    def _nota(self, lay, texto):
        n = QLabel(texto)
        n.setWordWrap(True)
        n.setStyleSheet(self.ESTILO_NOTA)
        lay.addWidget(n)
        return n

    def _grupo_exclusivo(self, lay, titulo, pares, estilo=None):
        if titulo:
            rot = QLabel(titulo)
            rot.setStyleSheet("color: #5fa8c0; font-size: 10px;")
            lay.addWidget(rot)
        grupo = QButtonGroup(self)
        grupo.setExclusive(True)
        botoes, linha = {}, QHBoxLayout()
        linha.setSpacing(6)
        for chave, nome in pares:
            b = QPushButton(nome)
            b.setCheckable(True)
            b.setStyleSheet(estilo or self.ESTILO_OPCAO)
            grupo.addButton(b)
            botoes[chave] = b
            linha.addWidget(b, 1)
        lay.addLayout(linha)
        return grupo, botoes

    # ---- aba 1: sistema e aparencia -------------------------------
    def _montar_aba_sistema(self):
        lay = self._pagina("SISTEMA & APARENCIA")
        self._secao(lay, "SISTEMA")
        self.btn_obsidian = self._botao("VINCULAR OBSIDIAN")
        lay.addWidget(self.btn_obsidian)
        linha_cmd = QHBoxLayout()
        linha_cmd.setSpacing(8)
        self.btn_add = self._botao("ADICIONAR COMANDO")
        self.btn_ver = self._botao("VER COMANDOS")
        linha_cmd.addWidget(self.btn_add, 1)
        linha_cmd.addWidget(self.btn_ver, 1)
        lay.addLayout(linha_cmd)
        self.chk_inicio = QCheckBox("Iniciar em segundo plano com o Sistema")
        self.chk_inicio.setToolTip("Abre o Jarvis oculto, na bandeja do relogio, quando voce entrar no computador.\n"
                                   "Windows: Registro | Linux: ~/.config/autostart | Mac: LaunchAgents")
        self.chk_inicio.setStyleSheet(self.ESTILO_CHECK)
        lay.addWidget(self.chk_inicio)

        self._secao(lay, "COR (VALE PARA AS 4 INTERFACES)")
        linha_cor = QHBoxLayout()
        linha_cor.setSpacing(8)
        self.btn_cores = self._botao("  SELETOR DE CORES")
        self.btn_padrao = self._botao("COR PADRAO")
        linha_cor.addWidget(self.btn_cores, 2)
        linha_cor.addWidget(self.btn_padrao, 1)
        lay.addLayout(linha_cor)

        # tudo abaixo so existe para o "Simples Reator" (a janela habilita/oculta este bloco)
        self.lbl_trava = QLabel("Skin, formato do reator, estilo da energia e plano de fundo ficam disponiveis "
                                "somente na interface \"Simples Reator\" (aba Interfaces do Nucleo).")
        self.lbl_trava.setWordWrap(True)
        self.lbl_trava.setStyleSheet("color: #5fa8c0; font-size: 11px; padding: 8px; "
                                     "border: 1px dashed #0b4a66; border-radius: 6px;")
        lay.addSpacing(6)
        lay.addWidget(self.lbl_trava)

        self.grupo_classico = QWidget()
        gl = QVBoxLayout(self.grupo_classico)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(8)
        self._secao(gl, "REATOR CLASSICO")
        self.chk_skin = QCheckBox("Ativar Skin Personalizada")
        self.chk_skin.setToolTip("Mostra a foto reator.webp (ou .png) no centro do Reator")
        self.chk_skin.setStyleSheet(self.ESTILO_CHECK)
        gl.addWidget(self.chk_skin)
        self.lbl_formato = QLabel("Formato do reator (com a skin desligada)")
        self.lbl_formato.setStyleSheet("color: #5fa8c0; font-size: 10px;")
        gl.addWidget(self.lbl_formato)
        self.grupo_formato = QButtonGroup(self)
        self.grupo_formato.setExclusive(True)
        self.btns_formato = {}
        linha_fmt = QHBoxLayout()
        linha_fmt.setSpacing(6)
        for chave, rotulo_btn in FORMATOS:
            b = QPushButton(rotulo_btn.split(None, 1)[1].title())
            b.setCheckable(True)
            b.setToolTip(rotulo_btn)
            b.setStyleSheet(self.ESTILO_OPCAO)
            self.grupo_formato.addButton(b)
            self.btns_formato[chave] = b
            linha_fmt.addWidget(b, 1)
        gl.addLayout(linha_fmt)
        self.grupo_energia, self.btns_energia = self._grupo_exclusivo(
            gl, "Estilo da energia ao redor do nucleo", ENERGIAS)
        self.grupo_fundo, self.btns_fundo = self._grupo_exclusivo(
            gl, "Plano de fundo (fundo.png / fundo_animado.gif na pasta do Jarvis)", FUNDOS)
        lay.addWidget(self.grupo_classico)
        lay.addStretch(1)

    # ---- aba 2: interfaces do nucleo ------------------------------
    def _montar_aba_nucleos(self):
        lay = self._pagina("INTERFACES DO NUCLEO")
        self._secao(lay, "ESCOLHA O NUCLEO (TROCA EM TEMPO REAL)")
        self.grupo_nucleo = QButtonGroup(self)
        self.grupo_nucleo.setExclusive(True)
        self.btns_nucleo = {}
        for i, (chave, nome) in enumerate(NUCLEOS, 1):
            b = QPushButton(f"{i}  ·  {nome.upper()}\n{self.DESCRICAO_NUCLEO[chave]}")
            b.setCheckable(True)
            b.setStyleSheet(self.ESTILO_CARTAO)
            self.grupo_nucleo.addButton(b)
            self.btns_nucleo[chave] = b
            lay.addWidget(b)

        self._secao(lay, "QUALIDADE (NANITES, CORACAO E UNIVERSO)")
        self.grupo_qualidade, self.btns_qualidade = self._grupo_exclusivo(
            lay, None, (("leve", "Leve"), ("normal", "Normal"), ("alta", "Alta")))
        self._nota(lay, "O Jarvis ainda reduz a resolucao sozinho se o PC nao alcancar ~60 FPS.")

        self._secao(lay, "MODO PROJECAO (NANOPARTICULAS)")
        linha = QHBoxLayout()
        linha.setSpacing(8)
        self.ed_projecao = QLineEdit()
        self.ed_projecao.setPlaceholderText("ex.: coracao, foguete, o texto OLA, ou qualquer objeto (precisa de IA)")
        self.btn_projetar = self._botao("PROJETAR")
        self.btn_dispersar = self._botao("DISPERSAR")
        linha.addWidget(self.ed_projecao, 1)
        linha.addWidget(self.btn_projetar)
        linha.addWidget(self.btn_dispersar)
        lay.addLayout(linha)
        self._nota(lay, "Tambem funciona falando ou digitando: \"Jarvis, projete uma estrela\", \"ilustre um carro\", "
                        "\"projete o texto OLA\". Formas conhecidas funcionam offline; objetos desconhecidos usam a IA.")

        self._secao(lay, "CONTROLES DO MOUSE")
        self._nota(lay,
                   "Nanites: mover arrasta a areia; botao esquerdo segurado puxa e gira; direito empurra; roda aproxima.\n"
                   "Coracao: segurar/arrastar puxa as orbes e eleva a energia do campo.\n"
                   "Universo: arrastar gira a galaxia em 3D; roda aproxima. Toque curto pausa o microfone.")
        lay.addStretch(1)

    # ---- aba 3: inteligencia artificial ---------------------------
    def _montar_aba_ia(self):
        lay = self._pagina("INTELIGENCIA ARTIFICIAL")
        self._secao(lay, "MODO DE CONVERSA")
        self.grupo_modo, self.btns_modo = self._grupo_exclusivo(
            lay, None, (("local", "LOCAL (OFFLINE)"), ("online", "ONLINE (API)")), self.ESTILO_CARTAO)
        self.lbl_estado_ia = QLabel("")
        self.lbl_estado_ia.setWordWrap(True)
        self.lbl_estado_ia.setStyleSheet("color: #00e5ff; font-size: 11px; padding: 2px 0;")
        lay.addWidget(self.lbl_estado_ia)

        # --- local ---
        self._secao(lay, "MODELOS LOCAIS (100% DENTRO DO JARVIS, SEM OLLAMA)")
        linha_motor = QHBoxLayout()
        self.lbl_motor = QLabel("")
        self.lbl_motor.setWordWrap(True)
        self.lbl_motor.setStyleSheet("color: #9fe8ff; font-size: 11px;")
        self.btn_motor = self._botao("INSTALAR MOTOR LOCAL")
        self.btn_motor.clicked.connect(self.pedido_instalar_motor.emit)
        linha_motor.addWidget(self.lbl_motor, 1)
        linha_motor.addWidget(self.btn_motor)
        lay.addLayout(linha_motor)
        self.lbl_log_motor = QLabel("")
        self.lbl_log_motor.setStyleSheet(self.ESTILO_NOTA)
        lay.addWidget(self.lbl_log_motor)

        self.corpo_modelos = QVBoxLayout()
        self.corpo_modelos.setSpacing(6)
        lay.addLayout(self.corpo_modelos)
        self._linhas_modelo = {}
        self._quadros_modelo = []
        linha_imp = QHBoxLayout()
        self.btn_importar = self._botao("IMPORTAR ARQUIVO .GGUF")
        self.btn_importar.clicked.connect(self.pedido_importar.emit)
        linha_imp.addWidget(self.btn_importar)
        linha_imp.addStretch(1)
        lay.addLayout(linha_imp)
        self._nota(lay, "Os modelos ficam na pasta models/ (fora do Git). Qwen2.5-3B e o recomendado para a maioria "
                        "dos PCs; use o 1.5B se o computador for bem simples.")

        # --- online ---
        self._secao(lay, "MODELOS ONLINE (APIs)")
        linha_prov = QHBoxLayout()
        rot = QLabel("Provedor ativo")
        rot.setStyleSheet("color: #5fa8c0; font-size: 10px;")
        self.cmb_provedor = QComboBox()
        for chave, nome, _ in PROVEDORES_IA:
            self.cmb_provedor.addItem(nome, chave)
        linha_prov.addWidget(rot)
        linha_prov.addWidget(self.cmb_provedor, 1)
        lay.addLayout(linha_prov)
        self.ed_chave, self.ed_modelo_online = {}, {}
        for chave, nome, padrao in PROVEDORES_IA:
            lbl = QLabel(nome)
            lbl.setStyleSheet("color: #5fa8c0; font-size: 10px;")
            lay.addWidget(lbl)
            linha = QHBoxLayout()
            ek = QLineEdit()
            ek.setEchoMode(QLineEdit.Password)
            ek.setPlaceholderText({"openai": "sk-...", "anthropic": "sk-ant-...", "gemini": "AIza..."}[chave])
            em = QLineEdit()
            em.setPlaceholderText(padrao)
            em.setToolTip("Nome do modelo (deixe vazio para usar o padrao). Edite se o provedor mudar os nomes.")
            linha.addWidget(ek, 3)
            linha.addWidget(em, 2)
            lay.addLayout(linha)
            self.ed_chave[chave], self.ed_modelo_online[chave] = ek, em
        # nomes antigos (v4.0) continuam apontando para os mesmos campos
        self.ed_openai, self.ed_anthropic = self.ed_chave["openai"], self.ed_chave["anthropic"]
        self.btn_chaves = self._botao("SALVAR CHAVES E MODELOS")
        lay.addWidget(self.btn_chaves)
        self._nota(lay, "As chaves ficam so neste PC, no config.json (texto simples). No modo Online suas mensagens "
                        "sao enviadas ao provedor escolhido; no modo Local nada sai do computador.")
        lay.addStretch(1)

    # ---- API usada pela janela -------------------------------------
    def atualizar_modelos(self, itens):
        """itens: [{arquivo, nome, descricao, mb, estado('baixar'|'baixando'|'ativar'|'ativo'), id}]"""
        for quadro_antigo in self._quadros_modelo:
            self.corpo_modelos.removeWidget(quadro_antigo)
            quadro_antigo.setParent(None)
            quadro_antigo.deleteLater()
        self._quadros_modelo = []
        self._linhas_modelo = {}
        for it in itens:
            quadro = QFrame()
            quadro.setStyleSheet("QFrame { border: 1px solid #0b4a66; border-radius: 6px; } "
                                 "QLabel { border: none; }")
            lq = QVBoxLayout(quadro)
            lq.setContentsMargins(10, 8, 10, 8)
            lq.setSpacing(4)
            cab = QHBoxLayout()
            tam = f"  ({it['mb']} MB)" if it.get("mb") else ""
            nome = QLabel(f"<b style='color:#e6fbff'>{html.escape(it['nome'])}</b>"
                          f"<span style='color:#5fa8c0'>{html.escape(tam)}</span>")
            btn = QPushButton()
            btn.setStyleSheet(self.ESTILO_BTN)
            estado = it["estado"]
            btn.setText({"baixar": "BAIXAR MODELO", "baixando": "CANCELAR", "ativar": "ATIVAR", "ativo": "ATIVO ✓"}[estado])
            btn.setEnabled(estado != "ativo")
            if estado == "baixar" and it.get("id"):
                btn.clicked.connect(lambda _=False, i=it["id"]: self.pedido_baixar.emit(i))
            elif estado == "baixando":
                btn.clicked.connect(self.pedido_cancelar.emit)
            elif estado == "ativar":
                btn.clicked.connect(lambda _=False, a=it["arquivo"]: self.pedido_ativar.emit(a))
            cab.addWidget(nome, 1)
            cab.addWidget(btn)
            lq.addLayout(cab)
            if it.get("descricao"):
                d = QLabel(it["descricao"])
                d.setWordWrap(True)
                d.setStyleSheet("color: #5fa8c0; font-size: 10px;")
                lq.addWidget(d)
            barra = QProgressBar()
            barra.setRange(0, 1000)
            barra.setTextVisible(True)
            barra.setFixedHeight(16)
            barra.setVisible(estado == "baixando")
            lq.addWidget(barra)
            self.corpo_modelos.addWidget(quadro)
            self._quadros_modelo.append(quadro)
            self._linhas_modelo[it["arquivo"]] = barra

    def definir_progresso(self, arquivo, baixados, total):
        barra = self._linhas_modelo.get(arquivo)
        if barra is None:
            return
        barra.setVisible(True)
        if total > 0:
            barra.setValue(int(baixados * 1000 / total))
            barra.setFormat(f"{baixados / 1e6:.0f} / {total / 1e6:.0f} MB   %p%".replace("%p%", f"{baixados * 100 // total}%"))
        else:
            barra.setValue(0)
            barra.setFormat(f"{baixados / 1e6:.0f} MB")

    def definir_trava_classica(self, liberado):
        """Regra da Aba 1: as opcoes do reator classico so existem com o 'Simples Reator' ativo."""
        self.grupo_classico.setVisible(liberado)
        self.grupo_classico.setEnabled(liberado)
        self.lbl_trava.setVisible(not liberado)


class JarvisWindow(QWidget):
    # preferencias salvas offline (Vault do Obsidian e cor da energia)
    ARQUIVO_CONFIG = os.path.join(PASTA_DADOS, "config.json")

    ESTILO_MENU = ("QPushButton { background: transparent; border: 1px solid #0b4a66; "
                   "border-radius: 15px; padding: 0px; } "
                   "QPushButton:hover { background: #06222e; border-color: #5df0ff; }")
    ESTILO_COMPACTO = "QPushButton { padding: 4px 6px; font-size: 10px; border-radius: 5px; }"

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"J.A.R.V.I.S. {VERSAO}")
        self.icone = carregar_icone()
        self.setWindowIcon(self.icone)
        self.resize(560, 800)
        self.setMinimumSize(480, 660)
        self.setObjectName("janela")
        # tudo transparente para o fundo (preto, foto ou GIF) pintado pela janela aparecer
        self.setStyleSheet(
            "#janela, #reator, #pilha, #terminal, #janela QLabel { background: transparent; } "
            "#terminal QTextEdit { background: rgba(0, 0, 0, 150); } "
            "#terminal QLineEdit { background: rgba(0, 0, 0, 170); } "
            "QToolTip { background-color: #02080c; color: #bfefff; border: 1px solid #00b8d9; }")
        self._fundo_modo = FUNDO_PADRAO
        self._fundo_pix = None
        self._filme = None

        self.config = self._ler_config()
        self.banco = BancoComandos(ARQUIVO_COMANDOS)
        # o Vault escolhido no botao (config.json) vale mais que a variavel CAMINHO_OBSIDIAN
        vault = self.config.get("obsidian")
        self.cerebro = CerebroObsidian(vault if isinstance(vault, str) and vault else CAMINHO_OBSIDIAN)
        self.ouvinte = None
        self._proc_voz = None
        self._mudo = False
        self._liberando = False
        self._ultimo_erro_rede = 0.0
        self._erro_obsidian_avisado = False
        self._calibracao_logada = False
        self.escuta_pausada = False
        # v5.0: nucleos, IA e projecao
        self.nucleo = "simples"
        self._nucleo_antes = None
        self._falando = False
        self.ia = ia_conversa.GerenteIA(self.config, PASTA_MODELOS)   # le o config.json "ao vivo"
        self._ia_ocupada = False
        self._ia_worker = None
        self._dl = None
        self._dl_ult = None
        self._pip = None
        self._copia = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        # topo: titulo centralizado e, no canto direito, o botao discreto do menu
        titulo = QLabel("J.A.R.V.I.S.")
        fonte = QFont("Segoe UI", 22, QFont.Bold)
        fonte.setLetterSpacing(QFont.AbsoluteSpacing, 8)
        titulo.setFont(fonte)
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("color: #00e5ff;")
        sub = QLabel("JUST A RATHER VERY INTELLIGENT SYSTEM")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #2f7f99; font-size: 10px;")
        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        coluna.addWidget(titulo)
        coluna.addWidget(sub)

        self.btn_menu = QPushButton()
        self.btn_menu.setFixedSize(30, 30)
        self.btn_menu.setToolTip("Central Stark")
        self.btn_menu.setStyleSheet(self.ESTILO_MENU)
        self._montar_icone_menu()
        self.btn_menu.clicked.connect(self.abrir_central)

        topo = QHBoxLayout()
        topo.addSpacing(30)          # equilibra o botao, para o titulo ficar centralizado
        topo.addLayout(coluna, 1)
        topo.addWidget(self.btn_menu, 0, Qt.AlignTop)
        lay.addLayout(topo)

        self.reator = ReatorArc(self.config.get("cor"))
        self.reator.setObjectName("reator")
        self.reator.clicado.connect(self.alternar_pausa)
        self.nucleos = {"simples": self.reator}
        self.pilha = QStackedWidget()
        self.pilha.setObjectName("pilha")
        self.pilha.addWidget(self.reator)
        lay.addWidget(self.pilha, 1)

        self.lbl_status = QLabel("INICIANDO...")
        self.lbl_status.setObjectName("status")
        self.lbl_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_status)

        # terminal inteligente (digitacao + logs): some com fade quando o mouse sai de perto
        self.terminal = QWidget()
        self.terminal.setObjectName("terminal")
        lt = QVBoxLayout(self.terminal)
        lt.setContentsMargins(0, 0, 0, 0)
        lt.setSpacing(10)
        linha = QHBoxLayout()
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Ou digite um comando, senhor...")
        self.entrada.returnPressed.connect(self.enviar_texto)
        btn_enviar = QPushButton("ENVIAR")
        btn_enviar.clicked.connect(self.enviar_texto)
        linha.addWidget(self.entrada, 1)
        linha.addWidget(btn_enviar)
        lt.addLayout(linha)

        self.logbox = QTextEdit()
        self.logbox.setReadOnly(True)
        self.logbox.setFixedHeight(150)
        lt.addWidget(self.logbox)
        lay.addWidget(self.terminal)

        self.efeito_terminal = QGraphicsOpacityEffect(self.terminal)
        self.efeito_terminal.setOpacity(1.0)
        self.terminal.setGraphicsEffect(self.efeito_terminal)
        self.anim_terminal = QPropertyAnimation(self.efeito_terminal, b"opacity", self)
        self.anim_terminal.setEasingCurve(QEasingCurve.InOutQuad)
        self._terminal_visivel = True
        self._terminal_ate = time.time() + 5.0      # comeca visivel por 5 s
        self._timer_sensor = QTimer(self)
        self._timer_sensor.timeout.connect(self._sensor_terminal)
        self._timer_sensor.start(80)

        # Central Stark (painel de controle aberto pelo botao do topo)
        self.central = CentralStark(self)
        self.central.btn_obsidian.clicked.connect(self.vincular_obsidian)
        self.central.btn_add.clicked.connect(self.adicionar_comando)
        self.central.btn_ver.clicked.connect(self.ver_comandos)
        self.central.btn_cores.clicked.connect(self.mudar_cor)
        self.central.btn_padrao.clicked.connect(self.restaurar_cor)
        self.central.btn_chaves.clicked.connect(self.salvar_chaves)
        self._atualizar_icone_cor()

        # skin e formato salvos no config.json (valores invalidos caem no padrao)
        skin = self.config.get("skin", True)
        formato = self.config.get("formato")
        self.reator.definir_skin(skin if isinstance(skin, bool) else True)
        self.reator.definir_formato(formato if isinstance(formato, str) else FORMATO_PADRAO)
        self.central.chk_skin.setChecked(self.reator.skin_ativa)
        self.central.btns_formato[self.reator.formato].setChecked(True)
        self.central.chk_skin.toggled.connect(self.alternar_skin)
        for chave, botao in self.central.btns_formato.items():
            botao.clicked.connect(lambda _=False, k=chave: self.escolher_formato(k))
        self._atualizar_menu_formato()

        # estilo da energia e plano de fundo (valores invalidos caem no padrao)
        energia = self.config.get("energia")
        energia = energia if energia in dict(ENERGIAS) else ENERGIA_PADRAO
        self.reator.definir_estilo_energia(energia)
        self.central.btns_energia[energia].setChecked(True)
        for chave, botao in self.central.btns_energia.items():
            botao.clicked.connect(lambda _=False, k=chave: self.escolher_energia(k))
        fundo = self.config.get("fundo")
        fundo = fundo if fundo in dict(FUNDOS) else FUNDO_PADRAO
        modo = self.aplicar_fundo(fundo, avisar=False)
        self.central.btns_fundo[modo].setChecked(True)
        for chave, botao in self.central.btns_fundo.items():
            botao.clicked.connect(lambda _=False, k=chave: self.escolher_fundo(k))
        self._fundo_pendente = fundo if modo != fundo else None

        # v5.0: aba Interfaces do Nucleo e aba IA
        qual = self.config.get("qualidade")
        self.central.btns_qualidade[qual if qual in ("leve", "normal", "alta") else "normal"].setChecked(True)
        for chave, botao in self.central.btns_nucleo.items():
            botao.clicked.connect(lambda _=False, k=chave: self.trocar_nucleo(k))
        for nome, botao in self.central.btns_qualidade.items():
            botao.clicked.connect(lambda _=False, n=nome: self.escolher_qualidade(n))
        self.central.btn_projetar.clicked.connect(self._projetar_do_painel)
        self.central.ed_projecao.returnPressed.connect(self._projetar_do_painel)
        self.central.btn_dispersar.clicked.connect(self._dispersar)
        self._ia_inicial()
        self._montar_aba_ia()
        salvo = self.config.get("nucleo")
        self.trocar_nucleo(salvo if salvo in dict(NUCLEOS) else "simples", salvar=False, avisar=False)

        # vigia o fim da fala do Jarvis para religar o microfone
        self._timer_voz = QTimer(self)
        self._timer_voz.timeout.connect(self._checar_voz)
        self._timer_voz.start(150)

        self.log("Sistemas online. Bem-vindo, senhor.", "ok")
        if self.banco.aviso:
            self.log(self.banco.aviso, "erro")
        if self.reator.imagem is None:
            self.log("Foto do reator nao encontrada (reator.webp ou .png na pasta do Jarvis): "
                     "usando o reator desenhado em codigo.", "info")
        if self.cerebro.ativo:
            self.log(f"Cerebro Obsidian ligado: {self.cerebro.base}", "ok")
        else:
            self.log("Obsidian desligado: clique em VINCULAR OBSIDIAN e escolha a pasta "
                     "do seu Vault.", "info")
        if self._fundo_pendente:
            self.log("Plano de fundo salvo nao encontrado (fundo.png / fundo_animado.gif): "
                     "usando fundo preto.", "info")
        n = len(self.banco.dados)
        if n:
            self.log(f"{n} comando(s) carregado(s) de comandos.json.", "info")
        else:
            self.log("Nenhum comando memorizado. Clique em ADICIONAR COMANDO.", "info")
        self.entrada.setFocus()

        self._montar_bandeja()
        QTimer.singleShot(400, self.preparar_voz)

    # ---- config.json (preferencias offline) ---------------------
    def _ler_config(self):
        try:
            with open(self.ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
                dados = json.load(f)
            return dados if isinstance(dados, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _salvar_config(self, **mudancas):
        """Atualiza so as chaves informadas e grava de forma segura (arquivo temporario)."""
        self.config.update(mudancas)
        tmp = self.ARQUIVO_CONFIG + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.ARQUIVO_CONFIG)

    # ---- botao VINCULAR OBSIDIAN --------------------------------
    def vincular_obsidian(self):
        inicio = self.cerebro.vault if self.cerebro.ativo else os.path.expanduser("~")
        pasta = QFileDialog.getExistingDirectory(
            self, "Escolha a pasta do seu Vault do Obsidian", inicio)
        if not pasta:
            return
        pasta = os.path.normpath(pasta)
        try:
            self._salvar_config(obsidian=pasta)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
            return
        self.cerebro = CerebroObsidian(pasta)
        self._erro_obsidian_avisado = False
        self._anotar_obsidian(self.cerebro._garantir_hub)   # cria a nota-nucleo ja de cara
        self.log(f"Vault do Obsidian vinculado e salvo no config.json: {pasta}", "ok")
        if not os.path.isdir(os.path.join(pasta, ".obsidian")):
            self.log("Aviso: nao achei a pasta .obsidian aqui. Confira se esta e a raiz do "
                     "Vault (a pasta que voce abre no Obsidian).", "info")
        self.status("OBSIDIAN VINCULADO")
        self._pulsar()
        self._idle_depois()

    # ---- menu flutuante (botao do topo) -------------------------
    def _montar_icone_menu(self):
        """Triangulo para baixo desenhado por codigo (nao depende de fonte com o simbolo)."""
        pix = QPixmap(18, 18)
        pix.fill(QColor(0, 0, 0, 0))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        tri = QPainterPath()
        tri.moveTo(3.0, 5.0)
        tri.lineTo(15.0, 5.0)
        tri.lineTo(9.0, 14.5)
        tri.closeSubpath()
        p.setBrush(Qt.NoBrush)
        pen = QPen(QColor(0, 229, 255), 2.0)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPath(tri)
        p.end()
        self.btn_menu.setIcon(QIcon(pix))
        self.btn_menu.setIconSize(pix.size())

    def abrir_central(self):
        self.central.show()
        self.central.raise_()
        self.central.activateWindow()

    # ---- terminal inteligente (fade-in / fade-out) --------------
    def _sensor_terminal(self):
        """Mostra o terminal com o mouse por perto (ou digitando); some quando o mouse sai."""
        ponto = self.mapFromGlobal(QCursor.pos())
        limite = self.terminal.geometry().top() - 40
        perto = self.rect().contains(ponto) and ponto.y() >= limite
        digitando = self.entrada.hasFocus() and bool(self.entrada.text())
        self._mostrar_terminal(perto or digitando or time.time() < self._terminal_ate)

    def _mostrar_terminal(self, visivel):
        if visivel == self._terminal_visivel:
            return
        self._terminal_visivel = visivel
        self.anim_terminal.stop()
        self.anim_terminal.setDuration(300 if visivel else 500)
        self.anim_terminal.setStartValue(self.efeito_terminal.opacity())
        self.anim_terminal.setEndValue(1.0 if visivel else 0.0)
        self.anim_terminal.start()

    # ---- nucleos (interfaces) ---------------------------------------
    def _obter_nucleo(self, chave):
        """Cria a interface na primeira vez que ela e escolhida (as outras nao gastam memoria nem CPU)."""
        w = self.nucleos.get(chave)
        if w is None:
            qual = self.config.get("qualidade")
            w = CLASSES_NUCLEO[chave](self.reator.cor_base, qual if qual in ("leve", "normal", "alta") else "normal")
            w.setObjectName("reator")
            w.clicado.connect(self.alternar_pausa)
            w.ouvindo, w.pausado = self.reator.ouvindo, self.reator.pausado
            self.pilha.addWidget(w)
            self.nucleos[chave] = w
        if chave == "universo":
            w.definir_vault(self.cerebro.vault if self.cerebro.ativo else "")
        return w

    def trocar_nucleo(self, chave, salvar=True, avisar=True, auto=False):
        """Troca a interface do nucleo em tempo real. 'auto' = troca temporaria feita pelo Jarvis (projecao)."""
        if chave not in dict(NUCLEOS):
            chave = "simples"
        if not auto:
            self._nucleo_antes = None
        w = self.reator if chave == "simples" else self._obter_nucleo(chave)
        w.ouvindo, w.pausado = self.reator.ouvindo, self.reator.pausado
        w.definir_falando(self._falando)
        self.pilha.setCurrentWidget(w)
        self.nucleo = chave
        if self._filme is not None:                 # GIF de fundo so anima no Simples Reator
            self._filme.setPaused(chave != "simples")
        self.update()
        self.central.btns_nucleo[chave].setChecked(True)
        self.central.definir_trava_classica(chave == "simples")
        for botao in self.central.btns_qualidade.values():
            botao.setEnabled(chave != "simples")
        self._atualizar_menu_formato()
        if salvar:
            try:
                self._salvar_config(nucleo=chave)
            except OSError as erro:
                self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        if avisar:
            self.log(f"Interface do nucleo: {dict(NUCLEOS)[chave]}.", "ok")

    def escolher_qualidade(self, nome):
        try:
            self._salvar_config(qualidade=nome)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        for chave, w in self.nucleos.items():
            if chave != "simples":
                w.definir_qualidade(nome)
        self.log(f"Qualidade das interfaces: {nome}.", "ok")

    def _aplicar_cor(self, cor):
        """Uma unica cor vale para o reator e para as 3 outras interfaces (None = cor padrao)."""
        self.reator.definir_cor(cor)
        for chave, w in self.nucleos.items():
            if chave != "simples":
                w.definir_cor(self.reator.cor_base)

    def _pulsar(self, forca=1.0):
        for w in self.nucleos.values():
            w.pulsar(forca)

    def _definir_estado_nucleos(self, **campos):
        for w in self.nucleos.values():
            for nome, valor in campos.items():
                setattr(w, nome, valor)

    # ---- projecao (nanoparticulas formam ilustracoes) ----------------
    def _tratar_projecao(self, frase):
        """True se a frase era um pedido de projecao (e ja foi tratado)."""
        r = projecao.interpretar(frase)
        if r is None:
            return False
        nanites = self.nucleos.get("nanites")
        if r[0] == "dispersar":
            if nanites is None or nanites.motor.modo != "proj":
                return False                       # "desfazer" numa conversa comum nao e pedido de projecao
            self._dispersar()
            return True
        if r[0] == "pontos":
            self._projetar(r[1], r[2])
        else:
            self._desenhar_com_ia(r[1])
        return True

    def _projetar(self, pontos, rotulo):
        if self.nucleo != "nanites":
            self._nucleo_antes = self.nucleo
            self.trocar_nucleo("nanites", salvar=False, avisar=False, auto=True)
        self.nucleos["nanites"].projetar(pontos)
        self.log(f"Projetando: {rotulo}.", "ok")
        self.status("PROJETANDO")
        self.falar("Projetando, senhor.")
        self._idle_depois(2500)

    def _dispersar(self):
        w = self.nucleos.get("nanites")
        if w is not None:
            w.dispersar()
            self.log("Projecao desfeita.", "info")

    def _desenhar_com_ia(self, objeto):
        pronto, motivo = self.ia.estado()
        if not pronto:
            nomes = ", ".join(sorted(projecao.FORMAS))
            self.log(f"Nao conheco '{objeto}' offline. Formas que sei projetar: {nomes}. "
                     "Configure uma IA na Central Stark para eu desenhar qualquer objeto.", "info")
            self.status("OBJETO DESCONHECIDO")
            self._idle_depois()
            return
        if self._ia_ocupada:
            self.log("Ainda estou ocupado com o pedido anterior, senhor.", "info")
            return
        self._ia_ocupada = True
        self.status("DESENHANDO...")
        w = DesenhoWorker(self.ia, objeto, self)
        w.pronto.connect(self._desenho_pronto)
        w.erro.connect(self._ia_erro)
        self._ia_worker = w
        w.start()

    def _desenho_pronto(self, pontos, objeto):
        self._ia_ocupada = False
        if pontos is None:
            self.log(f"A IA nao devolveu um desenho utilizavel de '{objeto}'. Tente de novo ou use outro modelo.", "erro")
            self.status("DESENHO FALHOU")
            self._idle_depois()
            return
        self._projetar(pontos, objeto)

    def _projetar_do_painel(self):
        texto = self.central.ed_projecao.text().strip()
        if not texto:
            return
        f = projecao.sem_acento(texto)
        frase = texto if any(f.startswith(g) for g in projecao.GATILHOS) else "projete " + texto
        if not self._tratar_projecao(frase):
            self.log("Nao entendi o que projetar.", "erro")

    # ---- conversa com a IA -------------------------------------------
    def _perguntar_ia(self, texto):
        pronto, motivo = self.ia.estado()
        if not pronto:
            self.log(motivo, "erro")
            self.status("IA NAO CONFIGURADA")
            self._idle_depois()
            return
        if self._ia_ocupada:
            self.log("Ainda estou pensando na pergunta anterior, senhor.", "info")
            return
        self._ia_ocupada = True
        self.status("PENSANDO...")
        self._pulsar(0.5)
        w = ConversaWorker(self.ia, texto, self)
        w.resposta.connect(self._ia_respondeu)
        w.erro.connect(self._ia_erro)
        self._ia_worker = w
        w.start()

    def _ia_respondeu(self, pergunta, resposta):
        self._ia_ocupada = False
        self.log(resposta, "voz")
        self.status("RESPOSTA PRONTA")
        self._pulsar(0.8)
        self.falar(ia_conversa.texto_para_fala(resposta))
        self._idle_depois(2500)

    def _ia_erro(self, msg):
        self._ia_ocupada = False
        self.log(msg, "erro")
        self.status("ERRO NA IA")
        self._idle_depois()

    # ---- aba Inteligencia Artificial ---------------------------------
    def _ia_inicial(self):
        """Primeira execucao: se ja ha um .gguf na pasta (ex.: baixado pelo instalador) e nenhum ativo, ativa-o."""
        arquivos = [f for f in ia_modelos.listar_gguf(PASTA_MODELOS)
                    if ia_modelos.arquivo_gguf_valido(os.path.join(PASTA_MODELOS, f))]
        atual = self.config.get("ia_modelo_local")
        if arquivos and not (isinstance(atual, str) and atual in arquivos):
            preferido = next((m.arquivo for m in ia_modelos.CATALOGO if m.arquivo in arquivos), arquivos[0])
            try:
                self._salvar_config(ia_modelo_local=preferido)
            except OSError:
                pass

    def _montar_aba_ia(self):
        c = self.central
        chaves = self.config.get("api")
        chaves = chaves if isinstance(chaves, dict) else {}
        mods = self.config.get("ia_modelos_online")
        mods = mods if isinstance(mods, dict) else {}
        for chave in c.ed_chave:
            if isinstance(chaves.get(chave), str):
                c.ed_chave[chave].setText(chaves[chave])
            if isinstance(mods.get(chave), str):
                c.ed_modelo_online[chave].setText(mods[chave])
        c.btns_modo[self.ia.modo()].setChecked(True)
        c.cmb_provedor.setCurrentIndex(max(0, c.cmb_provedor.findData(self.ia.provedor())))
        for modo, botao in c.btns_modo.items():
            botao.clicked.connect(lambda _=False, m=modo: self.definir_modo_ia(m))
        c.cmb_provedor.currentIndexChanged.connect(self.definir_provedor)
        c.pedido_baixar.connect(self.baixar_modelo)
        c.pedido_ativar.connect(self.ativar_modelo)
        c.pedido_cancelar.connect(self.cancelar_download)
        c.pedido_importar.connect(self.importar_gguf)
        c.pedido_instalar_motor.connect(self.instalar_motor)
        self._atualizar_aba_ia()

    def _atualizar_aba_ia(self):
        c = self.central
        pronto, desc = self.ia.estado()
        c.lbl_estado_ia.setText(("●  PRONTO  —  " if pronto else "○  ") + desc)
        c.lbl_estado_ia.setStyleSheet("color: %s; font-size: 11px; padding: 2px 0;" % ("#00ffa3" if pronto else "#ffd166"))
        instalado = ia_conversa.llama_disponivel()
        busy = self._pip is not None and self._pip.isRunning()
        if instalado:
            c.lbl_motor.setText("Motor local (llama-cpp-python) embutido e pronto ✓" if CONGELADO else
                                "Motor local (llama-cpp-python) instalado ✓")
        elif CONGELADO:
            motivo = ia_conversa.llama_erro()
            c.lbl_motor.setText("O motor local nao carregou neste executavel" + (f" ({motivo})" if motivo else
                                " (nao esta no pacote)") + ". Um app empacotado nao instala pacotes: gere o build de novo "
                                "com o build_exe.bat/build_appimage.sh mais recentes ou use o modo Online.")
        else:
            c.lbl_motor.setText("Motor local (llama-cpp-python) NAO instalado — necessario para rodar os .gguf.")
        c.btn_motor.setVisible(not instalado and not CONGELADO)    # empacotado: nao existe pip, o botao some
        c.btn_motor.setEnabled(not busy)
        ativo = self.config.get("ia_modelo_local")
        ativo = ativo if isinstance(ativo, str) else ""
        itens, vistos = [], set()
        for m in ia_modelos.CATALOGO:
            vistos.add(m.arquivo)
            baixando = self._dl is not None and self._dl.isRunning() and self._dl.modelo.id == m.id
            valido = ia_modelos.esta_baixado(m, PASTA_MODELOS) and ia_modelos.arquivo_gguf_valido(
                ia_modelos.caminho_modelo(m, PASTA_MODELOS))
            estado = "baixando" if baixando else ("ativo" if valido and m.arquivo == ativo else
                                                  "ativar" if valido else "baixar")
            nome = m.nome + ("  ★ recomendado" if m is ia_modelos.CATALOGO[0] else "")
            itens.append({"arquivo": m.arquivo, "nome": nome, "descricao": m.descricao, "mb": m.tamanho_mb,
                          "estado": estado, "id": m.id})
        for arq in ia_modelos.listar_gguf(PASTA_MODELOS):
            if arq not in vistos and ia_modelos.arquivo_gguf_valido(os.path.join(PASTA_MODELOS, arq)):
                itens.append({"arquivo": arq, "nome": arq, "descricao": "Arquivo local (importado).", "mb": 0,
                              "estado": "ativo" if arq == ativo else "ativar", "id": None})
        c.atualizar_modelos(itens)
        if self._dl_ult:
            c.definir_progresso(*self._dl_ult)

    def definir_modo_ia(self, modo):
        try:
            self._salvar_config(ia_modo=modo)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        self.log("IA em modo LOCAL (offline)." if modo == "local" else "IA em modo ONLINE (API).", "ok")
        self._atualizar_aba_ia()

    def definir_provedor(self, _indice=0):
        prov = self.central.cmb_provedor.currentData()
        if prov:
            try:
                self._salvar_config(ia_provedor=prov)
            except OSError as erro:
                self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
            self._atualizar_aba_ia()

    def salvar_chaves(self):
        chaves, mods = {}, {}
        for chave in self.central.ed_chave:
            valor = self.central.ed_chave[chave].text().strip()
            if valor:
                chaves[chave] = valor
            nome_mod = self.central.ed_modelo_online[chave].text().strip()
            if nome_mod:
                mods[chave] = nome_mod
        try:
            for nome, dados in (("api", chaves), ("ia_modelos_online", mods)):
                if dados:
                    self.config[nome] = dados
                else:
                    self.config.pop(nome, None)
            self._salvar_config()
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
            return
        if chaves:
            self.log("Chaves salvas: " + ", ".join(ia_conversa.NOMES_PROVEDOR[n] for n in chaves) + ".", "ok")
        else:
            self.log("Chaves removidas do config.json.", "ok")
        self._atualizar_aba_ia()

    def baixar_modelo(self, ident):
        if self._dl is not None and self._dl.isRunning():
            self.log("Ja ha um download em andamento. Aguarde ou cancele.", "info")
            return
        m = ia_modelos.achar_modelo(ident)
        if m is None:
            return
        self.log(f"Baixando {m.nome} (~{m.tamanho_mb} MB) para a pasta models/ ...", "info")
        self._dl_ult = None
        self._dl = DownloadWorker(m, PASTA_MODELOS, self)
        self._dl.progresso.connect(lambda b, t, a=m.arquivo: self._dl_progresso(a, b, t))
        self._dl.pronto.connect(self._dl_pronto)
        self._dl.erro.connect(self._dl_erro)
        self._dl.start()
        self._atualizar_aba_ia()

    def _dl_progresso(self, arquivo, baixados, total):
        self._dl_ult = (arquivo, baixados, total)
        self.central.definir_progresso(arquivo, baixados, total)

    def _dl_pronto(self, caminho):
        self._dl_ult = None
        self.log(f"Modelo baixado: {os.path.basename(caminho)}", "ok")
        ativo = self.config.get("ia_modelo_local")
        if not (isinstance(ativo, str) and ativo and os.path.isfile(os.path.join(PASTA_MODELOS, ativo))):
            self.ativar_modelo(os.path.basename(caminho))
        else:
            self._atualizar_aba_ia()
        if not ia_conversa.llama_disponivel():
            self.log("Falta instalar o motor local: Central Stark > Inteligencia Artificial > INSTALAR MOTOR LOCAL.", "info")

    def _dl_erro(self, msg):
        self._dl_ult = None
        self.log(msg, "erro")
        self._atualizar_aba_ia()

    def cancelar_download(self):
        if self._dl is not None and self._dl.isRunning():
            self._dl.cancelar()

    def ativar_modelo(self, arquivo):
        ia_conversa.descarregar_local()          # libera a memoria do modelo anterior
        try:
            self._salvar_config(ia_modelo_local=arquivo)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        self.log(f"Modelo local ativo: {arquivo}", "ok")
        self._atualizar_aba_ia()

    def importar_gguf(self):
        origem, _ = QFileDialog.getOpenFileName(self.central, "Escolha um modelo .gguf", os.path.expanduser("~"),
                                                "Modelos GGUF (*.gguf)")
        if not origem:
            return
        if not ia_modelos.arquivo_gguf_valido(origem):
            self.log("Esse arquivo nao parece um modelo GGUF valido.", "erro")
            return
        destino = os.path.join(PASTA_MODELOS, os.path.basename(origem))
        if os.path.abspath(origem) == os.path.abspath(destino):
            self.ativar_modelo(os.path.basename(origem))
            return
        self.log("Copiando o modelo para a pasta models/ (arquivos grandes demoram um pouco)...", "info")
        self._copia = CopiaWorker(origem, destino, self)
        self._copia.pronto.connect(lambda c: (self.log("Modelo importado.", "ok"), self.ativar_modelo(os.path.basename(c))))
        self._copia.erro.connect(lambda m: self.log(m, "erro"))
        self._copia.start()

    def instalar_motor(self):
        if self._pip is not None and self._pip.isRunning():
            return
        self.log("Instalando o motor local (llama-cpp-python). Pode levar alguns minutos...", "info")
        self._pip = PipWorker(self)
        self._pip.linha.connect(lambda t: self.central.lbl_log_motor.setText(t))
        self._pip.pronto.connect(self._motor_instalado)
        self._pip.erro.connect(self._motor_erro)
        self._pip.start()
        self._atualizar_aba_ia()

    def _motor_instalado(self):
        self.central.lbl_log_motor.setText("")
        self.log("Motor local instalado.", "ok")
        self._atualizar_aba_ia()

    def _motor_erro(self, msg):
        self.central.lbl_log_motor.setText("")
        self.log(msg, "erro")
        self._atualizar_aba_ia()

    # ---- bandeja do sistema e inicio com o sistema ---------------
    def _montar_bandeja(self):
        self.tray = None
        self._saindo = False
        self._encerrado = False
        self._aviso_bandeja = False
        self._servidor = None
        self._segundo_plano = inicio_automatico_ativo()
        self.central.chk_inicio.setChecked(self._segundo_plano)
        self.central.chk_inicio.toggled.connect(self.alternar_inicio)
        if self._segundo_plano:
            try:
                definir_inicio_automatico(True)     # renova o caminho (pasta ou venv que mudou)
            except Exception:
                pass
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.icone, self)
        self.menu_bandeja = QMenu()
        self.menu_bandeja.addAction("Abrir Jarvis").triggered.connect(lambda _=False: self.mostrar_janela())
        self.menu_bandeja.addAction("Pausar / retomar escuta").triggered.connect(
            lambda _=False: self.alternar_pausa())
        self.menu_bandeja.addAction("Central Stark").triggered.connect(lambda _=False: self.abrir_central())
        self.menu_bandeja.addSeparator()
        self.menu_bandeja.addAction("Sair").triggered.connect(lambda _=False: self.sair_de_vez())
        self.tray.setContextMenu(self.menu_bandeja)
        self.tray.setToolTip(f"J.A.R.V.I.S. {VERSAO}")
        self.tray.activated.connect(self._bandeja_clicada)
        self.tray.show()

    def _bandeja_clicada(self, motivo):
        if motivo in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self.mostrar_janela()

    def mostrar_janela(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def alternar_inicio(self, ativa):
        try:
            definir_inicio_automatico(ativa)
        except Exception as erro:
            self.log(f"Nao foi possivel {'ativar' if ativa else 'desativar'} o inicio com o sistema: {erro}", "erro")
            self.central.chk_inicio.blockSignals(True)
            self.central.chk_inicio.setChecked(not ativa)
            self.central.chk_inicio.blockSignals(False)
            return
        self._segundo_plano = bool(ativa)
        if ativa:
            self.log("Inicio com o sistema ativado: o Jarvis abrira oculto, na bandeja do relogio.", "ok")
            if self.tray is None:
                self.log("Sua area de trabalho nao tem bandeja do sistema: a janela abrira normalmente.", "info")
        else:
            self.log("Inicio com o sistema desativado.", "ok")

    def sair_de_vez(self):
        """Fecha o Jarvis por completo (menu da bandeja)."""
        self._saindo = True
        self._encerrar()
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()

    def _encerrar(self):
        if self._encerrado:
            return
        self._encerrado = True
        if self._dl is not None and self._dl.isRunning():
            self._dl.cancelar()
            self._dl.wait(2000)
        if self.ouvinte and self.ouvinte.isRunning():
            self.ouvinte.parar()
            self.ouvinte.wait(1500)
        if self._proc_voz and self._proc_voz.poll() is None:
            self._proc_voz.terminate()

    def _atualizar_menu_formato(self):
        """Os formatos so valem com a skin desligada (ou sem foto na pasta)."""
        livre = self.nucleo == "simples" and not self.reator.skin_visivel
        for botao in self.central.btns_formato.values():
            botao.setEnabled(livre)

    def alternar_skin(self, ativa):
        self.reator.definir_skin(ativa)
        try:
            self._salvar_config(skin=bool(ativa))
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        if ativa and self.reator.imagem is None:
            self.log("Skin ativada, mas nao achei reator.webp (ou .png) na pasta do Jarvis. "
                     "Mostrando o reator desenhado em codigo.", "info")
        else:
            self.log("Skin personalizada ativada." if ativa else
                     "Skin desligada: reator desenhado em codigo.", "ok")
        self._atualizar_menu_formato()

    def escolher_energia(self, chave):
        self.reator.definir_estilo_energia(chave)
        try:
            self._salvar_config(energia=chave)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        self.log(f"Estilo da energia: {dict(ENERGIAS)[chave]}.", "ok")

    def aplicar_fundo(self, chave, avisar=True):
        """Troca o plano de fundo. Devolve o modo realmente aplicado
        (cai em 'preto' se o arquivo nao existir ou nao abrir)."""
        if self._filme is not None:
            self._filme.stop()
            self._filme = None
        self._fundo_pix = None
        modo = FUNDO_PADRAO
        if chave == "foto":
            caminho = achar_arquivo("fundo.png", "fundo.jpg", "fundo.jpeg", "fundo.webp")
            pix = QPixmap(caminho) if caminho else None
            if pix is not None and not pix.isNull():
                self._fundo_pix, modo = pix, "foto"
            elif avisar:
                self.log("Nao achei fundo.png na pasta do Jarvis. Salve a imagem la com esse nome.", "erro")
        elif chave == "animado":
            caminho = achar_arquivo("fundo_animado.gif")
            filme = QMovie(caminho) if caminho else None
            if filme is not None and filme.isValid():
                filme.finished.connect(filme.start)               # repete em loop
                filme.frameChanged.connect(lambda _=0: self.update())
                filme.start()
                self._filme, modo = filme, "animado"
            elif avisar:
                self.log("Nao achei fundo_animado.gif na pasta do Jarvis. Salve o GIF la com esse nome.", "erro")
        self._fundo_modo = modo
        self.update()
        return modo

    def escolher_fundo(self, chave):
        modo = self.aplicar_fundo(chave)
        self.central.btns_fundo[modo].setChecked(True)            # se falhou, marca 'Preto'
        try:
            self._salvar_config(fundo=modo)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        if modo == chave:
            self.log(f"Plano de fundo: {dict(FUNDOS)[modo]}.", "ok")

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0))                  # preto puro (padrao)
        fonte = None
        if self.nucleo != "simples":
            fonte = None                                          # outras interfaces: sempre fundo preto
        elif self._fundo_modo == "foto":
            fonte = self._fundo_pix
        elif self._fundo_modo == "animado" and self._filme is not None:
            fonte = self._filme.currentPixmap()
        if fonte is not None and not fonte.isNull():
            larg, alt = float(self.width()), float(self.height())
            pw, ph = float(fonte.width()), float(fonte.height())
            k = max(larg / pw, alt / ph)                          # preenche a janela (corta o excesso)
            sw, sh = larg / k, alt / k
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(0, 0, larg, alt), fonte,
                         QRectF((pw - sw) / 2, (ph - sh) / 2, sw, sh))
            p.fillRect(self.rect(), QColor(0, 0, 0, FUNDO_ESCURECER))   # escurece para o texto ler bem
        p.end()

    def escolher_formato(self, chave):
        self.reator.definir_formato(chave)
        try:
            self._salvar_config(formato=chave)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o config.json: {erro}", "erro")
        self.log(f"Formato do reator: {dict(FORMATOS)[chave].split(None, 1)[1].title()}.", "ok")

    def _atualizar_icone_cor(self):
        """Icone de paleta (desenhado por codigo); a bolinha de baixo mostra a cor atual."""
        pix = QPixmap(24, 24)
        pix.fill(QColor(0, 0, 0, 0))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(8, 30, 42))
        p.setPen(QPen(QColor(0, 229, 255), 1.5))
        p.drawEllipse(QRectF(1.5, 3.0, 21.0, 18.0))                  # corpo da paleta
        p.setPen(Qt.NoPen)
        for x, y, cor in ((7.0, 9.0, QColor(255, 90, 90)), (12.0, 6.5, QColor(255, 210, 80)),
                          (17.0, 9.0, QColor(90, 220, 120)), (6.5, 15.0, self.reator.cor_base)):
            p.setBrush(cor)
            p.drawEllipse(QPointF(x, y), 2.1, 2.1)
        p.setBrush(QColor(0, 0, 0))                                  # furo do polegar
        p.setPen(QPen(QColor(0, 229, 255), 1.2))
        p.drawEllipse(QPointF(16.0, 15.5), 2.4, 2.4)
        p.end()
        self.central.btn_cores.setIcon(QIcon(pix))
        self.central.btn_cores.setIconSize(pix.size())

    def mudar_cor(self):
        original = QColor(self.reator.cor_base)
        era_padrao = not self.reator.personalizada
        dlg = QColorDialog(original, self)
        dlg.setWindowTitle("Cor da energia do Reator")
        dlg.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)

        # previa ao vivo: a energia muda enquanto voce arrasta no seletor
        pendente = {"cor": None}
        timer = QTimer(dlg)
        timer.setSingleShot(True)
        timer.setInterval(120)
        timer.timeout.connect(lambda: pendente["cor"] is not None
                              and self._aplicar_cor(pendente["cor"]))

        def previa(cor):
            pendente["cor"] = QColor(cor)
            timer.start()
        dlg.currentColorChanged.connect(previa)

        if dlg.exec():
            timer.stop()
            nova = dlg.selectedColor()
            self._aplicar_cor(nova)
            try:
                self._salvar_config(cor=nova.name())     # ex.: "#00e5ff"
            except OSError as erro:
                self.log(f"Cor aplicada, mas nao foi possivel salvar no config.json: {erro}", "erro")
            else:
                self.log(f"Cor da energia alterada para {nova.name()} e salva.", "ok")
            self._atualizar_icone_cor()
            self.status("COR ALTERADA")
            self._idle_depois()
        else:
            timer.stop()
            # cancelou: volta exatamente como estava (inclusive o azul padrao)
            self._aplicar_cor(None if era_padrao else original)

    def restaurar_cor(self):
        self._aplicar_cor(None)
        self.config.pop("cor", None)
        try:
            self._salvar_config()
        except OSError as erro:
            self.log(f"Cor restaurada, mas nao foi possivel atualizar o config.json: {erro}", "erro")
        else:
            self.log("Cor padrao restaurada.", "ok")
        self._atualizar_icone_cor()
        self.status("COR PADRAO")
        self._idle_depois()

    # ---- log e status ------------------------------------------
    def log(self, msg, tipo="info"):
        hora = datetime.now().strftime("%H:%M:%S")
        self._terminal_ate = time.time() + 3.0       # mensagem nova: terminal reaparece um instante
        cor = CORES_LOG.get(tipo, CORES_LOG["info"])
        self.logbox.append(
            f'<span style="color:#3b6e86">[{hora}]</span> '
            f'<span style="color:{cor}">{html.escape(msg).replace(chr(10), "<br>")}</span>')

    def status(self, texto):
        self.lbl_status.setText(texto)

    def _status_idle(self):
        if self.ouvinte and self.ouvinte.isRunning():
            if self.escuta_pausada:
                self.status("MICROFONE PAUSADO - CLIQUE NO REATOR")
            else:
                self.status("OUVINDO...")
        else:
            self.status("EM ESPERA")

    def _idle_depois(self, ms=2200):
        QTimer.singleShot(ms, self._status_idle)

    # ---- escuta ------------------------------------------------
    def preparar_voz(self):
        if not bibliotecas_voz_ok():
            self.log("Escuta por voz indisponivel: faltam as bibliotecas.", "erro")
            self.log("  Instale com: python -m pip install SpeechRecognition sounddevice", "info")
            self.log("Enquanto isso, use o campo de texto.", "info")
            self.status("MODO TEXTO")
            return
        self.iniciar_escuta()

    def iniciar_escuta(self):
        self.ouvinte = OuvinteGoogle(self)
        self.ouvinte.status.connect(self.status)
        self.ouvinte.pronto.connect(self.ao_pronto)
        self.ouvinte.voz_detectada.connect(self.ao_voz_detectada)
        self.ouvinte.frases.connect(self.ao_frases)
        self.ouvinte.nao_entendi.connect(self.ao_nao_entendi)
        self.ouvinte.erro.connect(self.ao_erro_escuta)
        self.ouvinte.erro_rede.connect(self.ao_erro_rede)
        self.ouvinte.calibrado.connect(self.ao_calibrado)
        self.ouvinte.finished.connect(self.ao_terminar_escuta)
        self.escuta_pausada = False
        self.ouvinte.start()

    def ao_pronto(self, nome_mic):
        self._definir_estado_nucleos(ouvindo=True, pausado=False)
        self.log(f"Microfone ativo: {nome_mic}", "ok")
        self.log('Diga um comando, ex.: "abrir summa" ou "abrir fastfind".', "info")
        self._status_idle()

    def ao_voz_detectada(self):
        self.status("CAPTANDO VOZ...")
        self._pulsar(0.5)

    def ao_nao_entendi(self):
        self.status("NAO ENTENDI")
        self._idle_depois(1500)

    def ao_erro_escuta(self, erro):
        self.log(f"Erro no microfone: {erro}", "erro")
        self.log("Confira se o microfone esta conectado e liberado em Configuracoes > "
                 "Privacidade > Microfone. Clique no reator para tentar de novo.", "info")
        self.status("ERRO NO MICROFONE")

    def ao_erro_rede(self, erro):
        agora = time.time()
        if agora - self._ultimo_erro_rede > 20:
            self._ultimo_erro_rede = agora
            self.log(f"Falha no reconhecimento do Google (confira a internet): {erro}", "erro")
        self.status("SEM CONEXAO COM O RECONHECIMENTO")
        self._idle_depois(2500)

    def ao_terminar_escuta(self):
        self._definir_estado_nucleos(ouvindo=False)

    def alternar_pausa(self):
        """Clique no reator: pausa/retoma o microfone (ou tenta ligar de novo)."""
        if not (self.ouvinte and self.ouvinte.isRunning()):
            self.preparar_voz()
            return
        self.escuta_pausada = not self.escuta_pausada
        self.ouvinte.pausado = self.escuta_pausada
        self._definir_estado_nucleos(pausado=self.escuta_pausada)
        self.log("Microfone pausado." if self.escuta_pausada else "Microfone retomado.", "info")
        self._status_idle()

    # ---- voz do Jarvis -----------------------------------------
    def _silenciar_microfone(self, sim):
        self._mudo = sim
        if self.ouvinte:
            self.ouvinte.descartar = sim

    def falar(self, texto):
        try:
            if self._proc_voz and self._proc_voz.poll() is None:
                self._proc_voz.terminate()
            self._silenciar_microfone(True)  # nao deixa o Jarvis ouvir a propria voz
            cmd_voz = ([sys.executable, "--falar", texto] if CONGELADO else
                       [python_sem_console(), os.path.abspath(__file__), "--falar", texto])
            self._proc_voz = subprocess.Popen(
                cmd_voz,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as erro:
            self._silenciar_microfone(False)
            self.log(f"Voz indisponivel: {erro}", "erro")

    def _checar_voz(self):
        falando = self._proc_voz is not None and self._proc_voz.poll() is None
        if falando != self._falando:
            self._falando = falando
            for w in self.nucleos.values():
                w.definir_falando(falando)
        if self._nucleo_antes and self.nucleo == "nanites" and self.nucleos["nanites"].motor.modo == "esfera":
            antes, self._nucleo_antes = self._nucleo_antes, None     # a projecao acabou: volta a interface escolhida
            self.trocar_nucleo(antes, salvar=False, avisar=False)
        if (self._mudo and not self._liberando
                and (self._proc_voz is None or self._proc_voz.poll() is not None)):
            self._liberando = True
            QTimer.singleShot(450, self._liberar_microfone)

    def _liberar_microfone(self):
        self._liberando = False
        if self._proc_voz is not None and self._proc_voz.poll() is None:
            return  # comecou outra fala; o vigia libera depois
        self._silenciar_microfone(False)

    # ---- cerebro Obsidian --------------------------------------
    def _anotar_obsidian(self, funcao, *args, **kwargs):
        """Escreve no Vault sem nunca derrubar o Jarvis se algo falhar."""
        if not self.cerebro.ativo:
            return
        try:
            nome = funcao(*args, **kwargs)
            if nome:
                self.log(f"Obsidian: nota '{nome}' criada no cerebro.", "ok")
        except Exception as erro:
            if not self._erro_obsidian_avisado:
                self._erro_obsidian_avisado = True
                self.log(f"Nao foi possivel escrever no Obsidian: {erro}", "erro")

    # ---- execucao de comandos ----------------------------------
    def ao_frases(self, alternativas):
        """Recebe o que o Google entendeu (varias hipoteses) e procura um comando."""
        self.log(f"Ouvi: {alternativas[0]}", "user")
        for texto in alternativas:                      # pedidos de projecao (precisam da palavra de ativacao)
            ativou, resto = separar_ativacao(texto)
            if ativou and resto and self._tratar_projecao(resto):
                return
        for texto in alternativas:
            ativou, resto = separar_ativacao(texto)
            alvo = resto if (ativou and resto) else texto
            palavra, caminho = self.banco.buscar(alvo)
            if palavra:
                self.executar(palavra, caminho, "voz", texto)
                return
        ativou, resto = separar_ativacao(alternativas[0])
        if ativou and resto and self.ia.estado()[0]:     # sem comando: "Jarvis, <pergunta>" vira conversa com a IA
            self._perguntar_ia(resto)
            return
        self.log("Nenhum comando corresponde ao que ouvi.", "info")
        self.status("SEM COMANDO CORRESPONDENTE")
        self._idle_depois()

    def enviar_texto(self):
        texto = self.entrada.text().strip()
        self.entrada.clear()
        if not texto:
            return
        self.log(f"> {texto}", "user")
        ativou, resto = separar_ativacao(texto)
        alvo = resto if (ativou and resto) else texto
        if self._tratar_projecao(alvo):
            return
        palavra, caminho = self.banco.buscar(alvo)
        if not palavra and self.ia.estado()[0]:         # texto digitado que nao e comando: conversa com a IA
            self._perguntar_ia(alvo)
            return
        if not palavra:
            self.log("Comando nao reconhecido. Para conversar, configure a IA na Central Stark.", "erro")
            self.status("COMANDO DESCONHECIDO")
            self._idle_depois()
            return
        self.executar(palavra, caminho, "texto", texto)

    def executar(self, palavra, caminho, origem="voz", ouvido=""):
        try:
            abrir_alvo(caminho)
        except FileNotFoundError:
            self.log(f"Arquivo nao encontrado: {caminho}", "erro")
            self.status("ARQUIVO NAO ENCONTRADO")
            self._idle_depois()
            return
        except Exception as erro:
            self.log(f"Falha ao abrir '{palavra}': {erro}", "erro")
            self.status("ERRO AO EXECUTAR")
            self._idle_depois()
            return

        self.log(f"Executando '{palavra}'.", "ok")
        self.log(FRASE_OK, "voz")
        self.status("ORDEM EXECUTADA")
        self._pulsar()
        self.falar(FRASE_OK)
        self._anotar_obsidian(self.cerebro.registrar_execucao, palavra, caminho, origem, ouvido)
        self._idle_depois()

    # ---- banco de comandos -------------------------------------
    def adicionar_comando(self):
        d = DialogoAdicionar(self)
        if not d.exec():
            return
        try:
            self.banco.adicionar(d.palavra, d.caminho)
        except OSError as erro:
            self.log(f"Nao foi possivel salvar o comando: {erro}", "erro")
            return
        self.log(f"Comando '{d.palavra}' salvo em comandos.json.", "ok")
        self.log(FRASE_MEMORIZADO, "voz")
        self.status("COMANDO MEMORIZADO")
        self._pulsar()
        self.falar(FRASE_MEMORIZADO)
        self._anotar_obsidian(self.cerebro.registrar_comando, d.palavra, d.caminho)
        self._idle_depois()

    def ao_calibrado(self, ruido):
        """Loga so a primeira calibracao (as outras acontecem em silencio)."""
        if not self._calibracao_logada:
            self._calibracao_logada = True
            self.log(f"Ouvido calibrado contra o ruido do ambiente (nivel {ruido:.0f}).", "info")

    def ver_comandos(self):
        DialogoComandos(self.banco,
                        lambda p: self.log(f"Comando '{p}' removido.", "info"),
                        self).exec()

    def closeEvent(self, e):
        encerrando_sessao = getattr(QApplication, "isSavingSession", lambda: False)()
        if (self._segundo_plano and self.tray is not None and self.tray.isVisible()
                and not self._saindo and not encerrando_sessao):
            e.ignore()                      # com o inicio em segundo plano, fechar a janela so a esconde
            self.hide()
            if not self._aviso_bandeja:
                self._aviso_bandeja = True
                self.tray.showMessage("Jarvis", "Continuo ouvindo na bandeja do relogio. "
                                      "Para sair, use o menu do icone.",
                                      QSystemTrayIcon.MessageIcon.Information, 4000)
            return
        self._encerrar()
        super().closeEvent(e)
        QApplication.quit()


def _instalar_log_de_erros():
    """Com pythonw nao existe terminal: qualquer erro fatal vai para jarvis_erro.log."""
    def gancho(tipo, valor, tb):
        try:
            import traceback
            with open(os.path.join(PASTA_DADOS, "jarvis_erro.log"), "a", encoding="utf-8") as f:
                f.write(datetime.now().strftime("\n[%Y-%m-%d %H:%M:%S]\n"))
                f.write("".join(traceback.format_exception(tipo, valor, tb)))
        except Exception:
            pass
    sys.excepthook = gancho


def main():
    _instalar_log_de_erros()
    if os.name == "nt":
        try:    # sem isso a barra de tarefas mostra o icone do Python em vez do Jarvis
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Jarvis.Assistente.5")
        except Exception:
            pass
    app = QApplication(sys.argv)
    if avisar_instancia_existente():        # ja tem um Jarvis aberto: so traz ele para a frente
        sys.exit(0)
    app.setApplicationName("Jarvis")
    app.setDesktopFileName("jarvis")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(ESTILO)
    app.setWindowIcon(carregar_icone())
    app.setQuitOnLastWindowClosed(False)    # a janela pode ficar escondida na bandeja
    janela = JarvisWindow()
    janela._servidor = abrir_servidor_instancia(janela)
    if "--oculto" in sys.argv[1:] and janela.tray is not None:
        janela.tray.showMessage("Jarvis", "Rodando em segundo plano. Clique no icone para abrir.",
                                QSystemTrayIcon.MessageIcon.Information, 3000)
    else:
        janela.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
