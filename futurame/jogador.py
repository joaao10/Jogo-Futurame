"""Jogador: movimentação, mira, tiro, dash, sobrecarga e animações."""

import json
import math
import os

import pygame

from . import caminhos as C
from .audio import som
from .combate import Projetil
from .config import (
    ALTURA_AGACHADO,
    ALTURA_EM_PE,
    ARMA_BOCA,
    ARMA_CHAMA_FRAMES,
    ARMA_EMPINADA_GRAUS,
    ARMA_RECUO,
    ARMA_RECUO_DECAI,
    ARMA_RECUO_ESPECIAL,
    AZUL,
    BRANCO,
    CD_TIRO_FRAMES,
    CHAO_Y,
    DANO_ESPECIAL,
    DASH_DURACAO,
    DASH_INVENC_EXTRA,
    DASH_RECARGA,
    DASH_VELOCIDADE,
    ENERGIA_MAX,
    GRAVIDADE,
    LARANJA,
    LARGURA_JOGADOR,
    MIRA_ANGULO_MAX,
    MIRA_FRAMES_ATIVA,
    MIRA_OMBRO_AGACHADO,
    MIRA_OMBRO_EM_PE,
    MIRA_ZONA_MORTA,
    PENTE_MAX,
    RECARGA_FRAMES,
    SOBRECARGA_CD_TIRO,
    SOBRECARGA_DANO,
    SOBRECARGA_DURACAO,
    SOBRECARGA_RECARGA,
    SPRITE_ALT,
    SPRITE_LARG,
    TICKS_AGACHADO,
    TICKS_CORRIDA,
    TICKS_DASH,
    TICKS_PARADO,
    VIDA_JOGADOR,
)
from .fisica import Corpo
from .relogio import agora_ms


def criar_arma():
    """Pistola em pixel art apontando para a DIREITA. Retorna (imagem, pivo)
    onde pivo é a posição da mão (empunhadura) dentro da imagem."""
    PRETO_A = (10, 10, 13)
    CORPO = (44, 47, 54)
    LUZ = (112, 118, 130)
    MEIO = (70, 75, 84)
    surf = pygame.Surface((26, 13), pygame.SRCALPHA)
    # carcaça / ferrolho
    pygame.draw.rect(surf, PRETO_A, (3, 2, 20, 7))
    pygame.draw.rect(surf, CORPO, (4, 3, 18, 5))
    pygame.draw.rect(surf, MEIO, (4, 6, 18, 2))
    pygame.draw.rect(surf, LUZ, (6, 3, 14, 1))
    # cano / alça de mira
    pygame.draw.rect(surf, PRETO_A, (22, 3, 4, 4))
    pygame.draw.rect(surf, MEIO, (22, 4, 3, 2))
    pygame.draw.rect(surf, PRETO_A, (4, 1, 3, 2))
    # empunhadura
    pygame.draw.rect(surf, PRETO_A, (4, 8, 7, 5))
    pygame.draw.rect(surf, CORPO, (5, 8, 5, 4))
    # guarda-mato
    pygame.draw.rect(surf, PRETO_A, (11, 8, 5, 2))
    return surf, (7, 8)


def criar_luva():
    """Mão que segura a arma (7x7), cobre a empunhadura."""
    surf = pygame.Surface((7, 7), pygame.SRCALPHA)
    pygame.draw.rect(surf, (14, 10, 8), (0, 1, 7, 6))
    pygame.draw.rect(surf, (14, 10, 8), (1, 0, 5, 7))
    pygame.draw.rect(surf, (78, 49, 30), (1, 1, 5, 5))
    pygame.draw.rect(surf, (104, 68, 42), (1, 1, 4, 2))
    return surf


class Jogador(Corpo):
    _ANIMS = {}
    _PONTOS_ARMA = None

    def __init__(self):
        super().__init__(100, CHAO_Y - ALTURA_EM_PE, LARGURA_JOGADOR, ALTURA_EM_PE)
        self.vida = VIDA_JOGADOR
        self.direcao = 1
        self.cd_tiro = 0
        self.invencivel = 0
        self.agachado = False
        self.dash_t = 0
        self.dash_cd = 0
        self.dash_invenc = 0
        self.dash_dir = 1
        self.energia = 0
        self.municao = PENTE_MAX
        self.recarregando = 0

        # Animações: cada uma é uma lista de (quadro, quadro_espelhado).
        # Carregadas uma só vez e compartilhadas entre as partidas.
        if not Jogador._ANIMS:
            pasta = C.JOGADOR
            Jogador._ANIMS = {nome: self._carregar(pasta, nome)
                              for nome in ("parado", "corrida", "agachar", "pular")}
        self.anim = Jogador._ANIMS
        # sequências de índices (ping-pong deixa o "respirar" sem salto)
        self.seq_parado = self._pingpong(len(self.anim["parado"]))
        self.seq_agachar = self._pingpong(len(self.anim["agachar"]))
        self.mira = pygame.Vector2(1, 0)   # direção do tiro (já limitada ao cone)
        self.lado_mira = 1                 # lado do mouse em relação ao jogador
        self.t_mira = 0                    # frames restantes "virado para a mira"
        self.estado_anim = "parado"
        self.indice_anim = 0
        self.timer_anim = 0
        self.ticks_no_ar = 0

        # Arma: onde a mão segura em cada quadro (dados/pontos_arma.json)
        if Jogador._PONTOS_ARMA is None:
            Jogador._PONTOS_ARMA = {}
            try:
                with open(C.ARQ_PONTOS_ARMA, encoding="utf-8") as f:
                    Jogador._PONTOS_ARMA = json.load(f)
            except (OSError, ValueError):
                print("pontos_arma.json não encontrado: usando posição padrão da arma")
        self.pontos_arma = Jogador._PONTOS_ARMA
        img, pivo = criar_arma()
        self.arma_img = img
        self.arma_pivo = pivo
        self.arma_img_esq = pygame.transform.flip(img, True, False)
        self.arma_pivo_esq = (img.get_width() - 1 - pivo[0], pivo[1])
        self.luva = criar_luva()
        self.recuo = 0.0       # px de recuo atual (decai sozinho)
        self.empurrao = 0.0    # empurrão ao levar dano (decai sozinho)
        self.coyote = 0        # frames em que ainda dá para pular após sair da borda
        self.buffer_pulo = 0   # pulo apertado um pouco antes de tocar o chão
        self._pulo_antes = False
        self._s_antes = False      # S estava apertada no quadro anterior (detecta o aperto)
        self.pedido_descer = False  # S foi apertada neste quadro (consumido em mover)
        self.rastro = []       # imagens fantasma do dash: [surface, x_mundo, y, vida]
        self.sobrecarga_t = 0  # quadros restantes da sobrecarga ativa
        self.sobrecarga_cd = 0  # recarga (0 = pronta)
        self.escudo = False
        self.ativou_sobrecarga = False   # aviso para o Jogo (efeitos de tela)
        self.disparos = 0      # contador de tiros normais (estatística)
        self.chama = 0         # frames restantes do clarão
        self.chama_grande = False

    @staticmethod
    def _pingpong(n):
        if n <= 2:
            return list(range(n))
        return list(range(n)) + list(range(n - 2, 0, -1))

    @staticmethod
    def _carregar(pasta, nome):
        """Carrega uma spritesheet (quadros de 58 px de largura) e já guarda a
        versão espelhada de cada quadro, para não espelhar a cada frame."""
        caminho = os.path.join(pasta, f"spritesheet_{nome}.png")
        quadros = []
        try:
            sheet = pygame.image.load(caminho).convert_alpha()
            for i in range(sheet.get_width() // SPRITE_LARG):
                q = sheet.subsurface(
                    (i * SPRITE_LARG, 0, SPRITE_LARG, sheet.get_height())).copy()
                quadros.append((q, pygame.transform.flip(q, True, False)))
        except (pygame.error, FileNotFoundError) as erro:
            print(f"Não foi possível carregar a animação '{nome}': {erro}")
        return quadros

    def _estado_visual(self):
        if self.dash_t > 0:
            return "corrida"
        if not self.no_chao:
            return "pular"
        if self.agachado:
            return "agachar"
        if abs(self.vx) > 0:
            return "corrida"
        return "parado"

    def atualizar_animacao(self):
        estado = self._estado_visual()
        if estado != self.estado_anim:
            self.estado_anim = estado
            self.indice_anim = 0
            self.timer_anim = 0
            self.ticks_no_ar = 0

        if estado == "pular":
            # O quadro depende da física (subindo / ápice / descendo), então o
            # pulo nunca "trava" nem fica fora de sincronia com o movimento.
            self.ticks_no_ar += 1
            n = len(self.anim["pular"])
            if n == 0:
                return
            if self.ticks_no_ar <= 3 and self.vy < 0 and n >= 4:
                self.indice_anim = 0          # impulso
            elif self.vy < -2:
                self.indice_anim = min(1, n - 1)   # subindo
            elif self.vy > 2:
                self.indice_anim = n - 1           # descendo
            else:
                self.indice_anim = min(2, n - 1)   # ápice
            return

        if estado == "corrida":
            passo = TICKS_DASH if self.dash_t > 0 else TICKS_CORRIDA
            total = len(self.anim["corrida"])
        elif estado == "agachar":
            passo, total = TICKS_AGACHADO, len(self.seq_agachar)
        else:
            passo, total = TICKS_PARADO, len(self.seq_parado)
        if total == 0:
            return
        self.timer_anim += 1
        if self.timer_anim >= passo:
            self.timer_anim = 0
            self.indice_anim = (self.indice_anim + 1) % total
            # passos: nos dois quadros em que um pé toca o chão
            if estado == "corrida" and self.dash_t == 0 and self.indice_anim in (0, total // 2):
                som("passo", 0.35, 90)

    def definir_agachado(self, agachar):
        if agachar == self.agachado:
            return
        base = self.rect.bottom
        self.rect.height = ALTURA_AGACHADO if agachar else ALTURA_EM_PE
        self.rect.bottom = base
        self.agachado = agachar

    def sobrecarga_pronta(self):
        return self.sobrecarga_t == 0 and self.sobrecarga_cd == 0

    def levar_dano(self, dano=1):
        """Retorna True se o dano foi aplicado (para o jogo tremer a tela etc.)
        ou "escudo" se o escudo da sobrecarga absorveu o golpe."""
        if self.invencivel == 0 and self.dash_invenc == 0 and self.escudo:
            self.escudo = False
            self.invencivel = 50
            som("escudo")
            return "escudo"
        if self.invencivel == 0 and self.dash_invenc == 0:
            self.vida -= dano
            self.invencivel = 90
            som("dano_jogador")
            return True
        return False

    def mover(self, plataformas):
        if self.dash_t > 0:
            self.vy = -GRAVIDADE
        if abs(self.empurrao) > 0.3:
            self.rect.x += int(round(self.empurrao))
            self.empurrao *= 0.8
        else:
            self.empurrao = 0.0
        if self.pedido_descer:
            self._descer_plataforma(plataformas)
        self.pedido_descer = False
        super().mover(plataformas)
        # Já passou da plataforma (ou pousou em outra coisa): volta a colidir com ela.
        if self.plat_ignorada is not None and (
                self.no_chao or self.rect.bottom > self.plat_ignorada.top):
            self.plat_ignorada = None

    def _descer_plataforma(self, plataformas):
        """Tecla S: atravessa para baixo a plataforma em que o jogador está pisando.
        Só vale apoiado em plataforma (nunca no chão, que é plataformas[0]), parado
        ou andando, e nunca durante o dash ou no meio de um pulo."""
        if self.dash_t > 0 or not self.no_chao or self.vy < 0:
            return
        for p in plataformas[1:]:
            if (p.top < CHAO_Y and self.rect.bottom == p.top
                    and self.rect.right > p.left and self.rect.left < p.right):
                self.plat_ignorada = p
                self.vy = max(self.vy, 2.5)   # já começa "caindo": animação e saída suaves
                self.coyote = 0                # sem pulo no ar logo após descer
                self.buffer_pulo = 0
                self.no_chao = False
                return

    def iniciar_recarga(self):
        if self.recarregando == 0 and self.municao < PENTE_MAX:
            self.recarregando = RECARGA_FRAMES
            som("recarga")

    def ombro(self):
        """Ponto de onde a mira e os tiros saem (altura da arma)."""
        h = MIRA_OMBRO_AGACHADO if self.agachado else MIRA_OMBRO_EM_PE
        return pygame.Vector2(self.rect.centerx, self.rect.bottom - h)

    def _quadro_atual(self):
        """(nome da animação, índice do quadro) que está sendo mostrado."""
        quadros = self.anim.get(self.estado_anim) or []
        if not quadros:
            return self.estado_anim, 0
        i = self.indice_anim
        if self.estado_anim == "parado":
            i = self.seq_parado[i % len(self.seq_parado)]
        elif self.estado_anim == "agachar":
            i = self.seq_agachar[i % len(self.seq_agachar)]
        elif self.estado_anim == "corrida":
            # recuando atirando: o ciclo toca ao contrário
            if self.dash_t == 0 and self.vx * self.direcao < 0:
                i = len(quadros) - 1 - i
        return self.estado_anim, i % len(quadros)

    def empunhadura(self):
        """Posição (mundo) da mão que segura a arma no quadro atual."""
        nome, i = self._quadro_atual()
        pts = self.pontos_arma.get(nome)
        if pts and i < len(pts):
            gx, gy = pts[i]
        else:
            gx, gy = 40, 50
        x0 = self.rect.centerx - SPRITE_LARG // 2
        y0 = self.rect.bottom - SPRITE_ALT + 1
        if self.direcao < 0:
            gx = SPRITE_LARG - 1 - gx
        return pygame.Vector2(x0 + gx + 0.5, y0 + gy + 0.5)

    def dir_arma(self):
        """Direção em que a arma aponta (sempre para o lado em que o
        personagem está virado; inclina junto com a mira)."""
        d = pygame.Vector2(self.direcao * abs(self.mira.x), self.mira.y)
        if d.length() == 0:
            d = pygame.Vector2(self.direcao, 0)
        return d.normalize()

    def boca(self):
        """Ponta do cano, já com o recuo aplicado: de onde saem os tiros."""
        return self.empunhadura() + self.dir_arma() * (ARMA_BOCA - self.recuo)

    def calcular_mira(self, alvo):
        """Direção do tiro = do ombro até o mouse, limitada a um cone de
        +-MIRA_ANGULO_MAX graus em torno da horizontal do lado do mouse.
        Assim o tiro NUNCA sai "para dentro" das costas do sprite."""
        d = pygame.Vector2(alvo) - self.ombro()
        if d.length() < MIRA_ZONA_MORTA:
            return
        if abs(d.x) >= 4:
            self.lado_mira = 1 if d.x > 0 else -1
        ang = math.atan2(d.y, max(abs(d.x), 0.001))
        lim = math.radians(MIRA_ANGULO_MAX)
        ang = max(-lim, min(lim, ang))
        self.mira = pygame.Vector2(self.lado_mira * math.cos(ang), math.sin(ang))

    def atualizar(self, teclas, projeteis, atirar, especial_mouse, alvo):
        esquerda = teclas[pygame.K_LEFT] or teclas[pygame.K_a]
        direita = teclas[pygame.K_RIGHT] or teclas[pygame.K_d]
        # S = descer da plataforma. Vale o APERTO (não segurar), para não atravessar
        # em cadeia as plataformas de baixo; quem decide é mover(), que sabe onde
        # o jogador está pisando.
        descer = bool(teclas[pygame.K_s])
        self.pedido_descer = descer and not self._s_antes
        self._s_antes = descer
        self.calcular_mira(alvo)
        self.recuo *= ARMA_RECUO_DECAI
        if self.recuo < 0.15:
            self.recuo = 0.0
        if self.chama > 0:
            self.chama -= 1

        # SOBRECARGA (E): ativa, conta a duração e depois a recarga
        if self.sobrecarga_t > 0:
            self.sobrecarga_t -= 1
            if self.sobrecarga_t == 0:
                self.escudo = False
        elif self.sobrecarga_cd > 0:
            self.sobrecarga_cd -= 1
        if teclas[pygame.K_e] and self.sobrecarga_pronta():
            self.sobrecarga_t = SOBRECARGA_DURACAO
            self.sobrecarga_cd = SOBRECARGA_RECARGA
            self.escudo = True
            self.recarregando = 0
            self.municao = PENTE_MAX
            self.ativou_sobrecarga = True
            som("sobrecarga")

        # Para onde o personagem olha:
        #  - atirando (ou até MIRA_FRAMES_ATIVA depois): vira para a mira,
        #    e andar para o outro lado vira "recuar atirando" (corrida ao contrário);
        #  - parado: olha para o lado do mouse;
        #  - correndo sem atirar: olha para onde está correndo (nunca corre de costas).
        quer_atirar = bool(atirar or especial_mouse or teclas[pygame.K_q])
        if quer_atirar:
            self.t_mira = MIRA_FRAMES_ATIVA
        elif self.t_mira > 0:
            self.t_mira -= 1
        if self.dash_t == 0:
            if self.t_mira > 0:
                self.direcao = self.lado_mira
            elif esquerda and not direita:
                self.direcao = -1
            elif direita and not esquerda:
                self.direcao = 1
            elif not (esquerda or direita):
                self.direcao = self.lado_mira
        if self.dash_t > 0 and self.mira.x * self.direcao < 0:
            # no dash o olhar fica travado: o tiro sai sempre para a frente
            self.mira = pygame.Vector2(self.direcao, self.mira.y)
        mira = self.mira

        if self.dash_cd > 0:
            self.dash_cd -= 1
        if self.dash_invenc > 0:
            self.dash_invenc -= 1
        quer_dash = teclas[pygame.K_LSHIFT] or teclas[pygame.K_k]
        if quer_dash and self.dash_cd == 0 and self.dash_t == 0 and not self.agachado:
            self.dash_t = DASH_DURACAO
            self.dash_cd = DASH_RECARGA
            som("dash")
            self.dash_invenc = DASH_DURACAO + DASH_INVENC_EXTRA
            if esquerda and not direita:
                self.dash_dir = -1
            elif direita and not esquerda:
                self.dash_dir = 1
            else:
                self.dash_dir = self.direcao

        if self.dash_t > 0:
            self.dash_t -= 1
            self.vx = DASH_VELOCIDADE * self.dash_dir
            if self.invencivel > 0:
                self.invencivel -= 1
            # a recarga e o intervalo de tiro continuam correndo durante o dash
            if self.cd_tiro > 0:
                self.cd_tiro -= 1
            if self.recarregando > 0:
                self.recarregando -= 1
                if self.recarregando == 0:
                    self.municao = PENTE_MAX
                    som("recarga_fim")
            return

        quer_agachar = teclas[pygame.K_LCTRL] or teclas[pygame.K_RCTRL]
        self.definir_agachado(bool(quer_agachar and (self.agachado or self.no_chao)))

        velocidade = 2 if self.agachado else 5
        self.vx = 0
        if esquerda:
            self.vx = -velocidade
        if direita:
            self.vx = velocidade
        # Pulo mais "perdoador": vale apertar um pouquinho antes de tocar o chão
        # (buffer) ou logo depois de sair da borda (coyote time). Soltar a tecla
        # cedo deixa o pulo mais baixo.
        pular = teclas[pygame.K_w] or teclas[pygame.K_UP]
        if pular and not self._pulo_antes:
            self.buffer_pulo = 8
        self._pulo_antes = pular
        if self.no_chao:
            self.coyote = 6
        elif self.coyote > 0:
            self.coyote -= 1
        if self.buffer_pulo > 0:
            self.buffer_pulo -= 1
            if self.coyote > 0 and not self.agachado:
                self.vy = -13
                self.coyote = 0
                self.buffer_pulo = 0
                som("pulo", 0.8)
        if not pular and self.vy < -5:
            self.vy = -5

        if self.recarregando > 0:
            self.recarregando -= 1
            if self.recarregando == 0:
                self.municao = PENTE_MAX
                som("recarga_fim")
        elif teclas[pygame.K_r]:
            self.iniciar_recarga()

        if self.cd_tiro > 0:
            self.cd_tiro -= 1
        origem = self.boca()
        if (atirar and self.cd_tiro == 0 and self.recarregando == 0
                and self.municao > 0):
            forte = self.sobrecarga_t > 0
            projeteis.append(Projetil(origem.x, origem.y, mira, "jogador",
                                      velocidade=13 if forte else 11,
                                      dano=SOBRECARGA_DANO if forte else 1,
                                      tamanho=(14, 12) if forte else (10, 10),
                                      estilo="forte" if forte else "bala"))
            som("tiro", 0.8)
            self.disparos += 1
            self.recuo = ARMA_RECUO
            self.chama = ARMA_CHAMA_FRAMES
            self.chama_grande = forte
            if forte:
                self.cd_tiro = SOBRECARGA_CD_TIRO      # munição infinita na sobrecarga
            else:
                self.municao -= 1
                self.cd_tiro = CD_TIRO_FRAMES
            if self.municao == 0:
                self.iniciar_recarga()
        elif atirar and self.recarregando > 0 and self.cd_tiro == 0:
            som("sem_municao", 0.6, 300)     # clique de arma vazia durante a recarga

        if (teclas[pygame.K_q] or especial_mouse) and self.energia >= ENERGIA_MAX:
            projeteis.append(Projetil(origem.x, origem.y, mira, "jogador",
                                      velocidade=9, dano=DANO_ESPECIAL, cor=LARANJA,
                                      tamanho=(34, 24), explosivo=True))
            self.energia = 0
            self.cd_tiro = 15
            som("especial")
            self.recuo = ARMA_RECUO_ESPECIAL
            self.chama = ARMA_CHAMA_FRAMES + 2
            self.chama_grande = True

        if self.invencivel > 0:
            self.invencivel -= 1

    def desenhar_arma(self, tela, cam=0):
        """Arma + mão girando para a mira, com recuo e clarão de tiro."""
        d = self.dir_arma()
        # ângulo em relação à horizontal do lado em que está virado
        ang = math.degrees(math.atan2(d.y, abs(d.x)))
        # o cano "empina" um pouco com o recuo
        kick = self.recuo * ARMA_EMPINADA_GRAUS
        if self.direcao > 0:
            img, pivo = self.arma_img, self.arma_pivo
            graus = -ang + kick
        else:
            img, pivo = self.arma_img_esq, self.arma_pivo_esq
            graus = ang - kick
        # posição da mão (com recuo para trás ao longo da mira)
        mao = self.empunhadura() - d * self.recuo * 0.6
        mao_tela = pygame.Vector2(mao.x - cam, mao.y)

        # gira a imagem em torno do pivô (a mão)
        rot = pygame.transform.rotate(img, graus)
        v = pygame.Vector2(img.get_width() / 2 - pivo[0],
                           img.get_height() / 2 - pivo[1])
        rad = math.radians(graus)
        vx = v.x * math.cos(rad) + v.y * math.sin(rad)
        vy = -v.x * math.sin(rad) + v.y * math.cos(rad)
        centro = (mao_tela.x + vx, mao_tela.y + vy)
        tela.blit(rot, rot.get_rect(center=(round(centro[0]), round(centro[1]))))
        # mão por cima da empunhadura
        tela.blit(self.luva, self.luva.get_rect(
            center=(round(mao_tela.x), round(mao_tela.y))))

        # clarão na boca do cano
        if self.chama > 0:
            ponta = self.boca()
            px, py = ponta.x - cam, ponta.y
            f = self.chama / float(ARMA_CHAMA_FRAMES + (2 if self.chama_grande else 0))
            comp = (16 if self.chama_grande else 9) * (0.6 + 0.4 * f)
            larg = (7 if self.chama_grande else 4) * (0.6 + 0.4 * f)
            n = pygame.Vector2(-d.y, d.x)           # perpendicular
            pts = [(px + d.x * comp, py + d.y * comp),
                   (px + n.x * larg * 0.5, py + n.y * larg * 0.5),
                   (px - d.x * 3, py - d.y * 3),
                   (px - n.x * larg * 0.5, py - n.y * larg * 0.5)]
            cor_ext = LARANJA if self.chama_grande else (255, 190, 60)
            pygame.draw.polygon(tela, cor_ext, pts)
            pts_in = [(px + d.x * comp * 0.65, py + d.y * comp * 0.65),
                      (px + n.x * larg * 0.28, py + n.y * larg * 0.28),
                      (px - d.x * 1, py - d.y * 1),
                      (px - n.x * larg * 0.28, py - n.y * larg * 0.28)]
            pygame.draw.polygon(tela, (255, 250, 220), pts_in)
            # faíscas laterais
            for sgn in (-1, 1):
                pygame.draw.line(tela, (255, 230, 120),
                                 (px + d.x * 2, py + d.y * 2),
                                 (px + d.x * (comp * 0.5) + sgn * n.x * larg,
                                  py + d.y * (comp * 0.5) + sgn * n.y * larg), 1)

    _AURA = {}

    def _desenhar_aura(self, tela, cam):
        """Brilho dourado atrás do personagem durante a sobrecarga."""
        pulso = int(4 * math.sin(agora_ms() / 70))
        w, h = 64 + pulso * 2, 86 + pulso * 2
        s = Jogador._AURA.get((w, h))
        if s is None:
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            for k, a in ((0, 40), (6, 55), (12, 70)):
                pygame.draw.ellipse(s, (255, 200, 60, a), (k, k, w - 2 * k, h - 2 * k))
            Jogador._AURA[(w, h)] = s
        tela.blit(s, s.get_rect(midbottom=(self.rect.centerx - cam, self.rect.bottom + 6)))

    def _desenhar_escudo(self, tela, cam):
        """Bolha de energia: bloqueia o próximo golpe."""
        t = agora_ms()
        raio = 46 + int(2 * math.sin(t / 120))
        chave = ("escudo", raio)
        s = Jogador._AURA.get(chave)
        if s is None:
            s = pygame.Surface((raio * 2 + 4, raio * 2 + 4), pygame.SRCALPHA)
            c = (raio + 2, raio + 2)
            pygame.draw.circle(s, (90, 210, 255, 45), c, raio)
            pygame.draw.circle(s, (150, 235, 255, 200), c, raio, 3)
            pygame.draw.circle(s, (230, 250, 255, 160), (c[0] - raio // 3, c[1] - raio // 3),
                               max(3, raio // 6))
            Jogador._AURA[chave] = s
        tela.blit(s, s.get_rect(center=(self.rect.centerx - cam, self.rect.centery - 4)))

    def desenhar(self, tela, cam=0):
        # fantasmas do dash (somem em poucos quadros)
        for f in self.rastro[:]:
            f[3] -= 1
            if f[3] <= 0:
                self.rastro.remove(f)
                continue
            f[0].set_alpha(25 * f[3])
            tela.blit(f[0], (f[1] - cam, f[2]))
        if self.invencivel % 10 >= 5:
            return

        quadros = self.anim.get(self.estado_anim) or []
        if quadros:
            _, i = self._quadro_atual()
            normal, espelhado = quadros[i]
            # O sprite olha para onde está virado (ver Jogador.atualizar).
            imagem = normal if self.direcao > 0 else espelhado
            # Âncora única: centro da hitbox, PÉS na base da hitbox.
            x = self.rect.centerx - SPRITE_LARG // 2 - cam
            y = self.rect.bottom - SPRITE_ALT + 1
            if self.dash_t > 0 and self.dash_t % 2 == 0:
                fantasma = imagem.copy()
                fantasma.fill((90, 160, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
                self.rastro.append([fantasma, x + cam, y, 5])
            if self.sobrecarga_t > 0:
                self._desenhar_aura(tela, cam)
                acabando = self.sobrecarga_t < 60 and (self.sobrecarga_t // 5) % 2
                if (agora_ms() // 90) % 3 == 0 and not acabando:
                    imagem = imagem.copy()
                    imagem.fill((70, 55, 0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            tela.blit(imagem, (x, y))
            self.desenhar_arma(tela, cam)
            if self.escudo:
                self._desenhar_escudo(tela, cam)
            return

        # fallback (sem PNGs): boneco desenhado por formas
        r = self.rect.move(-cam, 0)
        cor = (150, 210, 255) if self.dash_invenc > 0 else AZUL
        pygame.draw.rect(tela, cor, r, border_radius=6)
        olho_x = r.centerx + 8 * self.direcao
        pygame.draw.circle(tela, BRANCO, (olho_x, r.top + 16), 5)
