"""Motor do Coracao: esfera luminosa organica com batimento (sistole/diastole) e orbes em orbita."""
import numpy as np

from . import render as R

QUALIDADES = {"leve": 900, "normal": 1800, "alta": 3200}


def batida(fase):
    """Envoltoria 'lub-dub' (0..1): dois pulsos suaves por ciclo, o segundo menor."""
    f = fase % 1.0
    return float(np.exp(-((f - 0.10) / 0.055) ** 2) + 0.55 * np.exp(-((f - 0.30) / 0.07) ** 2))


class MotorCoracao:
    def __init__(self, rgb=(0, 229, 255), n=1800, orbes=13, semente=11):
        self.rng = np.random.default_rng(semente)
        self.n, self.t = int(n), 0.0
        self.bpm = 58.0
        self.fase = 0.0
        self.pulso = 0.0                  # suavizado da batida
        self.nivel_voz = 0.0
        self.energia = 0.0                # 0..1: sobe ao segurar o mouse
        self.mouse = None
        self.botao = 0
        self.yaw, self.pitch = 0.0, 0.2
        d = self.rng.normal(size=(self.n, 3)).astype(np.float32)
        self.D = d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-6)
        self.fase_ruido = self.rng.uniform(0, 6.28, (self.n, 3)).astype(np.float32)
        no = int(orbes)
        self.raio_o = self.rng.uniform(0.62, 1.05, no).astype(np.float32)
        self.vel_o = (self.rng.uniform(0.35, 0.9, no) * self.rng.choice([-1, 1], no)).astype(np.float32)
        self.ang_o = self.rng.uniform(0, 6.28, no).astype(np.float32)
        self.incl_o = self.rng.uniform(-1.2, 1.2, no).astype(np.float32)
        self.eixo_o = self.rng.uniform(0, 6.28, no).astype(np.float32)
        self.tam_o = self.rng.uniform(0.018, 0.04, no).astype(np.float32)
        self.R_extra = np.zeros(no, dtype=np.float32)        # deslocamento causado pelo mouse
        self.V_extra = np.zeros(no, dtype=np.float32)
        self.definir_cor(rgb)

    def definir_cor(self, rgb):
        base = R.rgb01(rgb)
        self.cor = base
        self.cor_claro = R.misturar(base, np.ones(3, dtype=np.float32), 0.55)
        self.cor_orbe = R.girar_matiz(base, 35)

    # ---- entrada ----
    def mover(self, x, y):
        self.mouse = None if x is None else (float(x), float(y))

    def apertar(self, botao):
        self.botao = botao

    def soltar(self):
        self.botao = 0

    def girar(self, dx, dy):
        self.yaw += dx * 2.2
        self.pitch = float(np.clip(self.pitch + dy * 2.2, -1.2, 1.2))

    # ---- simulacao ----
    def passo(self, dt):
        dt = min(float(dt), 0.05)
        self.t += dt
        bpm = self.bpm * (1.0 + 0.35 * self.energia + 0.5 * self.nivel_voz)
        self.fase += dt * bpm / 60.0
        alvo = batida(self.fase) + 0.8 * self.nivel_voz * (0.6 + 0.4 * np.sin(self.t * 11.0))
        self.pulso += (alvo - self.pulso) * min(1.0, dt * 18.0)
        alvo_e = 1.0 if (self.botao and self.mouse is not None) else 0.0
        self.energia += (alvo_e - self.energia) * min(1.0, dt * (3.0 if alvo_e else 1.2))
        self.yaw += dt * 0.18
        self.ang_o += self.vel_o * dt * (1.0 + 1.6 * self.energia + 0.8 * self.pulso)
        # mouse segurado: as orbes proximas do cursor sao puxadas (esq.) ou afastadas (dir.)
        if self.mouse is not None and self.botao:
            px, py, _ = self._orbes_xyz()
            mx, my = self.mouse
            d = np.hypot(px - mx, py - my) + 0.05
            sinal = 1.0 if self.botao == 1 else -1.0
            alvo_r = np.where(d < 0.55, -sinal * 0.30 * (1 - d / 0.55), 0.0)
            self.V_extra += (alvo_r - self.R_extra) * 18.0 * dt
        self.V_extra *= float(np.exp(-5.0 * dt))
        self.R_extra += self.V_extra * dt
        self.R_extra *= float(np.exp(-0.8 * dt))
        self.R_extra = np.clip(self.R_extra, -0.4, 0.5)

    def _orbes_xyz(self):
        r = self.raio_o + self.R_extra + 0.04 * self.pulso
        x0, y0 = r * np.cos(self.ang_o), r * np.sin(self.ang_o)
        ci, si = np.cos(self.incl_o), np.sin(self.incl_o)
        x1, y1, z1 = x0, y0 * ci, y0 * si
        ce, se = np.cos(self.eixo_o), np.sin(self.eixo_o)
        x2, y2, z2 = x1 * ce - y1 * se, x1 * se + y1 * ce, z1
        Rm = R.matriz_rotacao(self.yaw, self.pitch)
        P = np.column_stack([x2, y2, z2]) @ Rm.T
        return P[:, 0], P[:, 1], P[:, 2]

    # ---- desenho ----
    def quadro(self, lado, ganho=1.35):
        buf = R.novo_quadro(lado, lado)
        c = lado / 2.0
        esc = lado / 2.0 * 0.9
        raio = 0.40 * (1.0 + 0.16 * self.pulso + 0.05 * self.energia)
        # "pele" organica: casca de particulas deformada por ruido que se move
        ruido = (np.sin(self.D[:, [1, 2, 0]] * 3.0 + self.t * 0.8 + self.fase_ruido) * 0.5).sum(1) * 0.09
        Rm = R.matriz_rotacao(self.yaw * 1.3, self.pitch)
        P = (self.D * (raio * (1.0 + ruido))[:, None]) @ Rm.T
        pers = 3.2 / (3.2 - P[:, 2])
        prof = np.clip((P[:, 2] / raio + 1) / 2, 0, 1)
        R.splat(buf, c + P[:, 0] * pers * esc, c + P[:, 1] * pers * esc, 0.5 + 0.9 * prof,
                np.tile(self.cor_claro, (self.n, 1)))
        # brilho interno (miolo) e halo que "respira" com a batida
        esfera_k = 1.0 + 0.9 * self.pulso
        R.esfera_luz(buf, c, c, esc * raio * 0.85, self.cor, 0.30 * esfera_k)
        R.esfera_luz(buf, c, c, esc * raio * 0.40, self.cor_claro, 0.30 * esfera_k)
        R.esfera_luz(buf, c, c, esc * raio * 1.35, self.cor, 0.05 + 0.09 * self.pulso + 0.08 * self.energia)
        # orbes
        ox, oy, oz = self._orbes_xyz()
        for x, y, z, tam in sorted(zip(ox, oy, oz, self.tam_o), key=lambda a: a[2]):
            pf = 3.2 / (3.2 - z)
            R.esfera_luz(buf, c + x * pf * esc, c + y * pf * esc, tam * esc * pf, self.cor_orbe, 1.5 + 0.4 * z)
        R.bloom(buf, 0.45)
        return R.para_bgra(buf, ganho)
