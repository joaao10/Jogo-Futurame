"""
Animações do menu principal do FUTURAME (por cima da arte original, que não
é alterada).

  Abertura (~1,7 s; qualquer tecla/clique pula):
      a tela se revela em blocos de pixel do centro para fora -> clarão na
      estrela do logo -> reflexo de luz nas letras -> os botões "ligam" em
      sequência até parar no JOGAR.
  Ambiente (sempre):
      brasas de pixel subindo dos focos de fogo, fogo tremulando, fumaça
      subindo, explosões distantes no horizonte, sol pulsando, estrela do logo
      cintilando e um reflexo metálico passando pelas letras de tempos em tempos.
  Botão selecionado:
      brilho "respirando" e setas balançando.

Posições (fogos, fumaça, estrela, sol, logo) vêm do layout.json gerado por
ferramentas/gerar_menu.py. Tudo que é imagem é preparado uma vez por tamanho
de janela (cache); por quadro só há blits e retângulos.
"""
import math
import os
import random

import pygame

from . import ui_pixel

QUADROS_INTRO = 100
QUADROS_INTRO_CURTA = 55       # ao voltar de uma partida
DURACAO_REFLEXO = 55
INTERVALO_REFLEXO = 430


class AnimacaoMenu:
    def __init__(self, ui, pasta_menu):
        self.ui = ui
        self.j = ui.j
        self.arte = ui.arte
        self.ok = False
        self.t = 0
        self.intro_t = 0
        self.intro_total = 1
        self.brasas = []
        self.fumacas = []
        self.flashes = []
        self._acum_brasas = 0.0
        self.prox_flash = 200
        self.prox_reflexo = 140
        self.reflexo_t = -1
        self.ping_t = 0
        self._cache = {}
        self._rng = random.Random(7)
        if not self.arte.ok:
            return
        try:
            def carregar(nome):
                return pygame.image.load(os.path.join(pasta_menu, nome))

            self.sel_sem = {b: carregar(f"sel_{b}_sem_setas.png").convert()
                            for b in self.arte.sel}
            self.press_sem = {b: carregar(f"press_{b}_sem_setas.png").convert()
                              for b in self.arte.sel}
            self.anel = carregar("brilho_anel.png").convert()
            self.mascara_logo = carregar("logo_mascara.png").convert()
            L = self.arte.layout
            self.fogos = L["fogos"]
            self.fumaca_pts = L["fumaca"]
            self.estrela = L["estrela"]
            self.sol = L["sol"]
            self.logo = L["logo"]
            self.setas_pos = L["setas"]
        except (OSError, pygame.error, KeyError) as erro:
            print(f"Animação do menu desativada (camadas faltando): {erro}")
            return
        self.pesos = [max(1, f[2]) for f in self.fogos]
        self.ok = True
        # o menu já abre "vivo": brasas e fumaça pré-simuladas
        for _ in range(240):
            self._atualizar_ambiente(som=False)

    # ------------------------------------------------------------ utilidades
    def _area(self):
        a = self.ui.area_tela()
        return a, a.w / self.arte.arte_w, a.h / self.arte.arte_h

    def _guardar(self, chave, criar):
        s = self._cache.get(chave)
        if s is None:
            if len(self._cache) > 450:      # (nunca chega aqui em uso normal)
                self._cache.clear()
            s = criar()
            self._cache[chave] = s
        return s

    def _brilho(self, r, cor, nivel):
        """Brilho radial aditivo (cacheado por raio/intensidade arredondados)."""
        # tamanhos e intensidades arredondados: poucas imagens diferentes,
        # todas criadas nos primeiros segundos (depois, só blit)
        passo = 4 if r < 48 else 12
        r = max(4, int(r) // passo * passo)
        nivel = round(max(0.0, min(1.0, nivel)) * 8) / 8

        def criar():
            pequeno = pygame.Surface((32, 32))
            pequeno.fill((0, 0, 0))
            for k in range(16, 0, -1):
                f = (1 - k / 16) ** 1.8 * nivel
                pygame.draw.circle(pequeno, tuple(int(c * f) for c in cor), (16, 16), k)
            return pygame.transform.smoothscale(pequeno, (r * 2, r * 2))
        return self._guardar(("brilho", r, cor, nivel), criar)

    def _bolha_fumaca(self, r_ui, u):
        """Nuvem de fumaça em pixel (desenhada em baixa resolução e ampliada)."""
        r_ui = max(3, int(r_ui))

        def criar():
            s = pygame.Surface((r_ui * 2, r_ui * 2), pygame.SRCALPHA)
            for k in range(r_ui, 0, -1):
                a = int(255 * (1 - k / r_ui) ** 0.7)
                pygame.draw.circle(s, (28, 16, 26, a), (r_ui, r_ui), k)
            return pygame.transform.scale(s, (r_ui * 2 * u, r_ui * 2 * u))
        return self._guardar(("fumaca", r_ui, u), criar)

    # ------------------------------------------------------------ abertura
    def iniciar_intro(self, curta=False):
        if not self.ok:
            return
        self.intro_total = QUADROS_INTRO_CURTA if curta else QUADROS_INTRO
        self.intro_t = self.intro_total
        self.reflexo_t = -1
        self.ui.som("sobrecarga", 0.32 if not curta else 0.2)

    def intro_ativa(self):
        return self.ok and self.intro_t > 0

    def pular_intro(self):
        self.intro_t = 0

    def _intro_decorrido(self):
        return self.intro_total - self.intro_t

    def _fase_intro(self):
        """(revelação 0-1, índice do botão 'ligando' ou None)."""
        e = self._intro_decorrido()
        k = self.intro_total / QUADROS_INTRO
        revela = min(1.0, e / (40 * k))
        botao = None
        ini = 58 * k
        if e >= ini and self.intro_t > 0:
            i = int((e - ini) / (8 * k))
            botao = i if i < 4 else 0
        return revela, botao

    def botao_intro(self):
        """None fora da abertura; -1 = nenhum botão aceso ainda; 0-3 = ligando."""
        if not self.intro_ativa():
            return None
        b = self._fase_intro()[1]
        return -1 if b is None else b

    # ------------------------------------------------------------ lógica
    def atualizar(self, estado):
        if not self.ok:
            return
        if self.intro_t > 0:
            e = self._intro_decorrido()
            k = self.intro_total / QUADROS_INTRO
            if abs(e - int(38 * k)) < 1:
                self.ping_t = 30                  # clarão da estrela
            if abs(e - int(44 * k)) < 1:
                self.reflexo_t = 0                # reflexo nas letras
            self.intro_t -= 1
        self._atualizar_ambiente(som=(estado == "menu" and self.intro_t == 0))

    def _atualizar_ambiente(self, som=True):
        self.t += 1                     # (também na pré-simulação da abertura)
        rng = self._rng
        t = self.t
        # brasas
        self._acum_brasas += 1.6
        while self._acum_brasas >= 1 and len(self.brasas) < 210:
            self._acum_brasas -= 1
            if rng.random() < 0.72:
                x, y, w = rng.choices(self.fogos, weights=self.pesos)[0]
                x += rng.uniform(-22, 22) * w
                y -= rng.uniform(0, 12)
            else:
                x, y = rng.uniform(0, self.arte.arte_w), rng.uniform(860, 940)
            vida = rng.randint(80, 190)
            self.brasas.append([x, y, rng.uniform(-0.25, 0.55), rng.uniform(-1.9, -0.6),
                                vida, vida, rng.choices((1, 2, 3), weights=(5, 4, 1))[0],
                                rng.uniform(0, 6.28)])
        vivas = []
        for b in self.brasas:
            b[0] += b[2] + 0.35 * math.sin(t * 0.045 + b[7])
            b[1] += b[3]
            b[3] *= 0.996
            b[4] -= 1
            if b[4] > 0 and b[1] > -10:
                vivas.append(b)
        self.brasas = vivas
        # fumaça
        if t % 34 == 0:
            x, y, _ = rng.choice(self.fumaca_pts)
            vida = rng.randint(260, 360)
            self.fumacas.append([x + rng.uniform(-30, 30), y + rng.uniform(-10, 20),
                                 rng.uniform(0.10, 0.32), rng.uniform(-0.32, -0.16),
                                 rng.uniform(16, 26), vida, vida])
        for f in self.fumacas:
            f[0] += f[2]
            f[1] += f[3]
            f[4] += 0.11
            f[5] -= 1
        self.fumacas = [f for f in self.fumacas if f[5] > 0]
        # explosões distantes no horizonte (longe dos botões e do logo)
        self.prox_flash -= 1
        if self.prox_flash <= 0:
            self.prox_flash = rng.randint(230, 520)
            lado = rng.random() < 0.5
            x = rng.uniform(70, 520) if lado else rng.uniform(1140, 1620)
            y = rng.uniform(560, 700)
            self.flashes.append([x, y, 0, 34])
            for _ in range(10):
                vida = rng.randint(30, 60)
                self.brasas.append([x, y, rng.uniform(-1.2, 1.2), rng.uniform(-2.2, -0.6),
                                    vida, vida, 1, rng.uniform(0, 6.28)])
            if som:
                self.ui.som("explosao", 0.09, 400)
        for f in self.flashes:
            f[2] += 1
        self.flashes = [f for f in self.flashes if f[2] < f[3]]
        # reflexo periódico nas letras do logo + "ping" da estrela
        self.prox_reflexo -= 1
        if self.prox_reflexo <= 0:
            self.prox_reflexo = INTERVALO_REFLEXO
            self.reflexo_t = 0
        if self.reflexo_t >= 0:
            self.reflexo_t += 1
            if self.reflexo_t > DURACAO_REFLEXO:
                self.reflexo_t = -1
        if self.ping_t > 0:
            self.ping_t -= 1
        elif t % 260 == 0:
            self.ping_t = 24

    # ------------------------------------------------------------ desenho
    def desenhar_fundo(self, d, completo=True):
        """Camadas entre a arte e os botões."""
        if not self.ok:
            return
        area, sx, sy = self._area()
        t = self.t
        if completo:
            # sol pulsando
            x, y, r = self.sol
            g = self._brilho(r * 1.9 * sx, (255, 110, 40), 0.16 + 0.05 * math.sin(t * 0.021))
            d.blit(g, g.get_rect(center=(area.x + x * sx, area.y + y * sy)),
                   special_flags=pygame.BLEND_ADD)
            # fogo tremulando
            for i, (x, y, w) in enumerate(self.fogos):
                f = 0.55 + 0.22 * math.sin(t * 0.23 + i * 1.7) + 0.13 * math.sin(t * 0.61 + i * 2.9)
                g = self._brilho((22 + 13 * w) * sx, (255, 120, 40), 0.55 * f)
                d.blit(g, g.get_rect(center=(area.x + x * sx, area.y + y * sy)),
                       special_flags=pygame.BLEND_ADD)
            # explosões distantes
            for x, y, k, total in self.flashes:
                p = k / total
                g = self._brilho((26 + 95 * p) * sx, (255, 140, 60), 0.85 * (1 - p) ** 1.4)
                d.blit(g, g.get_rect(center=(area.x + x * sx, area.y + y * sy)),
                       special_flags=pygame.BLEND_ADD)
        # fumaça (alfa sobe e desce ao longo da vida)
        u = self.j._u_ui()
        for x, y, _vx, _vy, r, vida, total in self.fumacas:
            p = 1 - vida / total
            alfa = int(70 * math.sin(math.pi * p))
            if alfa <= 2:
                continue
            b = self._bolha_fumaca(r * sx / u, u)
            b.set_alpha(alfa)
            d.blit(b, b.get_rect(center=(area.x + x * sx, area.y + y * sy)))
        self.desenhar_brasas(d)

    _CORES_BRASA = [tuple(int(c * k / 8) for c in base)
                    for base in ((255, 226, 130), (255, 150, 52), (206, 70, 34))
                    for k in range(9)]

    def desenhar_brasas(self, d):
        if not self.ok:
            return
        area, sx, sy = self._area()
        u = self.j._u_ui()
        cores = self._CORES_BRASA
        t = self.t
        for x, y, _vx, _vy, vida, total, tam, fase in self.brasas:
            p = vida / total
            cx, cy = area.x + x * sx, area.y + y * sy
            # halo só nas brasas grandes ou recém-nascidas (as mais brilhantes)
            if tam == 3 or (tam == 2 and p > 0.72):
                g = self._brilho(5 * tam * u, (255, 120, 40), 0.5 * p)
                d.blit(g, (cx - g.get_width() // 2, cy - g.get_height() // 2),
                       special_flags=pygame.BLEND_ADD)
            faixa = 0 if p > 0.66 else (1 if p > 0.33 else 2)
            k = 7 + (1 if math.sin(t * 0.4 + fase * 3) > 0 else 0)
            px = int(cx) // u * u
            py = int(cy) // u * u
            lado = (tam + 1) * u
            d.fill(cores[faixa * 9 + k], (px, py, lado, lado))
            if tam >= 2:                       # miolo mais claro
                d.fill((255, 245, 200), (px + u // 2, py + u // 2, u, u))

    def desenhar_botao(self, d, indice, pressionado, nomes):
        """Botão selecionado: faixa sem setas + brilho respirando + setas
        balançando. Durante a abertura, os botões 'ligam' em sequência."""
        area, sx, sy = self._area()
        intro = self.botao_intro()
        if intro == -1:
            return
        if intro is not None:
            indice, pressionado = intro, False
        nome = nomes[indice]
        img = (self.press_sem if pressionado else self.sel_sem)[nome]
        x, y, w, h = self.arte.layout["botoes"][nome]["faixa"]
        x0, y0 = round(area.x + x * sx), round(area.y + y * sy)
        tam = (round(area.x + (x + w) * sx) - x0, round(area.y + (y + h) * sy) - y0)
        faixa = self._guardar(("faixa", nome, pressionado, tam),
                              lambda: pygame.transform.smoothscale(img, tam))
        d.blit(faixa, (x0, y0))
        # respiração do brilho
        nivel = round((0.35 + 0.45 * (0.5 + 0.5 * math.sin(self.t * 0.085))) * 6) / 6

        def anel():
            s = pygame.transform.smoothscale(self.anel, tam)
            v = int(255 * nivel)
            s.fill((v, v, v), special_flags=pygame.BLEND_MULT)
            return s
        d.blit(self._guardar(("anel", tam, nivel), anel), (x0, y0),
               special_flags=pygame.BLEND_ADD)
        if intro is not None:
            return
        # setas balançando (aproximam e afastam do botão)
        off = (0.5 + 0.5 * math.sin(self.t * 0.13)) * 7
        topo = self.arte.layout["botoes"][nome]["clique"][1] + self.setas_pos["topo_rel"]
        esq_img, dir_img = self.arte.setas
        for img_s, pos, sinal, chave in ((esq_img, self.setas_pos["esq"], -1, "e"),
                                         (dir_img, self.setas_pos["dir"], 1, "d")):
            sw, sh = round(pos[2] * sx), round(pos[3] * sy)
            s = self._guardar(("seta", chave, sw, sh),
                              lambda img_s=img_s, sw=sw, sh=sh: pygame.transform.smoothscale(img_s, (sw, sh)))
            d.blit(s, (round(area.x + (pos[0] + sinal * off) * sx), round(area.y + topo * sy)),
                   special_flags=pygame.BLEND_ADD)

    def desenhar_logo_fx(self, d):
        """Estrela cintilando + reflexo de luz nas letras."""
        if not self.ok:
            return
        area, sx, sy = self._area()
        u = self.j._u_ui()
        # reflexo
        if self.reflexo_t >= 0:
            lx, ly, lw, lh = self.logo
            W, H = max(1, int(lw * sx / u)), max(1, int(lh * sy / u))
            mascara = self._guardar(("mascara", W, H),
                                    lambda: pygame.transform.scale(self.mascara_logo, (W, H)))
            p = self.reflexo_t / DURACAO_REFLEXO
            banda = pygame.Surface((W, H))
            banda.fill((0, 0, 0))
            xc = -0.25 * W + p * 1.5 * W
            larg = max(3, W // 16)
            incl = H * 0.55
            pygame.draw.polygon(banda, (150, 138, 118),
                                [(xc - larg, 0), (xc + larg, 0), (xc + larg - incl, H),
                                 (xc - larg - incl, H)])
            pygame.draw.polygon(banda, (235, 225, 205),
                                [(xc - larg * 0.3, 0), (xc + larg * 0.3, 0),
                                 (xc + larg * 0.3 - incl, H), (xc - larg * 0.3 - incl, H)])
            banda.blit(mascara, (0, 0), special_flags=pygame.BLEND_MULT)
            d.blit(pygame.transform.scale(banda, (W * u, H * u)),
                   (round(area.x + lx * sx), round(area.y + ly * sy)),
                   special_flags=pygame.BLEND_ADD)
        # estrela: brilho pulsando + cruz de pixels
        ex, ey = self.estrela
        cx, cy = area.x + ex * sx, area.y + ey * sy
        pulso = 0.5 + 0.5 * math.sin(self.t * 0.07)
        ping = self.ping_t / 30 if self.ping_t else 0.0
        g = self._brilho((26 + 20 * pulso + 70 * ping) * sx, (255, 90, 80), 0.45 + 0.35 * ping)
        d.blit(g, g.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_ADD)
        braco = int(4 + 3 * pulso + 14 * ping)
        p = ui_pixel.Pincel(d, u, int(cx) // u * u, int(cy) // u * u)
        cores = ((255, 255, 240), (255, 200, 180), (255, 120, 100), (200, 60, 60))
        for k in range(braco, 0, -1):
            cor = cores[min(3, k * 4 // (braco + 1))]
            for dx, dy in ((k, 0), (-k, 0), (0, k), (0, -k)):
                p.rect(dx, dy, 1, 1, cor)
        p.rect(0, 0, 1, 1, (255, 255, 255))

    def desenhar_revelacao(self, d):
        """Abertura: blocos pretos somem do centro para fora + clarão."""
        if not self.intro_ativa():
            return
        revela, _ = self._fase_intro()
        area, sx, sy = self._area()
        if revela < 1.0:
            u = self.j._u_ui()
            B = 8 * u
            cols, lins = d.get_width() // B + 1, d.get_height() // B + 1
            chave = ("limiares", cols, lins)

            def criar():
                rng = random.Random(3)
                cx, cy = cols / 2, lins / 2
                dmax = math.hypot(cx, cy)
                return [(0.55 * rng.random() + 0.45 * math.hypot(c + 0.5 - cx, lin + 0.5 - cy) / dmax,
                         c * B, lin * B) for lin in range(lins) for c in range(cols)]
            for lim, x, y in self._guardar(chave, criar):
                if lim > revela:
                    d.fill((0, 0, 0), (x, y, B, B))
        e = self._intro_decorrido()
        k = self.intro_total / QUADROS_INTRO
        ini = 38 * k
        if ini <= e < ini + 16 * k:
            a = int(110 * (1 - (e - ini) / (16 * k)))
            flash = self._guardar(("flash", d.get_size()), lambda: _superficie_cor(d.get_size()))
            flash.set_alpha(a)
            d.blit(flash, (0, 0))


def _superficie_cor(tam, cor=(255, 236, 210)):
    s = pygame.Surface(tam)
    s.fill(cor)
    return s
