import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jarvis.sistema import monitor, obsidian


def test_tudo():
    a = monitor.amostrar()
    assert set(a) == {"cpu", "ram_pct", "ram_usada_gb", "ram_total_gb", "nucleos"}
    if monitor.psutil:
        assert 0 <= a["cpu"] <= 100 and 0 < a["ram_pct"] <= 100 and a["ram_total_gb"] > 0
    antes = monitor.psutil; monitor.psutil = None
    assert monitor.amostrar()["cpu"] is None; monitor.psutil = antes

    v = tempfile.mkdtemp()
    os.makedirs(os.path.join(v, ".obsidian")); os.makedirs(os.path.join(v, "Pasta"))
    def nota(rel, txt, t):
        p = os.path.join(v, rel); open(p, "w", encoding="utf-8").write(txt); os.utime(p, (t, t))
    agora = time.time()
    nota("antiga.md", "- [ ] velha\n- [x] feita\n", agora - 1000)
    nota("Pasta/nova.md", "- [ ] um\n  * [ ] dois\ntexto [ ] solto\n", agora - 10)
    nota(".obsidian/ignorada.md", "- [ ] nao conta\n", agora)
    nota("leia.txt", "- [ ] nao e md\n", agora)
    r = obsidian.resumir(v)
    assert r["ativo"] and r["total"] == 2 and r["tarefas"] == 3, r
    assert [n for n, _ in r["recentes"]] == ["nova", "antiga"]
    assert obsidian.resumir("/nao/existe")["ativo"] is False and obsidian.resumir("")["recentes"] == []
    assert obsidian.resumir(v, max_notas=1)["tarefas"] == 2                 # limita a leitura


if __name__ == "__main__":
    test_tudo(); print("SISTEMA_OK")
