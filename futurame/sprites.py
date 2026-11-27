"""Carregamento e preparo dos sprites de inimigos, chefe, projéteis e efeitos."""

import os

import pygame

from . import caminhos as C
from .config import ROBO_COMUM_OLHA_DIREITA, ROBO_OLHA_ESQUERDA

SPR = {"tiro": [], "especial": [], "robo_idle": [], "robo_walk": [], "chama": []}
_CACHE_DESIGN = {}
_CACHE_TIRO = {}
# duração (ms) de cada quadro das animações dos robôs
MS_ANDANDO, MS_SOCO, MS_MORTE = 110, 85, 110
MORTE_PERMANECE_MS = 600      # tempo que o robô fica caído antes de sumir
# O divisor "some" encolhendo enquanto os minis saem dele: não fica caído.
MORTE_PERMANECE_TIPO = {"divisor": 60}
# Cada tipo procura seus quadros em assets/inimigos/<pasta>/  (nome_01.png, nome_02.png...)
# Animações reconhecidas: parado, andando, pulando, socando, atirando, atacando,
# dano, morrendo. Basta existir "andando" para o tipo usar o próprio design.
# Os quadros devem olhar para a DIREITA, com os pés na última linha da imagem.
# Detalhes em docs/ESPECIFICACAO_SPRITES.txt.
PASTAS_DESIGN = {"comum": "robo_comum_limpo", "divisor": "divisor", "mini": "mini",
                 "atirador": "atirador", "chefe": "chefe"}
ANIMS_DESIGN = ("parado", "andando", "pulando", "socando", "atirando", "atacando",
                "dano", "morrendo")
# Animações que existem na pasta mas NÃO servem para a ação (ver relatório):
#   divisor/socando = cópia exata de divisor/parado (não há soco desenhado);
#   mini/morrendo   = 6 poses em pé, sem queda (o mini "morria" em pé).
# Sem elas o jogo usa o comportamento padrão (sem soco / explosão na morte).
# Quando os quadros certos chegarem, basta apagar a linha correspondente.
ANIMS_INADEQUADAS = {("divisor", "socando"), ("mini", "morrendo")}
# Quadros individuais com defeito de desenho (índice a partir de 0), ignorados:
#   comum/pulando_04: topo do capacete cortado e partes transparentes no corpo
#   (a descida do pulo passa a usar o quadro do ápice, pulando_03).
QUADROS_DEFEITUOSOS = {("comum", "pulando"): {3}}
# Enquanto um tipo não tem design próprio, ele usa os quadros do robô comum
# com esta cor multiplicada por cima (o comum é cinza-lilás, então a cor pega bem).
TINTA_PROVISORIA = {"divisor": (255, 165, 80), "mini": (150, 200, 255),
                    "atirador": (120, 235, 150)}
DESIGNS = {}   # tipo -> {"anims": {...}, "corr": {...}, "ref": px, "tinta": cor, "proprio": bool}


def _carregar_pngs(pasta, prefixo):
    """Carrega todos os PNGs 'prefixo*.png' de uma pasta (caminho completo)."""
    lista = []
    if not os.path.isdir(pasta):
        return lista
    for arq in sorted(os.listdir(pasta)):
        if arq.startswith(prefixo) and arq.lower().endswith(".png"):
            try:
                lista.append(pygame.image.load(os.path.join(pasta, arq)).convert_alpha())
            except (pygame.error, OSError):
                continue
    return lista


def _altura_corpo(img):
    """Altura útil (sem bordas transparentes) de um quadro."""
    return max(1, img.get_bounding_rect(min_alpha=40).height)


def _mediana(valores):
    v = sorted(valores)
    return v[len(v) // 2] if v else 1


def _sem_repeticao(quadros):
    """Tira quadros repetidos em sequência (inclusive o último igual ao
    primeiro): a caminhada do divisor/mini tinha A,B,A,B,A,A -> 'tropeçava'."""
    saida = []
    for q in quadros:
        if saida and _mesma_imagem(saida[-1], q):
            continue
        saida.append(q)
    while len(saida) > 2 and _mesma_imagem(saida[-1], saida[0]):
        saida.pop()
    return saida


def _mesma_imagem(a, b):
    return a.get_size() == b.get_size() and a.get_view("2").raw == b.get_view("2").raw


def _montar_design(anims):
    """Altura de referência do corpo (mediana da caminhada).
    Os PNGs de assets/inimigos já estão normalizados (mesma escala em todos os
    quadros, tronco no centro da imagem e pés na última linha — ver
    ferramentas/normalizar_sprites.py), então não há mais correção por quadro."""
    base = anims.get("andando") or anims.get("parado") or next(iter(anims.values()))
    ref = _mediana([_altura_corpo(q) for q in base])
    return ref, {nome: [1.0] * len(q) for nome, q in anims.items()}


def carregar_sprites_extras():
    """Robôs, chefe, projéteis e efeitos. Chamar DEPOIS de set_mode."""
    SPR["tiro"] = _carregar_pngs(C.TIRO, "projetil_")
    SPR["especial"] = _carregar_pngs(C.TIRO_ESPECIAL, "especial_")
    SPR["robo_idle"] = _carregar_pngs(C.SENTINELA_NEGRO, "idle_")
    SPR["robo_walk"] = _carregar_pngs(C.SENTINELA_NEGRO, "walk_")
    SPR["chama"] = _carregar_pngs(C.EFEITOS, "chama_")

    for tipo, pasta in PASTAS_DESIGN.items():
        anims = {}
        for nome in ANIMS_DESIGN:
            if (tipo, nome) in ANIMS_INADEQUADAS:
                continue
            q = _carregar_pngs(os.path.join(C.INIMIGOS, pasta), nome + "_")
            ruins = QUADROS_DEFEITUOSOS.get((tipo, nome), ())
            q = [f for i, f in enumerate(q) if i not in ruins]
            if nome in ("andando", "parado"):
                q = _sem_repeticao(q)
            if q:
                anims[nome] = q
        if "andando" in anims:
            ref, corr = _montar_design(anims)
            DESIGNS[tipo] = {"anims": anims, "corr": corr, "ref": ref,
                             "tinta": None, "proprio": True,
                             "olha_esquerda": tipo == "comum" and not ROBO_COMUM_OLHA_DIREITA}
    comum = DESIGNS.get("comum")
    for tipo, cor in TINTA_PROVISORIA.items():
        if tipo not in DESIGNS and comum:
            DESIGNS[tipo] = dict(comum, tinta=cor, proprio=False)
    if "chefe" not in DESIGNS and SPR["robo_walk"]:
        # Provisório até o design do chefe chegar: Sentinela Negro (olha p/ esquerda)
        anims = {"andando": SPR["robo_walk"], "parado": SPR["robo_idle"] or SPR["robo_walk"]}
        ref, corr = _montar_design(anims)
        DESIGNS["chefe"] = {"anims": anims, "corr": corr, "ref": ref, "tinta": None,
                            "proprio": False, "olha_esquerda": ROBO_OLHA_ESQUERDA}


def tem_anim(tipo, nome):
    d = DESIGNS.get(tipo)
    return bool(d and d["anims"].get(nome))


def n_quadros(tipo, nome):
    d = DESIGNS.get(tipo)
    return len(d["anims"].get(nome) or []) if d else 0


def quadro_design(tipo, nome, i, olhando_dir, altura_corpo, efeito=None):
    """Quadro já escalado (pixel nítido), tingido, espelhado e com efeito
    ('flash' = silhueta branca, 'furia' = avermelhado). Tudo em cache.
    olhando_dir: 1 = olhando para a direita, -1 = para a esquerda."""
    d = DESIGNS.get(tipo)
    if not d:
        return None
    lista = d["anims"].get(nome) or d["anims"].get("andando")
    if not lista:
        return None
    if nome not in d["anims"]:
        nome = "andando"
    i = max(0, min(int(i), len(lista) - 1))
    chave = (tipo, nome, i, olhando_dir, int(altura_corpo), efeito)
    img = _CACHE_DESIGN.get(chave)
    if img is None:
        base = lista[i]
        fator = altura_corpo / d["ref"]        # mesma escala para TODOS os quadros
        tamanho = (max(1, round(base.get_width() * fator)),
                   max(1, round(base.get_height() * fator)))
        img = _reduzir(base, tamanho)
        if d["tinta"]:
            img = img.copy()
            img.fill(d["tinta"] + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        olha_esq = d.get("olha_esquerda", False)
        if (olhando_dir < 0) != olha_esq:
            img = pygame.transform.flip(img, True, False)
        if efeito == "flash":
            img = img.copy()
            img.fill((115, 105, 105, 0), special_flags=pygame.BLEND_RGBA_ADD)
        elif efeito == "furia":
            img = img.copy()
            img.fill((55, 0, 0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        _CACHE_DESIGN[chave] = img
    return img


def _reduzir(img, tamanho):
    """Reduz um quadro grande (160x200) para o tamanho na tela.
    Até 2x o tamanho final a redução é feita pela média dos pixels (descarta
    menos detalhe); o último passo é nítido (vizinho mais próximo), mantendo
    os contornos escuros e o aspecto pixel art do resto do jogo."""
    w, h = img.get_size()
    tw, th = tamanho
    if tw * 2 < w and th * 2 < h:
        img = pygame.transform.smoothscale(img, (tw * 2, th * 2))
    return pygame.transform.scale(img, tamanho)


def quadro_tiro(lista, i, tamanho, angulo):
    """Sprite do projétil escalado e girado (ângulo arredondado a 6°, em cache)."""
    ang = int(round(angulo / 6.0)) * 6 % 360
    chave = (id(lista), i, tamanho, ang)
    img = _CACHE_TIRO.get(chave)
    if img is None:
        img = pygame.transform.scale(lista[i], tamanho)
        img = pygame.transform.rotate(img, ang)
        _CACHE_TIRO[chave] = img
    return img
