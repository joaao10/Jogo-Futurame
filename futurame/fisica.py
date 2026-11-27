"""Corpo com gravidade e colisão com plataformas."""

import pygame

from .config import GRAVIDADE, LARGURA


class Corpo:
    limite_x = LARGURA
    # Plataforma que este corpo está atravessando de propósito (descida com S).
    # Só o Jogador define isso; para os demais fica sempre None e nada muda.
    plat_ignorada = None

    def __init__(self, x, y, largura, altura):
        self.rect = pygame.Rect(x, y, largura, altura)
        self.vx = 0
        self.vy = 0.0
        self.resto_x = 0.0      # fração de pixel acumulada (velocidades como 2.4)
        self.no_chao = False

    def mover(self, plataformas):
        self.vy = min(self.vy + GRAVIDADE, 15)
        # guarda a parte fracionária: com vel 2.6 anda 2 px e acumula 0.6 para o próximo quadro
        dx = self.vx + self.resto_x
        passo = int(dx)
        self.resto_x = dx - passo
        self.rect.x += passo
        self.rect.left = max(0, self.rect.left)
        self.rect.right = min(self.limite_x, self.rect.right)

        base_antes = self.rect.bottom
        self.rect.y += int(self.vy)
        self.no_chao = False
        if self.vy >= 0:
            for p in plataformas:
                if p is self.plat_ignorada:
                    continue
                dentro_x = self.rect.right > p.left and self.rect.left < p.right
                if dentro_x and base_antes <= p.top <= self.rect.bottom:
                    self.rect.bottom = p.top
                    self.vy = 0
                    self.no_chao = True
                    break
