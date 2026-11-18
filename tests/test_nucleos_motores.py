"""Testa os motores numpy (sem Qt): render, projecao, nanites, coracao, universo."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np

from jarvis.nucleos import render as R, projecao as P
from jarvis.nucleos.nanites_motor import MotorNanites
from jarvis.nucleos.coracao_motor import MotorCoracao, batida
from jarvis.nucleos.universo_motor import MotorUniverso

# ---- render ----
buf = R.novo_quadro(64, 64)
R.splat(buf, np.array([10.5, 40.2]), np.array([20.0, 30.7]), np.array([1.0, 2.0]), np.ones(3))
assert abs(buf[..., 0].sum() - 3.0) < 1e-4, "o splat bilinear conserva a luz"
R.splat(buf, np.array([-50.0, 500.0]), np.array([10.0, 10.0]), np.ones(2), np.ones(3))      # fora do quadro: ignorado
assert abs(buf[..., 0].sum() - 3.0) < 1e-4
bg = R.para_bgra(buf)
assert bg.shape == (64, 64, 4) and bg.dtype == np.uint8 and (bg[..., 3] == 255).all()
assert R.lado_interno(1000, 800, 0.62) % 4 == 0 and 160 <= R.lado_interno(100, 100, 0.1) <= 640
assert np.allclose(R.matriz_rotacao(0, 0), np.eye(3))
m = R.matriz_rotacao(0.7, 0.3); assert np.allclose(m @ m.T, np.eye(3), atol=1e-5)
c = R.girar_matiz(R.rgb01((0, 229, 255)), 120); assert c.max() > 0.7

# ---- projecao ----
r = P.interpretar("Jarvis, projete um coração")
assert r[0] == "pontos" and r[2] == "coracao" and -1.01 <= r[1].min() and r[1].max() <= 1.01
assert P.interpretar("ilustre a lua")[2] == "lua" and P.interpretar("projete uma estrela")[2] == "estrela"
assert P.interpretar("projete o texto Olá Tony")[0] == "pontos"
assert P.interpretar("ilustre um dragão") == ("desenhar", "dragao")
assert P.interpretar("que horas são") is None and P.interpretar("") is None
assert P.interpretar("dispersar")[0] == "dispersar"
assert P.interpretar("desenhe um dragao") is None, "so projete/ilustre disparam (evita sequestrar conversas)"
for nome in P.FORMAS:
    pts = P.forma(nome)
    assert pts.ndim == 2 and pts.shape[1] == 2 and 150 < len(pts) < 3000, (nome, len(pts))
    assert np.abs(pts).max() <= 0.91, nome
t = P.pontos_de_texto("Olá, Tony 2026!")
assert len(t) > 100 and np.abs(t).max() <= 0.96
j = P.pontos_de_json('Claro! {"tracos": [[[-1,0],[0,-1],[1,0],[0,1],[-1,0]]]} pronto')
assert j is not None and len(j) > 20
for ruim in ("", "sem json", '{"tracos": 5}', '{"tracos": [[[1,2]]]}', '{"tracos": [[["a","b"],["c","d"]]]}', "{quebrado"):
    assert P.pontos_de_json(ruim) is None, ruim
assert P.pontos_de_json('{"tracos": [[[0,0],[1e9,1e9]]]}') is not None      # valores enormes sao normalizados

# ---- nanites ----
n = MotorNanites(n=1500)
assert n.P.shape == (1500, 3) and n.C.shape == (1500, 3)
for _ in range(240):
    n.passo(1 / 60)
assert np.isfinite(n.P).all() and np.linalg.norm(n.P, axis=1).max() < 3.0
q = n.quadro(200)
assert q.shape == (200, 200, 4) and q[..., :3].max() > 60
# projecao: as particulas convergem para a silhueta e depois se dispersam sozinhas
assert n.projetar(P.forma("coracao"), duracao=6.0)
assert n.convergencia() < 0.2
for _ in range(180):
    n.passo(1 / 60)
assert n.convergencia(0.06) > 0.8, n.convergencia(0.06)
assert not n.projetar(np.zeros((0, 2)))
for _ in range(60 * 4):
    n.passo(1 / 60)
assert n.modo == "esfera", "a projecao expira sozinha"
# mouse: segurar puxa as particulas para o cursor; empurrar afasta
def puxar(botao):
    m = MotorNanites(n=1500)
    for _ in range(120): m.passo(1 / 60)
    m.mover(0.5, 0.0, 1.0); m.apertar(botao)
    for _ in range(60): m.passo(1 / 60)
    Rm = R.matriz_rotacao(m.yaw, m.pitch)
    Pv = m.P @ Rm.T
    return float(np.mean(np.hypot(Pv[:, 0] - 0.5, Pv[:, 1] - 0.0) < 0.2))
base = MotorNanites(n=1500)
for _ in range(180): base.passo(1 / 60)
Rb = R.matriz_rotacao(base.yaw, base.pitch); Pb = base.P @ Rb.T
perto_base = float(np.mean(np.hypot(Pb[:, 0] - 0.5, Pb[:, 1]) < 0.2))
assert puxar(1) > perto_base * 1.15, "botao esquerdo puxa a nuvem"
assert puxar(2) < perto_base * 0.85, "botao direito empurra"
# arrastar gira
a = MotorNanites(n=500); y = a.yaw; a.girar(0.2, 0.0, 0.016); assert a.yaw > y
a.ampliar(5); assert a.zoom <= 2.5
# cor
a.definir_cor((255, 0, 0)); assert a.C[:, 0].max() > 0.9

# ---- coracao ----
assert batida(0.10) > 0.9 and batida(0.5) < 0.05 and 0.3 < batida(0.30) < 0.7 and batida(1.10) == batida(0.10)
h = MotorCoracao(n=900)
vals = []
for _ in range(120):
    h.passo(1 / 60); vals.append(h.pulso)
assert max(vals) > 0.6 and min(vals) < 0.2, "o coracao bate (sistole/diastole)"
h.mover(0.0, 0.0); h.apertar(1)
for _ in range(60): h.passo(1 / 60)
assert h.energia > 0.5
h.soltar(); h.mover(None, None)
for _ in range(240): h.passo(1 / 60)
assert h.energia < 0.1
h.nivel_voz = 1.0
for _ in range(30): h.passo(1 / 60)
assert np.isfinite(h.R_extra).all() and np.abs(h.R_extra).max() <= 0.5
assert h.quadro(200).shape == (200, 200, 4)

# ---- universo ----
u = MotorUniverso(n_poeira=1200)
assert u.textos()[0] == ("CPU", "—") and u.textos()[3] == ("NOTAS", "vincule o Vault")
u.definir_dados({"cpu": 37.0, "ram_pct": 62.0, "ram_usada_gb": 9.8, "ram_total_gb": 16.0},
                {"ativo": True, "total": 120, "recentes": [("A", 1), ("B", 2)], "tarefas": 9})
t = dict(u.textos())
assert t["CPU"] == "37%" and t["RAM"].startswith("62%") and "9.8/16 GB" in t["RAM"]
assert t["TAREFAS"] == "9 pendentes" and t["NOTAS"] == "120 notas"
assert [n for n, _, _ in u.luas_pos(300)] == ["A", "B"] and len(u.posicoes_texto(300)) == 4
u.passo(0.016); q = u.quadro(240); assert q.shape == (240, 240, 4) and q[..., :3].max() > 40
y = u.yaw; u.girar(0.1, 0.0); assert u.yaw > y
print("MOTORES_OK")
