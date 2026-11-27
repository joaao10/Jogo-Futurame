"""Robôs inimigos: comum, divisor, mini e atirador."""

import math
import random

import pygame

from .audio import som
from .combate import Projetil
from .config import BRANCO, CHAO_Y, CINZA, LARANJA, VERDE_ESC, VERMELHO
from .fases import ROBOS_FASE
from .fisica import Corpo
from .relogio import agora_ms
from .sprites import MS_ANDANDO, MS_SOCO, n_quadros, quadro_design, tem_anim


class Robo(Corpo):
    TIPOS = {
        "comum":    dict(larg=40, alt=58, vida=2, cor=CINZA),
        "divisor":  dict(larg=48, alt=66, vida=4, cor=LARANJA),
        "mini":     dict(larg=30, alt=40, vida=1, cor=(150, 150, 165)),
        "atirador": dict(larg=40, alt=58, vida=2, cor=VERDE_ESC),
    }
    AVISO_TIRO = 32          # frames de "mira" antes do atirador disparar
    # Boca do canhão do atirador, medida no sprite (atirando_01/02), em frações
    # da altura do corpo: à frente do tronco e abaixo do topo da cabeça.
    BOCA_ATIRADOR = (0.47, 0.37)
    DISPARO_QUADROS = 6      # quadros mostrando o clarão (atirando_02)
    RECUO_QUADROS = 10       # quadros mostrando o recuo (atirando_03)
    DANO_QUADROS = 12        # reação ao tiro (animação "dano", se existir)
    NASCENDO_QUADROS = 40    # minis recém-saídos do divisor não causam dano
    # Investida (bote) do robô comum: para e "carrega", depois avança rápido
    INVESTIDA_PREPARO = 18   # frames parado avisando (olhos acendem) — dá tempo de reagir
    INVESTIDA_DURACAO = 22   # frames avançando
    INVESTIDA_MULT = 2.6     # velocidade do bote = vel * isto
    INVESTIDA_ALCANCE = 190  # distância (px) em que ele decide dar o bote

    def __init__(self, tipo="comum", x=None, y=-60, fase=1):
        cfg = self.TIPOS[tipo]
        if x is None:
            x = random.choice([20, Corpo.limite_x - 20 - cfg["larg"]])
        super().__init__(x, y, cfg["larg"], cfg["alt"])
        self.tipo = tipo
        self.cor = cfg["cor"]
        # atributos da fase (ROBOS_FASE); tipos sem entrada usam os da fase 2
        perfil = ROBOS_FASE.get(fase, {}).get(tipo) or ROBOS_FASE[2].get(tipo, {})
        self.perfil = perfil
        self.vida = perfil.get("vida", cfg["vida"])
        self.vel = random.uniform(*perfil.get("vel", (1.0, 2.0)))
        self.sentido = 1
        self.cd_tiro = random.randint(70, 110)
        self.recuo_t = 0                 # pequenos frames de recuo após o disparo
        self.investida_cd = random.randint(*perfil["investida"]) if "investida" in perfil else None
        self.investida_t = 0     # >0: em investida (preparo + avanço)
        self.investida_dir = 1
        self.rumo_descida = None
        self.nivel_descida = 0
        self.descida_t = 0
        self.fase_anim = random.randint(0, 7)   # robôs não andam todos em sincronia
        self.soco_ini = None                    # ms em que o soco atual começou
        self.flash = 0                          # frames piscando branco (levou tiro)
        self.dano_t = 0                         # frames da reação ao tiro
        self.disparo_t = 0                      # frames do clarão do disparo
        self.nascendo = 0                       # >0: sem dano de contato
        self.knock = 0.0                        # empurrão horizontal do impacto
        self.pousou = False                     # já tocou o chão (poeira na chegada)

    def altura_sprite(self):
        return self.rect.height * 1.2

    @property
    def rect_tiro(self):
        """Área que recebe tiros: acompanha o desenho (~20% mais alto que o corpo),
        para que tiros na cabeça acertem. O dano de contato usa self.rect."""
        r = pygame.Rect(0, 0, self.rect.width + 8, int(self.altura_sprite() * 0.95))
        r.midbottom = self.rect.midbottom
        return r

    @property
    def perigoso(self):
        """Só causa dano de contato depois de pousar (robô que cai do alto não
        acerta o jogador de surpresa) e fora do período de 'nascimento'."""
        return self.pousou and self.nascendo == 0

    def levar_tiro(self, dano, direcao_x):
        self.vida -= dano
        self.flash = 4
        if tem_anim(self.tipo, "dano"):
            self.dano_t = self.DANO_QUADROS
        empurra = 5.0 if self.tipo == "mini" else (2.0 if self.tipo == "divisor" else 3.5)
        self.knock = empurra * (1 if direcao_x >= 0 else -1)

    @property
    def preparando_investida(self):
        return self.investida_t > self.INVESTIDA_DURACAO

    def _quadro(self):
        """(nome da animação, índice) do quadro atual."""
        agora = agora_ms()
        t = self.tipo
        if self.preparando_investida:
            # pose de preparo: 1º quadro do soco, parado
            return ("socando", 0) if tem_anim(t, "socando") else ("andando", 0)
        if t == "atirador" and tem_anim(t, "atirando"):
            n = n_quadros(t, "atirando")
            # Sequência do disparo, sempre na ordem certa e no momento certo:
            #   mira (aviso) -> clarão (no quadro em que o tiro nasce) -> recuo
            if self.disparo_t > 0:
                return "atirando", min(1, n - 1)
            if self.recuo_t > 0:
                return "atirando", min(2, n - 1)
            if self.cd_tiro <= self.AVISO_TIRO:
                return "atirando", 0
        if self.dano_t > 0 and tem_anim(t, "dano"):
            n = n_quadros(t, "dano")
            return "dano", min(n - 1, (self.DANO_QUADROS - self.dano_t) * n // self.DANO_QUADROS)
        n_soco = n_quadros(t, "socando")
        if (self.soco_ini is not None and n_soco
                and agora - self.soco_ini < MS_SOCO * n_soco):
            return "socando", (agora - self.soco_ini) // MS_SOCO
        if not self.no_chao and tem_anim(t, "pulando"):
            # 0 = preparação (não usada no ar), 1 = subindo, 2 = ápice, 3 = descendo
            n = n_quadros(t, "pulando")
            i = 1 if self.vy < -4 else (2 if self.vy < 2 else 3)
            return "pulando", min(i, n - 1)
        if abs(self.vx) > 0 or not tem_anim(t, "parado"):
            n = max(1, n_quadros(t, "andando"))
            # passo da animação acompanha a velocidade (sem "patinar")
            ms = max(55, int(MS_ANDANDO * 2.0 / max(1.0, abs(self.vx))))
            i = (agora // ms + self.fase_anim) % n if abs(self.vx) > 0 else 0
            if self.vx * self.sentido < 0:
                i = n - 1 - i          # andando de costas (recuando): ciclo ao contrário
            return "andando", i
        n = max(1, n_quadros(t, "parado"))
        return "parado", (agora // 200 + self.fase_anim) % n

    def _sprite(self):
        nome, i = self._quadro()
        efeito = "flash" if self.flash > 0 else None
        if efeito is None and self.preparando_investida and (self.investida_t // 3) % 2 == 0:
            efeito = "furia"           # pisca avermelhado: aviso do bote
        return quadro_design(self.tipo, nome, i, self.sentido, self.altura_sprite(), efeito)

    def plataforma_atual(self, plataformas):
        if not self.no_chao:
            return None
        for p in plataformas:
            if (self.rect.bottom == p.top and self.rect.right > p.left
                    and self.rect.left < p.right):
                return p
        return None

    def atualizar_rumo(self, jogador, plataformas):
        if self.rumo_descida is not None:
            self.descida_t -= 1
            self.vx = self.rumo_descida * self.vel
            if self.rect.bottom > self.nivel_descida + 10 or self.descida_t <= 0:
                self.rumo_descida = None
            return

        plat = self.plataforma_atual(plataformas)
        if (plat is not None and plat.top < CHAO_Y
                and jogador.rect.top > self.rect.bottom
                and plat.left - 10 <= jogador.rect.centerx <= plat.right + 10):
            esq = self.rect.centerx - plat.left
            dire = plat.right - self.rect.centerx
            self.rumo_descida = -1 if esq < dire else 1
            self.nivel_descida = plat.top
            self.descida_t = 300
            self.vx = self.rumo_descida * self.vel
            return

        dist = jogador.rect.centerx - self.rect.centerx
        self.vx = 0 if abs(dist) <= 3 else self.vel * self.sentido

    def atualizar(self, jogador, plataformas, projeteis, particulas=None):
        if self.flash > 0:
            self.flash -= 1
        if self.dano_t > 0:
            self.dano_t -= 1
        if self.nascendo > 0:
            self.nascendo -= 1
        if self.disparo_t > 0:
            self.disparo_t -= 1
            if self.disparo_t == 0:
                self.recuo_t = self.RECUO_QUADROS
        elif self.recuo_t > 0:
            self.recuo_t -= 1
        dist = jogador.rect.centerx - self.rect.centerx
        self.sentido = 1 if dist > 0 else -1
        if self.investida_t > 0:
            self.sentido = self.investida_dir      # no bote ele não vira

        if (self.tipo != "atirador" and n_quadros(self.tipo, "socando")
                and self.investida_t == 0):
            agora = agora_ms()
            perto = (abs(dist) < self.rect.width + 14
                     and abs(jogador.rect.centery - self.rect.centery) < 50)
            ciclo = MS_SOCO * n_quadros(self.tipo, "socando") + 350
            if perto and (self.soco_ini is None or agora - self.soco_ini > ciclo):
                self.soco_ini = agora
                som("soco", 0.8, 80)

        if self.tipo == "atirador":
            if abs(dist) > 350:
                self.vx = self.vel * self.sentido
            elif abs(dist) < 250:
                self.vx = -self.vel * self.sentido
            else:
                self.vx = 0
            if self.disparo_t > 0 or self.recuo_t > 0:
                self.vx = 0                       # firme durante o disparo e o recuo
            else:
                self.cd_tiro -= 1
            if self.cd_tiro <= self.AVISO_TIRO:
                self.vx = 0                       # para e mira (aviso visual)
                if particulas is not None and self.cd_tiro % 6 == 0 and self.cd_tiro > 0:
                    b = self.boca_canhao()
                    particulas.emitir(b.x, b.y, 2, ((255, 80, 60), (255, 200, 120)),
                                      vel=(0.3, 1.2), vida=(6, 12), tam=(2, 3), grav=0)
            if self.cd_tiro <= 0:
                b = self.boca_canhao()
                alvo = pygame.Vector2(jogador.rect.centerx, jogador.rect.centery)
                direcao = alvo - b
                # o canhão é fixo no braço: o tiro sai para a frente, com no
                # máximo 40° de inclinação (nunca "para trás" do robô)
                if direcao.x * self.sentido <= 0 or direcao.length() == 0:
                    direcao = pygame.Vector2(self.sentido, 0)
                ang = math.degrees(math.atan2(direcao.y, abs(direcao.x)))
                ang = max(-40.0, min(40.0, ang))
                direcao = pygame.Vector2(self.sentido * math.cos(math.radians(ang)),
                                         math.sin(math.radians(ang)))
                projeteis.append(Projetil(b.x, b.y, direcao, "robo",
                                          velocidade=self.perfil.get("vel_tiro", 6),
                                          dano=0.5, cor=VERMELHO))
                som("tiro_robo", 0.7, 60)
                if particulas is not None:
                    particulas.faiscas(b.x, b.y, 5, ((255, 220, 150), (255, 120, 60), BRANCO))
                self.disparo_t = self.DISPARO_QUADROS
                self.knock -= self.sentido * 1.2     # coice do canhão
                self.cd_tiro = random.randint(*self.perfil.get("tiro", (110, 140)))
        elif not (self.investida_cd is not None
                  and self._investida(jogador, dist, particulas)):
            self.atualizar_rumo(jogador, plataformas)

        if abs(self.knock) > 0.2:
            self.vx += self.knock
            self.knock *= 0.75
        else:
            self.knock = 0.0

        if (self.no_chao and self.investida_t == 0
                and jogador.rect.bottom < self.rect.top - 20
                and random.random() < self.perfil.get("pulo", 0.01)):
            self.vy = -13
        self.mover(plataformas)
        if self.no_chao and not self.pousou:
            self.pousou = True
            if particulas is not None:
                particulas.poeira(self.rect.centerx, self.rect.bottom, 10)

    def boca_canhao(self):
        """Ponta do canhão do atirador no sprite atual (mundo)."""
        alt = self.altura_sprite()
        fx, fy = self.BOCA_ATIRADOR
        return pygame.Vector2(self.rect.centerx + self.sentido * fx * alt,
                              self.rect.bottom + 1 - alt + fy * alt)

    def _investida(self, jogador, dist, particulas):
        """Bote do robô comum. Retorna True enquanto controla o movimento."""
        if self.investida_t > 0:
            self.investida_t -= 1
            if self.investida_t > self.INVESTIDA_DURACAO:          # preparo (aviso)
                self.vx = 0
                if particulas is not None and self.investida_t % 4 == 0:
                    ox = self.rect.centerx + self.investida_dir * self.rect.width * 0.3
                    particulas.emitir(ox, self.rect.top + 14, 2,
                                      ((255, 70, 50), (255, 190, 110)), vel=(0.3, 1.0),
                                      vida=(6, 10), tam=(2, 3), grav=0)
                return True
            if self.investida_t == self.INVESTIDA_DURACAO:         # começou o avanço
                self.soco_ini = agora_ms()
                som("soco", 0.9, 80)
            self.vx = self.vel * self.INVESTIDA_MULT * self.investida_dir
            if particulas is not None and self.no_chao and self.investida_t % 3 == 0:
                particulas.poeira(self.rect.centerx - self.investida_dir * 12,
                                  self.rect.bottom, 2)
            if self.investida_t == 0:
                self.investida_cd = random.randint(*self.perfil["investida"])
            return True
        if self.investida_cd > 0:
            self.investida_cd -= 1
            return False
        alinhado = abs(jogador.rect.bottom - self.rect.bottom) < 30
        if (self.no_chao and alinhado and self.rumo_descida is None
                and 60 < abs(dist) < self.INVESTIDA_ALCANCE):
            self.investida_t = self.INVESTIDA_PREPARO + self.INVESTIDA_DURACAO
            self.investida_dir = 1 if dist > 0 else -1
            self.vx = 0
            return True
        return False

    def desenhar(self, tela, cam=0):
        r = self.rect.move(-cam, 0)
        img = self._sprite()
        if img is not None:
            # pés do sprite na base da hitbox, centralizado
            tela.blit(img, img.get_rect(midbottom=(r.centerx, r.bottom + 1)))
        else:
            pygame.draw.rect(tela, BRANCO if self.flash else self.cor, r, border_radius=4)
            olho_larg = max(8, r.width - 12)
            pygame.draw.rect(tela, VERMELHO, (r.x + 6, r.y + 8, olho_larg, 6))
