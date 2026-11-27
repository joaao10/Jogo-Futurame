"""Jogo: estados, fases, câmera, combate e laço principal (o desenho fica em desenho.py)."""

import random
import sys

import pygame

from . import audio
from .audio import AUDIO_FREQ, SOM_MORTE, som
from .chefe import Chefe
from .combate import Projetil
from .config import (
    ALARME_CHEFE,
    ALTURA,
    AMARELO,
    CHAO_Y,
    CHEFE_NOME,
    CHEFE_VEL_MISSIL,
    CREDITOS_AGRADECIMENTO,
    CURA_CORACAO,
    CURA_ENTRE_FASES,
    DESLOC,
    ENERGIA_MAX,
    ENERGIA_POR_ACERTO_CHEFE,
    ENERGIA_POR_ROBO,
    FIM_FASE,
    FPS,
    INTRO_FASE,
    LARGURA,
    PENTE_MAX,
    RAIO_ESPECIAL,
    TITULO_JOGO,
    VERMELHO,
    VIDA_JOGADOR,
)
from .desenho import DesenhoJogo
from .fases import (
    CORACOES,
    FILAS,
    FOGOS,
    MUNDO_LARGURA,
    NOMES_FASES,
    SPAWN,
    ULTIMA_FASE,
    criar_plataformas,
)
from .fisica import Corpo
from .inimigos import Robo
from .interface import menu as interface_menu
from .jogador import Jogador
from .particulas import Particulas
from .relogio import Relogio, agora_ms
from .sprites import (
    MORTE_PERMANECE_MS,
    MORTE_PERMANECE_TIPO,
    MS_MORTE,
    carregar_sprites_extras,
    n_quadros,
    tem_anim,
)


def stats_zeradas():
    """Estatísticas da campanha (tela de vitória e save)."""
    return {"robos": 0, "tiros": 0, "acertos": 0, "frames": 0, "continues": 0}


class TeclasVazias:
    """Usado nas cenas (intro do chefe): o jogador não recebe comandos."""

    def __getitem__(self, _):
        return False


class Jogo(DesenhoJogo):
    def __init__(self):
        self.audio = None
        pygame.mixer.pre_init(AUDIO_FREQ, -16, 2, 512)   # buffer pequeno = som sem atraso
        pygame.init()
        pygame.display.set_caption(TITULO_JOGO)
        self.config = interface_menu.carregar_config()
        self.tela_cheia = self.config["tela_cheia"]
        self._cache_hud = {}

        self.janelas_piscando = []      # usadas só no cenário gerado por código
        # Inicializa o modo de vídeo ANTES de carregar imagens com convert().
        # Assim, fundo.png é realmente carregado em vez de cair no cenário genérico.
        self.aplicar_modo_video()

        carregar_sprites_extras()
        self.audio = audio.iniciar()
        self.aplicar_volumes()

        # Fundo: duas camadas (cidade com parallax + chão que rola 1:1).
        # Se não houver fundo.png, cai no cenário gerado por código.
        self.bg_cidade = None
        self.fundos = {}
        self.img_ceu = self.img_fumaca = self.img_predios = None
        if not self._carregar_fundo_em_camadas():
            self.img_ceu, self.img_fumaca, self.img_predios = self._gerar_fundo_parallax()
        self._preparar_visual()
        self.particulas = Particulas()
        self.preto = pygame.Surface((LARGURA, ALTURA))
        self.branco = pygame.Surface((LARGURA, ALTURA))
        self.branco.fill((255, 255, 255))
        self.relogio = pygame.time.Clock()
        self.estado = "menu"
        self.menu_t = 0
        self.tremor = 0.0
        self.flash_tela = None          # [surface, frames, frames_total, alfa_max]
        self.fade = 0
        self.vitoria_tela_t = 0
        self.jogador = None
        self.fase = 1
        self.fogos = []
        self.stats = stats_zeradas()
        self.congelado = None           # último quadro da partida (fundo da pausa)
        self.trava_tiro = False         # ignora o clique que fechou um menu
        self.ultima_fase = ULTIMA_FASE
        # Menu, configurações, créditos e pausa (interface/menu.py)
        self.ui = interface_menu.Interface(self, interface_menu.CREDITOS_EQUIPE,
                                           CREDITOS_AGRADECIMENTO)
        self.ui.ao_entrar_menu()

    # ---------- configurações / navegação entre telas
    def aplicar_volumes(self):
        if self.audio is None:
            return
        c = self.config
        self.audio.definir_volumes(c["volume_geral"] / 100, c["volume_musica"] / 100 * 0.5,
                              c["volume_efeitos"] / 100)

    def tocar_som(self, nome, vol=1.0, intervalo=0):
        som(nome, vol, intervalo)

    def nome_fase(self, numero):
        return NOMES_FASES.get(numero, "")

    def alternar_tela_cheia(self, valor=None):
        self.tela_cheia = (not self.tela_cheia) if valor is None else bool(valor)
        self.config["tela_cheia"] = self.tela_cheia
        self.aplicar_modo_video()
        self._cache_hud = {}
        self._buf_final = None
        interface_menu.salvar_config(self.config)

    def pausar(self):
        self.congelado = self.tela.copy()
        self.estado = "pausa"
        self.ui.ao_pausar()
        if self.audio is not None:
            self.audio.abafar(True)
        som("menu_ok", 0.6)

    def retomar(self):
        self.estado = "jogando"
        self.congelado = None
        self.trava_tiro = True
        if self.audio is not None:
            self.audio.abafar(False)

    def voltar_ao_menu(self):
        """Volta ao menu descartando TUDO da partida (nada fica ativo)."""
        if self.audio is not None:
            self.audio.abafar(False)
            self.audio.parar_efeitos()
        self.jogador = None
        self.chefe = None
        self.robos, self.corpos, self.projeteis = [], [], []
        self.explosoes, self.alertas, self.coracoes = [], [], []
        self.particulas.limpar()
        self.tremor = 0.0
        self.flash_tela = None
        self.anuncio = None
        self.congelado = None
        self.estado = "menu"
        self.ui.ao_entrar_menu()

    def sair(self):
        interface_menu.salvar_config(self.config)
        pygame.quit()
        sys.exit()

    # ---------- controle de fases
    def novo_jogo(self):
        interface_menu.apagar_save()
        self.jogador = Jogador()
        self.stats = stats_zeradas()
        self.iniciar_fase(1)
        self.estado = "jogando"
        self.trava_tiro = True

    def continuar_salvo(self, save):
        """Menu > JOGAR > CONTINUAR: começa a fase salva com a vida cheia
        (igual ao 'tentar de novo' do game over)."""
        self.jogador = Jogador()
        self.stats = stats_zeradas()
        for chave in self.stats:
            valor = save["stats"].get(chave)
            if isinstance(valor, int) and valor >= 0:
                self.stats[chave] = valor
        self.iniciar_fase(save["fase"])
        self.estado = "jogando"
        self.trava_tiro = True

    def continuar(self):
        """Depois do game over: recomeça a MESMA fase com a vida cheia."""
        self.jogador = Jogador()
        self.stats["continues"] += 1
        self.iniciar_fase(self.fase)
        self.estado = "jogando"

    def iniciar_fase(self, numero):
        self.fase = numero
        self.plataformas = criar_plataformas(numero)
        self.robos = []
        self.corpos = []        # robôs em animação de morte
        self.projeteis = []
        self.explosoes = []
        self.alertas = []       # marcas da chuva de mísseis: [x, frames_restantes]
        self.particulas.limpar()
        self.mundo = MUNDO_LARGURA[numero]
        Corpo.limite_x = self.mundo

        self.mundo_rect = pygame.Rect(0, -200, self.mundo, ALTURA + 200)

        self.camera_x = 0.0
        self.coracoes = []
        for cx, cy in CORACOES.get(numero, []):
            c = pygame.Rect(0, 0, 30, 30)
            c.center = (cx, cy - DESLOC)
            self.coracoes.append(c)
        self.chefe = Chefe() if numero == ULTIMA_FASE else None
        self.fila = []
        for tipo, qtd in FILAS.get(numero, {}).items():
            self.fila += [tipo] * qtd
        random.shuffle(self.fila)
        self.total_fase = len(self.fila) + 2 * self.fila.count("divisor")
        self.spawn_cd = 60
        self.intro_t = 0 if numero == ULTIMA_FASE else INTRO_FASE
        self.alarme_t = ALARME_CHEFE if numero == ULTIMA_FASE else 0
        self.fim_fase_t = 0
        self.vitoria_t = 0
        self.anuncio = None
        self.fade = 255
        self.tremor = 0.0
        self.flash_tela = None
        self.fogos = FOGOS.get(numero, [])
        self._chefe_antes = None
        if numero == 1:
            self.anunciar("Dica: aperte E para ativar a SOBRECARGA", INTRO_FASE + 200, AMARELO)
        j = self.jogador
        j.rect.midbottom = (120, CHAO_Y)
        j.vx, j.vy = 0, 0
        j.dash_t = 0
        j.dash_invenc = 0
        j.municao = PENTE_MAX
        j.recarregando = 0
        j.empurrao = 0.0
        j.plat_ignorada = None
        j.pedido_descer = False
        if numero == ULTIMA_FASE:
            som("alarme_chefe", 0.9)
        if numero >= 2:                      # CONTINUAR do menu volta para cá
            interface_menu.salvar_progresso(numero, self.stats)

    # ---------- efeitos de tela
    def tremer(self, forca):
        self.tremor = max(self.tremor, float(forca))

    def piscar_tela(self, surf, frames, alfa):
        self.flash_tela = [surf, frames, frames, alfa]

    def anunciar(self, texto, frames=120, cor=AMARELO):
        self.anuncio = [texto, frames, frames, cor]

    def dano_jogador(self, dano, origem_x):
        j = self.jogador
        if self.chefe is not None and self.chefe.estado in ("morrendo", "morto"):
            return
        resultado = j.levar_dano(dano)
        if resultado == "escudo":
            # escudo da sobrecarga segurou o golpe
            self.tremer(4)
            self.anunciar("ESCUDO BLOQUEOU!", 60, (150, 235, 255))
            self.particulas.emitir(j.rect.centerx, j.rect.centery - 4, 22,
                                   ((150, 235, 255), (230, 250, 255), (90, 200, 255)),
                                   vel=(2, 5), vida=(12, 22), tam=(2, 3), grav=0.05)
        elif resultado:
            self.tremer(7)
            self.piscar_tela(self.vinheta_vermelha, 18, 255)
            j.empurrao = 6.0 if j.rect.centerx >= origem_x else -6.0
            self.particulas.emitir(j.rect.centerx, j.rect.centery, 10,
                                   ((255, 70, 60), (255, 160, 140)), vel=(1, 4),
                                   vida=(10, 20), tam=(2, 3), grav=0.2)

    # ---------- eventos do chefe
    def ao_furia_chefe(self):
        self.tremer(10)
        self.piscar_tela(self.vinheta_vermelha, 36, 255)
        self.anunciar(f"O {CHEFE_NOME} ENTROU EM FÚRIA!", 150, VERMELHO)
        som("alarme_chefe", 0.6)
        c = pygame.Rect(0, 0, 30, 30)            # uma ajudinha no meio da luta
        c.center = (LARGURA // 2, CHAO_Y - 40)
        self.coracoes.append(c)

    def ao_chefe_derrotado(self):
        self.projeteis = [p for p in self.projeteis if p.dono == "jogador"]
        self.alertas = []
        self.jogador.dash_invenc = 10 ** 6       # ninguém morre durante a explosão
        som("chefe_morte", 1.0)
        self.tremer(8)

    def ao_chefe_explodir(self):
        c = self.chefe.rect
        for _ in range(6):
            self.particulas.explosao(random.uniform(c.left, c.right),
                                     random.uniform(c.top, c.bottom), 1.6)
        self.explosoes.append([c.center, 170, 26])
        self.tremer(24)
        self.piscar_tela(self.branco, 50, 255)
        som("explosao", 1.0)
        self.vitoria_t = 170
        self.stats["robos"] += 1

    # ---------- mira
    def alvo_mundo(self):
        """Posição do mouse em coordenadas do mundo (tela lógica + câmera)."""
        mx, my = self.para_tela_logica(*pygame.mouse.get_pos())
        return (mx + int(round(self.camera_x)), my)

    # ---------- lógica
    def atualizar(self):
        self.particulas.atualizar()
        self._efeitos_ambiente()
        if self.tremor > 0:
            self.tremor = self.tremor * 0.86 if self.tremor > 0.4 else 0.0
        if self.flash_tela:
            self.flash_tela[1] -= 1
            if self.flash_tela[1] <= 0:
                self.flash_tela = None
        if self.anuncio:
            self.anuncio[1] -= 1
            if self.anuncio[1] <= 0:
                self.anuncio = None
        if self.fade > 0 and self.fim_fase_t == 0:
            self.fade = max(0, self.fade - 10)
        for e in self.explosoes[:]:
            e[2] -= 1
            if e[2] <= 0:
                self.explosoes.remove(e)

        Relogio.avancar()
        agora = agora_ms()
        for c in self.corpos[:]:
            fim = (MS_MORTE * n_quadros(c["tipo"], "morrendo")
                   + MORTE_PERMANECE_TIPO.get(c["tipo"], MORTE_PERMANECE_MS))
            if agora - c["ini"] > fim:
                self.corpos.remove(c)

        if self.intro_t > 0:
            self.intro_t -= 1
            return
        self.stats["frames"] += 1

        if self.alarme_t > 0:
            self.alarme_t -= 1
            if self.alarme_t == 0:
                self.chefe.iniciar_queda()

        j = self.jogador
        cena = self.chefe is not None and self.chefe.estado in ("espera", "caindo", "rugido")
        if cena:
            teclas, atirar, direito = TeclasVazias(), False, False
        else:
            teclas = pygame.key.get_pressed()
            esquerdo, _, direito = pygame.mouse.get_pressed()
            atirar = esquerdo or teclas[pygame.K_SPACE]
            if self.trava_tiro:      # o clique/ESPAÇO que fechou o menu não atira
                if atirar or direito:
                    atirar = direito = False
                else:
                    self.trava_tiro = False
        disparos_antes = j.disparos
        j.atualizar(teclas, self.projeteis, atirar, direito, self.alvo_mundo())
        self.stats["tiros"] += j.disparos - disparos_antes
        if j.ativou_sobrecarga:
            j.ativou_sobrecarga = False
            self.tremer(5)
            self.piscar_tela(self.vinheta_dourada, 24, 255)
            self.anunciar("SOBRECARGA!", 80, AMARELO)
            self.particulas.emitir(j.rect.centerx, j.rect.centery, 26,
                                   ((255, 220, 90), (255, 250, 210), (255, 160, 40)),
                                   vel=(2, 6), vida=(14, 28), tam=(2, 4), grav=0.02)
        if j.sobrecarga_t > 0 and j.sobrecarga_t % 3 == 0:
            self.particulas.emitir(j.rect.centerx + random.uniform(-18, 18), j.rect.bottom - 6,
                                   1, ((255, 220, 90), (255, 250, 210)), vel=(0.5, 1.5),
                                   vida=(14, 24), tam=(1, 2), grav=-0.06, ang=(70, 110))
        if self.chefe is not None:
            if self._chefe_antes == "rugido" and self.chefe.estado == "andar" and j.sobrecarga_pronta():
                self.anunciar("Dica: aperte E para usar a SOBRECARGA!", 180, AMARELO)
            self._chefe_antes = self.chefe.estado
        estava_no_ar, vy_antes = not j.no_chao, j.vy
        j.atualizar_animacao()
        j.mover(self.plataformas)
        if estava_no_ar and j.no_chao and vy_antes > 7:
            self.particulas.poeira(j.rect.centerx, j.rect.bottom, 6)
        if j.dash_t > 0 and j.no_chao and j.dash_t % 2 == 0:
            self.particulas.poeira(j.rect.centerx - j.dash_dir * 14, j.rect.bottom, 2)
        self.coletar_coracoes()
        self.atualizar_camera()

        if self.fase in FILAS:
            self.atualizar_horda()
        else:
            self.atualizar_chefe()

        self.tratar_tiros()
        self.atualizar_alertas()

        if j.vida <= 0:
            self.estado = "gameover"
            self.gameover_t = 0
            som("game_over")
        elif (self.fase in FILAS and not self.fila and not self.robos
              and self.fim_fase_t == 0):
            self.fim_fase_t = FIM_FASE
            som("fase_nova")
        if self.fim_fase_t > 0:
            self.fim_fase_t -= 1
            if self.fim_fase_t < 30:
                self.fade = int(255 * (1 - self.fim_fase_t / 30))
            if self.fim_fase_t == 0:
                j.vida = min(VIDA_JOGADOR, j.vida + CURA_ENTRE_FASES)
                self.iniciar_fase(self.fase + 1)
        if self.vitoria_t > 0:
            self.vitoria_t -= 1
            if self.vitoria_t == 0:
                self.estado = "vitoria"
                interface_menu.apagar_save()     # campanha concluída
                self.vitoria_tela_t = 0
                self.particulas.limpar()
                som("vitoria")

    def _efeitos_ambiente(self):
        """Brasas e fumaça saindo dos focos de incêndio (só os que estão na tela)."""
        if not self.fogos:
            return
        cam = self.camera_x
        for x in self.fogos:
            if not (-60 < x - cam < LARGURA + 60):
                continue
            if random.random() < 0.14:
                self.particulas.emitir(x + random.uniform(-10, 10), CHAO_Y - 20, 1,
                                       ((255, 170, 60), (255, 220, 120), (240, 90, 40)),
                                       vel=(0.3, 1.2), vida=(30, 60), tam=(1, 2),
                                       grav=-0.03, ang=(60, 120))
            if random.random() < 0.05:
                self.particulas.fumaca(x, CHAO_Y - 34, 1, sobe=0.7)

    def atualizar_horda(self):
        cfg = SPAWN[self.fase]
        self.spawn_cd -= 1
        if self.spawn_cd <= 0 and self.fila and self.fim_fase_t == 0:
            grandes_na_tela = sum(1 for r in self.robos if r.tipo != "mini")
            if cfg["limite"] is None or grandes_na_tela < cfg["limite"]:
                cam = int(self.camera_x)
                jx = self.jogador.rect.centerx
                for i in range(min(cfg["qtd"], len(self.fila))):
                    deslocamento = (i // 2) * 60 if cfg["qtd"] > 1 else 0
                    esquerda = (i % 2 == 0) if cfg["qtd"] > 1 else random.choice([True, False])
                    x = cam + (20 + deslocamento if esquerda else LARGURA - 64 - deslocamento)
                    # nunca cair em cima do jogador: afasta para o lado da borda;
                    # se não houver espaço desse lado (jogador encostado na
                    # ponta do mapa), nasce do outro lado
                    ocupados = [r.rect.centerx for r in self.robos if not r.pousou]
                    if abs(x + 20 - jx) < 90 or any(abs(x + 20 - o) < 44 for o in ocupados):
                        for bruto in ((jx - 130 - deslocamento, jx + 90 + deslocamento) if esquerda
                                      else (jx + 90 + deslocamento, jx - 130 - deslocamento)):
                            cand = max(0, min(self.mundo - 50, bruto))
                            if abs(cand + 20 - jx) >= 90 and all(abs(cand + 20 - o) >= 44
                                                                 for o in ocupados):
                                x = cand
                                break
                    x = max(0, min(self.mundo - 50, x))
                    self.robos.append(Robo(self.fila.pop(), x=x, fase=self.fase))
                self.spawn_cd = cfg["intervalo"]
        for r in self.robos:
            r.atualizar(self.jogador, self.plataformas, self.projeteis, self.particulas)
            if r.perigoso and r.rect.colliderect(self.jogador.rect):
                self.dano_jogador(1, r.rect.centerx)
        self.separar_robos()

    def separar_robos(self):
        for _ in range(3):
            for i in range(len(self.robos)):
                for j in range(i + 1, len(self.robos)):
                    a, b = self.robos[i], self.robos[j]
                    if not a.rect.colliderect(b.rect):
                        continue
                    if a.rect.centerx > b.rect.centerx:
                        a, b = b, a
                    sobra = min(a.rect.right, b.rect.right) - max(a.rect.left, b.rect.left)
                    metade = (sobra + 1) // 2
                    a.rect.x -= metade
                    b.rect.x += sobra - metade
                    for r in (a, b):
                        r.rect.left = max(0, r.rect.left)
                        r.rect.right = min(self.mundo, r.rect.right)

    def atualizar_camera(self):
        alvo = self.jogador.rect.centerx - LARGURA // 2
        alvo = max(0, min(self.mundo - LARGURA, alvo))
        self.camera_x += (alvo - self.camera_x) * 0.15
        self.camera_x = max(0, min(self.mundo - LARGURA, self.camera_x))

    def coletar_coracoes(self):
        if self.jogador.vida >= VIDA_JOGADOR:
            return
        for c in self.coracoes[:]:
            if c.colliderect(self.jogador.rect):
                self.jogador.vida = min(VIDA_JOGADOR, self.jogador.vida + CURA_CORACAO)
                self.coracoes.remove(c)
                som("coracao")
                self.particulas.emitir(c.centerx, c.centery, 12,
                                       ((255, 90, 110), (255, 200, 210)), vel=(1, 3),
                                       vida=(14, 26), tam=(2, 3), grav=-0.05)
                if self.jogador.vida >= VIDA_JOGADOR:
                    break

    def atualizar_chefe(self):
        c = self.chefe
        c.atualizar(self)
        if c.em_luta and c.rect.colliderect(self.jogador.rect):
            self.dano_jogador(1, c.rect.centerx)

    def atualizar_alertas(self):
        for a in self.alertas[:]:
            a[1] -= 1
            if a[1] <= 0:
                self.alertas.remove(a)
                self.projeteis.append(Projetil(a[0], -30, (0, 1), "chefe",
                                               velocidade=CHEFE_VEL_MISSIL,
                                               dano=1, tamanho=(14, 26), estilo="missil"))

    def ganhar_energia(self, quantidade):
        self.jogador.energia = min(ENERGIA_MAX, self.jogador.energia + quantidade)

    def alvos_jogador(self):
        alvos = list(self.robos)
        if self.chefe is not None and self.chefe.estado not in ("espera", "morto"):
            alvos.append(self.chefe)
        return alvos

    def explodir(self, centro, raio, dano):
        self.explosoes.append([centro, raio, 18])
        som("explosao")
        self.tremer(9)
        cx, cy = centro
        self.particulas.explosao(cx, cy, 1.5)
        for alvo in self.alvos_jogador():
            rr = alvo.rect_tiro
            px = max(rr.left, min(cx, rr.right))
            py = max(rr.top, min(cy, rr.bottom))
            if (px - cx) ** 2 + (py - cy) ** 2 <= raio ** 2:
                if alvo is self.chefe:
                    alvo.levar_tiro(dano)
                else:
                    alvo.levar_tiro(dano, alvo.rect.centerx - cx)

    def tratar_tiros(self):
        j = self.jogador
        for p in self.projeteis[:]:
            p.atualizar()
            if p.estilo == "missil":
                if p.idade % 2 == 0:
                    self.particulas.emitir(p.pos.x, p.rect.top, 1,
                                           ((255, 200, 90), (255, 120, 50)), vel=(0.2, 0.8),
                                           vida=(6, 12), tam=(2, 3), grav=-0.05, ang=(80, 100))
                if p.rect.bottom >= CHAO_Y:
                    self.particulas.explosao(p.rect.centerx, CHAO_Y - 4, 0.7)
                    self.tremer(4)
                    som("explosao", 0.4, 90)
                    if abs(j.rect.centerx - p.rect.centerx) < 24 and j.rect.bottom > CHAO_Y - 40:
                        self.dano_jogador(p.dano, p.rect.centerx)
                    self.projeteis.remove(p)
                    continue
            if not self.mundo_rect.colliderect(p.rect):
                self.projeteis.remove(p)
                continue
            if p.dono == "jogador":
                for alvo in self.alvos_jogador():
                    area = alvo.rect_tiro
                    if not p.rect.colliderect(area):
                        continue
                    if p.explosivo:
                        self.explodir(p.rect.center, RAIO_ESPECIAL, p.dano)
                    elif alvo is self.chefe:
                        if alvo.levar_tiro(p.dano):
                            self.stats["acertos"] += 1
                            self.ganhar_energia(ENERGIA_POR_ACERTO_CHEFE)
                            som("chefe_acerto", 0.9, 60)
                            self.particulas.faiscas(p.rect.centerx, p.rect.centery, 7,
                                                    ((230, 160, 255), (255, 255, 255)))
                        else:
                            # blindado (entrando, em fúria...): o tiro só ricocheteia
                            self.particulas.faiscas(p.rect.centerx, p.rect.centery, 4,
                                                    ((170, 170, 180), (230, 230, 240)))
                    else:
                        alvo.levar_tiro(p.dano, p.vel.x)
                        self.stats["acertos"] += 1
                        som("tiro_acerto", 0.7, 30)
                        self.particulas.faiscas(p.rect.centerx, p.rect.centery)
                    self.projeteis.remove(p)
                    break
            elif p.rect.colliderect(j.rect):
                self.dano_jogador(p.dano, p.pos.x)
                self.projeteis.remove(p)

        for r in [r for r in self.robos if r.vida <= 0]:
            self.ganhar_energia(ENERGIA_POR_ROBO[r.tipo])
            self.stats["robos"] += 1
            if r.tipo in SOM_MORTE:
                som(SOM_MORTE[r.tipo], 0.9, 40)
            self.tremer(2.5)
            self.particulas.explosao(r.rect.centerx, r.rect.centery, 0.6)
            if tem_anim(r.tipo, "morrendo"):
                self.corpos.append({"ini": agora_ms(), "tipo": r.tipo,
                                    "pos": r.rect.midbottom, "alt": r.altura_sprite(),
                                    "dir": r.sentido})
            else:
                self.particulas.explosao(r.rect.centerx, r.rect.centery, 1.0)
            if r.tipo == "divisor":
                som("divisor_divide", 1.0)
                self.particulas.faiscas(r.rect.centerx, r.rect.centery, 14,
                                        ((255, 120, 220), (255, 230, 255), (200, 80, 255)))
                for lado in (-1, 1):
                    larg = Robo.TIPOS["mini"]["larg"]
                    x = r.rect.centerx + lado * 24 - larg // 2
                    x = max(0, min(self.mundo - larg, x))       # nunca fora do mundo
                    mini = Robo("mini", x=x, y=r.rect.bottom - Robo.TIPOS["mini"]["alt"] - 4,
                                fase=self.fase)
                    mini.vy = -8
                    mini.knock = lado * 4.0
                    mini.sentido = lado
                    mini.nascendo = Robo.NASCENDO_QUADROS
                    mini.pousou = False
                    self.robos.append(mini)
        self.robos = [r for r in self.robos if r.vida > 0]

    def musica_do_estado(self):
        if self.estado in ("menu", "creditos"):
            return "musica_menu"
        if self.estado == "opcoes" and self.ui.origem_opcoes == "menu":
            return "musica_menu"
        if self.estado in ("pausa", "opcoes") and self.audio is not None:
            return self.audio.musica_atual
        if self.estado == "jogando":
            if self.fase != ULTIMA_FASE:
                return "musica_jogo"
            c = self.chefe
            if c is None or c.estado in ("espera", "caindo", "morrendo", "morto"):
                return None
            return "musica_chefe"
        if self.estado == "vitoria" and self.vitoria_tela_t > 150:
            return "musica_menu"
        return None          # game over / vitória: só o som de fim, sem música

    # ---------- loop principal
    TELAS_INTERFACE = ("menu", "opcoes", "creditos", "pausa")

    def tratar_evento(self, evento):
        if evento.type == pygame.QUIT:
            self.sair()
        if evento.type == pygame.VIDEORESIZE and not self.tela_cheia:
            self.display = pygame.display.set_mode(
                (max(640, evento.w), max(360, evento.h)), pygame.RESIZABLE)
            self._cache_hud = {}
            return
        # janela perdeu o foco no meio da partida: pausa sozinho
        if evento.type == getattr(pygame, "WINDOWFOCUSLOST", -1) and self.estado == "jogando":
            if not self.ui.em_transicao():
                self.pausar()
            return
        if self.ui.em_transicao():
            return                       # durante o fade nenhuma tecla/clique vale
        if evento.type == pygame.KEYDOWN:
            if evento.key == pygame.K_F11:
                self.alternar_tela_cheia()
                return
            if evento.key == pygame.K_m and self.audio is not None:
                self.audio.alternar_mudo()
                return
        if self.estado in self.TELAS_INTERFACE:
            self.ui.evento(evento)
            return
        if evento.type != pygame.KEYDOWN:
            return
        k = evento.key
        enter = k in (pygame.K_RETURN, pygame.K_KP_ENTER)
        if self.estado == "jogando":
            if k == pygame.K_ESCAPE:
                self.pausar()
        elif self.estado == "gameover":
            if enter and self.gameover_t > 40:
                som("menu_ok")
                self.continuar()
                self.trava_tiro = True
            elif k == pygame.K_ESCAPE:
                som("menu_voltar")
                self.ui.transicao(self.voltar_ao_menu)
        elif self.estado == "vitoria":
            if (enter and self.vitoria_tela_t > 60) or k == pygame.K_ESCAPE:
                som("menu_ok")
                self.ui.transicao(self.voltar_ao_menu, 16)

    def quadro(self, eventos, passos=1):
        """Um quadro completo do jogo (eventos -> lógica -> desenho).
        passos = quantas atualizações de lógica (1/60 s cada) cabem neste quadro:
        num computador lento ele recebe 2-3 e o jogo mantém a velocidade certa."""
        for evento in eventos:
            self.tratar_evento(evento)

        if self.audio is not None:
            self.audio.musica(self.musica_do_estado())

        if self.estado == "jogando":
            for _ in range(passos):
                self.atualizar()
                if self.estado != "jogando":
                    break

        if self.estado == "jogando":
            self.desenhar_jogo()
            self.apresentar_jogo()
        elif self.estado in self.TELAS_INTERFACE:
            self.ui.quadro()
        elif self.estado == "gameover":
            self.apresentar_gameover()
        elif self.estado == "vitoria":
            self.apresentar_vitoria()

        self.ui.desenhar_fade()          # transição suave entre telas
        pygame.mouse.set_visible(self.estado != "jogando")

    def rodar(self):
        passo = 1000.0 / FPS
        acumulado = passo
        while True:
            # Lógica em passo fixo de 1/60 s. A tolerância de 10% evita alternar
            # 0 e 2 atualizações por quadro quando o PC roda bem perto de 60 FPS.
            passos = 0
            while acumulado >= passo * 0.9 and passos < 3:
                acumulado -= passo
                passos += 1
            acumulado = max(-passo * 0.5, min(acumulado, passo * 3))
            self.quadro(pygame.event.get(), passos)
            pygame.display.flip()
            acumulado += min(250, self.relogio.tick(FPS))
