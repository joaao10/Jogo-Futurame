"""
Fonte pixel do FUTURAME (desenho original, feito para o jogo).

Estilo: letras maiúsculas grossas (traços de 2 pixels), preenchidas em faixas
de cor — mais claro em cima, mais escuro embaixo — com contorno escuro e um
"degrau" 3D por baixo. Cada letra é uma grade de 7 linhas (altura da
maiúscula); acentos ficam numa área de 3 linhas acima e a cedilha/vírgula
numa área de 2 linhas abaixo. O texto é montado em 1 pixel por "pixel da
fonte" e depois ampliado por um número INTEIRO (nítido em qualquer tela).

Uso:
    img = renderizar("FASE CONCLUÍDA", unidade=3, cor=(255, 194, 96))
Minúsculas são desenhadas como maiúsculas (padrão de fontes de fliperama).
"""
import pygame

ALTURA = 7            # altura da letra maiúscula
ACIMA = 3             # área dos acentos
ABAIXO = 2            # área da cedilha / vírgula
ESPACO_LETRAS = 1     # pixels entre letras

# ----------------------------------------------------------------- glifos
# '#' = pixel cheio. Linhas além da 7ª descem abaixo da base (vírgula etc.).
G = {
    "A": [".####.", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "B": ["#####.", "##..##", "##..##", "#####.", "##..##", "##..##", "#####."],
    "C": [".####.", "##..##", "##....", "##....", "##....", "##..##", ".####."],
    "D": ["#####.", "##..##", "##..##", "##..##", "##..##", "##..##", "#####."],
    "E": ["######", "##....", "##....", "#####.", "##....", "##....", "######"],
    "F": ["######", "##....", "##....", "#####.", "##....", "##....", "##...."],
    "G": [".####.", "##..##", "##....", "##.###", "##..##", "##..##", ".#####"],
    "H": ["##..##", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "I": ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "######"],
    "J": ["..####", "....##", "....##", "....##", "##..##", "##..##", ".####."],
    "K": ["##..##", "##.##.", "####..", "###...", "####..", "##.##.", "##..##"],
    "L": ["##....", "##....", "##....", "##....", "##....", "##....", "######"],
    "M": ["##...##", "###.###", "#######", "##.#.##", "##...##", "##...##", "##...##"],
    "N": ["##..##", "###.##", "######", "##.###", "##..##", "##..##", "##..##"],
    "O": [".####.", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    "P": ["#####.", "##..##", "##..##", "#####.", "##....", "##....", "##...."],
    "Q": [".####.", "##..##", "##..##", "##..##", "##.###", "##..##", ".###.#"],
    "R": ["#####.", "##..##", "##..##", "#####.", "####..", "##.##.", "##..##"],
    "S": [".#####", "##....", "##....", ".####.", "....##", "....##", "#####."],
    "T": ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."],
    "U": ["##..##", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    "V": ["##..##", "##..##", "##..##", "##..##", "##..##", ".####.", "..##.."],
    "W": ["##...##", "##...##", "##...##", "##.#.##", "#######", "###.###", "##...##"],
    "X": ["##..##", "##..##", ".####.", "..##..", ".####.", "##..##", "##..##"],
    "Y": ["##..##", "##..##", "##..##", ".####.", "..##..", "..##..", "..##.."],
    "Z": ["######", "....##", "...##.", "..##..", ".##...", "##....", "######"],
    "0": [".####.", "##..##", "##.###", "######", "###.##", "##..##", ".####."],
    "1": ["..##..", ".###..", "..##..", "..##..", "..##..", "..##..", ".####."],
    "2": [".####.", "##..##", "....##", "..###.", ".##...", "##....", "######"],
    "3": ["#####.", "....##", "....##", ".####.", "....##", "....##", "#####."],
    "4": ["...###", "..####", ".##.##", "##..##", "######", "....##", "....##"],
    "5": ["######", "##....", "#####.", "....##", "....##", "##..##", ".####."],
    "6": [".####.", "##....", "##....", "#####.", "##..##", "##..##", ".####."],
    "7": ["######", "....##", "...##.", "..##..", "..##..", "..##..", "..##.."],
    "8": [".####.", "##..##", "##..##", ".####.", "##..##", "##..##", ".####."],
    "9": [".####.", "##..##", "##..##", ".#####", "....##", "....##", ".####."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
    ".": ["..", "..", "..", "..", "..", "##", "##"],
    ",": ["..", "..", "..", "..", "..", "##", "##", ".#"],
    ":": ["..", "##", "##", "..", "##", "##", ".."],
    ";": ["..", "##", "##", "..", "##", "##", ".#"],
    "!": ["##", "##", "##", "##", "##", "..", "##"],
    "?": [".####.", "##..##", "....##", "..###.", "..##..", "......", "..##.."],
    "-": ["....", "....", "....", "####", "....", "....", "...."],
    "_": ["......", "......", "......", "......", "......", "......", "######"],
    "+": ["......", "..##..", "..##..", "######", "..##..", "..##..", "......"],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "*": ["......", "#.##.#", ".####.", "######", ".####.", "#.##.#", "......"],
    "/": ["....##", "....##", "...##.", "..##..", ".##...", "##....", "##...."],
    "%": ["##...#", "##..##", "...##.", "..##..", ".##...", "##..##", "#...##"],
    "(": [".##", "##.", "##.", "##.", "##.", "##.", ".##"],
    ")": ["##.", ".##", ".##", ".##", ".##", ".##", "##."],
    "[": ["###", "##.", "##.", "##.", "##.", "##.", "###"],
    "]": ["###", ".##", ".##", ".##", ".##", ".##", "###"],
    "{": ["..##", ".##.", ".##.", "##..", ".##.", ".##.", "..##"],
    "}": ["##..", ".##.", ".##.", "..##", ".##.", ".##.", "##.."],
    "'": ["##", "##", ".#", "..", "..", "..", ".."],
    '"': ["##.##", "##.##", ".#..#", ".....", ".....", ".....", "....."],
    ">": ["##...", ".##..", "..##.", "...##", "..##.", ".##..", "##..."],
    "<": ["...##", "..##.", ".##..", "##...", ".##..", "..##.", "...##"],
    "#": [".##.##", "######", ".##.##", ".##.##", "######", ".##.##", "......"],
    "&": [".###..", "##.##.", ".###..", "###.##", "##.##.", "##..##", ".###.#"],
    "°": [".##.", "#..#", ".##.", "....", "....", "....", "...."],
    "·": ["..", "..", "..", "##", "##", "..", ".."],
    "‹": ["....", "..##", ".##.", "##..", ".##.", "..##", "...."],
    "›": ["....", "##..", ".##.", "..##", ".##.", "##..", "...."],
    "«": [".......", "..##.##", ".##.##.", "##.##..", ".##.##.", "..##.##", "......."],
    "»": [".......", "##.##..", ".##.##.", "..##.##", ".##.##.", "##.##..", "......."],
    "←": [".......", "..#....", ".##....", "#######", ".##....", "..#....", "......."],
    "→": [".......", "....#..", "....##.", "#######", "....##.", "....#..", "......."],
    "↑": ["..##..", ".####.", "######", "..##..", "..##..", "..##..", "..##.."],
    "↓": ["..##..", "..##..", "..##..", "..##..", "######", ".####.", "..##.."],
    "∞": [".........", ".##...##.", "####.####", "##.###.##", "####.####", ".##...##.", "........."],
    "×": ["......", "##..##", ".####.", "..##..", ".####.", "##..##", "......"],
}

# acentos (2 linhas, centralizados sobre a letra, 1 linha de folga)
ACENTOS = {
    "agudo": ["..##", ".##."],
    "grave": [".##.", "..##"],
    "circ": [".##.", "#..#"],
    "til": [".#.#", "#.#."],
    "trema": ["#..#", "#..#"],
}
COMPOSTOS = {
    "Á": ("A", "agudo"), "À": ("A", "grave"), "Â": ("A", "circ"), "Ã": ("A", "til"),
    "É": ("E", "agudo"), "È": ("E", "grave"), "Ê": ("E", "circ"),
    "Í": ("I", "agudo"), "Ì": ("I", "grave"), "Î": ("I", "circ"),
    "Ó": ("O", "agudo"), "Ò": ("O", "grave"), "Ô": ("O", "circ"), "Õ": ("O", "til"),
    "Ú": ("U", "agudo"), "Ù": ("U", "grave"), "Û": ("U", "circ"), "Ü": ("U", "trema"),
    "Ñ": ("N", "til"),
}

# Paleta "ouro" (títulos), no espírito de letreiro de fliperama:
# faixas do claro (topo) ao escuro (base) + contorno marrom-escuro.
OURO = ((255, 232, 120), (255, 204, 72), (246, 164, 44), (222, 118, 30))
CONTORNO_OURO = (52, 22, 14)


# ----------------------------------------------------------------- glifos -> máscaras
_MASCARAS = {}


def _glifo(c):
    """(linhas_acima, linhas_corpo) de um caractere já em maiúscula."""
    if c in COMPOSTOS:
        base, ac = COMPOSTOS[c]
        return ACENTOS[ac], G[base]
    if c == "Ç":
        return None, G["C"] + ["..##..", ".##..."]
    if c in G:
        return None, G[c]
    return None, G["?"]


def _mascara_char(c):
    """Superfície 1 px = 1 pixel da fonte (branco opaco onde há traço)."""
    m = _MASCARAS.get(c)
    if m is not None:
        return m
    acima, corpo = _glifo(c)
    larg = max(len(linha) for linha in corpo)
    s = pygame.Surface((larg, ACIMA + ALTURA + ABAIXO), pygame.SRCALPHA)
    for y, linha in enumerate(corpo):
        for x, ch in enumerate(linha):
            if ch == "#":
                s.fill((255, 255, 255, 255), (x, ACIMA + y, 1, 1))
    if acima:
        ax = (larg - len(acima[0])) // 2
        for y, linha in enumerate(acima):
            for x, ch in enumerate(linha):
                if ch == "#":
                    s.fill((255, 255, 255, 255), (ax + x, y, 1, 1))
    _MASCARAS[c] = s
    return s


def normalizar(texto):
    return texto.upper().replace("ß", "SS")


def largura(texto, espaco_extra=0):
    """Largura do texto em pixels da fonte (sem contorno)."""
    texto = normalizar(texto)
    if not texto:
        return 0
    soma = sum(_mascara_char(c).get_width() for c in texto)
    return soma + (ESPACO_LETRAS + espaco_extra) * (len(texto) - 1)


# ----------------------------------------------------------------- cores
def _misturar(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def paleta_de(cor):
    """4 faixas (topo->base) e contorno a partir de uma cor base."""
    cor = tuple(cor[:3])
    if cor == OURO[1] or cor == (255, 194, 96):
        return OURO, CONTORNO_OURO
    faixas = (_misturar(cor, (255, 255, 255), 0.40), _misturar(cor, (255, 255, 255), 0.12),
              cor, _misturar(cor, (40, 20, 30), 0.30))
    contorno = _misturar(cor, (18, 8, 14), 0.86)
    return faixas, contorno


# ----------------------------------------------------------------- render
_CACHE = {}


def renderizar(texto, unidade=2, cor=(255, 255, 255), espaco_extra=0, sombra=True):
    """Superfície (SRCALPHA) do texto. 'unidade' = pixels da tela por pixel
    da fonte (inteiro). 'espaco_extra' em pixels da fonte."""
    unidade = max(1, int(unidade))
    chave = (texto, unidade, tuple(cor[:3]), espaco_extra, sombra)
    img = _CACHE.get(chave)
    if img is not None:
        return img
    if len(_CACHE) > 900:
        _CACHE.clear()
    t = normalizar(texto)
    w = max(1, largura(t, espaco_extra))
    h = ACIMA + ALTURA + ABAIXO
    # máscara do texto, 1 px por pixel da fonte, com margem para o contorno
    M = 1                                    # margem esquerda/topo
    mask = pygame.Surface((w + 2 * M, h + 2 * M + 2), pygame.SRCALPHA)
    x = M
    for c in t:
        m = _mascara_char(c)
        mask.blit(m, (x, M))
        x += m.get_width() + ESPACO_LETRAS + espaco_extra
    faixas, contorno = paleta_de(cor)
    W, H = mask.get_size()
    # contorno (8 vizinhos) + degrau 3D (2 px para baixo)
    escuro = mask.copy()
    escuro.fill(contorno + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    saida = pygame.Surface((W, H), pygame.SRCALPHA)
    vizinhos = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
    if sombra:
        vizinhos += [(-1, 2), (0, 2), (1, 2)]
    for dx, dy in vizinhos:
        saida.blit(escuro, (dx, dy))
    # preenchimento em faixas (por linha da letra)
    grad = pygame.Surface((W, H), pygame.SRCALPHA)
    limites = (2, 4, 6, ALTURA)              # linhas 0-1, 2-3, 4-5, 6
    for y in range(H):
        linha = y - M - ACIMA
        if linha < 0:
            idx = 0
        else:
            idx = next(i for i, lim in enumerate(limites) if linha < lim or i == 3)
        grad.fill(faixas[idx] + (255,), (0, y, W, 1))
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    saida.blit(grad, (0, 0))
    if unidade > 1:
        saida = pygame.transform.scale(saida, (W * unidade, H * unidade))
    _CACHE[chave] = saida
    return saida
