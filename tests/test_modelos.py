"""Testa o downloader de modelos com um servidor HTTP local (com suporte a Range)."""
import os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jarvis.ia import modelos as m

DADOS = b"GGUF" + bytes(range(256)) * 4000          # ~1 MB com o cabecalho correto
MODO = {"tipo": "ok"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/404": return self.send_error(404)
        if self.path == "/403": return self.send_error(403)
        corpo = DADOS if self.path != "/html" else b"<html>erro</html>"
        ini = 0
        rng = self.headers.get("Range")
        if rng and MODO["tipo"] == "ok":
            ini = int(rng.split("=")[1].split("-")[0])
            if ini >= len(corpo):
                return self.send_error(416)
            self.send_response(206)
        else:
            self.send_response(200)
        parte = corpo[ini:]
        self.send_header("Content-Length", str(len(parte)))
        self.end_headers()
        self.wfile.write(parte)


def servidor():
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"


def modelo(url, nome="t.gguf"):
    return m.Modelo("t", "Teste", nome, url, 1, "")


def test_tudo():
    s, base = servidor()
    pasta = tempfile.mkdtemp()
    # download completo com progresso
    prog = []
    mod = modelo(base + "/ok")
    caminho = m.baixar(mod, pasta, lambda a, b: prog.append((a, b)))
    assert open(caminho, "rb").read() == DADOS and prog[-1] == (len(DADOS), len(DADOS))
    assert m.esta_baixado(mod, pasta) and m.arquivo_gguf_valido(caminho) and not os.path.exists(caminho + ".part")
    # ja baixado: nao baixa de novo
    assert m.baixar(mod, pasta) == caminho
    # cancelar no meio e retomar
    pasta2 = tempfile.mkdtemp(); contagem = []
    def cancela(): contagem.append(1); return len(contagem) > 2
    try:
        m.baixar(modelo(base + "/ok"), pasta2, cancelar=cancela); raise SystemExit("deveria cancelar")
    except m.ErroDownload as e:
        assert "cancelado" in str(e)
    parcial = os.path.join(pasta2, "t.gguf.part")
    assert 0 < os.path.getsize(parcial) < len(DADOS)
    m.baixar(modelo(base + "/ok"), pasta2)
    assert open(os.path.join(pasta2, "t.gguf"), "rb").read() == DADOS
    # servidor sem Range: recomeca do zero e termina certo
    pasta3 = tempfile.mkdtemp(); open(os.path.join(pasta3, "t.gguf.part"), "wb").write(DADOS[:5000])
    MODO["tipo"] = "sem-range"
    m.baixar(modelo(base + "/ok"), pasta3)
    assert open(os.path.join(pasta3, "t.gguf"), "rb").read() == DADOS
    MODO["tipo"] = "ok"
    # erros amigaveis
    for rota, trecho in (("/404", "nao encontrado"), ("/403", "recusou"), ("/html", "nao e um modelo")):
        try:
            m.baixar(modelo(base + rota, "x.gguf"), tempfile.mkdtemp()); raise SystemExit("deveria falhar " + rota)
        except m.ErroDownload as e:
            assert trecho in str(e), (rota, str(e))
    try:
        m.baixar(modelo("http://127.0.0.1:9/x"), tempfile.mkdtemp()); raise SystemExit("deveria falhar")
    except m.ErroDownload as e:
        assert "conexao" in str(e)
    # catalogo
    assert m.achar_modelo("1").id == "qwen2.5-3b" and m.achar_modelo("gemma-3-4b") and m.achar_modelo("9") is None
    assert all(x.url.startswith("https://huggingface.co/") and x.url.endswith(x.arquivo) for x in m.CATALOGO)
    pasta4 = tempfile.mkdtemp(); open(os.path.join(pasta4, "meu.GGUF"), "wb").write(b"x")
    assert m.listar_gguf(pasta4) == ["meu.GGUF"] and m.listar_gguf("/nao/existe") == []


if __name__ == "__main__":
    test_tudo(); print("MODELOS_OK")
