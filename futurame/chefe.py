"""Chefe final COLOSSO."""

import random

import pygame

from .audio import som
from .combate import Projetil
from .config import (
    AMARELO,
    BRANCO,
    CHAO_Y,
    CHEFE_ALT,
    CHEFE_ALT_SPRITE,
    CHEFE_ALVO_LARG,
    CHEFE_AVISO_MISSIL,
    CHEFE_AVISO_RAJADA,
    CHEFE_AVISO_SALTO,
    CHEFE_BOCA,
    CHEFE_LARG,
    CHEFE_MISSEIS,
    CHEFE_NUCLEO,
    CHEFE_PAUSA,
    CHEFE_RAJADA_INTERVALO,
    CHEFE_RAJADA_TIROS,
    CHEFE_VEL,
    CHEFE_VEL_BALA,
    CHEFE_VEL_ONDA,
    CHEFE_VIDA,
    GRAVIDADE,
    LARGURA,
    ROXO,
    VERMELHO,
)
from .fisica import Corpo
from .relogio import agora_ms
from .sprites import n_quadros, quadro_design, tem_anim

# tremida do sprite: sorteio só visual, separado do random da lógica
_RNG_VISUAL = random.Random()


class Chefe(Corpo):
    """Chefe final. Todo ataque tem aviso antes:
      rajada  -> canhão brilha, depois tiros mirados (leque de 3 na fúria)
      salto   -> agacha soltando poeira, pula na direção do jogador e, ao cair,
                 solta duas ondas de choque pelo chão (pule por cima delas)
      chuva   -> marcas vermelhas no chão mostram onde cairão as bombas
                 (3 bombas; 5 na fúria)
    O próximo ataque é sorteado (nunca o mesmo duas vezes seguidas). Com metade
    da vida ele entra em FÚRIA: mais rápido, leque de tiros e chuva mais densa."""

    ESTADOS_LUTA = ("andar", "carga", "rajada", "agachar", "salto", "chuva_prep")

    def __init__(self):
        super().__init__(LARGURA - 260, -320, CHEFE_LARG, CHEFE_ALT)
        self.vida_max = CHEFE_VIDA
        self.vida = CHEFE_VIDA
        self.vida_fantasma = float(CHEFE_VIDA)    # barra branca que "escorre"
        self.estado = "espera"
        self.t = 0
        self.dir = -1
        self.flash = 0
        self.furia_feita = False
        self.ciclo = 0
        self.disparos = 0
        self.no_ar_t = 0
        self.ultimo_ataque = None
        self.tiro_t = 0           # quadros mostrando o clarão do canhão
        self.pouso_t = 0          # quadros da animação de aterrissagem
        self._passo = -1          # último quadro da caminhada (som de passo)

    # ---------- consultas
    @property
    def furia(self):
        return self.furia_feita

    @property
    def em_luta(self):
        return self.estado in self.ESTADOS_LUTA

    @property
    def invencivel(self):
        return not self.em_luta

    @property
    def vivo(self):
        return self.estado != "morto"

    def _ponto(self, fx, fy):
        alt = CHEFE_ALT_SPRITE
        return pygame.Vector2(self.rect.centerx + self.dir * fx * alt,
                              self.rect.bottom + 1 - alt + fy * alt)

    def boca(self):
        """Boca do canhão (de onde saem os tiros), medida no sprite."""
        return self._ponto(*CHEFE_BOCA)

    def nucleo(self):
        return self._ponto(*CHEFE_NUCLEO)

    @property
    def rect_tiro(self):
        """Área que recebe os tiros do jogador: acompanha o desenho (bem mais
        largo que o corpo). O dano de CONTATO continua usando self.rect."""
        r = pygame.Rect(0, 0, CHEFE_ALVO_LARG, int(CHEFE_ALT_SPRITE * 0.9))
        r.midbottom = self.rect.midbottom
        return r

    def mudar(self, estado, t=0):
        self.estado = estado
        self.t = t

    def levar_tiro(self, dano):
        if self.invencivel:
            return False
        self.vida -= dano
        self.flash = 2          # piscada curta: o chefe leva muitos tiros seguidos
        return True

    def iniciar_queda(self):
        self.mudar("caindo")
        self.vy = 4

    # ---------- lógica
    def _olhar(self, jogador):
        self.dir = 1 if jogador.rect.centerx > self.rect.centerx else -1

    def _escolher_ataque(self):
        if self.ciclo == 0:
            atk = "rajada"                    # o primeiro ensina: aviso + tiros
        else:
            pesos = {"rajada": 3, "salto": 3, "chuva": 3 if self.furia else 2}
            opcoes = [a for a in pesos if a != self.ultimo_ataque]
            atk = random.choices(opcoes, weights=[pesos[a] for a in opcoes])[0]
        self.ultimo_ataque = atk
        self.ciclo += 1
        if atk == "rajada":
            self.mudar("carga", CHEFE_AVISO_RAJADA[self.furia])
            som("chefe_carga", 0.8)
        elif atk == "salto":
            self.mudar("agachar", CHEFE_AVISO_SALTO[self.furia])
        else:
            self.mudar("chuva_prep", 40)
            som("chefe_carga", 0.8)

    def _pausa_andar(self):
        return random.randint(*CHEFE_PAUSA[self.furia])

    def atualizar(self, jogo):
        j = jogo.jogador
        part = jogo.particulas
        chao = jogo.plataformas[:1]          # o chefe ignora as plataformas
        if self.flash > 0:
            self.flash -= 1
        if self.tiro_t > 0:
            self.tiro_t -= 1
        if self.pouso_t > 0:
            self.pouso_t -= 1
        if self.vida_fantasma > self.vida:
            self.vida_fantasma = max(self.vida, self.vida_fantasma - 0.3)
        self.t -= 1
        e = self.estado

        if e in ("espera", "morto"):
            return

        # derrota e fúria têm prioridade sobre qualquer ataque
        if self.vida <= 0 and e != "morrendo":
            self.mudar("morrendo", 200)
            self.vx = 0
            jogo.ao_chefe_derrotado()
            return
        if (not self.furia_feita and self.vida <= self.vida_max // 2
                and e in self.ESTADOS_LUTA and self.no_chao):
            self.furia_feita = True
            self.mudar("furia", 100)
            self.vx = 0
            jogo.ao_furia_chefe()
            return

        if e == "caindo":
            self.vx = 0
            self.mover(chao)
            if self.no_chao:
                jogo.tremer(18)
                som("chefe_pisada")
                part.poeira(self.rect.left + 10, self.rect.bottom, 14)
                part.poeira(self.rect.right - 10, self.rect.bottom, 14)
                self.pouso_t = 16
                self.mudar("rugido", 90)
                som("chefe_rugido", 1.0)
            return

        if e == "rugido":
            self._olhar(j)
            if self.t % 4 == 0:
                jogo.tremer(4)
                b = self.nucleo()
                part.emitir(b.x, b.y, 3, ((255, 60, 50), (255, 180, 80)), vel=(0.5, 2.5),
                            vida=(10, 20), tam=(2, 4), grav=-0.05)
            if self.t <= 0:
                self.mudar("andar", 40)
            self.mover(chao)
            return

        if e == "furia":
            self.vx = 0
            if self.t % 3 == 0:
                jogo.tremer(5)
                part.emitir(self.rect.centerx + random.uniform(-40, 40),
                            self.rect.top + random.uniform(10, self.rect.height - 10), 2,
                            ((255, 50, 40), (255, 140, 60)), vel=(1, 3), vida=(10, 18),
                            tam=(2, 4), grav=-0.1)
            if self.t <= 0:
                self.mudar("andar", 40)
            self.mover(chao)
            return

        if e == "morrendo":
            self.vx = 0
            if self.t % 9 == 0:
                x = random.uniform(self.rect.left, self.rect.right)
                y = random.uniform(self.rect.top, self.rect.bottom - 20)
                part.explosao(x, y, 0.8)
                som("explosao", 0.5, 120)
                jogo.tremer(6)
            if self.t <= 0:
                self.mudar("morto")
                jogo.ao_chefe_explodir()
            self.mover(chao)
            return

        # ----- estados de luta
        vel = CHEFE_VEL[self.furia]
        if e == "andar":
            self._olhar(j)
            dist = abs(j.rect.centerx - self.rect.centerx)
            self.vx = 0 if dist < 20 else vel * self.dir
            if self.vx and self.pouso_t == 0:
                # passos pesados sincronizados com os quadros da caminhada
                n = max(1, n_quadros("chefe", "andando"))
                i = agora_ms() // (95 if self.furia else 130) % n
                if i != self._passo and i in (0, n // 2):
                    som("chefe_passo", 0.55)
                    jogo.tremer(1.5)
                self._passo = i
            if self.t <= 0:
                self._escolher_ataque()

        elif e == "carga":
            self.vx = 0
            self._olhar(j)
            if self.t % 3 == 0:
                b = self.boca()
                part.emitir(b.x + random.uniform(-14, 14), b.y + random.uniform(-14, 14), 1,
                            ((255, 230, 120), (255, 90, 60)), vel=(0.2, 0.6),
                            vida=(8, 12), tam=(2, 3), grav=0)
            if self.t <= 0:
                self.disparos = CHEFE_RAJADA_TIROS[self.furia]
                self.mudar("rajada", 0)

        elif e == "rajada":
            self.vx = 0
            self._olhar(j)
            if self.t <= 0:
                b = self.boca()
                alvo = pygame.Vector2(j.rect.center)
                d = alvo - b
                if d.length() == 0:
                    d = pygame.Vector2(self.dir, 0)
                angulos = (-16, 0, 16) if self.furia else (0,)
                if d.x * self.dir <= 0:          # jogador "atrás" da boca do canhão
                    d = pygame.Vector2(self.dir, 0.25)
                for a in angulos:
                    jogo.projeteis.append(Projetil(b.x, b.y, d.rotate(a), "chefe",
                                                   velocidade=CHEFE_VEL_BALA, dano=1,
                                                   cor=(205, 90, 255), tamanho=(14, 14)))
                part.faiscas(b.x, b.y, 8, ((230, 160, 255), BRANCO))
                som("tiro_chefe", 0.9)
                jogo.tremer(3)
                self.tiro_t = 7
                self.disparos -= 1
                self.t = CHEFE_RAJADA_INTERVALO[self.furia]
                if self.disparos <= 0:
                    self.mudar("andar", self._pausa_andar())

        elif e == "agachar":
            self.vx = 0
            self._olhar(j)
            if self.t % 5 == 0:
                part.poeira(self.rect.centerx + random.uniform(-40, 40), self.rect.bottom, 3)
            if self.t <= 0:
                self.vy = -15
                voo = 2 * 15 / GRAVIDADE
                self.vx = max(-6.0, min(6.0, (j.rect.centerx - self.rect.centerx) / voo))
                self.no_ar_t = 0
                som("pulo", 1.0)
                self.mudar("salto", 0)

        elif e == "salto":
            self.no_ar_t += 1
            if self.no_chao and self.no_ar_t > 5:
                self.vx = 0
                self.pouso_t = 16
                jogo.tremer(13)
                som("chefe_pisada")
                part.poeira(self.rect.left + 6, self.rect.bottom, 12)
                part.poeira(self.rect.right - 6, self.rect.bottom, 12)
                v_onda = CHEFE_VEL_ONDA[self.furia]
                for lado in (-1, 1):
                    x = self.rect.centerx + lado * (self.rect.width // 2 + 6)
                    jogo.projeteis.append(Projetil(x, CHAO_Y - 12, (lado, 0), "chefe",
                                                   velocidade=v_onda, dano=1,
                                                   tamanho=(28, 24), estilo="onda"))
                self.mudar("andar", self._pausa_andar())

        elif e == "chuva_prep":
            self.vx = 0
            if self.t % 4 == 0:
                jogo.tremer(2)
            if self.t == 14:
                som("chefe_bombas", 0.9)          # lança as bombas (quadro do soco p/ cima)
            if self.t <= 0:
                xs = [j.rect.centerx]
                tentativas = 0
                while len(xs) < CHEFE_MISSEIS[self.furia] and tentativas < 200:
                    tentativas += 1
                    x = random.randint(40, LARGURA - 40)
                    if all(abs(x - o) > 70 for o in xs):
                        xs.append(x)
                random.shuffle(xs)
                for i, x in enumerate(xs):
                    jogo.alertas.append([x, CHEFE_AVISO_MISSIL + i * 12])
                self.mudar("andar", 100)

        self.mover(chao)

    # ---------- desenho
    def _anim(self):
        """Quadro do sprite para cada estado (ver docs/RELATORIO_REVISAO.md):
          parado ...... rugido, fúria, pausas
          andando ..... caminhada
          pulando 1 ... agachado preparando o salto | 2 impulso | 3 subindo
                  4-5 . caindo | 6 aterrissagem
          atacando 1-2  canhão apontando/carregando | 3 disparo (clarão)
                   4-6  soco para cima lançando as bombas da chuva
          morrendo .... derrota"""
        e = self.estado
        agora = agora_ms()
        n_pulo = n_quadros("chefe", "pulando")
        n_atq = n_quadros("chefe", "atacando")
        if e == "morrendo" and tem_anim("chefe", "morrendo"):
            n = n_quadros("chefe", "morrendo")
            return "morrendo", min(n - 1, (200 - self.t) * n // 200)
        if e == "agachar" and n_pulo:
            return "pulando", 0
        if e in ("caindo", "salto") and not self.no_chao:
            if n_pulo >= 4:
                if e == "salto" and self.no_ar_t < 6:
                    return "pulando", 1
                if self.vy < 2:
                    return "pulando", 2                      # subindo / ápice
                return "pulando", 3 if (self.vy < 9 or n_pulo < 5) else 4   # caindo
            return "parado", 0
        if self.pouso_t > 0 and n_pulo >= 6:
            return "pulando", 5                              # aterrissagem
        if n_atq >= 6:
            if e == "carga":
                total = CHEFE_AVISO_RAJADA[self.furia]
                return "atacando", 0 if self.t > total * 0.6 else 1
            if e == "rajada":
                return "atacando", 2 if self.tiro_t > 0 else 1
            if e == "chuva_prep":
                return "atacando", 3 if self.t > 26 else (4 if self.t > 12 else 5)
        elif e in ("carga", "rajada", "chuva_prep") and n_atq:
            return "atacando", min(n_atq - 1, agora // 120 % n_atq)
        if e == "andar" and abs(self.vx) > 0:
            ms = 95 if self.furia else 130
            return "andando", agora // ms % max(1, n_quadros("chefe", "andando"))
        if tem_anim("chefe", "parado"):
            return "parado", agora // 200 % max(1, n_quadros("chefe", "parado"))
        return "andando", 0

    def desenhar(self, tela, cam=0):
        if self.estado in ("espera", "morto"):
            return
        r = self.rect.move(-cam, 0)
        # sombra no chão (mostra onde ele vai cair durante o salto/queda)
        alt = max(0, CHAO_Y - self.rect.bottom)
        larg = max(30, int(self.rect.width * 1.3 - alt * 0.15))
        sombra = pygame.Rect(0, 0, larg, 12)
        sombra.center = (r.centerx, CHAO_Y + 2)
        pygame.draw.ellipse(tela, (20, 10, 12), sombra)

        nome, i = self._anim()
        efeito = None
        if self.flash > 0 or (self.estado == "morrendo" and self.t % 8 < 4):
            efeito = "flash"
        elif self.furia and (agora_ms() // 110) % 4 == 0:
            efeito = "furia"
        img = quadro_design("chefe", nome, i, self.dir, CHEFE_ALT_SPRITE, efeito)
        dx = 0
        if self.estado in ("morrendo", "furia", "rugido"):
            dx = _RNG_VISUAL.randint(-2, 2)
        if self.estado == "agachar":
            # leve "afundada" de preparo (desloca, não deforma o sprite)
            dx = _RNG_VISUAL.randint(-1, 1)
        if img is not None:
            tela.blit(img, img.get_rect(midbottom=(r.centerx + dx, r.bottom + 1)))
        else:
            pygame.draw.rect(tela, VERMELHO if self.furia else ROXO, r, border_radius=10)
            pygame.draw.rect(tela, AMARELO, (r.x + 15, r.y + 25, r.width - 30, 14))

        # brilho do canhão carregando (aviso da rajada)
        if self.estado == "carga":
            b = self.boca()
            total = CHEFE_AVISO_RAJADA[self.furia]
            prog = 1 - max(0, self.t) / total
            raio = int(4 + 10 * prog)
            pygame.draw.circle(tela, (255, 70, 60), (int(b.x - cam), int(b.y)), raio + 3)
            pygame.draw.circle(tela, (255, 230, 150), (int(b.x - cam), int(b.y)), raio)
