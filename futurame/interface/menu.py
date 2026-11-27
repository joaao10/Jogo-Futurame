"""
Interface do FUTURAME: menu principal (com a arte original), configurações,
créditos, pausa e o diálogo de progresso salvo.

Organização
  ArteMenu .... carrega UMA vez as imagens da pasta menu/ e guarda versões
                escaladas em cache (nada é recarregado ou reescalado por quadro)
  Lista ....... lista de botões navegável por mouse (hover, pressionar, clicar)
                e teclado (setas/W/S, ←/→ nos ajustes, ENTER/ESPAÇO, ESC)
  Interface ... telas e transições (fade). O jogo.py só chama
                evento(), quadro() e desenhar_fade().

As camadas da pasta menu/ são geradas a partir de menu/menu_design.png por
ferramentas/gerar_menu.py (não é preciso rodar de novo, já vão prontas).
"""
import json
import os

import pygame

from .. import caminhos as C
from . import menu_animado, ui_pixel

PASTA_MENU = C.MENU
ARQ_CONFIG = C.ARQ_CONFIG
ARQ_SAVE = C.ARQ_SAVE

# paleta tirada da arte do menu
COR_TXT = (214, 200, 204)          # lilás claro dos botões normais
COR_TXT_SEL = (255, 226, 196)      # creme do botão JOGAR selecionado
COR_SUAVE = (160, 146, 152)
COR_TITULO = (240, 232, 220)
COR_DESTAQUE = (255, 194, 96)      # âmbar (mesmo UI_DESTAQUE do jogo)
COR_VERMELHO = (255, 78, 40)       # brilho vermelho dos botões
COR_TRILHO = (16, 9, 14)

BOTOES_MENU = ("jogar", "configuracoes", "creditos", "sair")

# Créditos exibidos na tela CRÉDITOS: (função, [nomes]). Edite à vontade.
CREDITOS_EQUIPE = [
    ("Código e funcionalidades do jogo", ["Elias", "João Pedro", "Vitor"]),
    ("Criação dos slides", ["Pedro", "Gilson", "João Batista"]),
    ("Visual e design do jogo", ["Laura", "Thomas", "Nicolas"]),
]

CONFIG_PADRAO = {
    "volume_geral": 100,     # %
    "volume_musica": 70,     # % (70% = volume original das músicas)
    "volume_efeitos": 70,    # % (70% = volume original dos efeitos)
    "tela_cheia": False,
    "tremor_tela": True,
}

TECLAS_CIMA = (pygame.K_UP, pygame.K_w)
TECLAS_BAIXO = (pygame.K_DOWN, pygame.K_s)
TECLAS_ESQ = (pygame.K_LEFT, pygame.K_a)
TECLAS_DIR = (pygame.K_RIGHT, pygame.K_d)
TECLAS_OK = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)


# ------------------------------------------------------------------ arquivos
def _ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def _gravar_json(caminho, dados):
    """Grava com arquivo temporário: um erro no meio não corrompe o antigo."""
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        tmp = caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=2, ensure_ascii=False)
        os.replace(tmp, caminho)
        return True
    except OSError as erro:
        print(f"Não foi possível salvar {os.path.basename(caminho)}: {erro}")
        return False


def carregar_config():
    cfg = dict(CONFIG_PADRAO)
    lido = _ler_json(ARQ_CONFIG) or {}
    for chave, padrao in CONFIG_PADRAO.items():
        valor = lido.get(chave)
        if isinstance(padrao, bool) and isinstance(valor, bool):
            cfg[chave] = valor
        elif isinstance(padrao, int) and isinstance(valor, int) and not isinstance(valor, bool):
            cfg[chave] = max(0, min(100, valor))
    return cfg


def salvar_config(cfg):
    _gravar_json(ARQ_CONFIG, cfg)


def carregar_save(ultima_fase):
    """Progresso salvo (fase em que o jogador parou) ou None."""
    dados = _ler_json(ARQ_SAVE)
    if not dados:
        return None
    fase = dados.get("fase")
    if not isinstance(fase, int) or not 2 <= fase <= ultima_fase:
        return None
    stats = dados.get("stats") if isinstance(dados.get("stats"), dict) else {}
    return {"fase": fase, "stats": stats}


def salvar_progresso(fase, stats):
    _gravar_json(ARQ_SAVE, {"versao": 1, "fase": fase, "stats": dict(stats)})


def apagar_save():
    try:
        os.remove(ARQ_SAVE)
    except OSError:
        pass


# ------------------------------------------------------------------ arte
class ArteMenu:
    """Imagens do menu. Carregadas uma vez; escalas em cache por tamanho."""

    def __init__(self):
        self.ok = False
        self._cache = {}
        try:
            with open(os.path.join(PASTA_MENU, "layout.json"), encoding="utf-8") as f:
                self.layout = json.load(f)
            def carregar(nome):
                return pygame.image.load(os.path.join(PASTA_MENU, nome))

            self.base = carregar("menu_base.png").convert()
            self.sel = {b: carregar(f"sel_{b}.png").convert() for b in BOTOES_MENU}
            self.press = {b: carregar(f"press_{b}.png").convert() for b in BOTOES_MENU}
            self.placa_img = {False: carregar("placa_normal.png").convert_alpha(),
                              True: carregar("placa_sel.png").convert_alpha()}
            self.setas = (carregar("seta_esq.png").convert(), carregar("seta_dir.png").convert())
            self.fundos = {"desfocado": carregar("fundo_desfocado.png").convert(),
                           "logo": carregar("fundo_logo.png").convert()}
            self.ok = True
        except (OSError, ValueError, pygame.error, KeyError) as erro:
            print(f"Arte do menu não encontrada (pasta menu/): {erro}")
            return
        self.arte_w, self.arte_h = self.layout["arte"]
        self.margem = self.layout["placa"]["margem"]
        self.chanfro = self.layout["placa"]["chanfro"]

    def _escalar(self, chave, img, tam):
        tam = (max(1, tam[0]), max(1, tam[1]))
        k = (chave, tam)
        s = self._cache.get(k)
        if s is None:
            if len(self._cache) > 80:          # janela redimensionada várias vezes
                self._cache.clear()
            s = pygame.transform.smoothscale(img, tam)
            self._cache[k] = s
        return s

    # ---------- menu principal
    def _mapa(self, area):
        """Converte coordenadas da arte (1672x941) para a janela."""
        sx, sy = area.w / self.arte_w, area.h / self.arte_h
        return lambda x, y: (area.x + round(x * sx), area.y + round(y * sy))

    def rect_botao(self, area, nome):
        x, y, w, h = self.layout["botoes"][nome]["clique"]
        m = self._mapa(area)
        x0, y0 = m(x, y)
        x1, y1 = m(x + w, y + h)
        return pygame.Rect(x0, y0, x1 - x0, y1 - y0)

    def desenhar_fundo(self, tela, area):
        tela.blit(self._escalar("base", self.base, area.size), area.topleft)

    def desenhar_menu(self, tela, area, selecionado, pressionado):
        self.desenhar_fundo(tela, area)
        if selecionado is None:
            return
        nome = BOTOES_MENU[selecionado]
        img = (self.press if pressionado else self.sel)[nome]
        x, y, w, h = self.layout["botoes"][nome]["faixa"]
        m = self._mapa(area)
        x0, y0 = m(x, y)
        x1, y1 = m(x + w, y + h)
        chave = ("press" if pressionado else "sel", nome)
        tela.blit(self._escalar(chave, img, (x1 - x0, y1 - y0)), (x0, y0))

    # ---------- placas (botões das outras telas, feitos com a moldura da arte)
    def placa(self, w, h, sel, press=False):
        """Placa da arte esticada para w x h (só o meio estica; os cantos
        chanfrados ficam na proporção original). Retorna (superfície, margem)."""
        chave = ("placa", w, h, sel, press)
        k = h / (self.placa_img[False].get_height() - 2 * self.margem)
        m = round(self.margem * k)
        s = self._cache.get(chave)
        if s is None:
            fonte = self.placa_img[sel]
            alto = h + 2 * m
            larg_orig = round(fonte.get_width() * k)
            img = pygame.transform.smoothscale(fonte, (larg_orig, alto))
            total = w + 2 * m
            canto = round((self.chanfro + self.margem + 8) * k)
            s = pygame.Surface((total, alto), pygame.SRCALPHA)
            if total <= 2 * canto:
                s.blit(pygame.transform.smoothscale(img, (total, alto)), (0, 0))
            else:
                s.blit(img, (0, 0), (0, 0, canto, alto))
                s.blit(img, (total - canto, 0), (larg_orig - canto, 0, canto, alto))
                meio = img.subsurface((canto, 0, larg_orig - 2 * canto, alto))
                s.blit(pygame.transform.smoothscale(meio, (total - 2 * canto, alto)), (canto, 0))
            if press:
                s.fill((185, 175, 175, 255), special_flags=pygame.BLEND_RGBA_MULT)
            if len(self._cache) > 80:
                self._cache.clear()
            self._cache[chave] = s
        return s, m

    def setas_para(self, h):
        """Setas ‹ › da arte na altura de um botão de altura h."""
        k = h / 82
        esq, dir_ = self.setas
        tam = (round(esq.get_width() * k), round(esq.get_height() * k))
        return (self._escalar("seta_esq", esq, tam), self._escalar("seta_dir", dir_, tam),
                round(61 * k), round(7 * k))

    def desenhar_fundo_tela(self, tela, area, nome):
        tela.blit(self._escalar(nome, self.fundos[nome], area.size), area.topleft)


# ------------------------------------------------------------------ widgets
class Item:
    """botao: executa 'acao'.  alternar: liga/desliga.  ajuste: valor 0-100."""

    def __init__(self, rotulo, acao=None, tipo="botao", ler=None, mudar=None, passo=10):
        self.rotulo = rotulo
        self.acao = acao
        self.tipo = tipo
        self.ler = ler
        self.mudar = mudar
        self.passo = passo


class Lista:
    """Botões navegáveis. 'rects' devolve a lista de pygame.Rect (pixels da
    janela) de cada item; assim as áreas de clique acompanham o desenho."""

    ATRASO_ACAO = 7          # quadros mostrando o botão afundado antes de agir

    def __init__(self, ui, itens, rects, ao_voltar=None, inicial=0):
        self.ui = ui
        self.itens = itens
        self.rects = rects
        self.ao_voltar = ao_voltar
        self.sel = inicial
        self.press = None          # índice afundado (mouse segurando)
        self.acionando = None      # [índice, quadros] — feedback antes da ação
        self.arrastando = None     # índice do ajuste sendo arrastado com o mouse

    def reiniciar(self, inicial=0):
        self.sel = inicial
        self.press = self.acionando = self.arrastando = None

    def indice_em(self, pos):
        for i, r in enumerate(self.rects()):
            if r.collidepoint(pos):
                return i
        return None

    def afundado(self, i):
        return self.press == i or (self.acionando is not None and self.acionando[0] == i)

    def _selecionar(self, i):
        if i is not None and i != self.sel:
            self.sel = i
            self.ui.som("menu_mover", 0.45, 30)

    def _mover(self, d):
        self.sel = (self.sel + d) % len(self.itens)
        self.ui.som("menu_mover", 0.45)

    def _ajustar(self, i, d):
        it = self.itens[i]
        if it.tipo == "ajuste":
            novo = max(0, min(100, it.ler() + d * it.passo))
            if novo != it.ler():
                it.mudar(novo)
                self.ui.som("menu_mover", 0.6)
        elif it.tipo == "alternar":
            it.mudar(not it.ler())
            self.ui.som("menu_ok", 0.7)

    def _ajuste_mouse(self, i, x):
        trilho = self.ui.trilho_ajuste(self.rects()[i])
        if trilho.w <= 0:
            return
        v = round(max(0.0, min(1.0, (x - trilho.x) / trilho.w)) * 100 / 5) * 5
        it = self.itens[i]
        if v != it.ler():
            it.mudar(v)
            self.ui.som("menu_mover", 0.5, 60)

    def ativar(self, i):
        it = self.itens[i]
        if it.tipo == "botao":
            self.acionando = [i, self.ATRASO_ACAO]
            self.ui.som("menu_ok")
        elif it.tipo == "alternar":
            self._ajustar(i, 1)

    def evento(self, ev):
        if self.acionando is not None:
            return
        if ev.type == pygame.MOUSEMOTION:
            if self.arrastando is not None:
                if ev.buttons[0]:
                    self._ajuste_mouse(self.arrastando, ev.pos[0])
                return
            i = self.indice_em(ev.pos)
            self._selecionar(i)
            if self.press is not None and i != self.press:
                self.press = None          # arrastou para fora: cancela o clique
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            i = self.indice_em(ev.pos)
            if i is None:
                return
            self._selecionar(i)
            if self.itens[i].tipo == "ajuste":
                self.arrastando = i
                self._ajuste_mouse(i, ev.pos[0])
            else:
                self.press = i
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            if self.arrastando is not None:
                self.arrastando = None
                return
            i = self.indice_em(ev.pos)
            alvo, self.press = self.press, None
            if i is not None and i == alvo:
                self.ativar(i)
        elif ev.type == pygame.MOUSEWHEEL:
            i = self.indice_em(pygame.mouse.get_pos())
            if i is not None and self.itens[i].tipo == "ajuste":
                self._ajustar(i, 1 if ev.y > 0 else -1)
        elif ev.type == pygame.KEYDOWN:
            k = ev.key
            if k in TECLAS_CIMA:
                self._mover(-1)
            elif k in TECLAS_BAIXO:
                self._mover(1)
            elif k in TECLAS_ESQ:
                self._ajustar(self.sel, -1)
            elif k in TECLAS_DIR:
                self._ajustar(self.sel, 1)
            elif k in TECLAS_OK:
                self.ativar(self.sel)
            elif k == pygame.K_ESCAPE and self.ao_voltar is not None:
                self.ui.som("menu_voltar")
                self.ao_voltar()

    def atualizar(self):
        if self.acionando is not None:
            self.acionando[1] -= 1
            if self.acionando[1] <= 0:
                i = self.acionando[0]
                self.acionando = None
                self.itens[i].acao()


# ------------------------------------------------------------------ interface
class Interface:
    """Telas fora do gameplay. O Jogo (jogo.py) guarda o estado atual em
    jogo.estado: 'menu', 'opcoes', 'creditos', 'pausa' são desenhados aqui."""

    def __init__(self, jogo, creditos, agradecimento):
        self.j = jogo
        self.creditos = creditos             # lista CREDITOS_EQUIPE (acima)
        self.agradecimento = agradecimento
        self.arte = ArteMenu()
        self.anim = menu_animado.AnimacaoMenu(self, PASTA_MENU)
        self._ja_abriu = False
        self.fade = None                 # [quadro, metade, ação, ação_feita]
        self.dialogo = None              # diálogo "progresso salvo" sobre o menu
        self.save = None
        self.origem_opcoes = "menu"

        self.lista_menu = Lista(self, [
            Item("JOGAR", self.jogar),
            Item("CONFIGURAÇÕES", lambda: self.abrir_opcoes("menu")),
            Item("CRÉDITOS", self.abrir_creditos),
            Item("SAIR", lambda: self.transicao(self.j.sair)),
        ], self._rects_menu, ao_voltar=self._esc_menu)

        cfg = self.j.config
        self.lista_opcoes = Lista(self, [
            Item("VOLUME GERAL", tipo="ajuste", ler=lambda: cfg["volume_geral"],
                 mudar=lambda v: self._mudar_volume("volume_geral", v)),
            Item("MÚSICA", tipo="ajuste", ler=lambda: cfg["volume_musica"],
                 mudar=lambda v: self._mudar_volume("volume_musica", v)),
            Item("EFEITOS SONOROS", tipo="ajuste", ler=lambda: cfg["volume_efeitos"],
                 mudar=lambda v: self._mudar_volume("volume_efeitos", v)),
            Item("TREMOR DE TELA", tipo="alternar", ler=lambda: cfg["tremor_tela"],
                 mudar=lambda v: cfg.__setitem__("tremor_tela", v)),
            Item("VOLTAR", self.fechar_opcoes),
        ], lambda: self._rects_coluna(130, 5, 520, 40, 52), ao_voltar=self.fechar_opcoes)

        self.lista_creditos = Lista(self, [Item("VOLTAR", self.fechar_creditos)],
                                    lambda: [self._rect_l(480 - 110, 482, 220, 36)],
                                    ao_voltar=self.fechar_creditos)

        self.lista_pausa = Lista(self, [
            Item("CONTINUAR", self.j.retomar),
            Item("CONFIGURAÇÕES", lambda: self.abrir_opcoes("pausa")),
            Item("MENU PRINCIPAL", lambda: self.transicao(self.j.voltar_ao_menu)),
            Item("SAIR DO JOGO", lambda: self.transicao(self.j.sair)),
        ], lambda: self._rects_coluna(168, 4, 300, 40, 52), ao_voltar=self.j.retomar)

    # ---------- utilidades
    def som(self, nome, vol=1.0, intervalo=0):
        self.j.tocar_som(nome, vol, intervalo)

    def area_tela(self):
        """Retângulo da janela ocupado pelo jogo (mesmo letterbox da gameplay)."""
        escala, ox, oy = self.j._transform()
        return pygame.Rect(ox, oy, int(960 * escala), int(540 * escala))

    def _rect_l(self, x, y, w, h):
        """Retângulo em coordenadas lógicas (960x540) -> pixels da janela."""
        x0, y0 = self.j._lf(x, y)
        x1, y1 = self.j._lf(x + w, y + h)
        return pygame.Rect(x0, y0, x1 - x0, y1 - y0)

    def _rects_coluna(self, y0, n, w, h, passo):
        return [self._rect_l(480 - w // 2, y0 + i * passo, w, h) for i in range(n)]

    def _rects_menu(self):
        area = self.area_tela()
        if self.arte.ok:
            return [self.arte.rect_botao(area, b) for b in BOTOES_MENU]
        return self._rects_coluna(250, 4, 260, 42, 54)

    def trilho_ajuste(self, rect):
        """Barra de volume dentro da placa (parte direita)."""
        x0 = rect.x + int(rect.w * 0.47)
        x1 = rect.right - self.j._ls(78)
        h = max(4, self.j._ls(8))
        return pygame.Rect(x0, rect.centery - h // 2, max(0, x1 - x0), h)

    def _mudar_volume(self, chave, v):
        self.j.config[chave] = v
        self.j.aplicar_volumes()
        if chave != "volume_musica":
            self.som("menu_ok", 0.5, 120)        # prévia do volume dos efeitos

    # ---------- transições
    def transicao(self, acao, quadros=10):
        """Escurece, executa a ação no meio e clareia de novo."""
        if self.fade is None:
            self.fade = [0, quadros, acao, False]

    def em_transicao(self):
        return self.fade is not None

    def desenhar_fade(self):
        f = self.fade
        if f is None:
            return
        f[0] += 1
        if not f[3] and f[0] >= f[1]:
            f[3] = True
            f[2]()
            if self.fade is not f:          # a ação abriu outra transição
                return
        if f[0] >= 2 * f[1]:
            self.fade = None
            return
        p = f[0] / f[1]
        alfa = p if p <= 1 else 2 - p
        self.j._veu(255 * max(0.0, min(1.0, alfa)))

    # ---------- navegação entre telas
    def ao_entrar_menu(self):
        self.dialogo = None
        self.lista_menu.reiniciar(0)
        self.anim.iniciar_intro(curta=self._ja_abriu)   # abertura animada
        self._ja_abriu = True

    def ao_pausar(self):
        self.lista_pausa.reiniciar(0)

    def _esc_menu(self):
        """ESC no menu principal só leva a seleção para SAIR (não fecha o jogo
        sem querer)."""
        self.lista_menu.sel = len(self.lista_menu.itens) - 1

    def jogar(self):
        self.save = carregar_save(self.j.ultima_fase)
        if self.save is None:
            self.transicao(self.j.novo_jogo)
            return
        fase = self.save["fase"]
        self.dialogo = Lista(self, [
            Item(f"CONTINUAR  ·  FASE {fase}",
                 lambda: self.transicao(lambda: self.j.continuar_salvo(self.save))),
            Item("NOVO JOGO", lambda: self.transicao(self.j.novo_jogo)),
            Item("VOLTAR", self._fechar_dialogo),
        ], lambda: self._rects_coluna(334, 3, 380, 38, 50), ao_voltar=self._fechar_dialogo)

    def _fechar_dialogo(self):
        self.dialogo = None

    def abrir_opcoes(self, origem):
        def abrir():
            self.origem_opcoes = origem
            self.lista_opcoes.reiniciar(0)
            self.j.estado = "opcoes"
        self.transicao(abrir, 7)

    def fechar_opcoes(self):
        salvar_config(self.j.config)
        destino = self.origem_opcoes

        def fechar():
            self.j.estado = destino
            if destino == "pausa":
                self.lista_pausa.reiniciar(1)
        self.transicao(fechar, 7)

    def abrir_creditos(self):
        def abrir():
            self.lista_creditos.reiniciar(0)
            self.j.estado = "creditos"
        self.transicao(abrir, 7)

    def fechar_creditos(self):
        def fechar():
            self.j.estado = "menu"
            self.lista_menu.reiniciar(2)
        self.transicao(fechar, 7)

    # ---------- entrada
    def evento(self, ev):
        if self.fade is not None:
            return
        estado = self.j.estado
        if estado == "menu" and self.anim.intro_ativa():
            # qualquer tecla ou clique pula a abertura
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                self.anim.pular_intro()
            return
        if estado == "menu":
            (self.dialogo or self.lista_menu).evento(ev)
        elif estado == "opcoes":
            self.lista_opcoes.evento(ev)
        elif estado == "creditos":
            self.lista_creditos.evento(ev)
        elif estado == "pausa":
            self.lista_pausa.evento(ev)

    # ---------- desenho (lógica separada: atualizar listas, depois desenhar)
    def quadro(self):
        estado = self.j.estado
        if estado in ("menu", "opcoes", "creditos"):
            self.anim.atualizar(estado)
        if estado == "menu":
            (self.dialogo or self.lista_menu).atualizar()
        elif estado == "opcoes":
            self.lista_opcoes.atualizar()
        elif estado == "creditos":
            self.lista_creditos.atualizar()
        elif estado == "pausa":
            self.lista_pausa.atualizar()
        estado = self.j.estado           # uma ação pode ter trocado a tela
        if estado == "menu":
            self.desenhar_menu()
        elif estado == "opcoes":
            self.desenhar_opcoes()
        elif estado == "creditos":
            self.desenhar_creditos()
        elif estado == "pausa":
            self.desenhar_pausa()

    def _fundo_arte(self, escurecer, nome="desfocado"):
        d = self.j.display
        d.fill((0, 0, 0))
        if self.arte.ok:
            self.arte.desenhar_fundo_tela(d, self.area_tela(), nome)
        if escurecer:
            self.j._veu(escurecer)

    def _fundo_jogo(self, escurecer):
        self.j.desenhar_congelado()
        self.j._veu(escurecer)

    def desenhar_menu(self):
        d = self.j.display
        d.fill((0, 0, 0))
        lm = self.lista_menu
        if self.arte.ok and self.anim.ok and not self.dialogo:
            area = self.area_tela()
            self.arte.desenhar_fundo(d, area)
            self.anim.desenhar_fundo(d)
            self.anim.desenhar_botao(d, lm.sel, lm.afundado(lm.sel), BOTOES_MENU)
            self.anim.desenhar_logo_fx(d)
            self.anim.desenhar_revelacao(d)
        elif self.arte.ok:
            sel = None if self.dialogo else lm.sel
            self.arte.desenhar_menu(d, self.area_tela(), sel, lm.afundado(lm.sel))
        else:                                  # sem a pasta menu/: lista simples
            self._desenhar_lista(lm)
        if self.dialogo:
            self._fundo_arte(0, "logo")
            self.anim.desenhar_fundo(d, completo=False)
            self.anim.desenhar_logo_fx(d)
            self._titulo("PROGRESSO SALVO", 262)
            nome = self.j.nome_fase(self.save["fase"])
            self.j.texto(f"Fase {self.save['fase']}  ·  {nome}", 22, COR_DESTAQUE, (480, 304))
            self.j.texto("NOVO JOGO apaga o progresso salvo", 12, COR_SUAVE, (480, 494))
            self._desenhar_lista(self.dialogo)

    def desenhar_opcoes(self):
        if self.origem_opcoes == "pausa":
            self._fundo_jogo(185)
        else:
            self._fundo_arte(130)
            self.anim.desenhar_brasas(self.j.display)
        self._titulo("CONFIGURAÇÕES", 70)
        self._desenhar_lista(self.lista_opcoes)
        self._rodape([("↑ ↓", "navegar"), ("← →", "ajustar"), ("ENTER", "confirmar"),
                      ("ESC", "voltar")])

    def desenhar_creditos(self):
        self._fundo_arte(0, "logo")             # logotipo da arte no lugar original
        self.anim.desenhar_fundo(self.j.display, completo=False)
        self.anim.desenhar_logo_fx(self.j.display)
        y0, y1 = 252, 448
        n = max(1, len(self.creditos))
        passo = min(46, (y1 - y0) / n)
        for i, (funcao, nomes) in enumerate(self.creditos):
            y = y0 + i * passo
            self.j.texto(funcao, 12, COR_DESTAQUE, (480, int(y)), espaco=1)
            self.j.texto("  ·  ".join(nomes), 18, COR_TITULO, (480, int(y + 20)))
        self.j.texto(self.agradecimento, 14, COR_SUAVE, (480, int(y0 + n * passo)))
        self._desenhar_lista(self.lista_creditos)

    def desenhar_pausa(self):
        self._fundo_jogo(165)
        self._titulo("PAUSA", 118, grande=True)
        self._desenhar_lista(self.lista_pausa)
        self.j.texto("O progresso é salvo no início de cada fase", 12, COR_SUAVE, (480, 392))
        self.j._teclas([("A D", "andar"), ("W", "pular"), ("Ctrl", "agachar"),
                        ("Mouse", "mirar/atirar"), ("R", "recarregar")], 452, tam=12)
        self.j._teclas([("Shift", "dash"), ("Q", "especial"), ("E", "sobrecarga"),
                        ("F11", "tela cheia"), ("M", "som")], 476, tam=12)

    def _titulo(self, texto, y, grande=False):
        self.j.texto(texto, 40 if grande else 28, COR_DESTAQUE, (480, y), espaco=2)
        self.j._linha(480, y + (28 if grande else 22), 40, COR_VERMELHO)

    def _rodape(self, pares):
        self.j._teclas(pares, 508, tam=12)

    def _desenhar_lista(self, lista):
        d = self.j.display
        rects = lista.rects()
        for i, (it, r) in enumerate(zip(lista.itens, rects)):
            sel = i == lista.sel
            press = lista.afundado(i)
            dy = self.j._ls(1) if press else 0
            if self.arte.ok:
                placa, m = self.arte.placa(r.w, r.h, sel, press)
                d.blit(placa, (r.x - m, r.y - m + dy))
                if sel:
                    esq, dir_, recuo, folga = self.arte.setas_para(r.h)
                    yy = r.centery - esq.get_height() // 2
                    d.blit(esq, (r.x - recuo, yy), special_flags=pygame.BLEND_ADD)
                    d.blit(dir_, (r.right + folga, yy), special_flags=pygame.BLEND_ADD)
            elif sel:
                pygame.draw.rect(d, COR_VERMELHO, r, max(1, self.j._ls(2)))
            cor = COR_TXT_SEL if sel else COR_TXT
            centro = (r.centerx, r.centery + dy)
            if it.tipo == "botao":
                self.j.texto(it.rotulo, 17, cor, centro, espaco=1, nativo=True)
                continue
            pad = self.j._ls(30)
            self.j.texto(it.rotulo, 15, cor, (r.x + pad, centro[1]), "midleft", espaco=1,
                         nativo=True)
            if it.tipo == "ajuste":
                self._desenhar_ajuste(r, it.ler(), sel, dy)
            else:
                ligado = it.ler()
                self.j.texto("LIGADO" if ligado else "DESLIGADO", 15,
                             COR_DESTAQUE if ligado else COR_SUAVE,
                             (r.right - pad, centro[1]), "midright", espaco=1, nativo=True)

    def _desenhar_ajuste(self, r, valor, sel, dy):
        """Volume em blocos de pixel (1 bloco = 5%), como medidor de fliperama."""
        d = self.j.display
        t = self.trilho_ajuste(r).move(0, dy)
        u = self.j._u_ui()
        n = 20
        larg = max(1, (t.w // u - (n - 1)) // n)
        alt = 4
        total = n * larg + (n - 1)
        p = ui_pixel.Pincel(d, u, t.x, t.centery - alt * u // 2)
        p.moldura(-1, -1, total + 2, alt + 2, None, (96, 80, 92))
        cor = COR_VERMELHO if sel else (190, 92, 70)
        p.segmentos(0, 0, n, round(valor / 5), cor, COR_TRILHO, larg=larg, alt=alt, gap=1)
        self.j.texto(f"{valor}%", 14, COR_TXT_SEL if sel else COR_TXT,
                     (r.right - self.j._ls(28), r.centery + dy), "midright", nativo=True)
