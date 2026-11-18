"""Baixa e configura um modelo de IA local (.gguf) para o Jarvis conversar offline.

Chamado pelos instaladores (.bat / .sh) e tambem pode ser usado a mao:
    python scripts/instalar_ia_local.py                 (modelo recomendado: Qwen2.5-3B-Instruct)
    python scripts/instalar_ia_local.py --modelo qwen2.5-1.5b
    python scripts/instalar_ia_local.py --listar
    python scripts/instalar_ia_local.py --sem-motor     (so baixa o modelo, nao instala o llama-cpp-python)

Codigos de saida: 0 = tudo pronto | 2 = modelo baixado, mas o motor local nao instalou | 1 = falhou.
"""
import argparse
import json
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from jarvis.ia import modelos  # noqa: E402  (so usa a biblioteca padrao)

INDICE_CPU = "https://abetlen.github.io/llama-cpp-python/whl/cpu"
PASTA_MODELOS = os.path.join(RAIZ, "models")
ARQUIVO_CONFIG = os.path.join(RAIZ, "config.json")


def ler_config():
    try:
        with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_config(**mudancas):
    dados = ler_config()
    dados.update(mudancas)
    tmp = ARQUIVO_CONFIG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ARQUIVO_CONFIG)


def barra(baixados, total):
    if total > 0:
        pct = baixados * 100 // total
        cheio = pct // 4
        sys.stdout.write(f"\r  [{'#' * cheio}{'.' * (25 - cheio)}] {pct:3d}%  {baixados / 1e6:7.0f} / {total / 1e6:.0f} MB")
    else:
        sys.stdout.write(f"\r  {baixados / 1e6:.0f} MB baixados")
    sys.stdout.flush()


def instalar_motor():
    """llama-cpp-python so por roda pre-compilada: sem compilador C++ e sem travar por minutos."""
    try:
        import llama_cpp  # noqa: F401
        print("Motor local (llama-cpp-python) ja instalado.")
        return True
    except Exception:
        pass
    print("Instalando o motor local (llama-cpp-python)...")
    cmd = [sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--upgrade", "llama-cpp-python",
           "--extra-index-url", INDICE_CPU]
    if subprocess.call(cmd) == 0:
        return True
    print("\n[AVISO] Nao ha uma versao pre-compilada do llama-cpp-python para este Python/sistema.")
    print("  O modelo foi baixado, mas o motor local nao instalou. Opcoes:")
    print("  - usar Python 3.11 ou 3.12 (tem mais versoes prontas) e rodar este instalador de novo;")
    print("  - instalar um compilador C++ e rodar:  python -m pip install llama-cpp-python;")
    print("  - ou usar o modo ONLINE (chave de API) na Central Stark.")
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelo", default=modelos.CATALOGO[0].id, help="id do modelo (veja --listar)")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--sem-motor", action="store_true", help="nao instala o llama-cpp-python")
    a = ap.parse_args()

    if a.listar:
        for m in modelos.CATALOGO:
            print(f"{m.id:18} {m.tamanho_mb:5} MB  {m.nome}")
        return 0
    m = modelos.achar_modelo(a.modelo)
    if m is None:
        print(f"Modelo '{a.modelo}' desconhecido. Use --listar.")
        return 1

    print(f"\nBaixando {m.nome} (~{m.tamanho_mb} MB) para: {PASTA_MODELOS}")
    print("Se a conexao cair, rode de novo: o download continua de onde parou.\n")
    try:
        modelos.baixar(m, PASTA_MODELOS, progresso=barra)
    except modelos.ErroDownload as erro:
        print(f"\n[ERRO] {erro}")
        return 1
    print("\n  Download concluido.")
    try:
        salvar_config(ia_modo="local", ia_modelo_local=m.arquivo)
    except OSError as erro:
        print(f"[AVISO] Nao consegui gravar o config.json ({erro}). Escolha o modelo na Central Stark.")
    print(f"Modelo ativo: {m.arquivo}")
    if a.sem_motor:
        return 0
    return 0 if instalar_motor() else 2


if __name__ == "__main__":
    sys.exit(main())
