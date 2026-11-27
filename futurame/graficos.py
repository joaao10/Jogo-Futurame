"""Elementos gráficos gerados por código: coração, brilho, vinheta e plataforma."""

import math
import random

import pygame

from .config import ALTURA, LARGURA


def coracao_pixel(tamanho, cor=(225, 45, 60), borda=(40, 10, 15), meio=False):
    """Coração em pixel art (9x8) ampliado. meio=True pinta só a metade esquerda."""
    mapa = [".XX...XX.",
            "XooX.XooX",
            "XowoXoooX",
            "XoooooooX",
            ".XoooooX.",
            "..XoooX..",
            "...XoX...",
            "....X...."]
    px = max(1, tamanho // 9)
    surf = pygame.Surface((9 * px, 8 * px), pygame.SRCALPHA)
    for y, linha in enumerate(mapa):
        for x, c in enumerate(linha):
            if c == ".":
                continue
            if c == "X":
                cc = borda
            elif meio and x > 4:
                cc = (70, 60, 70)
            elif c == "w":
                cc = (255, 220, 225)
            else:
                cc = cor
            surf.fill(cc, (x * px, y * px, px, px))
    return surf


_CACHE_BRILHO = {}


def brilho(rx, ry, cor, nivel=1.0):
    """Luz radial pré-renderizada para desenhar com BLEND_ADD (preto = sem efeito).
    Em cache por (tamanho, cor, nível)."""
    nivel = round(nivel, 2)
    chave = (rx, ry, cor, nivel)
    s = _CACHE_BRILHO.get(chave)
    if s is None:
        s = pygame.Surface((rx * 2, ry * 2))
        passos = 14
        for k in range(passos):
            f = 1 - k / passos                 # 1 = borda, ~0 = centro
            forca = nivel * (1 - f) ** 1.8
            c = tuple(min(255, int(v * forca)) for v in cor)
            w, h = max(1, int(rx * 2 * f)), max(1, int(ry * 2 * f))
            pygame.draw.ellipse(s, c, (rx - w // 2, ry - h // 2, w, h))
        _CACHE_BRILHO[chave] = s
    return s


def criar_vinheta(cor, alfa_max, curva=2.2, interno=0.45):
    """Escurece/colore só as bordas da tela (centro transparente).
    Calculada uma vez em baixa resolução e ampliada suavemente."""
    w, h = 96, 54
    peq = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            dx = (x + 0.5) / w * 2 - 1
            dy = (y + 0.5) / h * 2 - 1
            d = math.sqrt(dx * dx * 0.8 + dy * dy * 1.2)
            t = max(0.0, (d - interno) / (1.25 - interno))
            peq.set_at((x, y), cor + (int(alfa_max * min(1.0, t) ** curva),))
    return pygame.transform.smoothscale(peq, (LARGURA, ALTURA))


_CACHE_PLATAFORMA = {}


def plataforma_pixel(w, h):
    """Laje de concreto/aço em pixel art, com a mesma paleta escura da cidade
    (pré-renderizada uma vez por tamanho)."""
    chave = (w, h)
    s = _CACHE_PLATAFORMA.get(chave)
    if s is not None:
        return s
    s = pygame.Surface((w, h + 6), pygame.SRCALPHA)
    rng = random.Random(w * 31 + h)
    # sombra suave embaixo
    for k in range(6):
        pygame.draw.rect(s, (10, 6, 10, 90 - k * 15), (2, h + k, w - 4, 1))
    pygame.draw.rect(s, (36, 28, 32), (0, 0, w, h))                 # contorno
    pygame.draw.rect(s, (66, 56, 58), (1, 1, w - 2, h - 2))         # corpo
    pygame.draw.rect(s, (52, 43, 46), (1, h - 5, w - 2, 4))         # face inferior
    pygame.draw.rect(s, (112, 98, 92), (1, 1, w - 2, 2))            # borda iluminada
    for x in range(1, w - 1, 3):                                    # brilho quente do fogo
        if rng.random() < 0.35:
            s.set_at((x, 1), (150, 116, 92))
    for x in range(10, w - 6, 26):                                  # rebites
        s.fill((30, 24, 28), (x, 6, 2, 2))
        s.set_at((x, 6), (120, 104, 98))
    for _ in range(max(1, w // 40)):                                # ferrugem / rachaduras
        x = rng.randint(4, w - 8)
        pygame.draw.line(s, (96, 54, 40), (x, 4), (x + rng.randint(-2, 2), h - 3))
    for x in (0, w - 1):                                            # ponta quebrada
        s.set_at((x, 0), (0, 0, 0, 0))
    _CACHE_PLATAFORMA[chave] = s
    return s
