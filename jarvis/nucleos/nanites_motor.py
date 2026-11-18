"""Motor das Nanoparticulas (Nanites): nuvem 3D de milhares de microparticulas com fisica de mouse.

Sem Qt: a janela (nanites.py) so repassa eventos de mouse e pinta o quadro.
Coordenadas: x para a direita, y para BAIXO (como a tela), z para quem olha; unidades normalizadas
(a esfera tem raio ~0.7; a tela vai de -1 a 1).
"""
import numpy as np

from . import render as R

F0 = 3.2            # distancia da "camera" (perspectiva)
SIGMA_MOUSE = 0.17  # alcance do mouse sobre a nuvem
QUALIDADES = {"leve": 1500, "normal": 3500, "alta": 7000}


class MotorNanites:
    def __init__(self, rgb=(0, 229, 255), n=3500, semente=7):
        self.rng = np.random.default_rng(semente)
        self.n = int(n)
        self.t = 0.0
        self.yaw, self.pitch = 0.0, 0.25
        self.wy, self.wp = 0.12, 0.0         # velocidades angulares (rad/s), com inercia
        self.auto_wy = 0.12
        self.zoom = 1.0
        self.mouse = None                    # (x, y) normalizados ou None
        self.mouse_v = np.zeros(2, dtype=np.float32)
        self._mouse_t = None
        self.botao = 0                       # 0 nada, 1 esquerdo (puxa), 2 direito (empurra)
        self.segurando = 0.0                 # ha quanto tempo o botao esta apertado
        self.nivel_voz = 0.0
        self.modo = "esfera"
        self.proj_ate = None
        self.H_esfera, self._grupo = self._esfera()
        self.H = self.H_esfera
        self.P = self.H * 1.0 + self.rng.normal(0, 0.35, (self.n, 3)).astype(np.float32)   # entra "se montando"
        self.V = np.zeros((self.n, 3), dtype=np.float32)
        self.definir_cor(rgb)

    # ---- formas ----
    def _esfera(self):
        n, rng = self.n, self.rng
        d = rng.normal(size=(n, 3)).astype(np.float32)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
        r = 0.70 * (1.0 - 0.55 * rng.random(n) ** 2.2)             # casca densa com cauda para dentro
        pos = d * r[:, None]
        grupo = np.full(n, -1, dtype=np.int8)
        for k in range(3):                                          # tres "aglomerados" coloridos
            c = rng.normal(size=3)
            c = (c / np.linalg.norm(c) * 0.62).astype(np.float32)
            sel = (rng.random(n) < 0.11) & (grupo < 0)
            m = rng.uniform(0.35, 0.8, sel.sum()).astype(np.float32)[:, None]
            pos[sel] = pos[sel] * (1 - m) + c * m + rng.normal(0, 0.03, (sel.sum(), 3)).astype(np.float32)
            grupo[sel] = k
        return pos.astype(np.float32), grupo

    def definir_cor(self, rgb):
        base = R.rgb01(rgb)
        claro = R.misturar(base, np.ones(3, dtype=np.float32), 0.62)
        self.cor_base = claro
        acentos = [R.girar_matiz(base, g) for g in (-55, -130, 120)]
        C = np.tile(claro, (self.n, 1)).astype(np.float32)
        for k, a in enumerate(acentos):
            C[self._grupo == k] = a
        self.C = C

    # ---- projecao (ilustracao feita de particulas) ----
    def projetar(self, pontos, duracao=14.0):
        pts = np.asarray(pontos, dtype=np.float32)
        if pts.ndim != 2 or len(pts) == 0:
            return False
        idx = self.rng.integers(0, len(pts), self.n)
        T = pts[idx] * 0.80 + self.rng.normal(0, 0.004, (self.n, 2)).astype(np.float32)
        self.H = np.column_stack([T, self.rng.normal(0, 0.02, self.n)]).astype(np.float32)
        self.modo = "proj"
        self.proj_ate = self.t + float(duracao)
        return True

    def dispersar(self):
        self.modo = "esfera"
        self.proj_ate = None
        self.H = self.H_esfera
        self.V += self.rng.normal(0, 0.6, self.V.shape).astype(np.float32)    # "explode" suavemente

    def convergencia(self, tol=0.03):
        """Fracao das particulas perto do destino (usada nos testes e para saber se a forma ja se formou)."""
        d = np.linalg.norm(self.P - self.H, axis=1)
        return float((d < tol).mean())

    # ---- entrada do usuario ----
    def mover(self, x, y, agora):
        if x is None:
            self.mouse = None
            self._mouse_t = None
            self.mouse_v[:] = 0
            return
        if self.mouse is not None and self._mouse_t is not None:
            dt = max(1e-3, agora - self._mouse_t)
            v = np.array([x - self.mouse[0], y - self.mouse[1]], dtype=np.float32) / dt
            self.mouse_v = 0.6 * self.mouse_v + 0.4 * np.clip(v, -6, 6)
        self.mouse = (float(x), float(y))
        self._mouse_t = agora

    def apertar(self, botao):
        self.botao = botao
        self.segurando = 0.0

    def soltar(self):
        self.botao = 0

    def girar(self, dx, dy, dt):
        """Arrastar: gira a nuvem (com inercia ao soltar)."""
        self.yaw += dx * 2.4
        self.pitch += dy * 2.4
        dt = max(dt, 1e-3)
        self.wy = float(np.clip(dx * 2.4 / dt, -7, 7))
        self.wp = float(np.clip(dy * 2.4 / dt, -7, 7))

    def ampliar(self, passos):
        self.zoom = float(np.clip(self.zoom * (1.0 + 0.1 * passos), 0.5, 2.5))

    # ---- simulacao ----
    def passo(self, dt):
        dt = min(float(dt), 0.05)
        self.t += dt
        proj = self.modo == "proj"
        if proj and self.proj_ate is not None and self.t > self.proj_ate:
            self.dispersar()
            proj = False
        if self.botao:
            self.segurando += dt

        # rotacao com inercia (na projecao a nuvem volta a encarar a tela)
        self.yaw += self.wy * dt
        self.pitch += self.wp * dt
        alvo = 0.0 if proj else self.auto_wy
        k = float(np.exp(-1.8 * dt))
        self.wy = alvo + (self.wy - alvo) * k
        self.wp *= k
        if proj and self.botao == 0:
            self.yaw = (self.yaw + np.pi) % (2 * np.pi) - np.pi
            f = min(1.0, 3.0 * dt)
            self.yaw -= self.yaw * f
            self.pitch -= self.pitch * f
        self.pitch = float(np.clip(self.pitch, -1.45, 1.45))
        Rm = R.matriz_rotacao(self.yaw, self.pitch)

        # mola ate o destino + turbulencia leve (a nuvem "respira")
        resp = 1.0 + (0.0 if proj else 0.03 * np.sin(1.1 * self.t)) + 0.10 * self.nivel_voz
        K = 14.0 if proj else 5.0
        F = (self.H * resp - self.P) * K
        if not proj:
            F += 0.30 * np.sin(self.P[:, [1, 2, 0]] * 3.1 + self.t * 0.9)

        # fisica do mouse (calculada no espaco da vista e devolvida ao espaco do modelo)
        if self.mouse is not None:
            Pv = self.P @ Rm.T
            pers = F0 / (F0 - Pv[:, 2])
            sx, sy = Pv[:, 0] * pers * self.zoom, Pv[:, 1] * pers * self.zoom
            dx, dy = self.mouse[0] - sx, self.mouse[1] - sy
            d2 = dx * dx + dy * dy
            w = np.exp(-d2 / (2 * SIGMA_MOUSE ** 2))
            if self.botao == 1:           # puxa (cada segundo segurando, mais forte)
                forca = 42.0 * (1.0 + min(2.0, self.segurando))
                Fv = np.column_stack([dx * w * forca, dy * w * forca, -Pv[:, 2] * w * 6.0])
            elif self.botao == 2:         # empurra
                dist = np.sqrt(d2) + 0.06
                Fv = np.column_stack([-dx / dist * w * 60.0, -dy / dist * w * 60.0, np.zeros(self.n)])
            else:                         # passar o mouse arrasta a "areia" na direcao do movimento
                Fv = np.column_stack([self.mouse_v[0] * w * 9.0, self.mouse_v[1] * w * 9.0, np.zeros(self.n)])
                Fv += np.column_stack([-dy * w * 0.8, dx * w * 0.8, np.zeros(self.n)]) * np.hypot(*self.mouse_v) * 0.4
            F += Fv.astype(np.float32) @ Rm

        self.V += F * dt
        self.V *= float(np.exp(-2.6 * dt))
        self.P += self.V * dt
        self.mouse_v *= float(np.exp(-4.0 * dt))

    # ---- desenho ----
    def quadro(self, lado, ganho=1.5):
        Rm = R.matriz_rotacao(self.yaw, self.pitch)
        Pv = self.P @ Rm.T
        pers = F0 / (F0 - Pv[:, 2])
        esc = lado / 2.0 * 0.92 * self.zoom
        px = lado / 2.0 + Pv[:, 0] * pers * esc
        py = lado / 2.0 + Pv[:, 1] * pers * esc
        prof = np.clip((Pv[:, 2] + 0.9) / 1.8, 0.0, 1.0)
        peso = (0.45 + 1.1 * prof) * (1.7 if self.modo == "proj" else 1.0) * (1.0 + 0.5 * self.nivel_voz)
        buf = R.novo_quadro(lado, lado)
        R.splat(buf, px, py, peso, self.C)
        R.bloom(buf, 0.5)
        return R.para_bgra(buf, ganho)
