"""Threads Qt para tarefas lentas da IA: baixar modelo, instalar o motor local (pip) e conversar.

Ficam fora de jarvis_gui.py para a janela so conectar sinais.
"""
import os
import subprocess
import sys

from PySide6.QtCore import QThread, Signal

from . import conversa, modelos

# Roda com o mesmo Python do Jarvis. So rodas pre-compiladas: sem compilador C++ e sem travar por minutos.
INDICE_CPU = "https://abetlen.github.io/llama-cpp-python/whl/cpu"


class DownloadWorker(QThread):
    progresso = Signal(int, int)       # baixados, total (bytes)
    pronto = Signal(str)               # caminho do .gguf
    erro = Signal(str)

    def __init__(self, modelo, pasta, parent=None):
        super().__init__(parent)
        self.modelo, self.pasta = modelo, pasta
        self._cancelar = False

    def cancelar(self):
        self._cancelar = True

    def run(self):
        try:
            caminho = modelos.baixar(self.modelo, self.pasta,
                                     progresso=lambda b, t: self.progresso.emit(int(b), int(t)),
                                     cancelar=lambda: self._cancelar)
            self.pronto.emit(caminho)
        except modelos.ErroDownload as e:
            self.erro.emit(str(e))
        except Exception as e:
            self.erro.emit(f"Falha inesperada no download: {e}")


class PipWorker(QThread):
    """Instala o llama-cpp-python (motor local). Em app congelado (.exe) nao ha pip: avisa o usuario."""
    linha = Signal(str)
    pronto = Signal()
    erro = Signal(str)

    def run(self):
        if getattr(sys, "frozen", False):
            self.erro.emit("Esta versao empacotada nao instala pacotes sozinha. Instale o motor local pelo "
                           "instalador (.bat/.sh) ou use o modo Online.")
            return
        cmd = [sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--upgrade", "llama-cpp-python",
               "--extra-index-url", INDICE_CPU]
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace", creationflags=flags)
            for ln in proc.stdout:
                ln = ln.strip()
                if ln:
                    self.linha.emit(ln[:160])
            proc.wait()
        except OSError as e:
            self.erro.emit(f"Nao consegui executar o pip: {e}")
            return
        if proc.returncode != 0:
            self.erro.emit("Nao ha versao pre-compilada do llama-cpp-python para este Python/sistema. Use o Python "
                           "3.11/3.12, instale um compilador C++ e rode 'pip install llama-cpp-python', ou use o modo Online.")
            return
        # um import novo so e visto se o cache de importacao for limpo
        import importlib
        importlib.invalidate_caches()
        self.pronto.emit()


class ConversaWorker(QThread):
    """Pergunta a IA (local ou online) sem travar a janela. Emite a resposta ou o erro ja traduzido."""
    resposta = Signal(str, str)        # (pergunta, resposta)
    erro = Signal(str)

    def __init__(self, gerente, texto, parent=None):
        super().__init__(parent)
        self.gerente, self.texto = gerente, texto

    def run(self):
        try:
            self.resposta.emit(self.texto, self.gerente.responder(self.texto))
        except conversa.ErroIA as e:
            self.erro.emit(str(e))
        except Exception as e:
            self.erro.emit(conversa.traduzir_erro(e))


class DesenhoWorker(QThread):
    """Pede a IA um desenho em JSON (polilinhas) para a projecao de objetos desconhecidos."""
    pronto = Signal(object, str)       # (pontos ndarray | None, objeto)
    erro = Signal(str)

    def __init__(self, gerente, objeto, parent=None):
        super().__init__(parent)
        self.gerente, self.objeto = gerente, objeto

    def run(self):
        from ..nucleos import projecao
        try:
            texto = self.gerente.perguntar_avulso(projecao.PROMPT_DESENHO.format(objeto=self.objeto),
                                                  sistema="Voce desenha formas simples em JSON.", max_tokens=1500)
            self.pronto.emit(projecao.pontos_de_json(texto), self.objeto)
        except conversa.ErroIA as e:
            self.erro.emit(str(e))
        except Exception as e:
            self.erro.emit(conversa.traduzir_erro(e))


class CopiaWorker(QThread):
    """Copia um .gguf escolhido pelo usuario para a pasta models/ (arquivos grandes: fora da interface)."""
    pronto = Signal(str)
    erro = Signal(str)

    def __init__(self, origem, destino, parent=None):
        super().__init__(parent)
        self.origem, self.destino = origem, destino

    def run(self):
        import shutil
        try:
            os.makedirs(os.path.dirname(self.destino), exist_ok=True)
            tmp = self.destino + ".part"
            shutil.copyfile(self.origem, tmp)
            os.replace(tmp, self.destino)
            self.pronto.emit(self.destino)
        except OSError as e:
            self.erro.emit(f"Nao consegui copiar o arquivo: {e}")
