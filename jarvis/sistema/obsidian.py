"""Resumo do Vault do Obsidian para a interface Universo: notas recentes e tarefas pendentes."""
import os
import re

PASTAS_IGNORADAS = {".obsidian", ".trash", ".git", "node_modules"}
RE_TAREFA = re.compile(r"^\s*[-*+]\s+\[ \]\s+\S", re.M)


def resumir(vault, max_notas=400, max_leitura=200_000, recentes=5):
    """{'ativo': bool, 'total': n, 'recentes': [(nome, mtime)], 'tarefas': n_pendentes}

    Le no maximo `max_notas` arquivos (as mais recentes) e `max_leitura` bytes de cada um,
    para nunca travar com Vaults enormes. Rode fora da thread da interface.
    """
    vazio = {"ativo": False, "total": 0, "recentes": [], "tarefas": 0}
    if not vault or not os.path.isdir(vault):
        return vazio
    notas = []
    for pasta, subs, arquivos in os.walk(vault):
        subs[:] = [s for s in subs if s not in PASTAS_IGNORADAS]
        for a in arquivos:
            if a.lower().endswith(".md"):
                caminho = os.path.join(pasta, a)
                try:
                    notas.append((os.path.getmtime(caminho), caminho))
                except OSError:
                    pass
    notas.sort(reverse=True)
    tarefas = 0
    for _, caminho in notas[:max_notas]:
        try:
            with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
                tarefas += len(RE_TAREFA.findall(f.read(max_leitura)))
        except OSError:
            pass
    return {"ativo": True, "total": len(notas),
            "recentes": [(os.path.splitext(os.path.basename(c))[0], t) for t, c in notas[:recentes]],
            "tarefas": tarefas}
