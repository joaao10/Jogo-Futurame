"""Partículas (faíscas, poeira, fumaça e explosões)."""

import math
import random

import pygame

from .config import BRANCO, CHAO_Y, COR_FUMACA, LARGURA

_CACHE_FUMACA = {}


def _bola_fumaca(raio, alfa):
    chave = (raio, alfa)
    s = _CACHE_FUMACA.get(chave)
    if s is None:
        # bolinha com borda suave (gradiente), na cor da fumaça do cenário
        s = pygame.Surface((raio * 2, raio * 2), pygame.SRCALPHA)
        for k in range(4):
            rr = max(1, int(raio * (1 - k * 0.22)))
            pygame.draw.circle(s, COR_FUMACA + (min(255, alfa * (k + 1) // 4),), (raio, raio), rr)
        _CACHE_FUMACA[chave] = s
    return s


class Particulas:
    """Sistema leve de partículas (faíscas, poeira, fumaça, destroços).
    Cada partícula: [x, y, vx, vy, vida, vida_max, cor, tamanho, gravidade, tipo]."""
    MAX = 450

    def __init__(self):
        self.lista = []

    def limpar(self):
        self.lista.clear()

    def emitir(self, x, y, n, cores, vel=(1.0, 4.0), vida=(14, 30), tam=(2, 4),
               grav=0.15, ang=(0, 360), tipo="p"):
        if len(self.lista) > self.MAX:
            n = min(n, 3)
        for _ in range(n):
            a = math.radians(random.uniform(*ang))
            v = random.uniform(*vel)
            vd = random.randint(*vida)
            self.lista.append([x, y, math.cos(a) * v, -math.sin(a) * v, vd, vd,
                               random.choice(cores), random.randint(*tam), grav, tipo])

    def faiscas(self, x, y, n=7, cores=((255, 230, 120), (255, 170, 60), BRANCO)):
        self.emitir(x, y, n, cores, vel=(1.5, 4.5), vida=(8, 16), tam=(2, 3), grav=0.2)

    def poeira(self, x, y, n=8):
        self.emitir(x, y, n, ((120, 105, 95), (90, 80, 75)), vel=(0.5, 2.2),
                    vida=(14, 26), tam=(2, 4), grav=-0.02, ang=(10, 170))

    def fumaca(self, x, y, n=3, sobe=0.6):
        for _ in range(n):
            vd = random.randint(40, 70)
            self.lista.append([x + random.uniform(-6, 6), y, random.uniform(-0.3, 0.3),
                               -random.uniform(0.3, sobe), vd, vd, None,
                               random.randint(6, 11), -0.005, "f"])

    def explosao(self, x, y, escala=1.0):
        n = int(18 * escala)
        self.emitir(x, y, n, ((255, 240, 160), (255, 180, 60), (240, 90, 30)),
                    vel=(1.5, 6.0 * escala), vida=(12, 26), tam=(3, 5), grav=0.05)
        self.emitir(x, y, int(8 * escala), ((60, 60, 70), (35, 35, 40), (110, 100, 110)),
                    vel=(2.0, 5.5 * escala), vida=(20, 40), tam=(2, 4), grav=0.3)
        self.fumaca(x, y, int(4 * escala) + 1, sobe=1.0)

    def atualizar(self):
        vivas = []
        for p in self.lista:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += p[8]
            p[4] -= 1
            if p[9] == "p" and p[1] > CHAO_Y + 4 and p[3] > 0:
                p[1] = CHAO_Y + 4
                p[3] *= -0.35
                p[2] *= 0.6
            if p[4] > 0:
                vivas.append(p)
        self.lista = vivas

    def desenhar(self, tela, cam=0):
        for x, y, _, _, vida, vmax, cor, tam, _, tipo in self.lista:
            f = vida / vmax
            sx = int(x - cam)
            if sx < -30 or sx > LARGURA + 30:
                continue
            if tipo == "f":
                raio = int(tam * (1.6 - 0.6 * f))
                s = _bola_fumaca(raio, int(70 * f) // 10 * 10)
                tela.blit(s, (sx - raio, int(y) - raio))
            else:
                t = max(1, int(round(tam * (0.4 + 0.6 * f))))
                tela.fill(cor, (sx, int(y), t, t))
