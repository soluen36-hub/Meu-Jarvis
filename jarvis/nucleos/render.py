"""Ferramentas de desenho com numpy para as interfaces do nucleo (sem Qt, testaveis).

Todo motor desenha em um quadro float32 (altura, largura, 3 canais RGB) onde a luz e SOMADA
(modo "aditivo", como brilho de verdade). No fim, `para_bgra` aplica uma curva suave e entrega
bytes prontos para virar QImage.Format_RGB32.
"""
import colorsys

import numpy as np


def novo_quadro(w, h):
    return np.zeros((h, w, 3), dtype=np.float32)


def rgb01(rgb):
    return np.array([c / 255.0 for c in rgb], dtype=np.float32)


def misturar(a, b, t):
    return a * (1.0 - t) + b * t


def girar_matiz(rgb01_cor, graus, brilho_min=0.75):
    """Gira o matiz de uma cor (0..1) mantendo-a viva e clara."""
    h, s, v = colorsys.rgb_to_hsv(*[float(c) for c in rgb01_cor])
    h = (h + graus / 360.0) % 1.0
    return np.array(colorsys.hsv_to_rgb(h, max(s, 0.55), max(v, brilho_min)), dtype=np.float32)


def splat(buf, x, y, peso, cores):
    """Soma pontos de luz com interpolacao bilinear (movimento suave, sem serrilhado).

    x, y: posicoes em pixels (N,); peso: (N,); cores: (N,3) ou (3,).
    """
    h, w = buf.shape[:2]
    x = np.asarray(x, dtype=np.float32)
    y = np.asarray(y, dtype=np.float32)
    peso = np.asarray(peso, dtype=np.float32)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = x - x0
    fy = y - y0
    cantos = (((0, 0), (1 - fx) * (1 - fy)), ((1, 0), fx * (1 - fy)),
              ((0, 1), (1 - fx) * fy), ((1, 1), fx * fy))
    idx, pes, orig = [], [], []
    for (dx, dy), pc in cantos:
        xi, yi = x0 + dx, y0 + dy
        ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        idx.append(yi[ok] * w + xi[ok])
        pes.append((pc * peso)[ok])
        orig.append(np.flatnonzero(ok))
    idx = np.concatenate(idx)
    pes = np.concatenate(pes)
    orig = np.concatenate(orig)
    if idx.size == 0:
        return
    cores = np.asarray(cores, dtype=np.float32)
    for c in range(3):
        col = cores[orig, c] if cores.ndim == 2 else cores[c]
        buf[..., c] += np.bincount(idx, weights=pes * col, minlength=h * w).reshape(h, w).astype(np.float32)


def esfera_luz(buf, cx, cy, sigma, cor, intensidade):
    """Mancha de luz gaussiana (astros, orbes). Desenha so numa janela pequena ao redor."""
    h, w = buf.shape[:2]
    r = int(sigma * 3.2) + 1
    x0, x1 = max(0, int(cx) - r), min(w, int(cx) + r + 1)
    y0, y1 = max(0, int(cy) - r), min(h, int(cy) + r + 1)
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xs - cx) ** 2 + (ys - cy) ** 2) / (2.0 * sigma * sigma)) * intensidade
    buf[y0:y1, x0:x1] += g[..., None] * np.asarray(cor, dtype=np.float32)


def bloom(buf, forca=0.6):
    """Brilho suave ao redor das luzes: reduz 4x, borra um pouco e soma de volta."""
    h, w = buf.shape[:2]
    h4, w4 = h // 4 * 4, w // 4 * 4
    if h4 < 8 or w4 < 8:
        return
    p = buf[:h4, :w4].reshape(h4 // 4, 4, w4 // 4, 4, 3).mean(axis=(1, 3))
    b = p.copy()
    b[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4.0
    c = b.copy()
    c[:, 1:-1] = (b[:, :-2] + 2 * b[:, 1:-1] + b[:, 2:]) / 4.0
    grande = np.repeat(np.repeat(c, 4, axis=0), 4, axis=1)
    buf[:h4, :w4] += grande * (forca * 4.0)


def para_bgra(buf, ganho=1.4):
    """Curva suave (nunca estoura em branco chapado) e conversao para BGRA uint8 (alpha=255)."""
    h, w = buf.shape[:2]
    mapeado = 1.0 - np.exp(-np.maximum(buf, 0.0) * ganho)
    saida = np.empty((h, w, 4), dtype=np.uint8)
    saida[..., 0] = (mapeado[..., 2] * 255.0).astype(np.uint8)
    saida[..., 1] = (mapeado[..., 1] * 255.0).astype(np.uint8)
    saida[..., 2] = (mapeado[..., 0] * 255.0).astype(np.uint8)
    saida[..., 3] = 255
    return saida


def matriz_rotacao(yaw, pitch):
    """Rotacao do modelo para a vista: primeiro gira em torno de Y (yaw), depois de X (pitch)."""
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], dtype=np.float32)
    return (rx @ ry).astype(np.float32)


def lado_interno(w, h, escala, minimo=160, maximo=640):
    """Tamanho (multiplo de 4) do quadro interno: menor que o widget para manter 60 FPS."""
    lado = int(min(w, h) * escala)
    return max(minimo, min(maximo, lado)) // 4 * 4
