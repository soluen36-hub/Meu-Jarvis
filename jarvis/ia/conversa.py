"""Conversa do Jarvis com a IA: modelo local (llama-cpp-python) ou online (OpenAI, Claude, Gemini).

Sem Qt. A janela chama GerenteIA.responder() dentro de uma thread (veja trabalhadores.py).

Configuracao lida do dicionario `cfg` (o mesmo do config.json):
    ia_modo            "local" | "online"
    ia_modelo_local    nome do arquivo .gguf dentro da pasta models/
    ia_provedor        "openai" | "anthropic" | "gemini"
    api                {"openai": "...", "anthropic": "...", "gemini": "..."}   (chaves)
    ia_modelos_online  {"openai": "gpt-5-mini", ...}                            (nomes dos modelos)
"""
import importlib.util
import sys
import json
import os
import threading
import urllib.error
import urllib.request

PROMPT_SISTEMA = (
    "Voce e o J.A.R.V.I.S., o assistente virtual pessoal do usuario, inspirado no do Homem de Ferro. "
    "Responda sempre em portugues do Brasil, de forma curta e direta (ate 3 frases), com elegancia e "
    "um leve toque de humor. Trate o usuario por 'senhor'. Quando pedirem codigo, entregue o codigo "
    "em um bloco de codigo e uma frase de explicacao. Nunca diga que executou uma acao no computador: "
    "voce apenas conversa e responde."
)

PROVEDORES = (
    ("openai", "OpenAI (ChatGPT)", "gpt-5-mini"),
    ("anthropic", "Anthropic (Claude)", "claude-haiku-5-5"),
    ("gemini", "Google Gemini", "gemini-2.5-flash"),
)
NOMES_PROVEDOR = {k: n for k, n, _ in PROVEDORES}
MODELO_PADRAO = {k: m for k, _, m in PROVEDORES}

MAX_TOKENS = 700
TIMEOUT_ONLINE = 60


class ErroIA(Exception):
    """Erro com mensagem pronta para mostrar ao usuario."""


_LLAMA_CARREGOU = None
_LLAMA_ERRO = ""


def llama_disponivel():
    """Motor local utilizavel? Empacotado (.exe/AppImage) carrega de verdade para pegar .dll/.so quebradas;
    em desenvolvimento basta o pacote existir (carregar custa ~1 s e a Central consulta isto varias vezes)."""
    global _LLAMA_CARREGOU, _LLAMA_ERRO
    if not getattr(sys, "frozen", False):
        return importlib.util.find_spec("llama_cpp") is not None
    if _LLAMA_CARREGOU is None:
        try:
            import llama_cpp  # noqa: F401
            _LLAMA_CARREGOU = True
        except Exception as erro:
            _LLAMA_CARREGOU = False
            _LLAMA_ERRO = f"{type(erro).__name__}: {erro}"[:300]
    return _LLAMA_CARREGOU


def llama_erro():
    """Motivo real da falha ao carregar o llama_cpp no app empacotado ('' se nao houve falha)."""
    return _LLAMA_ERRO


def traduzir_erro(e):
    """Transforma excecoes das bibliotecas em mensagens claras."""
    if isinstance(e, ErroIA):
        return str(e)
    codigo = getattr(e, "status_code", None) or getattr(e, "code", None)
    if isinstance(codigo, int):
        if codigo in (401, 403):
            return "Chave de API invalida ou sem permissao."
        if codigo == 404:
            return "Modelo nao encontrado: confira o nome do modelo na Central Stark."
        if codigo == 429:
            return "Limite de uso ou credito da API atingido."
        if codigo >= 500:
            return "O servico da IA esta com problemas agora. Tente de novo em instantes."
    nome = type(e).__name__.lower()
    if "connect" in nome or "timeout" in nome or isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)):
        return "Sem conexao com a internet (ou o servico demorou demais)."
    return f"{type(e).__name__}: {str(e)[:200]}"


# ---------------- modelo local ----------------
_LOCAL = {"caminho": None, "llm": None}
_TRAVA = threading.Lock()


def descarregar_local():
    with _TRAVA:
        _LOCAL["caminho"] = _LOCAL["llm"] = None


def _carregar_local(caminho):
    if _LOCAL["llm"] is not None and _LOCAL["caminho"] == caminho:
        return _LOCAL["llm"]
    try:
        from llama_cpp import Llama
    except ImportError:
        raise ErroIA("O motor local (llama-cpp-python) nao esta instalado. "
                     "Abra a Central Stark > Inteligencia Artificial > Instalar motor local.")
    try:
        llm = Llama(model_path=caminho, n_ctx=4096, n_threads=max(1, (os.cpu_count() or 4) // 2),
                    verbose=False)
    except Exception as e:
        raise ErroIA(f"Nao consegui carregar o modelo local: {str(e)[:200]}")
    _LOCAL["caminho"], _LOCAL["llm"] = caminho, llm
    return llm


def responder_local(caminho, mensagens, sistema=PROMPT_SISTEMA, max_tokens=MAX_TOKENS):
    if not os.path.isfile(caminho):
        raise ErroIA("O modelo local escolhido nao foi encontrado na pasta models/. "
                     "Baixe ou ative um modelo na Central Stark.")
    with _TRAVA:
        llm = _carregar_local(caminho)
        completo = [{"role": "system", "content": sistema}] + mensagens
        try:
            r = llm.create_chat_completion(messages=completo, max_tokens=max_tokens, temperature=0.7)
        except Exception:
            # alguns modelos (ex.: Gemma antigos) nao aceitam o papel "system": junta no primeiro turno
            juntas = [dict(m) for m in mensagens]
            if juntas:
                juntas[0]["content"] = sistema + "\n\n" + juntas[0]["content"]
            try:
                r = llm.create_chat_completion(messages=juntas, max_tokens=max_tokens, temperature=0.7)
            except Exception as e:
                raise ErroIA(f"O modelo local falhou ao responder: {str(e)[:200]}")
    try:
        return str(r["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError):
        raise ErroIA("O modelo local devolveu uma resposta vazia.")


# ---------------- modelos online ----------------
def responder_openai(chave, modelo, mensagens, sistema=PROMPT_SISTEMA, max_tokens=MAX_TOKENS):
    try:
        from openai import OpenAI
    except ImportError:
        raise ErroIA("A biblioteca 'openai' nao esta instalada (pip install openai).")
    try:
        cli = OpenAI(api_key=chave, timeout=TIMEOUT_ONLINE)
        r = cli.chat.completions.create(model=modelo,
                                        messages=[{"role": "system", "content": sistema}] + mensagens)
        return (r.choices[0].message.content or "").strip()
    except Exception as e:
        raise ErroIA(traduzir_erro(e))


def responder_anthropic(chave, modelo, mensagens, sistema=PROMPT_SISTEMA, max_tokens=MAX_TOKENS):
    try:
        import anthropic
    except ImportError:
        raise ErroIA("A biblioteca 'anthropic' nao esta instalada (pip install anthropic).")
    try:
        cli = anthropic.Anthropic(api_key=chave, timeout=TIMEOUT_ONLINE)
        r = cli.messages.create(model=modelo, max_tokens=max_tokens, system=sistema, messages=mensagens)
        return "".join(getattr(b, "text", "") for b in r.content if getattr(b, "type", "") == "text").strip()
    except Exception as e:
        raise ErroIA(traduzir_erro(e))


def responder_gemini(chave, modelo, mensagens, sistema=PROMPT_SISTEMA, max_tokens=MAX_TOKENS):
    corpo = {
        "system_instruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user" if m["role"] == "user" else "model",
                      "parts": [{"text": m["content"]}]} for m in mensagens],
        "generationConfig": {"maxOutputTokens": max_tokens},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
    pedido = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "application/json", "x-goog-api-key": chave})
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_ONLINE) as r:
            dados = json.loads(r.read().decode("utf-8"))
        partes = dados["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in partes).strip()
    except (KeyError, IndexError, ValueError):
        raise ErroIA("O Gemini devolveu uma resposta vazia ou bloqueada.")
    except Exception as e:
        raise ErroIA(traduzir_erro(e))


RESPONDEDORES = {"openai": responder_openai, "anthropic": responder_anthropic, "gemini": responder_gemini}


# ---------------- gerente ----------------
class GerenteIA:
    """Guarda o historico da conversa e escolhe o motor (local ou online) conforme a configuracao."""

    def __init__(self, cfg, pasta_modelos, max_turnos=8):
        self.cfg = cfg
        self.pasta_modelos = pasta_modelos
        self.max_turnos = max_turnos
        self.historico = []

    # -- configuracao --
    def modo(self):
        return "online" if self.cfg.get("ia_modo") == "online" else "local"

    def provedor(self):
        p = self.cfg.get("ia_provedor")
        return p if p in RESPONDEDORES else "openai"

    def chave(self, provedor):
        chaves = self.cfg.get("api")
        valor = chaves.get(provedor) if isinstance(chaves, dict) else None
        return valor.strip() if isinstance(valor, str) and valor.strip() else ""

    def modelo_online(self, provedor):
        mods = self.cfg.get("ia_modelos_online")
        valor = mods.get(provedor) if isinstance(mods, dict) else None
        return valor.strip() if isinstance(valor, str) and valor.strip() else MODELO_PADRAO[provedor]

    def caminho_local(self):
        nome = self.cfg.get("ia_modelo_local")
        if not isinstance(nome, str) or not nome:
            return ""
        return os.path.join(self.pasta_modelos, os.path.basename(nome))

    def estado(self):
        """(pronto, descricao) - usado no log e no terminal."""
        if self.modo() == "local":
            caminho = self.caminho_local()
            if not caminho:
                return False, "Modo local sem modelo ativo (escolha um na Central Stark)."
            if not os.path.isfile(caminho):
                return False, "O modelo local escolhido nao esta na pasta models/."
            if not llama_disponivel():
                return False, "Motor local nao instalado (Central Stark > Inteligencia Artificial)."
            return True, f"Local: {os.path.basename(caminho)}"
        p = self.provedor()
        if not self.chave(p):
            return False, f"Modo online sem chave de {NOMES_PROVEDOR[p]} (Central Stark > IA)."
        return True, f"Online: {NOMES_PROVEDOR[p]} ({self.modelo_online(p)})"

    # -- conversa --
    def _chamar(self, mensagens, sistema, max_tokens):
        pronto, motivo = self.estado()
        if not pronto:
            raise ErroIA(motivo)
        if self.modo() == "local":
            return responder_local(self.caminho_local(), mensagens, sistema, max_tokens)
        p = self.provedor()
        return RESPONDEDORES[p](self.chave(p), self.modelo_online(p), mensagens, sistema, max_tokens)

    def responder(self, texto):
        texto = texto.strip()
        if not texto:
            raise ErroIA("Mensagem vazia.")
        recentes = self.historico[-2 * self.max_turnos:] + [{"role": "user", "content": texto}]
        resposta = self._chamar(recentes, PROMPT_SISTEMA, MAX_TOKENS)
        if not resposta:
            raise ErroIA("A IA devolveu uma resposta vazia.")
        self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": resposta}]
        self.historico = self.historico[-2 * self.max_turnos:]
        return resposta

    def perguntar_avulso(self, texto, sistema=PROMPT_SISTEMA, max_tokens=MAX_TOKENS):
        """Pergunta sem historico (ex.: pedir um desenho para a projecao)."""
        return self._chamar([{"role": "user", "content": texto}], sistema, max_tokens)

    def limpar(self):
        self.historico = []


def texto_para_fala(resposta, limite=380):
    """Prepara a resposta para o pyttsx3: sem blocos de codigo/markdown e com tamanho razoavel."""
    if "```" in resposta:
        antes = resposta.split("```", 1)[0].strip()
        base = (antes + " " if antes else "") + "O codigo esta no terminal, senhor."
    else:
        base = resposta
    for marca in ("**", "__", "`", "#"):
        base = base.replace(marca, "")
    base = " ".join(base.split())
    if len(base) > limite:
        corte = base[:limite]
        ponto = max(corte.rfind(". "), corte.rfind("! "), corte.rfind("? "))
        base = corte[:ponto + 1] if ponto > 80 else corte.rsplit(" ", 1)[0] + "..."
    return base
