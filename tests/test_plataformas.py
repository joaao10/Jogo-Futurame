"""Testes de física e plataformas (não abrem janela nem carregam sprites).

Rodar na pasta do projeto:  python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame

from futurame.config import ALTURA_EM_PE, CHAO_Y, LARGURA_JOGADOR
from futurame.fases import criar_plataformas
from futurame.fisica import Corpo
from futurame.jogador import Jogador


def novo_jogador(x, base):
    """Jogador sem passar por __init__ (que carrega sprites e precisa de janela)."""
    j = object.__new__(Jogador)
    j.rect = pygame.Rect(x, base - ALTURA_EM_PE, LARGURA_JOGADOR, ALTURA_EM_PE)
    j.vx, j.vy, j.resto_x = 0, 0.0, 0.0
    j.no_chao = False
    j.dash_t = 0
    j.empurrao = 0.0
    j.coyote = j.buffer_pulo = 0
    j.pedido_descer = False
    Corpo.limite_x = 3000
    return j


class TestPlataformas(unittest.TestCase):
    def setUp(self):
        self.plats = criar_plataformas(1)
        self.chao = self.plats[0]
        self.alta = self.plats[1]

    def passos(self, j, n, descer=False):
        for i in range(n):
            j.pedido_descer = descer and i == 0
            j.mover(self.plats)

    def test_pousa_e_permanece_sem_apertar_s(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top - 100)
        self.passos(j, 200)
        self.assertTrue(j.no_chao)
        self.assertEqual(j.rect.bottom, self.alta.top)

    def test_s_desce_ate_o_chao(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top)
        self.passos(j, 5)
        self.passos(j, 80, descer=True)
        self.assertEqual(j.rect.bottom, self.chao.top)
        self.assertIsNone(j.plat_ignorada)

    def test_s_andando(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top)
        self.passos(j, 5)
        j.vx = 5
        self.passos(j, 80, descer=True)
        self.assertEqual(j.rect.bottom, self.chao.top)

    def test_s_no_chao_nao_faz_nada(self):
        j = novo_jogador(400, self.chao.top)
        self.passos(j, 5)
        self.passos(j, 20, descer=True)
        self.assertEqual(j.rect.bottom, self.chao.top)
        self.assertIsNone(j.plat_ignorada)

    def test_s_no_ar_nao_faz_nada(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top - 60)
        self.passos(j, 1, descer=True)
        self.assertIsNone(j.plat_ignorada)

    def test_cai_na_plataforma_de_baixo(self):
        par = next(((a, b) for a in self.plats[1:] for b in self.plats[1:]
                    if b.top > a.top and a.right > b.left and a.left < b.right), None)
        self.assertIsNotNone(par)
        cima, baixo = par
        j = novo_jogador(max(cima.left, baixo.left) + 20, cima.top)
        self.passos(j, 5)
        self.passos(j, 80, descer=True)
        self.assertEqual(j.rect.bottom, baixo.top)

    def test_nao_atravessa_sem_s(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top - 200)
        self.passos(j, 100)
        self.assertEqual(j.rect.bottom, self.alta.top)

    def test_subir_por_baixo_continua_funcionando(self):
        j = novo_jogador(self.alta.x + 20, self.alta.top + 60)
        j.vy = -14
        self.passos(j, 80)
        self.assertEqual(j.rect.bottom, self.alta.top)

    def test_corpo_comum_nunca_ignora_plataforma(self):
        robo = Corpo(self.alta.x + 20, self.alta.top - 80, 30, 50)
        for _ in range(80):
            robo.mover(self.plats)
        self.assertEqual(robo.rect.bottom, self.alta.top)
        self.assertIsNone(robo.plat_ignorada)

    def test_chao_fica_na_linha_configurada(self):
        self.assertEqual(self.chao.top, CHAO_Y)


if __name__ == "__main__":
    unittest.main()
