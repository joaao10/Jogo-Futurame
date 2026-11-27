"""Projéteis do jogador, dos robôs e do chefe."""

import math

import pygame

from .config import AMARELO, BRANCO
from .relogio import agora_ms
from .sprites import SPR, quadro_tiro


class Projetil:
    """estilo: 'bala' (padrão), 'onda' (onda de choque do chefe no chão) ou
    'missil' (chuva de mísseis do chefe, cai de cima)."""

    def __init__(self, x, y, direcao, dono, velocidade=11, dano=1, cor=AMARELO,
                 tamanho=(10, 10), explosivo=False, estilo="bala"):
        self.pos = pygame.Vector2(x, y)
        self.vel = pygame.Vector2(direcao).normalize() * velocidade
        self.dono = dono
        self.dano = dano
        self.cor = cor
        self.explosivo = explosivo
        self.estilo = estilo
        self.idade = 0
        self.rect = pygame.Rect(0, 0, *tamanho)
        self.rect.center = self.pos

    def atualizar(self):
        self.pos += self.vel
        self.rect.center = self.pos
        self.idade += 1

    def desenhar(self, tela, cam=0):
        r = self.rect.move(-cam, 0)
        lista = SPR["especial"] if self.explosivo else SPR["tiro"]
        if self.dono == "jogador" and lista:
            i = (agora_ms() // 60) % len(lista)
            tam = (48, 30) if self.explosivo else ((34, 16) if self.estilo == "forte" else (24, 12))
            if self.estilo == "forte":
                pygame.draw.circle(tela, (255, 200, 70), r.center, 9)
                pygame.draw.circle(tela, (255, 245, 200), r.center, 5)
            ang = math.degrees(math.atan2(-self.vel.y, self.vel.x))
            img = quadro_tiro(lista, i, tam, ang)
            tela.blit(img, img.get_rect(center=r.center))
            return
        if self.estilo == "onda":
            # onda de choque rente ao chão: crista que tremula
            h = r.height + int(3 * math.sin(self.idade * 0.8))
            base = r.bottom
            pts = [(r.left, base), (r.centerx - 4, base - h), (r.centerx + 4, base - h + 4),
                   (r.right, base)]
            pygame.draw.polygon(tela, (120, 40, 200), pts)
            pygame.draw.polygon(tela, (230, 160, 255),
                                [(r.left + 6, base), (r.centerx - 2, base - h + 6),
                                 (r.right - 6, base)])
            return
        if self.estilo == "missil":
            cx, cy = r.center
            pygame.draw.rect(tela, (60, 20, 25), (cx - 6, cy - 14, 12, 24), border_radius=4)
            pygame.draw.rect(tela, (220, 60, 50), (cx - 4, cy - 12, 8, 20), border_radius=3)
            pygame.draw.polygon(tela, (255, 220, 120), [(cx - 5, cy + 8), (cx + 5, cy + 8),
                                                        (cx, cy + 16)])
            return
        if self.explosivo:
            pygame.draw.ellipse(tela, self.cor, r)
            pygame.draw.ellipse(tela, BRANCO, r.inflate(-14, -10))
        else:
            # bala inimiga com brilho (anel escuro + miolo claro)
            raio = max(3, r.width // 2)
            pygame.draw.circle(tela, tuple(c // 3 for c in self.cor), r.center, raio + 3)
            pygame.draw.circle(tela, self.cor, r.center, raio + 1)
            pygame.draw.circle(tela, (255, 235, 235), r.center, max(1, raio - 2))
