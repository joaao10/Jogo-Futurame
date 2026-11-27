"""
Desenho de interface em grade de pixels (mesmo "pixel" da fonte_pixel).

Tudo é desenhado em unidades de interface (1 unidade = u pixels da tela,
u inteiro). Molduras com cantos cortados, barras com brilho e sombra, barras
em segmentos, círculos/mira em pixel — combinando com a fonte e a pixel art.
"""
import math

import pygame


def clarear(c, t=0.35):
    return tuple(min(255, int(v + (255 - v) * t)) for v in c[:3])


def escurecer(c, t=0.35):
    return tuple(int(v * (1 - t)) for v in c[:3])


_CIRC = {}


def pontos_circulo(r):
    """Contorno de círculo em pixels (algoritmo do ponto médio), com o ângulo
    de cada ponto medido a partir do topo, no sentido horário."""
    pts = _CIRC.get(r)
    if pts is not None:
        return pts
    s = set()
    x, y, d = r, 0, 1 - r
    while x >= y:
        for px, py in ((x, y), (y, x), (-y, x), (-x, y), (-x, -y), (-y, -x), (y, -x), (x, -y)):
            s.add((px, py))
        y += 1
        if d < 0:
            d += 2 * y + 1
        else:
            x -= 1
            d += 2 * (y - x) + 1
    pts = sorted(((px, py, (math.atan2(px, -py)) % (2 * math.pi)) for px, py in s),
                 key=lambda p: p[2])
    _CIRC[r] = pts
    return pts


class Pincel:
    """Pinta retângulos alinhados à grade de pixels da interface."""

    def __init__(self, superficie, u, ox=0, oy=0):
        self.s = superficie
        self.u = max(1, int(u))
        self.ox, self.oy = int(ox), int(oy)

    def rect(self, x, y, w, h, cor):
        if w > 0 and h > 0:
            u = self.u
            self.s.fill(cor, (self.ox + x * u, self.oy + y * u, w * u, h * u))

    def moldura(self, x, y, w, h, fundo, borda, chanfro=1):
        """Caixa com cantos cortados e borda de 1 unidade."""
        c = chanfro
        if fundo is not None:
            self.rect(x + 1, y + 1, w - 2, h - 2, fundo)
        self.rect(x + c, y, w - 2 * c, 1, borda)
        self.rect(x + c, y + h - 1, w - 2 * c, 1, borda)
        self.rect(x, y + c, 1, h - 2 * c, borda)
        self.rect(x + w - 1, y + c, 1, h - 2 * c, borda)
        if c >= 2:                      # degrau do canto
            for px, py in ((x + 1, y + 1), (x + w - 2, y + 1), (x + 1, y + h - 2), (x + w - 2, y + h - 2)):
                self.rect(px, py, 1, 1, borda)

    def barra(self, x, y, w, h, prog, cor, trilho, borda, fantasma=None, cor_fantasma=None):
        """Barra com moldura; o preenchimento tem faixa clara em cima e escura embaixo."""
        self.moldura(x, y, w, h, trilho, borda)
        iw, ih = w - 2, h - 2
        if fantasma is not None and cor_fantasma is not None:
            self.rect(x + 1, y + 1, int(iw * max(0.0, min(1.0, fantasma))), ih, cor_fantasma)
        cheio = int(iw * max(0.0, min(1.0, prog)))
        if cheio > 0:
            self.rect(x + 1, y + 1, cheio, ih, cor)
            self.rect(x + 1, y + 1, cheio, 1, clarear(cor, 0.4))
            if ih >= 3:
                self.rect(x + 1, y + h - 2, cheio, 1, escurecer(cor, 0.3))

    def segmentos(self, x, y, n, cheios, cor, vazio, larg=3, alt=3, gap=1):
        """Barra em blocos (estilo medidor de fliperama)."""
        for i in range(n):
            bx = x + i * (larg + gap)
            if i < cheios:
                self.rect(bx, y, larg, alt, cor)
                self.rect(bx, y, larg, 1, clarear(cor, 0.4))
            else:
                self.rect(bx, y, larg, alt, vazio)

    def circulo(self, r, cor, prog=1.0, grossura=1):
        """Contorno de círculo em pixels ao redor da origem; 'prog' (0-1) desenha
        só o arco a partir do topo, no sentido horário."""
        limite = prog * 2 * math.pi + 1e-6
        for g in range(grossura):
            for px, py, ang in pontos_circulo(r + g):
                if ang <= limite:
                    self.rect(px, py, 1, 1, cor)


def superficie_ui(w, h, u, desenhar):
    """Superfície transparente (w x h unidades) pintada por desenhar(pincel)."""
    s = pygame.Surface((w * u, h * u), pygame.SRCALPHA)
    desenhar(Pincel(s, u))
    return s
