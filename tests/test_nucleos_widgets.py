"""Testa os widgets dos nucleos (tempo, mouse, qualidade adaptativa, dados do Universo) com Qt de mentira."""
import os
import sys
import time
import types

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.dirname(AQUI))
import fakeqt

fakeqt.instalar()
Qt = sys.modules["PySide6.QtCore"].Qt
Qt.LeftButton, Qt.RightButton = 1, 2
from jarvis.nucleos import widgets as W

Sinal = fakeqt._Sinal


class Pos:
    def __init__(self, x, y): self._x, self._y = x, y
    def x(self): return self._x
    def y(self): return self._y


class Ev:
    def __init__(self, x, y, botao=1): self._p, self._b = Pos(x, y), botao
    def position(self): return self._p
    def button(self): return self._b


def criar(classe, **k):
    class Tela(classe):
        atualizacoes = 0
        def width(self): return 800
        def height(self): return 600
        def update(self): self.atualizacoes += 1
        def setFocus(self): pass
    w = Tela(**k)
    w.clicado = Sinal()
    return w


# ---- nanites ----
w = criar(W.NucleoNanites)
assert w.motor.n == 3500 and w.qualidade == "normal"
for _ in range(5):
    w._tick()
assert w._quadro.shape[2] == 4 and w._quadro.shape[0] == w._quadro.shape[1] % 1000 and w.atualizacoes == 5
assert w._quadro.shape[0] % 4 == 0 and 160 <= w._quadro.shape[0] <= 640
# mouse: mover -> motor recebe coordenadas normalizadas; centro = (0,0)
w.mouseMoveEvent(Ev(400, 300))
assert abs(w.motor.mouse[0]) < 1e-6 and abs(w.motor.mouse[1]) < 1e-6
w.mouseMoveEvent(Ev(400 + 300 * 0.92, 300))
assert abs(w.motor.mouse[0] - 1.0) < 1e-6
# segurar puxa (botao 1), direito empurra (2); soltar libera
w.mousePressEvent(Ev(400, 300, 1)); assert w.motor.botao == 1
w.mouseReleaseEvent(Ev(400, 300, 1)); assert w.motor.botao == 0
w.mousePressEvent(Ev(400, 300, 2)); assert w.motor.botao == 2
w.mouseReleaseEvent(Ev(400, 300, 2))
# clique curto sem mover emite clicado (pausa o microfone); arrastar nao
cliques = []
w.clicado.connect(lambda: cliques.append(1))
w.mousePressEvent(Ev(100, 100)); w.mouseReleaseEvent(Ev(100, 100)); assert cliques == [1]
w.mousePressEvent(Ev(100, 100)); w.mouseMoveEvent(Ev(150, 140)); w.mouseReleaseEvent(Ev(150, 140)); assert cliques == [1]
# arrastar com o esquerdo gira a nuvem
y0 = w.motor.yaw
w.mousePressEvent(Ev(100, 100)); w.mouseMoveEvent(Ev(100, 100)); w.mouseMoveEvent(Ev(220, 100))
assert w.motor.yaw != y0
w.mouseReleaseEvent(Ev(220, 100))
# sair da janela solta tudo
w.mousePressEvent(Ev(1, 1)); w.leaveEvent(None); assert w.motor.botao == 0 and w.motor.mouse is None
# roda do mouse
w.wheelEvent(types.SimpleNamespace(angleDelta=lambda: types.SimpleNamespace(y=lambda: 120)))
assert w.motor.zoom > 1.0
# projecao e dispersao
import numpy as np
assert w.projetar(np.array([[0.0, 0.0], [0.5, 0.5]], dtype=np.float32)) and w.motor.modo == "proj"
w.dispersar(); assert w.motor.modo == "esfera"
# cor
w.definir_cor(fakeqt.FakeQColor("#ff0000")); assert w._rgb == (255, 0, 0)
w.definir_cor(fakeqt.FakeQColor("nao-e-cor")); assert w._rgb == (255, 0, 0), "cor invalida e ignorada"
# qualidade recria o motor com outra quantidade de particulas
w.definir_qualidade("leve"); assert w.motor.n == 1500 and w.qualidade == "leve"
w.definir_qualidade("invalida"); assert w.qualidade == "leve"
# qualidade adaptativa: PC lento reduz a escala; PC folgado devolve ate o limite escolhido
base = W.ESCALAS["leve"]
for _ in range(60):
    w._ajustar_qualidade(40.0)
assert w._escala < base and w._escala >= 0.3
for _ in range(400):
    w._ajustar_qualidade(3.0)
assert abs(w._escala - base) < 1e-9
# fala: o nivel de voz sobe com falando=True e cai sem ele
w.definir_falando(True)
n = max(w._nivel_voz(t * 0.016, 0.016) for t in range(120))
assert n > 0.3
w.definir_falando(False); w.flash = 0.0
assert w._nivel_voz(1.0, 0.016) == 0.0
w.pausado = True; w.definir_falando(True)
assert w._nivel_voz(1.0, 0.016) == 0.0, "pausado: nao pulsa"
w.pausado = False
w.pulsar(0.8); assert w._nivel_voz(1.0, 0.016) >= 0.8

# ---- coracao ----
c = criar(W.NucleoCoracao)
for _ in range(5):
    c._tick()
assert c._quadro is not None
c.mousePressEvent(Ev(400, 300)); c.mouseMoveEvent(Ev(450, 300))
assert c.motor.botao == 1 and c.motor.mouse is not None
for _ in range(30):
    c._tick()
assert c.motor.energia > 0.2, "segurar o mouse eleva a energia do campo"
c.mouseReleaseEvent(Ev(450, 300))
c.definir_falando(True)
for _ in range(30):
    c._tick()
assert c.motor.nivel_voz > 0.0

# ---- universo (dados reais) ----
u = criar(W.NucleoUniverso)
u._t_obs = time.perf_counter() + 1e9           # nao dispara a thread do Obsidian neste teste
u._tick()
d = u.motor.dados
assert d["cpu"] is None or 0 <= d["cpu"] <= 100
txt = dict(u.motor.textos())
assert set(txt) == {"CPU", "RAM", "TAREFAS", "NOTAS"}
# leitura do Vault em thread: resumo chega e atualiza o Universo
vault = os.path.join(AQUI, "_vault_teste")
os.makedirs(vault, exist_ok=True)
open(os.path.join(vault, "Nota A.md"), "w", encoding="utf-8").write("- [ ] fazer isso\n- [ ] e aquilo\n- [x] feito\n")
u2 = criar(W.NucleoUniverso)
u2.definir_vault(vault)
u2._atualizar_dados()
for _ in range(100):
    if not u2._lendo and u2._resumo_obsidian is not None:
        break
    time.sleep(0.02)
u2._atualizar_dados()
assert u2.motor.dados["obsidian"] and u2.motor.dados["notas"] == 1 and u2.motor.dados["tarefas"] == 2
assert dict(u2.motor.textos())["TAREFAS"] == "2 pendentes" and u2.motor.luas_pos(300)[0][0] == "Nota A"
# trocar a qualidade nao perde os dados do Obsidian
u2.definir_qualidade("alta")
assert u2.motor.dados["notas"] == 1
# vault inexistente: sem erro
u3 = criar(W.NucleoUniverso); u3.definir_vault("/nao/existe"); u3._ler_obsidian("/nao/existe")
assert u3._resumo_obsidian["ativo"] is False
# arrastar gira o universo
y0 = u.motor.yaw
u.mousePressEvent(Ev(100, 100)); u.mouseMoveEvent(Ev(100, 100)); u.mouseMoveEvent(Ev(300, 100))
assert u.motor.yaw != y0
import shutil; shutil.rmtree(vault, ignore_errors=True)
print("WIDGETS_OK")
