"""Testa o gerente de IA com bibliotecas simuladas (sem internet, sem modelo real)."""
import os, sys, tempfile, types, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jarvis.ia import conversa as c


def test_tudo():
    pasta = tempfile.mkdtemp()
    cfg = {}
    g = c.GerenteIA(cfg, pasta)
    # --- nada configurado ---
    ok, motivo = g.estado(); assert not ok and "modelo ativo" in motivo
    try: g.responder("oi"); raise SystemExit("deveria falhar")
    except c.ErroIA as e: assert "modelo ativo" in str(e)
    cfg["ia_modo"] = "online"
    ok, motivo = g.estado(); assert not ok and "sem chave" in motivo.lower() and "OpenAI" in motivo

    # --- OpenAI simulada ---
    chamadas = []
    class Msg: 
        def __init__(s, t): s.content = t
    class Esc:
        def __init__(s, t): s.message = Msg(t)
    class Resp:
        def __init__(s, t): s.choices = [Esc(t)]
    class FakeOpenAI:
        def __init__(self, api_key, timeout): self.k = api_key; self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))
        def create(self, model, messages): chamadas.append(("openai", self.k, model, messages)); return Resp("  Ola, senhor.  ")
    mod = types.ModuleType("openai"); mod.OpenAI = FakeOpenAI; sys.modules["openai"] = mod
    cfg.update({"api": {"openai": " sk-1 "}, "ia_provedor": "openai"})
    ok, desc = g.estado(); assert ok and "gpt-5-mini" in desc
    assert g.responder("oi") == "Ola, senhor."
    assert chamadas[0][1] == "sk-1" and chamadas[0][2] == "gpt-5-mini"
    assert chamadas[0][3][0]["role"] == "system" and chamadas[0][3][-1] == {"role": "user", "content": "oi"}
    g.responder("e agora?")
    assert [m["role"] for m in chamadas[1][3]] == ["system", "user", "assistant", "user"]     # historico mantido
    cfg["ia_modelos_online"] = {"openai": "meu-modelo"}; g.responder("x"); assert chamadas[2][2] == "meu-modelo"
    for i in range(30): g.responder(f"p{i}")
    assert len(g.historico) <= 2 * g.max_turnos
    g.limpar(); assert g.historico == []

    # --- Anthropic simulada ---
    ch2 = []
    class FakeAnth:
        def __init__(self, api_key, timeout): self.messages = types.SimpleNamespace(create=self.create)
        def create(self, **kw):
            ch2.append(kw)
            return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text="Claro"), types.SimpleNamespace(type="tool_use"), types.SimpleNamespace(type="text", text=" senhor")])
    mod = types.ModuleType("anthropic"); mod.Anthropic = FakeAnth; sys.modules["anthropic"] = mod
    cfg.update({"ia_provedor": "anthropic", "api": {"anthropic": "k"}})
    assert g.responder("oi") == "Claro senhor"
    assert ch2[0]["model"] == "claude-haiku-5-5" and ch2[0]["system"] == c.PROMPT_SISTEMA and ch2[0]["max_tokens"] == c.MAX_TOKENS

    # --- erros traduzidos ---
    class E401(Exception): status_code = 401
    class E429(Exception): status_code = 429
    class APIConnectionError(Exception): pass
    assert "invalida" in c.traduzir_erro(E401()) and "Limite" in c.traduzir_erro(E429()) and "internet" in c.traduzir_erro(APIConnectionError())
    def explode(**kw): raise E401()
    FakeAnth.create = lambda self, **kw: explode(**kw)
    g.limpar()
    try: g.responder("oi"); raise SystemExit("deveria falhar")
    except c.ErroIA as e: assert "invalida" in str(e)
    assert g.historico == []                                   # falha nao suja o historico

    # --- Gemini simulada (urllib) ---
    visto = {}
    class FakeResp:
        def __init__(s, d): s.d = d
        def read(s): return json.dumps(s.d).encode()
        def __enter__(s): return s
        def __exit__(s, *a): return False
    def fake_urlopen(req, timeout):
        visto["url"], visto["h"], visto["b"] = req.full_url, dict(req.header_items()), json.loads(req.data)
        return FakeResp({"candidates": [{"content": {"parts": [{"text": "Bom dia"}, {"text": ", senhor"}]}}]})
    c.urllib.request.urlopen = fake_urlopen
    cfg.update({"ia_provedor": "gemini", "api": {"gemini": "gk"}})
    assert g.responder("oi") == "Bom dia, senhor"
    assert visto["url"].endswith("gemini-2.5-flash:generateContent") and visto["h"]["X-goog-api-key"] == "gk"
    assert visto["b"]["contents"][0] == {"role": "user", "parts": [{"text": "oi"}]} and "gk" not in json.dumps(visto["b"])
    c.urllib.request.urlopen = lambda req, timeout: FakeResp({"candidates": []})
    try: g.responder("oi"); raise SystemExit("deveria falhar")
    except c.ErroIA as e: assert "vazia" in str(e)

    # --- modo local simulado ---
    cfg.clear(); cfg["ia_modo"] = "local"
    ok, motivo = g.estado(); assert not ok and "modelo ativo" in motivo
    cfg["ia_modelo_local"] = "../../etc/m.gguf"
    assert g.caminho_local() == os.path.join(pasta, "m.gguf")                   # sem sair da pasta
    ok, motivo = g.estado(); assert not ok and "nao esta na pasta" in motivo
    open(os.path.join(pasta, "m.gguf"), "wb").write(b"GGUF")
    sys.modules.pop("llama_cpp", None); c.llama_disponivel = lambda: False
    ok, motivo = g.estado(); assert not ok and "Motor local" in motivo
    c.llama_disponivel = lambda: True
    ok, desc = g.estado(); assert ok and "m.gguf" in desc
    usos = []
    class FakeLlama:
        def __init__(self, model_path, n_ctx, n_threads, verbose): usos.append(("load", model_path, n_ctx, verbose)); self.falha_system = False
        def create_chat_completion(self, messages, max_tokens, temperature):
            usos.append(("chat", messages[0]["role"]))
            if messages[0]["role"] == "system" and FakeLlama.rejeita: raise ValueError("System role not supported")
            return {"choices": [{"message": {"content": " resposta local "}}]}
    FakeLlama.rejeita = False
    mod = types.ModuleType("llama_cpp"); mod.Llama = FakeLlama; sys.modules["llama_cpp"] = mod
    assert g.responder("oi") == "resposta local"
    g.responder("de novo"); assert [u[0] for u in usos].count("load") == 1          # modelo carregado uma vez
    c.descarregar_local(); FakeLlama.rejeita = True
    assert g.responder("oi") == "resposta local" and usos[-1] == ("chat", "user")    # reenvia sem 'system'
    assert g.perguntar_avulso("desenhe") == "resposta local"

    # --- fala ---
    assert c.texto_para_fala("Ola **senhor**.") == "Ola senhor."
    f = c.texto_para_fala("Aqui esta:\n```python\nprint(1)\n```\nFim")
    assert f == "Aqui esta: O codigo esta no terminal, senhor." and "print" not in f
    longo = ("Frase numero um. " * 60).strip()
    r = c.texto_para_fala(longo); assert len(r) <= 380 and r.endswith(".")


if __name__ == "__main__":
    test_tudo(); print("CONVERSA_OK")
