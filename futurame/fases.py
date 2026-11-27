"""Dados das fases (hordas, tamanho do mundo, corações, focos de fogo) e plataformas."""

import pygame

from .config import CHAO_Y, DESLOC, LARGURA

FILAS = {
    1: {"comum": 12},
    2: {"comum": 6, "divisor": 2, "atirador": 3},
}
ULTIMA_FASE = 3
SPAWN = {
    1: {"qtd": 2, "intervalo": 95, "limite": 6},
    2: {"qtd": 3, "intervalo": 150, "limite": 8},
}
# vel = faixa de velocidade (px por quadro, sorteada por robô), vida = tiros
# normais para destruir, investida = intervalo (quadros) entre os botes do
# robô comum, pulo = chance por quadro de pular atrás do jogador que está acima.
ROBOS_FASE = {
    1: {"comum": dict(vel=(2.2, 2.8), vida=3, investida=(100, 160), pulo=0.02)},
    2: {"comum": dict(vel=(2.6, 3.2), vida=3, investida=(75, 120), pulo=0.03),
        "divisor": dict(vel=(1.7, 2.1), vida=5, pulo=0.01),
        "mini": dict(vel=(3.2, 3.8), vida=1, pulo=0.03),
        "atirador": dict(vel=(1.8, 2.2), vida=3, tiro=(90, 115), vel_tiro=7, pulo=0.01)},
}
MUNDO_LARGURA = {1: 2400, 2: 2400, 3: LARGURA}
CORACOES = {
    1: [(1060, 320), (1320, 250), (1930, 250)],
    2: [(720, 250), (1290, 390), (1740, 250)],
    3: [(210, 360), (750, 360)],
}
NOMES_FASES = {1: "A INVASÃO", 2: "REFORÇOS", 3: "O CONFRONTO FINAL"}
# Focos de incêndio no chão de cada fase (posição x no mundo)
FOGOS = {1: [300, 880, 1420, 2120], 2: [230, 770, 1310, 1890, 2290], 3: [30, 930]}
FOGOS_MENU = [90, 870]
ESCALAS_FOGO = (0.5, 0.4, 0.6)   # tamanhos das chamas (variam de foco para foco)


def criar_plataformas(fase):
    chao = pygame.Rect(0, CHAO_Y, MUNDO_LARGURA[fase], 60)
    if fase == 1:
        lista = [pygame.Rect(140, 410, 200, 16),
                 pygame.Rect(430, 340, 180, 16),
                 pygame.Rect(700, 410, 200, 16),
                 pygame.Rect(960, 340, 200, 16),
                 pygame.Rect(1180, 410, 200, 16),
                 pygame.Rect(1240, 270, 160, 16),
                 pygame.Rect(1500, 340, 200, 16),
                 pygame.Rect(1780, 410, 200, 16),
                 pygame.Rect(1850, 270, 160, 16),
                 pygame.Rect(2040, 340, 180, 16)]
    elif fase == 2:
        lista = [pygame.Rect(100, 410, 180, 16),
                 pygame.Rect(360, 340, 200, 16),
                 pygame.Rect(640, 270, 160, 16),
                 pygame.Rect(900, 340, 200, 16),
                 pygame.Rect(1180, 410, 220, 16),
                 pygame.Rect(1420, 340, 160, 16),
                 pygame.Rect(1640, 270, 200, 16),
                 pygame.Rect(1920, 340, 180, 16),
                 pygame.Rect(2160, 410, 180, 16)]
    else:
        lista = [pygame.Rect(120, 380, 180, 16),
                 pygame.Rect(660, 380, 180, 16)]
    # sobe as plataformas junto com o chão (mesmas distâncias de pulo de antes)
    for p in lista:
        p.y -= DESLOC
    return [chao] + lista
