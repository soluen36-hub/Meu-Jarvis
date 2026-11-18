"""Testa scripts/instalar_ia_local.py com um servidor HTTP local (sem internet)."""
import dataclasses
import http.server
import json
import os
import sys
import tempfile
import threading

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import instalar_ia_local as I
from jarvis.ia import modelos

tmp = tempfile.mkdtemp()
servir = os.path.join(tmp, "www"); os.makedirs(servir)
conteudo = b"GGUF" + os.urandom(3_000_000)
open(os.path.join(servir, "m.gguf"), "wb").write(conteudo)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=servir, **k)
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
falso = dataclasses.replace(modelos.CATALOGO[0], id="teste", arquivo="teste.gguf",
                            url=f"http://127.0.0.1:{srv.server_port}/m.gguf", tamanho_mb=3)
modelos.CATALOGO = modelos.CATALOGO + (falso,)
I.PASTA_MODELOS = os.path.join(tmp, "models")
I.ARQUIVO_CONFIG = os.path.join(tmp, "config.json")
json.dump({"obsidian": "C:/Vault", "cor": "#ff0000"}, open(I.ARQUIVO_CONFIG, "w"))

sys.argv = ["x", "--modelo", "teste", "--sem-motor"]
assert I.main() == 0
assert open(os.path.join(I.PASTA_MODELOS, "teste.gguf"), "rb").read() == conteudo
cfg = json.load(open(I.ARQUIVO_CONFIG))
assert cfg == {"obsidian": "C:/Vault", "cor": "#ff0000", "ia_modo": "local", "ia_modelo_local": "teste.gguf"}, cfg
sys.argv = ["x", "--modelo", "teste", "--sem-motor"]      # segunda vez: ja baixado, nao baixa de novo
assert I.main() == 0
# servidor fora do ar: erro amigavel, codigo 1
srv.shutdown(); srv.server_close()
os.remove(os.path.join(I.PASTA_MODELOS, "teste.gguf"))
assert I.main() == 1
print("INSTALAR_IA_OK")
