"""Projecao: transforma um pedido ("projete um coracao") em pontos 2D normalizados (-1..1, y para baixo).

Sem Qt. Tres fontes: biblioteca de formas, texto em bitmap 5x7 ("projete o texto OLA") e
desenho em JSON de polilinhas (usado quando a IA e pedida para desenhar algo desconhecido).
"""
import json
import math
import re
import unicodedata

import numpy as np

GATILHOS = ("projete", "projetar", "projeta", "ilustre", "ilustrar", "ilustra", "materialize", "mostre em particulas")
ARTIGOS = ("um ", "uma ", "o ", "a ", "os ", "as ", "de ", "do ", "da ", "uns ", "umas ")
DISPERSAR = ("dispersar", "disperse", "desfazer", "desfaca", "limpar projecao", "parar projecao", "cancelar projecao",
             "voltar ao normal")


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _amostrar(poli, passo=0.02, fechar=False):
    pts = []
    seq = list(poli) + ([poli[0]] if fechar else [])
    for (x0, y0), (x1, y1) in zip(seq[:-1], seq[1:]):
        n = max(1, min(400, int(math.hypot(x1 - x0, y1 - y0) / passo)))
        for i in range(n):
            t = i / n
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    pts.append(seq[-1])
    return pts


def _curva(f, n=160):
    return [f(2 * math.pi * i / n) for i in range(n)]


def _normalizar(pts, margem=0.9):
    a = np.asarray(pts, dtype=np.float32)
    mn, mx = a.min(0), a.max(0)
    c = (mn + mx) / 2
    s = max((mx - mn).max(), 1e-6) / 2
    return (a - c) / s * margem


# ---- biblioteca de formas (cada uma devolve lista de polilinhas e se e fechada) ----
def _coracao():
    return [(_curva(lambda t: (16 * math.sin(t) ** 3, -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))), True)]


def _estrela():
    p = []
    for i in range(10):
        r = 1.0 if i % 2 == 0 else 0.42
        a = -math.pi / 2 + i * math.pi / 5
        p.append((r * math.cos(a), r * math.sin(a)))
    return [(p, True)]


def _circulo():
    return [(_curva(lambda t: (math.cos(t), math.sin(t))), True)]


def _quadrado():
    return [([(-1, -1), (1, -1), (1, 1), (-1, 1)], True)]


def _triangulo():
    return [([(0, -1), (0.95, 0.75), (-0.95, 0.75)], True)]


def _casa():
    return [([(-0.9, 0.9), (-0.9, -0.1), (0, -0.95), (0.9, -0.1), (0.9, 0.9)], True),
            ([(-0.2, 0.9), (-0.2, 0.2), (0.2, 0.2), (0.2, 0.9)], False)]


def _espiral():
    return [(_curva(lambda t: ((0.1 + t / 7.5) * math.cos(3 * t), (0.1 + t / 7.5) * math.sin(3 * t)), 400)[:330], False)]


def _seta():
    return [([(-1, -0.25), (0.2, -0.25), (0.2, -0.7), (1, 0), (0.2, 0.7), (0.2, 0.25), (-1, 0.25)], True)]


def _lua():
    ext = [(math.cos(a), math.sin(a)) for a in np.linspace(0.9, 2 * math.pi - 0.9, 80)]
    inn = [(0.45 + 0.75 * math.cos(a), 0.75 * math.sin(a)) for a in np.linspace(2 * math.pi - 1.1, 1.1, 60)]
    return [(ext + inn, True)]


def _sol():
    raios = [([(0.6 * math.cos(a), 0.6 * math.sin(a)), (1.0 * math.cos(a), 1.0 * math.sin(a))], False)
             for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
    return [(_curva(lambda t: (0.42 * math.cos(t), 0.42 * math.sin(t)), 90), True)] + raios


def _raio():
    return [([(0.25, -1), (-0.55, 0.15), (-0.05, 0.15), (-0.3, 1), (0.6, -0.25), (0.1, -0.25)], True)]


def _arvore():
    return [([(0, -1), (0.55, -0.3), (0.3, -0.3), (0.75, 0.3), (0.12, 0.3), (0.12, 0.95), (-0.12, 0.95), (-0.12, 0.3), (-0.75, 0.3), (-0.3, -0.3), (-0.55, -0.3)], True)]


def _carro():
    return [([(-1, 0.3), (-1, -0.05), (-0.55, -0.1), (-0.3, -0.5), (0.4, -0.5), (0.7, -0.1), (1, -0.05), (1, 0.3)], True),
            (_curva(lambda t: (-0.55 + 0.2 * math.cos(t), 0.32 + 0.2 * math.sin(t)), 40), True),
            (_curva(lambda t: (0.55 + 0.2 * math.cos(t), 0.32 + 0.2 * math.sin(t)), 40), True)]


def _foguete():
    return [(_curva(lambda t: (0.28 * math.sin(t) * (1 if math.sin(t) * 0 == 0 else 1), -math.cos(t)), 120), True),
            ([(-0.28, 0.4), (-0.7, 0.95), (-0.28, 0.75)], True), ([(0.28, 0.4), (0.7, 0.95), (0.28, 0.75)], True)]


def _cubo():
    f = [(-0.6, -0.4), (0.4, -0.4), (0.4, 0.6), (-0.6, 0.6)]
    b = [(x + 0.4, y - 0.4) for x, y in f]
    return [(f, True), (b, True)] + [([f[i], b[i]], False) for i in range(4)]


def _olho():
    sup = [(t, -0.6 * (1 - t * t)) for t in np.linspace(-1, 1, 60)]
    inf = [(t, 0.6 * (1 - t * t)) for t in np.linspace(1, -1, 60)]
    return [(sup + inf, True), (_curva(lambda t: (0.3 * math.cos(t), 0.3 * math.sin(t)), 50), True)]


def _flor():
    return [(_curva(lambda t: (math.cos(5 * t) * math.cos(t), math.cos(5 * t) * math.sin(t)), 400), True)]


def _infinito():
    return [(_curva(lambda t: (math.cos(t) / (1 + math.sin(t) ** 2), math.sin(t) * math.cos(t) / (1 + math.sin(t) ** 2)), 240), True)]


def _arco_reator():
    return [(_curva(lambda t: (math.cos(t), math.sin(t)), 160), True), (_curva(lambda t: (0.62 * math.cos(t), 0.62 * math.sin(t)), 120), True),
            ([(0.6 * math.cos(a), 0.6 * math.sin(a)) for a in (math.pi / 2, math.pi / 2 + 2.094, math.pi / 2 + 4.189)], True)]


FORMAS = {
    "coracao": (_coracao, ("coracao", "heart")), "estrela": (_estrela, ("estrela", "star")),
    "circulo": (_circulo, ("circulo", "bola", "esfera", "aro")), "quadrado": (_quadrado, ("quadrado", "caixa")),
    "triangulo": (_triangulo, ("triangulo",)), "casa": (_casa, ("casa", "lar")),
    "espiral": (_espiral, ("espiral", "galaxia", "caracol")), "seta": (_seta, ("seta", "flecha")),
    "lua": (_lua, ("lua", "crescente")), "sol": (_sol, ("sol",)), "raio": (_raio, ("raio", "relampago", "trovao")),
    "arvore": (_arvore, ("arvore", "pinheiro")), "carro": (_carro, ("carro", "automovel")),
    "foguete": (_foguete, ("foguete", "nave")), "cubo": (_cubo, ("cubo", "dado")), "olho": (_olho, ("olho",)),
    "flor": (_flor, ("flor", "margarida")), "infinito": (_infinito, ("infinito",)),
    "reator": (_arco_reator, ("reator", "arc", "triangulo reator")),
}


def pontos_de_formas(polis, passo=0.012):
    """Normaliza TODAS as polilinhas juntas (-1..1) e so entao amostra: densidade igual em qualquer forma."""
    todos = np.asarray([v for p, _ in polis for v in p], dtype=np.float32)
    mn, mx = todos.min(0), todos.max(0)
    c, esc = (mn + mx) / 2, max((mx - mn).max(), 1e-6) / 2
    pts = []
    for p, fechar in polis:
        q = [tuple((np.asarray(v, dtype=np.float32) - c) / esc * 0.9) for v in p]
        pts += _amostrar(q, passo, fechar)
    return np.asarray(pts, dtype=np.float32)


def forma(nome):
    f = FORMAS.get(nome)
    return pontos_de_formas(f[0]()) if f else None


# ---- texto em bitmap 5x7 ----
FONTE = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    "!": "00100 00100 00100 00100 00100 00000 00100", "?": "01110 10001 00001 00010 00100 00000 00100",
    ".": "00000 00000 00000 00000 00000 01100 01100", "-": "00000 00000 00000 11111 00000 00000 00000",
    "+": "00000 00100 00100 11111 00100 00100 00000", ":": "00000 01100 01100 00000 01100 01100 00000",
    "<": "00010 00100 01000 10000 01000 00100 00010", ">": "01000 00100 00010 00001 00010 00100 01000",
    "/": "00001 00010 00010 00100 01000 01000 10000", " ": "00000 00000 00000 00000 00000 00000 00000",
}


def pontos_de_texto(texto, max_chars=12):
    t = sem_acento(texto).upper().strip()[:max_chars] or "?"
    pts = []
    for ci, ch in enumerate(t):
        linhas = FONTE.get(ch, FONTE["?"]).split()
        for r, linha in enumerate(linhas):
            for c, v in enumerate(linha):
                if v == "1":
                    for sx in (0.0, 0.5):                      # 2x2 pontos por pixel: letra "cheia"
                        for sy in (0.0, 0.5):
                            pts.append((ci * 6 + c + sx, r + sy))
    a = np.asarray(pts, dtype=np.float32)
    larg = (len(t) * 6 - 1)
    a[:, 0] = (a[:, 0] - larg / 2.0) / (larg / 2.0)
    a[:, 1] = (a[:, 1] - 3.5) / (larg / 2.0)
    if larg < 12:                                              # palavras curtas nao ficam gigantes
        pass
    return np.clip(a * 0.92, -0.95, 0.95)


# ---- JSON de desenho (IA) ----
def pontos_de_json(texto):
    """Aceita {"tracos": [[[x,y],...], ...]} (-1..1) possivelmente cercado de texto. None se invalido."""
    m = re.search(r"\{.*\}", texto or "", re.S)
    if not m:
        return None
    try:
        dados = json.loads(m.group(0))
        pts = []
        for poli in dados.get("tracos", [])[:40]:
            seq = [(max(-4.0, min(4.0, float(x))), max(-4.0, min(4.0, float(y)))) for x, y in poli][:300]
            if len(seq) >= 2:
                pts += _amostrar(seq, 0.024, False)
        return _normalizar(pts) if len(pts) >= 8 else None
    except (ValueError, TypeError, KeyError, AttributeError):
        return None


PROMPT_DESENHO = ("Desenhe com tracos simples: {objeto}. Responda SOMENTE com JSON no formato "
                  '{{"tracos": [[[x,y],[x,y],...], ...]}} com coordenadas entre -1 e 1 (y positivo para baixo), '
                  "ate 20 tracos e 40 pontos por traco. Sem explicacoes.")


# ---- interpretacao do pedido ----
def interpretar(frase):
    """Devolve None, ('dispersar',), ('pontos', ndarray, rotulo) ou ('desenhar', objeto)."""
    f = sem_acento(frase).strip()
    if any(f.startswith(d) or f" {d}" in f for d in DISPERSAR):
        return ("dispersar",)
    gat = next((g for g in GATILHOS if re.search(rf"\b{re.escape(g)}\b", f)), None)
    if not gat:
        return None
    resto = f.split(gat, 1)[1].strip(" .,!?:")
    m = re.match(r"(?:o\s+)?(?:texto|palavra|frase|escrito)\s+(.+)", resto)
    if m:
        original = re.split(r"(?i)\b(?:texto|palavra|frase|escrito)\b\s*", frase, maxsplit=1)[-1].strip(" .,!?:\"'")
        return ("pontos", pontos_de_texto(original or m.group(1)), f"texto {m.group(1)[:12]}")
    for art in ARTIGOS:
        if resto.startswith(art):
            resto = resto[len(art):]
            break
    palavras = set(re.findall(r"[a-z]+", resto))
    for nome, (_, apelidos) in FORMAS.items():
        if any((a in palavras) if " " not in a else a in resto for a in apelidos):
            return ("pontos", forma(nome), nome)
    return ("desenhar", resto or "uma ideia") if resto else None
