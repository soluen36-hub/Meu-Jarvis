"""Widgets Qt das interfaces do nucleo (Nanites, Coracao, Universo).

Cada um segue o mesmo "contrato" do ReatorArc classico, para a janela trocar de nucleo sem cerimonia:
  clicado (sinal), ouvindo, pausado, definir_cor(cor), pulsar(forca), definir_falando(bool),
  definir_qualidade(nome), iniciar()/parar() (o relogio so roda enquanto o widget esta visivel).
O desenho vem dos motores numpy (sem Qt); aqui so ha tempo, mouse e pintura.
"""
import math
import threading
import time

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import render as R
from .coracao_motor import MotorCoracao, QUALIDADES as Q_CORACAO
from .nanites_motor import MotorNanites, QUALIDADES as Q_NANITES
from .universo_motor import MotorUniverso, QUALIDADES as Q_UNIVERSO

ESCALAS = {"leve": 0.45, "normal": 0.62, "alta": 0.9}      # tamanho do quadro interno / widget
QUALIDADE_PADRAO = "normal"
QUADRO_MS = 16


def cor_para_rgb(cor, padrao=(0, 229, 255)):
    c = QColor(cor) if not isinstance(cor, QColor) else cor
    return (c.red(), c.green(), c.blue()) if c.isValid() else padrao


class NucleoBase(QWidget):
    clicado = Signal()
    NOME = "base"
    ESC = 0.92                  # (metade do lado) * ESC = unidade do motor em pixels do quadro
    QUALIDADES = Q_NANITES
    MOVIMENTO_CLIQUE = 6        # px: acima disso o gesto e "arrastar", nao "clicar"

    def __init__(self, cor=None, qualidade=QUALIDADE_PADRAO, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 300)
        self.setMouseTracking(True)
        self.ouvindo = False
        self.pausado = False
        self.falando = False
        self.flash = 0.0
        self.qualidade = qualidade if qualidade in ESCALAS else QUALIDADE_PADRAO
        self._escala = ESCALAS[self.qualidade]
        self._rgb = cor_para_rgb(cor) if cor else (0, 229, 255)
        self._ult = time.perf_counter()
        self._media_ms = 12.0
        self._quadro = None
        self._imagem = None
        self._press = None          # (pos, instante, botao, moveu)
        self._ultimo_mouse = None
        self.motor = self._criar_motor()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    # ---- a ser definido por cada nucleo ----
    def _criar_motor(self):
        raise NotImplementedError

    # ---- contrato com a janela ----
    def iniciar(self):
        if not self._timer.isActive():
            self._ult = time.perf_counter()
            self._timer.start(QUADRO_MS)

    def parar(self):
        self._timer.stop()

    def showEvent(self, e):
        self.iniciar()
        super().showEvent(e)

    def hideEvent(self, e):
        self.parar()
        super().hideEvent(e)

    def definir_cor(self, cor):
        self._rgb = cor_para_rgb(cor, self._rgb)
        self.motor.definir_cor(self._rgb)

    def pulsar(self, forca=1.0):
        self.flash = max(self.flash, float(forca))

    def definir_falando(self, sim):
        self.falando = bool(sim)

    def definir_qualidade(self, nome):
        if nome in ESCALAS and nome != self.qualidade:
            self.qualidade = nome
            self._escala = ESCALAS[nome]
            self._recriar_motor()

    def _recriar_motor(self):
        self.motor = self._criar_motor()

    # ---- voz: nivel 0..1 que sobe ao falar (envelope simulado) e com os pulsos de acao ----
    def _nivel_voz(self, t, dt):
        alvo = 0.0
        if self.falando and not self.pausado:
            alvo = 0.45 + 0.30 * math.sin(t * 9.0) * math.sin(t * 3.7 + 1.0) + 0.25 * math.sin(t * 17.0 + 0.5)
            alvo = min(1.0, max(0.0, alvo))
        alvo = max(alvo, self.flash)
        self.flash = max(0.0, self.flash - dt * 1.8)
        return alvo

    # ---- relogio ----
    def _lado(self):
        return R.lado_interno(self.width(), self.height(), self._escala)

    def _tick(self):
        agora = time.perf_counter()
        dt = min(agora - self._ult, 0.05)
        self._ult = agora
        t0 = agora
        ritmo = 0.25 if self.pausado else 1.0
        self.motor.nivel_voz += (self._nivel_voz(agora, dt) - self.motor.nivel_voz) * min(1.0, dt * 14.0)
        self.motor.passo(dt * ritmo)
        lado = self._lado()
        self._quadro = np.ascontiguousarray(self.motor.quadro(lado))
        self._imagem = QImage(self._quadro.data, lado, lado, lado * 4, QImage.Format_RGB32)
        self._ajustar_qualidade((time.perf_counter() - t0) * 1000.0)
        self.update()

    def _ajustar_qualidade(self, ms):
        """Se o PC nao der conta (> ~22 ms por quadro), encolhe o quadro interno; sobra folga, devolve."""
        self._media_ms = 0.9 * self._media_ms + 0.1 * ms
        base = ESCALAS[self.qualidade]
        if self._media_ms > 22 and self._escala > 0.3:
            self._escala = max(0.3, self._escala * 0.92)
            self._media_ms = 16.0
        elif self._media_ms < 9 and self._escala < base:
            self._escala = min(base, self._escala * 1.05)
            self._media_ms = 12.0

    # ---- mouse ----
    def _lado_tela(self):
        return float(min(self.width(), self.height()))

    def _norm(self, pos):
        s = self._lado_tela() / 2.0
        return ((pos.x() - self.width() / 2.0) / (s * self.ESC), (pos.y() - self.height() / 2.0) / (s * self.ESC))

    def _delta_norm(self, a, b):
        s = self._lado_tela() / 2.0
        return ((b.x() - a.x()) / s, (b.y() - a.y()) / s)

    def mousePressEvent(self, e):
        self.setFocus()
        self._press = [e.position(), time.perf_counter(), e.button(), False]
        self._ultimo_mouse = e.position()
        self._ao_apertar(e.button(), e.position())

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._press is not None and not self._press[3]:
            if math.hypot(pos.x() - self._press[0].x(), pos.y() - self._press[0].y()) > self.MOVIMENTO_CLIQUE:
                self._press[3] = True
        ant = self._ultimo_mouse
        self._ultimo_mouse = pos
        self._ao_mover(pos, ant, self._press is not None)

    def mouseReleaseEvent(self, e):
        p, self._press = self._press, None
        self._ao_soltar(e.button())
        if p and not p[3] and p[2] == Qt.LeftButton and time.perf_counter() - p[1] < 0.35:
            self.clicado.emit()          # toque curto = alterna pausa (como no reator classico)

    def leaveEvent(self, e):
        self._press = None
        self._ultimo_mouse = None
        self._ao_sair()

    def wheelEvent(self, e):
        passos = e.angleDelta().y() / 120.0
        if hasattr(self.motor, "ampliar"):
            self.motor.ampliar(passos)

    def _ao_apertar(self, botao, pos): pass
    def _ao_mover(self, pos, ant, apertado): pass
    def _ao_soltar(self, botao): pass
    def _ao_sair(self): pass

    # ---- pintura ----
    def _retangulo(self):
        s = self._lado_tela()
        return QRectF((self.width() - s) / 2.0, (self.height() - s) / 2.0, s, s)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor(0, 0, 0))
        if self._imagem is not None:
            p.drawImage(self._retangulo(), self._imagem)
        self._pintar_extras(p)
        p.end()

    def _pintar_extras(self, p): pass


class NucleoNanites(NucleoBase):
    NOME = "nanites"
    ESC = 0.92
    QUALIDADES = Q_NANITES

    def _criar_motor(self):
        return MotorNanites(self._rgb, n=self.QUALIDADES[self.qualidade])

    def projetar(self, pontos, duracao=14.0):
        ok = self.motor.projetar(pontos, duracao)
        self.pulsar(0.6)
        return ok

    def dispersar(self):
        self.motor.dispersar()

    def _ao_apertar(self, botao, pos):
        self.motor.apertar(2 if botao == Qt.RightButton else 1)

    def _ao_soltar(self, botao):
        self.motor.soltar()

    def _ao_mover(self, pos, ant, apertado):
        x, y = self._norm(pos)
        self.motor.mover(x, y, time.perf_counter())
        if apertado and ant is not None and self._press and self._press[2] != Qt.RightButton:
            dx, dy = self._delta_norm(ant, pos)
            self.motor.girar(dx * 0.7, dy * 0.7, max(self._media_ms / 1000.0, 0.016))

    def _ao_sair(self):
        self.motor.soltar()
        self.motor.mover(None, None, 0.0)


class NucleoCoracao(NucleoBase):
    NOME = "coracao"
    ESC = 0.90
    QUALIDADES = Q_CORACAO

    def _criar_motor(self):
        return MotorCoracao(self._rgb, n=self.QUALIDADES[self.qualidade])

    def _ao_apertar(self, botao, pos):
        self.motor.apertar(2 if botao == Qt.RightButton else 1)

    def _ao_soltar(self, botao):
        self.motor.soltar()

    def _ao_mover(self, pos, ant, apertado):
        x, y = self._norm(pos)
        self.motor.mover(x, y)
        if apertado and ant is not None:
            dx, dy = self._delta_norm(ant, pos)
            self.motor.girar(dx * 0.6, dy * 0.6)

    def _ao_sair(self):
        self.motor.soltar()
        self.motor.mover(None, None)


class NucleoUniverso(NucleoBase):
    NOME = "universo"
    ESC = 0.82
    QUALIDADES = Q_UNIVERSO
    ATUALIZAR_SISTEMA_S = 1.5
    ATUALIZAR_NOTAS_S = 30.0

    def __init__(self, cor=None, qualidade=QUALIDADE_PADRAO, parent=None):
        self._vault = ""
        self._resumo_obsidian = None
        self._lendo = False
        self._t_sis = 0.0
        self._t_obs = -1e9
        self._dados_guardados = None
        super().__init__(cor, qualidade, parent)
        if self._dados_guardados:
            self.motor.definir_dados(*self._dados_guardados)

    def _criar_motor(self):
        m = MotorUniverso(self._rgb, n_poeira=self.QUALIDADES[self.qualidade])
        if self._dados_guardados:
            m.definir_dados(*self._dados_guardados)
        return m

    def definir_vault(self, caminho):
        self._vault = caminho or ""
        self._t_obs = -1e9              # forca nova leitura ja no proximo quadro

    def _atualizar_dados(self):
        agora = time.perf_counter()
        if agora - self._t_sis > self.ATUALIZAR_SISTEMA_S:
            self._t_sis = agora
            try:
                from ..sistema.monitor import amostrar
                self.motor.definir_dados(sistema=amostrar())
            except Exception:
                pass
        if agora - self._t_obs > self.ATUALIZAR_NOTAS_S and not self._lendo:
            self._t_obs = agora
            self._lendo = True
            threading.Thread(target=self._ler_obsidian, args=(self._vault,), daemon=True).start()
        if self._resumo_obsidian is not None:
            self.motor.definir_dados(obsidian=self._resumo_obsidian)
            self._dados_guardados = (None, self._resumo_obsidian)
            self._resumo_obsidian = None

    def _ler_obsidian(self, vault):
        """Roda em outra thread: Vault grande nunca trava a animacao."""
        try:
            from ..sistema.obsidian import resumir
            self._resumo_obsidian = resumir(vault)
        except Exception:
            self._resumo_obsidian = {"ativo": False, "total": 0, "recentes": [], "tarefas": 0}
        finally:
            self._lendo = False

    def _tick(self):
        self._atualizar_dados()
        super()._tick()

    def _ao_mover(self, pos, ant, apertado):
        if apertado and ant is not None:
            dx, dy = self._delta_norm(ant, pos)
            self.motor.girar(dx, dy)

    def _pintar_extras(self, p):
        if self._imagem is None:
            return
        lado = self._imagem.width()
        r = self._retangulo()
        k = r.width() / float(lado)
        cor = QColor(*self._rgb)
        suave = QColor(cor.red(), cor.green(), cor.blue(), 255)
        fonte = QFont("Consolas")
        fonte.setStyleHint(QFont.Monospace)
        fonte.setPixelSize(max(10, int(r.width() * 0.022)))
        p.setFont(fonte)
        textos = self.motor.textos()
        for (x, y, z), (nome, valor) in zip(self.motor.posicoes_texto(lado), textos):
            px, py = r.left() + x * k, r.top() + y * k
            p.setPen(QPen(suave))
            p.drawText(QPointF(px + 12, py - 8), nome)
            p.setPen(QPen(QColor(220, 235, 240, 230)))
            p.drawText(QPointF(px + 12, py + 6), valor)
        fonte.setPixelSize(max(9, int(r.width() * 0.018)))
        p.setFont(fonte)
        p.setPen(QPen(QColor(200, 225, 235, 190)))
        for nome, x, y in self.motor.luas_pos(lado):
            p.drawText(QPointF(r.left() + x * k + 8, r.top() + y * k + 4), nome[:22])


NUCLEOS = (("simples", "Simples Reator"),
           ("nanites", "Nanopartículas (Nanites)"),
           ("coracao", "Coração"),
           ("universo", "Universo"))
CLASSES_NUCLEO = {"nanites": NucleoNanites, "coracao": NucleoCoracao, "universo": NucleoUniverso}
