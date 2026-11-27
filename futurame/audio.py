"""Efeitos sonoros e músicas."""

import os

import pygame

from . import caminhos as C

SONS = ["tiro", "tiro_robo", "tiro_chefe", "recarga", "recarga_fim", "sem_municao",
        "especial", "explosao", "dash", "pulo", "passo", "dano_jogador", "coracao",
        "tiro_acerto", "chefe_acerto", "robo_morre", "atirador_morre", "mini_morre",
        "divisor_divide", "soco", "menu_ok", "fase_nova", "game_over", "vitoria",
        "alarme_chefe", "chefe_pisada", "chefe_passo", "chefe_carga", "chefe_rugido",
        "chefe_bombas", "chefe_morte", "sobrecarga", "escudo", "menu_mover", "menu_voltar"]
# som de destruição de cada inimigo (o divisor toca "divisor_divide" ao se partir)
SOM_MORTE = {"comum": "robo_morre", "atirador": "atirador_morre", "mini": "mini_morre"}
AUDIO_FREQ = 44100


class Audio:
    """Efeitos (.wav) e músicas (.ogg ou .wav) de assets/sons, gerados por
    ferramentas/gerar_sons.py.
    Se o computador não tiver placa de som ou a pasta faltar, o jogo continua
    normalmente, só sem áudio."""

    def __init__(self):
        self.ok = False
        self.sons = {}
        self.mudo = False
        self.vol_geral = 1.0
        self.vol_sfx = 0.7
        self.vol_musica = 0.35
        self.abafado = False          # música mais baixa durante a pausa
        self.musica_atual = None
        self._ultimo = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(AUDIO_FREQ, -16, 2, 512)
            pygame.mixer.set_num_channels(32)       # os sons novos têm cauda (reverb)
            self.ok = True
        except pygame.error as erro:
            print(f"Áudio indisponível, o jogo seguirá sem som: {erro}")
            return
        pasta = C.SONS
        for nome in SONS:
            try:
                self.sons[nome] = pygame.mixer.Sound(os.path.join(pasta, nome + ".wav"))
            except (pygame.error, OSError):
                continue
        if not self.sons:
            print("Pasta 'sons' não encontrada: rode  python ferramentas/gerar_sons.py")

    def tocar(self, nome, vol=1.0, intervalo=0):
        """Toca um efeito. 'intervalo' (ms) evita repetir o mesmo som em rajada."""
        if not self.ok or self.mudo:
            return
        som_ = self.sons.get(nome)
        if som_ is None:
            return
        agora = pygame.time.get_ticks()
        if intervalo and agora - self._ultimo.get(nome, -10 ** 9) < intervalo:
            return
        self._ultimo[nome] = agora
        som_.set_volume(min(1.0, vol * self.vol_sfx * self.vol_geral))
        som_.play()

    def musica(self, nome):
        """Troca a música de fundo (None = silêncio). Chamar todo frame é seguro."""
        if not self.ok or nome == self.musica_atual:
            return
        self.musica_atual = nome
        if nome is None:
            pygame.mixer.music.fadeout(500)
            return
        caminho = os.path.join(C.SONS, nome + ".ogg")
        if not os.path.exists(caminho):
            caminho = os.path.join(C.SONS, nome + ".wav")
        try:
            pygame.mixer.music.load(caminho)
            pygame.mixer.music.set_volume(self.volume_musica())
            pygame.mixer.music.play(-1, fade_ms=600)
        except (pygame.error, OSError):
            self.musica_atual = None

    def volume_musica(self):
        if self.mudo:
            return 0.0
        return self.vol_geral * self.vol_musica * (0.4 if self.abafado else 1.0)

    def definir_volumes(self, geral, musica, efeitos):
        """Valores 0..1 vindos das Configurações."""
        self.vol_geral, self.vol_musica, self.vol_sfx = geral, musica, efeitos
        if self.ok:
            pygame.mixer.music.set_volume(self.volume_musica())

    def abafar(self, sim):
        self.abafado = sim
        if self.ok:
            pygame.mixer.music.set_volume(self.volume_musica())

    def parar_efeitos(self):
        if self.ok:
            pygame.mixer.stop()

    def alternar_mudo(self):
        self.mudo = not self.mudo
        if not self.ok:
            return
        pygame.mixer.music.set_volume(self.volume_musica())
        if self.mudo:
            pygame.mixer.stop()


_instancia = None


def iniciar():
    """Cria o áudio do jogo; som() passa a tocar por ele."""
    global _instancia
    _instancia = Audio()
    return _instancia


def som(nome, vol=1.0, intervalo=0):
    if _instancia is not None:
        _instancia.tocar(nome, vol, intervalo)
