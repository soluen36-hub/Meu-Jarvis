"""Motor do Universo: galaxia 3D com nos luminosos ligados por linhas finas e dados reais (CPU, RAM, tarefas, notas)."""
import numpy as np

from . import render as R

QUALIDADES = {"leve": 1200, "normal": 2800, "alta": 5000}


class MotorUniverso:
    """Astros principais: 0 CPU, 1 RAM, 2 Tarefas, 3 Notas (+ luas = notas recentes)."""

    def __init__(self, rgb=(0, 229, 255), n_poeira=2800, semente=5):
        self.rng = np.random.default_rng(semente)
        self.t = 0.0
        self.yaw, self.pitch = 0.4, 0.55
        self.wy = 0.0
        self.zoom = 1.0
        self.nivel_voz = 0.0          # 0..1: sobe enquanto o Jarvis fala (os astros pulsam)
        self.n = int(n_poeira)
        self.mouse = None
        self.dados = {"cpu": None, "ram_pct": None, "ram_usada_gb": None, "ram_total_gb": None,
                      "tarefas": 0, "notas": 0, "recentes": [], "obsidian": False}
        # galaxia: 3 bracos espirais de poeira
        braco = self.rng.integers(0, 3, self.n)
        r = self.rng.random(self.n) ** 0.6 * 1.05
        ang = braco * 2.094 + r * 4.2 + self.rng.normal(0, 0.28, self.n) * (0.4 + r)
        y = self.rng.normal(0, 0.05 + 0.04 * (1 - r), self.n)
        self.poeira = np.column_stack([r * np.cos(ang), y, r * np.sin(ang)]).astype(np.float32)
        self.poeira_t = r.astype(np.float32)
        # astros principais, em posicoes fixas e bem separadas
        self.astros = np.array([[-0.62, -0.05, 0.35], [0.58, 0.08, 0.42], [0.10, -0.10, -0.66], [-0.05, 0.12, 0.05]],
                               dtype=np.float32)
        self.nomes = ["CPU", "RAM", "TAREFAS", "NOTAS"]
        self.luas = np.zeros((0, 3), dtype=np.float32)
        self._luas_nomes = []
        self.ligacoes = [(0, 3), (1, 3), (2, 3), (0, 1), (1, 2), (2, 0)]
        self.definir_cor(rgb)
        self._atualizar_luas()

    def definir_cor(self, rgb):
        base = R.rgb01(rgb)
        self.cor = base
        self.claro = R.misturar(base, np.ones(3, dtype=np.float32), 0.6)
        self.acentos = [R.girar_matiz(base, g) for g in (0, 60, -60, 130)]

    def definir_dados(self, sistema=None, obsidian=None):
        if sistema:
            self.dados.update({k: sistema.get(k) for k in ("cpu", "ram_pct", "ram_usada_gb", "ram_total_gb")})
        if obsidian is not None:
            self.dados.update({"tarefas": obsidian.get("tarefas", 0), "notas": obsidian.get("total", 0),
                               "recentes": [n for n, _ in obsidian.get("recentes", [])],
                               "obsidian": obsidian.get("ativo", False)})
            self._atualizar_luas()

    def _atualizar_luas(self):
        nomes = self.dados["recentes"][:5]
        k = len(nomes)
        self._luas_nomes = list(nomes)
        if k == 0:
            self.luas = np.zeros((0, 3), dtype=np.float32)
            return
        ang = np.linspace(0, 2 * np.pi, k, endpoint=False)
        self.luas = (self.astros[3] + np.column_stack([0.26 * np.cos(ang), 0.05 * np.sin(ang * 2), 0.26 * np.sin(ang)])).astype(np.float32)

    def textos(self):
        d = self.dados
        cpu = "—" if d["cpu"] is None else f"{d['cpu']:.0f}%"
        if d["ram_pct"] is None:
            ram = "—"
        else:
            ram = f"{d['ram_pct']:.0f}%"
            if d["ram_usada_gb"] is not None:
                ram += f" · {d['ram_usada_gb']:.1f}/{d['ram_total_gb']:.0f} GB"
        tarefas = f"{d['tarefas']} pendentes" if d["obsidian"] else "sem Obsidian"
        notas = f"{d['notas']} notas" if d["obsidian"] else "vincule o Vault"
        return [("CPU", cpu), ("RAM", ram), ("TAREFAS", tarefas), ("NOTAS", notas)]

    # ---- entrada ----
    def girar(self, dx, dy):
        self.yaw += dx * 2.4
        self.pitch = float(np.clip(self.pitch + dy * 2.4, -1.4, 1.4))
        self.wy = float(np.clip(dx * 2.4 / 0.016, -4, 4))

    def ampliar(self, passos):
        self.zoom = float(np.clip(self.zoom * (1.0 + 0.1 * passos), 0.5, 2.5))

    def passo(self, dt):
        dt = min(float(dt), 0.05)
        self.t += dt
        self.yaw += (0.05 + self.wy) * dt
        self.wy *= float(np.exp(-2.2 * dt))

    # ---- projecao ----
    def _proj(self, P, lado):
        Pv = P @ R.matriz_rotacao(self.yaw, self.pitch).T
        pers = 3.0 / (3.0 - Pv[:, 2] * 0.9)
        esc = lado / 2.0 * 0.82 * self.zoom
        return lado / 2.0 + Pv[:, 0] * pers * esc, lado / 2.0 + Pv[:, 1] * pers * esc, Pv[:, 2], pers

    def posicoes_texto(self, lado):
        """Posicoes na tela (px do quadro) dos 4 astros principais, para a janela escrever os rotulos."""
        x, y, z, _ = self._proj(self.astros, lado)
        return [(float(a), float(b), float(c)) for a, b, c in zip(x, y, z)]

    def quadro(self, lado, ganho=1.4):
        buf = R.novo_quadro(lado, lado)
        pulsos = [0.5 + 0.5 * np.sin(self.t * (1.3 + 0.4 * k)) for k in range(4)]
        # poeira da galaxia
        x, y, z, pf = self._proj(self.poeira, lado)
        prof = np.clip((z + 1.1) / 2.2, 0.0, 1.0)
        cores = self.cor * (1 - self.poeira_t[:, None]) + self.claro * self.poeira_t[:, None]
        R.splat(buf, x, y, 0.35 + 0.8 * prof, cores)
        # linhas finas entre astros, luas e o miolo
        todos = np.vstack([self.astros, self.luas]) if len(self.luas) else self.astros
        tx, ty, tz, tpf = self._proj(todos, lado)
        pares = list(self.ligacoes) + [(3, 4 + i) for i in range(len(self.luas))]
        for a, b in pares:
            n = max(8, int(np.hypot(tx[a] - tx[b], ty[a] - ty[b]) / 2.5))
            s = np.linspace(0, 1, n, dtype=np.float32)
            R.splat(buf, tx[a] + (tx[b] - tx[a]) * s, ty[a] + (ty[b] - ty[a]) * s, np.full(n, 0.45, dtype=np.float32), self.cor)
        # astros: tamanho proporcional a carga real (CPU/RAM) ou quantidade (tarefas/notas)
        d = self.dados
        cargas = [(d["cpu"] or 0) / 100.0, (d["ram_pct"] or 0) / 100.0, min(1.0, d["tarefas"] / 20.0), min(1.0, d["notas"] / 300.0)]
        for k in range(len(self.astros)):
            s = lado * (0.010 + 0.016 * cargas[k]) * tpf[k] * (1.0 + 0.10 * pulsos[k] + 0.35 * self.nivel_voz)
            R.esfera_luz(buf, tx[k], ty[k], s, self.acentos[k], 1.6)
            R.esfera_luz(buf, tx[k], ty[k], s * 2.6, self.acentos[k], 0.08 + 0.08 * cargas[k])
        for i in range(len(self.luas)):
            k = 4 + i
            R.esfera_luz(buf, tx[k], ty[k], lado * 0.011 * tpf[k], self.claro, 1.3)
        R.bloom(buf, 0.45)
        return R.para_bgra(buf, ganho)

    def luas_pos(self, lado):
        """[(nome, x, y)] das luas (notas recentes) na tela."""
        if not len(self.luas):
            return []
        x, y, _, _ = self._proj(self.luas, lado)
        return [(n, float(a), float(b)) for n, a, b in zip(self._luas_nomes, x, y)]
