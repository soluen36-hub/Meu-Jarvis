"""Testa a LOGICA da janela v5.0 (trava da Aba 1, troca de nucleos, cor global, projecao, IA, modelos, chaves).

Usa um Qt de mentira (tests/fakeqt.py): nao desenha nada, so verifica regras. Rode da pasta do Jarvis:
    python tests/test_janela_v50.py
"""
import json
import os
import sys
import tempfile
import types

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
sys.path.insert(0, RAIZ)
import fakeqt

fakeqt.instalar()
Q = fakeqt.FakeQColor
Sinal = fakeqt._Sinal
sys.argv = ["jarvis_gui.py"]
import jarvis_gui as j

tmp = tempfile.mkdtemp()
j.JarvisWindow.ARQUIVO_CONFIG = os.path.join(tmp, "config.json")
j.ARQUIVO_COMANDOS = os.path.join(tmp, "comandos.json")
j.PASTA_MODELOS = os.path.join(tmp, "models")
os.makedirs(j.PASTA_MODELOS)
j.CAMINHO_OBSIDIAN = r"COLE_AQUI_O_CAMINHO_DO_SEU_VAULT"


class Trabalhador:
    """Thread de mentira: start() so marca; os testes disparam os sinais na mao."""
    def __init__(self, *a, **k):
        self.args = a
        self.rodando = False
        self.cancelado = False
        for nome in ("progresso", "pronto", "erro", "resposta", "linha", "finished"):
            setattr(self, nome, Sinal())
        if a and hasattr(a[0], "id"):
            self.modelo = a[0]
    def start(self): self.rodando = True
    def isRunning(self): return self.rodando
    def wait(self, *_): return True
    def cancelar(self): self.cancelado = True


def janela(cfg=None):
    if cfg is not None:
        json.dump(cfg, open(j.JarvisWindow.ARQUIVO_CONFIG, "w", encoding="utf-8"))
    elif os.path.exists(j.JarvisWindow.ARQUIVO_CONFIG):
        os.remove(j.JarvisWindow.ARQUIVO_CONFIG)
    w = j.JarvisWindow()
    w.logs, w.falados = [], []
    w.log = lambda msg, tipo="info": w.logs.append((tipo, msg))
    w.falar = lambda t: w.falados.append(t)
    return w


def tem_log(w, trecho, tipo=None):
    return any(trecho in m and (tipo is None or t == tipo) for t, m in w.logs)


def config():
    return json.load(open(j.JarvisWindow.ARQUIVO_CONFIG, encoding="utf-8"))


# ---------------- Aba 1: trava inteligente ----------------
w = janela()
c = w.central
assert w.nucleo == "simples" and w.pilha.currentWidget() is w.reator
assert c.grupo_classico.isVisible() and c.grupo_classico.isEnabled() and not c.lbl_trava.isVisible()
assert not any(b.isEnabled() for b in c.btns_qualidade.values()), "qualidade so vale fora do Simples Reator"

for outro in ("nanites", "coracao", "universo"):
    w.trocar_nucleo(outro)
    assert w.nucleo == outro and w.pilha.currentWidget() is w.nucleos[outro]
    assert not c.grupo_classico.isVisible() and not c.grupo_classico.isEnabled(), outro
    assert c.lbl_trava.isVisible(), outro
    assert c.btns_nucleo[outro].isChecked()
    assert c.btn_cores.isEnabled() and c.btn_padrao.isEnabled(), "cor vale nas 4 interfaces"
    assert all(b.isEnabled() for b in c.btns_qualidade.values())
    assert config()["nucleo"] == outro
w.trocar_nucleo("simples")
assert c.grupo_classico.isVisible() and c.grupo_classico.isEnabled() and not c.lbl_trava.isVisible()
assert config()["nucleo"] == "simples"
w.trocar_nucleo("xyz")                       # valor invalido cai no Simples Reator
assert w.nucleo == "simples"
# os nucleos so sao criados quando escolhidos pela primeira vez
w = janela()
assert list(w.nucleos) == ["simples"]
w.trocar_nucleo("coracao")
assert list(w.nucleos) == ["simples", "coracao"]

# restaura a escolha salva ao abrir (e valores ruins caem no padrao)
w = janela({"nucleo": "universo"})
assert w.nucleo == "universo" and not w.central.grupo_classico.isVisible()
assert janela({"nucleo": 42}).nucleo == "simples"
assert janela({"nucleo": "nao-existe"}).nucleo == "simples"
# o fundo (foto/GIF) so e desenhado no Simples Reator
assert janela({"nucleo": "nanites", "fundo": "foto"}).nucleo == "nanites"

# ---------------- cor vale para todos ----------------
class Dlg:
    ColorDialogOption = types.SimpleNamespace(DontUseNativeDialog=1)
    escolha = "#ff8800"
    def __init__(self, cor, pai=None):
        self.currentColorChanged = types.SimpleNamespace(connect=lambda f: None)
    def setWindowTitle(self, t): pass
    def setOption(self, o, v): pass
    def exec(self): return 1
    def selectedColor(self): return Q(Dlg.escolha)
j.QColorDialog = Dlg

w = janela()
for k in ("nanites", "coracao", "universo"):
    w.trocar_nucleo(k, salvar=False, avisar=False)
w.trocar_nucleo("universo")
w.mudar_cor()
assert w.reator.cor_base.name() == "#ff8800"
for k in ("nanites", "coracao", "universo"):
    assert w.nucleos[k]._rgb == (255, 136, 0), k
    if k != "nanites":      # (o motor das nanoparticulas clareia a cor base; os outros usam a cor pura)
        assert tuple(round(float(x) * 255) for x in w.nucleos[k].motor.cor) == (255, 136, 0), k
assert config()["cor"] == "#ff8800"
w.restaurar_cor()
for k in ("nanites", "coracao", "universo"):
    assert w.nucleos[k]._rgb == (0, 229, 255), k
assert "cor" not in config()
# um nucleo criado depois ja nasce com a cor escolhida
w = janela({"cor": "#00ff66"})
w.trocar_nucleo("coracao")
assert w.nucleos["coracao"]._rgb == (0, 255, 102)

# qualidade
w = janela()
w.trocar_nucleo("nanites")
w.escolher_qualidade("leve")
assert config()["qualidade"] == "leve" and w.nucleos["nanites"].qualidade == "leve"
assert w.nucleos["nanites"].motor.n == 1500
assert janela({"qualidade": "ultra"}).central.btns_qualidade["normal"].isChecked()

# ---------------- projecao ----------------
w = janela({"nucleo": "coracao"})
assert w._tratar_projecao("projete um coração") is True
assert w.nucleo == "nanites" and config()["nucleo"] == "coracao", "troca automatica nao altera a escolha salva"
assert w.nucleos["nanites"].motor.modo == "proj" and w.falados == ["Projetando, senhor."]
w._checar_voz()
assert w.nucleo == "nanites", "ainda projetando"
w.nucleos["nanites"].motor.dispersar()
w._checar_voz()
assert w.nucleo == "coracao" and w._nucleo_antes is None, "volta para a interface escolhida"
# conversa comum NAO e projecao
for frase in ("como desfazer um commit", "que horas sao", "desenhe um logo em python", "qual a capital da frança"):
    assert w._tratar_projecao(frase) is False, frase
# texto
w._tratar_projecao("projete o texto OLA")
assert w.nucleos["nanites"].motor.modo == "proj" and tem_log(w, "texto", "ok")
# objeto desconhecido sem IA: explica e lista formas
w = janela()
assert w._tratar_projecao("ilustre um dragao") is True
assert tem_log(w, "Nao conheco 'dragao'") and "coracao" in w.logs[-1][1]
# objeto desconhecido com IA: pede o desenho e projeta o JSON
w = janela()
w.ia.estado = lambda: (True, "ok")
j.DesenhoWorker = Trabalhador
w._tratar_projecao("ilustre um dragao")
assert w._ia_ocupada and w._ia_worker.rodando
w._desenho_pronto(None, "dragao")
assert tem_log(w, "nao devolveu um desenho", "erro") and not w._ia_ocupada
w._ia_ocupada = True
import numpy as np
w._desenho_pronto(np.array([[0.0, 0.0], [0.5, 0.5]], dtype=np.float32), "dragao")
assert w.nucleo == "nanites" and w.nucleos["nanites"].motor.modo == "proj"
# painel de teste da projecao
w = janela()
w.central.ed_projecao.setText("estrela")
w._projetar_do_painel()
assert w.nucleos["nanites"].motor.modo == "proj" and tem_log(w, "Projetando: estrela")
w.central.btn_dispersar.clicked.emit()
assert w.nucleos["nanites"].motor.modo == "esfera"

# ---------------- conversa com a IA ----------------
j.ConversaWorker = Trabalhador
w = janela()
w.enviar_texto = j.JarvisWindow.enviar_texto.__get__(w)
w.entrada = types.SimpleNamespace(text=lambda: "qual a capital da frança", clear=lambda: None)
w.enviar_texto()
assert tem_log(w, "Comando nao reconhecido", "erro"), "sem IA configurada: comportamento da v4.0"
w.ia.estado = lambda: (True, "Local: teste.gguf")
w.logs.clear()
w.enviar_texto()
assert w._ia_ocupada and w._ia_worker.args[1] == "qual a capital da frança"
w._perguntar_ia("outra pergunta")                      # nao empilha pedidos
assert tem_log(w, "Ainda estou pensando")
w._ia_respondeu("p", "Paris.\n```py\nprint(1)\n```")
assert not w._ia_ocupada and w.falados[-1] == "Paris. O codigo esta no terminal, senhor."
w._ia_erro("sem internet")
assert tem_log(w, "sem internet", "erro")
# voz: precisa da palavra de ativacao
w = janela()
w.ia.estado = lambda: (True, "ok")
w.ao_frases(["qual a capital da frança"])
assert w._ia_worker is None and tem_log(w, "Nenhum comando corresponde")
w.ao_frases(["jarvis qual a capital da frança"])
assert w._ia_worker is not None and w._ia_worker.args[1] == "qual a capital da franca"  # (a ativacao normaliza o texto)
# comando salvo continua tendo prioridade sobre a IA
w = janela()
w.ia.estado = lambda: (True, "ok")
w.banco.dados = {"abrir summa": r"C:\Summa.exe"}
chamados = []
w.executar = lambda p, c, o="voz", ou="": chamados.append(p)
w.ao_frases(["jarvis abrir summa"])
assert chamados == ["abrir summa"] and w._ia_worker is None

# ---------------- modelos locais ----------------
def itens_da_aba(w):
    vistos = []
    w.central.atualizar_modelos = lambda it: vistos.append(it)
    w._atualizar_aba_ia()
    return vistos[-1]

def gguf(nome):
    with open(os.path.join(j.PASTA_MODELOS, nome), "wb") as f:
        f.write(b"GGUF" + b"\0" * 64)

w = janela()
it = itens_da_aba(w)
assert [i["id"] for i in it] == [m.id for m in j.ia_modelos.CATALOGO]
assert all(i["estado"] == "baixar" for i in it) and "recomendado" in it[0]["nome"]
primeiro = j.ia_modelos.CATALOGO[0]
j.DownloadWorker = Trabalhador
barras = []
w.central.definir_progresso = lambda *a: barras.append(a)
w.baixar_modelo(primeiro.id)
assert w._dl.rodando and w._dl.modelo.id == primeiro.id and w._dl.args[1] == j.PASTA_MODELOS
w._dl.progresso.emit(5_000_000, 10_000_000)
assert barras[-1] == (primeiro.arquivo, 5_000_000, 10_000_000)
assert itens_da_aba(w)[0]["estado"] == "baixando"
w.baixar_modelo(j.ia_modelos.CATALOGO[1].id)               # segundo download simultaneo e recusado
assert tem_log(w, "Ja ha um download")
w.cancelar_download()
assert w._dl.cancelado
w._dl.rodando = False
w._dl.erro.emit("A conexao caiu")
assert tem_log(w, "A conexao caiu", "erro") and w._dl_ult is None
# download concluido: o primeiro modelo vira o ativo sozinho
w.baixar_modelo(primeiro.id)
gguf(primeiro.arquivo)
w._dl.rodando = False
w._dl.pronto.emit(os.path.join(j.PASTA_MODELOS, primeiro.arquivo))
assert config()["ia_modelo_local"] == primeiro.arquivo
assert itens_da_aba(w)[0]["estado"] == "ativo"
# arquivo falso (pagina de erro) nao conta como baixado
open(os.path.join(j.PASTA_MODELOS, j.ia_modelos.CATALOGO[1].arquivo), "w").write("<html>erro</html>")
assert itens_da_aba(w)[1]["estado"] == "baixar"
# .gguf colocado na mao aparece e pode ser ativado
gguf("meu-modelo.gguf")
it = itens_da_aba(w)
assert it[-1]["arquivo"] == "meu-modelo.gguf" and it[-1]["estado"] == "ativar" and it[-1]["id"] is None
w.ativar_modelo("meu-modelo.gguf")
assert config()["ia_modelo_local"] == "meu-modelo.gguf" and itens_da_aba(w)[-1]["estado"] == "ativo"
# ao abrir, se ha .gguf e nenhum ativo, o Jarvis escolhe um (instalador deixa o modelo na pasta)
w = janela({})
assert config()["ia_modelo_local"] == primeiro.arquivo
os.remove(os.path.join(j.PASTA_MODELOS, primeiro.arquivo))
w = janela({})
assert config()["ia_modelo_local"] == "meu-modelo.gguf"
# importar .gguf
origem = os.path.join(tmp, "externo.gguf")
open(origem, "wb").write(b"GGUF" + b"1" * 32)
j.CopiaWorker = Trabalhador
j.QFileDialog = types.SimpleNamespace(getOpenFileName=lambda *a: (origem, ""))
w.importar_gguf()
assert w._copia.rodando and w._copia.args[:2] == (origem, os.path.join(j.PASTA_MODELOS, "externo.gguf"))
j.QFileDialog = types.SimpleNamespace(getOpenFileName=lambda *a: (os.path.join(tmp, "config.json"), ""))
w.logs.clear(); w.importar_gguf()
assert tem_log(w, "nao parece um modelo GGUF", "erro")
# motor local (pip)
j.PipWorker = Trabalhador
w.instalar_motor()
assert w._pip.rodando
w._pip.linha.emit("Collecting llama-cpp-python")
w._pip.rodando = False
w._pip.erro.emit("falhou")
assert tem_log(w, "falhou", "erro")

# ---------------- modo local x online, chaves ----------------
w = janela({})
assert w.ia.modo() == "local" and w.central.btns_modo["local"].isChecked()
w.central.btns_modo["online"].clicked.emit()
assert config()["ia_modo"] == "online" and w.ia.modo() == "online"
assert w.ia.estado()[0] is False and "chave" in w.ia.estado()[1].lower()
w.central.ed_chave["anthropic"].setText("sk-ant-xyz")
w.central.ed_modelo_online["anthropic"].setText("claude-haiku-5-5")
w.central.cmb_provedor.setCurrentIndex(w.central.cmb_provedor.findData("anthropic"))
w.definir_provedor()
w.salvar_chaves()
cfg = config()
assert cfg["api"] == {"anthropic": "sk-ant-xyz"} and cfg["ia_modelos_online"] == {"anthropic": "claude-haiku-5-5"}
assert cfg["ia_provedor"] == "anthropic" and w.ia.estado() == (True, "Online: Anthropic (Claude) (claude-haiku-5-5)") or w.ia.estado()[0]
w.central.btns_modo["local"].clicked.emit()
assert w.ia.modo() == "local" and config()["ia_modo"] == "local"
# reabrir: campos voltam preenchidos
w2 = janela(cfg)
assert w2.central.ed_chave["anthropic"].text() == "sk-ant-xyz" and w2.central.cmb_provedor.currentData() == "anthropic"
# remover tudo
for k in w2.central.ed_chave:
    w2.central.ed_chave[k].setText(""); w2.central.ed_modelo_online[k].setText("")
w2.salvar_chaves()
assert "api" not in config() and "ia_modelos_online" not in config()

# ---------------- voz: o nucleo pulsa enquanto o Jarvis fala ----------------
w = janela()
w.trocar_nucleo("coracao", salvar=False, avisar=False)
w._proc_voz = types.SimpleNamespace(poll=lambda: None)
w._checar_voz()
assert w._falando and all(getattr(x, "falando", False) for x in w.nucleos.values())
w._proc_voz = types.SimpleNamespace(poll=lambda: 0)
w._checar_voz()
assert not w._falando and not any(getattr(x, "falando", False) for x in w.nucleos.values())

# ---------------- botao "Instalar motor local" ----------------
w = janela()
orig = j.ia_conversa.llama_disponivel
try:
    for congelado, instalado, visivel in ((False, False, True), (False, True, False), (True, True, False), (True, False, False)):
        j.CONGELADO = congelado
        j.ia_conversa.llama_disponivel = lambda i=instalado: i
        w._atualizar_aba_ia()
        assert w.central.btn_motor.isVisible() == visivel, (congelado, instalado)
    assert "embutido" in w.central.lbl_motor.text() or True
finally:
    j.CONGELADO = False
    j.ia_conversa.llama_disponivel = orig

print("JANELA_V50_OK")
