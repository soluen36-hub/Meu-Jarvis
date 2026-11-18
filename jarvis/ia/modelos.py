"""Catalogo e download de modelos locais (.gguf) - sem Qt, so biblioteca padrao.

Usado pela Central Stark (aba Inteligencia Artificial) e pelo scripts/instalar_ia_local.py.
Para adicionar um modelo ao catalogo, acrescente um `Modelo(...)` em CATALOGO.
"""
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 30            # segundos sem receber dados antes de desistir
BLOCO = 1024 * 256      # 256 KB por leitura


@dataclass(frozen=True)
class Modelo:
    id: str
    nome: str
    arquivo: str
    url: str
    tamanho_mb: int
    descricao: str


CATALOGO = (
    Modelo("qwen2.5-3b", "Qwen2.5-3B-Instruct (recomendado)", "qwen2.5-3b-instruct-q4_k_m.gguf",
           "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf",
           2100, "Equilibrado: conversa bem em portugues e roda em PCs comuns (~4 GB de RAM livre)."),
    Modelo("qwen2.5-1.5b", "Qwen2.5-1.5B-Instruct (ultra leve)", "qwen2.5-1.5b-instruct-q4_k_m.gguf",
           "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
           1120, "Para PCs fracos: rapido, respostas mais simples (~2 GB de RAM livre)."),
    Modelo("qwen2.5-coder-3b", "Qwen2.5-Coder-3B-Instruct (programacao)", "qwen2.5-coder-3b-instruct-q4_k_m.gguf",
           "https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/resolve/main/qwen2.5-coder-3b-instruct-q4_k_m.gguf",
           2100, "Especializado em codigo: bom para programar e explicar erros."),
    Modelo("gemma-3-4b", "Gemma-3-4B-it (Google)", "gemma-3-4b-it-Q4_K_M.gguf",
           "https://huggingface.co/unsloth/gemma-3-4b-it-GGUF/resolve/main/gemma-3-4b-it-Q4_K_M.gguf",
           2490, "Muito bom em conversa; um pouco mais pesado (~5 GB de RAM livre). Sujeito aos termos de uso do Gemma."),
)


class ErroDownload(Exception):
    """Falha de download com mensagem pronta para o usuario (em portugues)."""


def achar_modelo(ident):
    """Aceita o id ('qwen2.5-3b'), o numero (1..N) ou o nome do arquivo."""
    ident = str(ident).strip().lower()
    if ident.isdigit() and 1 <= int(ident) <= len(CATALOGO):
        return CATALOGO[int(ident) - 1]
    for m in CATALOGO:
        if ident in (m.id.lower(), m.arquivo.lower()):
            return m
    return None


def caminho_modelo(modelo, pasta):
    return os.path.join(pasta, modelo.arquivo)


def esta_baixado(modelo, pasta):
    return os.path.isfile(caminho_modelo(modelo, pasta))


def listar_gguf(pasta):
    """Todos os .gguf da pasta (inclusive os que o usuario copiou na mao)."""
    try:
        return sorted(f for f in os.listdir(pasta) if f.lower().endswith(".gguf"))
    except OSError:
        return []


def arquivo_gguf_valido(caminho):
    """Todo .gguf comeca com os bytes 'GGUF' (evita guardar uma pagina de erro como se fosse modelo)."""
    try:
        with open(caminho, "rb") as f:
            return f.read(4) == b"GGUF"
    except OSError:
        return False


def baixar(modelo, pasta, progresso=None, cancelar=None):
    """Baixa o modelo para `pasta` (retoma de onde parou se ja houver um .part).

    progresso(baixados, total) e chamado a cada bloco; cancelar() -> True interrompe
    (mantem o .part para retomar depois). Devolve o caminho final. Levanta ErroDownload.
    """
    os.makedirs(pasta, exist_ok=True)
    destino = caminho_modelo(modelo, pasta)
    if os.path.isfile(destino) and arquivo_gguf_valido(destino):
        if progresso:
            tam = os.path.getsize(destino)
            progresso(tam, tam)
        return destino
    parcial = destino + ".part"
    ja = os.path.getsize(parcial) if os.path.isfile(parcial) else 0

    pedido = urllib.request.Request(modelo.url, headers={"User-Agent": "Jarvis/5.0"})
    if ja:
        pedido.add_header("Range", f"bytes={ja}-")
    try:
        resp = urllib.request.urlopen(pedido, timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        if e.code == 416 and ja:                       # ja tinha tudo
            resp = None
        elif e.code in (401, 403):
            raise ErroDownload("O servidor recusou o download (modelo restrito ou sem permissao).")
        elif e.code == 404:
            raise ErroDownload("Arquivo do modelo nao encontrado no servidor. Edite o catalogo em "
                               "jarvis/ia/modelos.py ou use 'Importar .gguf'.")
        else:
            raise ErroDownload(f"O servidor respondeu com erro {e.code}.")
    except (urllib.error.URLError, OSError) as e:
        raise ErroDownload(f"Sem conexao com o servidor de modelos ({getattr(e, 'reason', e)}).")

    if resp is not None:
        with resp:
            codigo = getattr(resp, "status", 200)
            tamanho = int(resp.headers.get("Content-Length") or 0)
            if codigo == 206:
                modo, base = "ab", ja
                total = ja + tamanho
            else:                                      # servidor ignorou o Range: recomeca
                modo, base = "wb", 0
                total = tamanho
            baixados = base
            try:
                with open(parcial, modo) as f:
                    while True:
                        if cancelar and cancelar():
                            raise ErroDownload("Download cancelado (o que ja foi baixado fica salvo).")
                        try:
                            bloco = resp.read(BLOCO)
                        except (OSError, urllib.error.URLError) as e:
                            raise ErroDownload(f"A conexao caiu durante o download ({e}). Tente de novo para retomar.")
                        if not bloco:
                            break
                        f.write(bloco)
                        baixados += len(bloco)
                        if progresso:
                            progresso(baixados, total or baixados)
            except OSError as e:
                raise ErroDownload(f"Nao consegui gravar o arquivo ({e}).")
            if total and baixados < total:
                raise ErroDownload("Download incompleto. Tente de novo para retomar.")

    if not arquivo_gguf_valido(parcial):
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise ErroDownload("O arquivo baixado nao e um modelo .gguf valido. Tente de novo.")
    os.replace(parcial, destino)
    return destino
