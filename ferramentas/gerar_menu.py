"""
Gera as camadas interativas do menu principal a partir da arte original
(assets/menu/menu_design.png). NENHUM elemento é redesenhado do zero: tudo sai dos
próprios pixels da arte.

  menu_base.png ........ arte com os 4 botões no estado normal (o JOGAR, que na
                         arte já vem "selecionado", ganha a moldura neutra do
                         botão CRÉDITOS e o próprio texto/ícone recolorido)
  sel_<botao>.png ...... faixa do botão SELECIONADO (o JOGAR usa a faixa original
                         da arte; os outros recebem a paleta vermelha do JOGAR)
  press_<botao>.png .... faixa do botão PRESSIONADO
  placa_*.png, seta_*.png  moldura dos botões e setas para as outras telas
  fundo_*.png .......... fundos das telas de configurações / créditos
  layout.json .......... retângulos (coordenadas da arte) usados nos cliques

Uso:  python ferramentas/gerar_menu.py
Requisitos: numpy, scipy e pillow  ->  pip install numpy scipy pillow
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "menu")
ORIGINAL = os.path.join(PASTA, "menu_design.png")

# ---- geometria medida na arte (1672 x 941) -----------------------------------
PASSO = 91                       # distância vertical entre os botões
BOTOES = ["jogar", "configuracoes", "creditos", "sair"]
TOPO = {"jogar": 436, "configuracoes": 528, "creditos": 618, "sair": 710}
ALTURA_BOTAO = 82
X0, X1 = 613, 1053               # contorno externo dos botões
CHANFRO = 22                     # cantos cortados (octógono)
# faixa trocada em volta de cada botão (inclui as setas e o brilho do JOGAR)
FX0, FX1 = 545, 1122
MARGEM_CIMA, MARGEM_BAIXO = 8, 10
# miolo do botão (onde ficam ícone e texto, dentro do bisel)
MX0, MX1 = 652, 1016
MIOLO_CIMA, MIOLO_BAIXO = 9, 70
AMOSTRA_LISA = (962, 1012)      # colunas sem ícone/texto no CRÉDITOS (textura do corpo)


def faixa(nome):
    t = TOPO[nome]
    return FX0, t - MARGEM_CIMA, FX1, t + ALTURA_BOTAO + MARGEM_BAIXO


def mascara_botao(h, w, ox, oy, topo):
    """Octógono do botão dentro de uma faixa (h x w) que começa em (ox, oy)."""
    yy, xx = np.mgrid[0:h, 0:w]
    x = xx + ox
    y = yy + oy
    dentro = (x >= X0) & (x <= X1) & (y >= topo) & (y <= topo + ALTURA_BOTAO)
    dx = np.minimum(x - X0, X1 - x)
    dy = np.minimum(y - topo, topo + ALTURA_BOTAO - y)
    return dentro & (dx + dy >= CHANFRO)


def lum(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def tabela_cores(pixels, n=256):
    """Cor mediana por percentil de luminância (paleta extraída da arte)."""
    ordem = np.argsort(lum(pixels))
    p = pixels[ordem]
    blocos = np.array_split(p, n)
    return np.array([np.median(b, axis=0) for b in blocos])


def transferir(pixels_origem, tabela):
    """Recolore mantendo a ordem de luminância (casamento de histograma)."""
    l = lum(pixels_origem)
    rank = np.argsort(np.argsort(l))
    idx = (rank * (len(tabela) - 1) / max(1, len(l) - 1)).astype(int)
    return tabela[idx]


def main():
    arte = np.asarray(Image.open(ORIGINAL).convert("RGB")).astype(np.float32)
    H, W, _ = arte.shape
    assert (W, H) == (1672, 941), f"arte com tamanho inesperado: {W}x{H}"
    base = arte.copy()

    # ---------- 1) JOGAR neutro
    # O fundo da linha do JOGAR é o ORIGINAL. Só mudam: (a) o botão em si, que
    # recebe a moldura do botão CRÉDITOS, e (b) o brilho vermelho + as setas em
    # volta dele, que são reconstruídos a partir do céu ao redor (difusão).
    jx0, jy0, jx1, jy1 = faixa("jogar")
    cx0, cy0, cx1, cy1 = faixa("creditos")
    hj, wj = jy1 - jy0, jx1 - jx0
    botao = arte[cy0:cy1, cx0:cx1].copy()      # mesma geometria relativa

    botao_com_texto = botao.copy()
    rng_m = np.random.default_rng(11)

    def limpar_miolo(arr):
        """Apaga ícone e texto sorteando pixels da faixa lisa do próprio botão
        (mesma linha, coluna aleatória): mantém o grão, sem padrão repetido."""
        y0 = TOPO["creditos"] + MIOLO_CIMA - cy0
        y1 = TOPO["creditos"] + MIOLO_BAIXO - cy0
        a0, a1 = AMOSTRA_LISA[0] - cx0, AMOSTRA_LISA[1] - cx0
        xs = np.arange(MX0 - cx0, a0)
        for y in range(y0, y1):
            cols = rng_m.integers(a0, a1, len(xs))
            arr[y, xs] = arr[y, cols]
        return arr

    botao = limpar_miolo(botao)

    botao_vazio = botao.copy()                 # moldura sem ícone/texto (placas)

    # conteúdo do JOGAR original (triângulo + texto creme) recolorido
    orig_j = arte[jy0:jy1, jx0:jx1]
    g, r = orig_j[..., 1], orig_j[..., 0]
    alfa = np.clip((g - 95) / 110.0, 0, 1) * (r > 170)
    miolo = np.zeros_like(alfa, dtype=bool)
    miolo[TOPO["jogar"] + MIOLO_CIMA - jy0:TOPO["jogar"] + MIOLO_BAIXO - jy0,
          MX0 - jx0:MX1 - jx0] = True
    alfa *= miolo
    txt = arte[TOPO["creditos"] + 20:TOPO["creditos"] + 62, 780:960].reshape(-1, 3)
    cor_txt = np.median(txt[lum(txt) > 150], axis=0)
    contorno = ndimage.maximum_filter(alfa, size=3) * 0.85
    botao = botao * (1 - contorno[..., None]) + np.array([12, 6, 10]) * contorno[..., None]
    brilho = (lum(orig_j) / 255.0)[..., None]
    cor = np.clip(cor_txt * (0.75 + 0.3 * brilho), 0, 255)
    botao = botao * (1 - alfa[..., None]) + cor * alfa[..., None]

    mask_j = mascara_botao(hj, wj, jx0, jy0, TOPO["jogar"])
    mask_j1 = ndimage.binary_dilation(mask_j, iterations=1)
    nova = orig_j.copy()
    nova[mask_j1] = botao[mask_j1]

    # região a reconstruir: anel de brilho em volta + setas
    anel = ndimage.binary_dilation(mask_j, iterations=13) & ~mask_j1
    setas = np.zeros_like(anel)
    for sx0, sx1 in ((552, 606), (1060, 1114)):
        setas[436 - jy0:520 - jy0, sx0 - jx0:sx1 - jx0] = True
    buraco = (anel | setas)
    buraco[TOPO["configuracoes"] - 1 - jy0:] = False       # não toca no botão de baixo
    conhecido = ~buraco
    preench = nova.copy()
    media = nova[conhecido].mean(axis=0)
    preench[buraco] = media
    for _ in range(400):
        for c in range(3):
            preench[..., c] = ndimage.uniform_filter(preench[..., c], size=5)
        preench[conhecido] = nova[conhecido]
    # devolve o "grão" do céu (ruído leve tirado do próprio fundo)
    rng = np.random.default_rng(3)
    amostra = arte[300:420, 560:640].reshape(-1, 3)
    grao = amostra - ndimage.uniform_filter(arte[300:420, 560:640], size=(7, 7, 1)).reshape(-1, 3)
    idx = rng.integers(0, len(grao), buraco.sum())
    preench[buraco] += grao[idx] * 0.6
    nova[buraco] = preench[buraco]
    base[jy0:jy1, jx0:jx1] = nova

    salvar = lambda arr, nome: Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(
        os.path.join(PASTA, nome))
    salvar(base, "menu_base.png")

    # ---------- 2) estados selecionado / pressionado
    tabela_vermelha = tabela_cores(arte[jy0:jy1, jx0:jx1][mask_j])
    # brilho vermelho em volta do botão: diferença entre a faixa original do
    # JOGAR (com brilho) e a mesma faixa sem brilho (a base), fora do octógono
    halo = np.clip(arte[jy0:jy1, jx0:jx1] - base[jy0:jy1, jx0:jx1], 0, 255)
    halo[~buraco] = 0
    halo *= 1.3                                  # setas um pouco mais nítidas

    layout = {"arte": [W, H], "botoes": {}}
    for nome in BOTOES:
        x0, y0, x1, y1 = faixa(nome)
        if nome == "jogar":
            sel = arte[y0:y1, x0:x1].copy()              # o design original
        else:
            sel = base[y0:y1, x0:x1].copy()
            m = mascara_botao(y1 - y0, x1 - x0, x0, y0, TOPO[nome])
            sel[m] = transferir(sel[m], tabela_vermelha)
            sel = np.clip(sel + halo[:y1 - y0], 0, 255)  # setas + brilho do JOGAR
        salvar(sel, f"sel_{nome}.png")
        # versão SEM as setas (o menu animado desenha as setas balançando)
        sem = sel.copy()
        sem[setas] = (base[y0:y1, x0:x1][setas] if nome != "jogar"
                      else base[jy0:jy1, jx0:jx1][setas])
        salvar(sem, f"sel_{nome}_sem_setas.png")

        # pressionado: miolo afunda (escurece) e o brilho diminui
        for origem, sufixo in ((sel, ""), (sem, "_sem_setas")):
            press = origem.copy()
            m = mascara_botao(y1 - y0, x1 - x0, x0, y0, TOPO[nome])
            press[m] *= 0.72
            fora = ~m
            press[fora] = base[y0:y1, x0:x1][fora] + (origem[fora] - base[y0:y1, x0:x1][fora]) * 0.55
            salvar(press, f"press_{nome}{sufixo}.png")

        layout["botoes"][nome] = {
            "faixa": [x0, y0, x1 - x0, y1 - y0],
            "clique": [X0, TOPO[nome], X1 - X0, ALTURA_BOTAO],
        }
    # ---------- 3) placas (moldura da arte sem texto) para as outras telas
    # canvas = botão + margem do brilho; normal e selecionada com alfa
    mg = MARGEM_CIMA
    py0, py1 = TOPO["creditos"] - cy0 - mg, TOPO["creditos"] + ALTURA_BOTAO + 1 - cy0 + mg
    px0, px1 = X0 - cx0 - mg, X1 + 1 - cx0 + mg
    m = mascara_botao(cy1 - cy0, cx1 - cx0, cx0, cy0, TOPO["creditos"])
    m = ndimage.binary_dilation(m, iterations=1)
    vazio = botao_vazio.copy()
    rgba = np.zeros(vazio.shape[:2] + (4,), np.float32)
    rgba[..., :3] = vazio
    rgba[..., 3] = m * 255
    salvar_rgba = lambda arr, nome: Image.fromarray(
        np.clip(arr, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(PASTA, nome))
    salvar_rgba(rgba[py0:py1, px0:px1], "placa_normal.png")
    sel = botao_com_texto.copy()
    sel[m] = transferir(sel[m], tabela_vermelha)
    sel = limpar_miolo(sel)
    my0, my1 = TOPO["creditos"] + MIOLO_CIMA - cy0, TOPO["creditos"] + MIOLO_BAIXO - cy0
    sel[my0:my1, MX0 - cx0:AMOSTRA_LISA[1] - cx0] *= 0.72   # texto legível por cima
    # brilho do anel (sem as setas) vira cor + alfa fora da moldura
    anel_halo = halo.copy()
    anel_halo[setas] = 0
    # alinha o anel do JOGAR (topo 436) com o botão da placa
    dj = TOPO["jogar"] - jy0 - (TOPO["creditos"] - cy0)
    anel_halo = np.roll(anel_halo, -dj, axis=0)
    forca = anel_halo.max(axis=2)
    rgba = np.zeros_like(rgba)
    rgba[..., :3] = np.where(m[..., None], sel,
                             anel_halo / np.maximum(forca, 1)[..., None] * 255)
    rgba[..., 3] = np.where(m, 255, np.clip(forca * 1.4, 0, 255))
    salvar_rgba(rgba[py0:py1, px0:px1], "placa_sel.png")
    # setas (camada aditiva, preto = transparente)
    for nome_s, (sx0, sx1) in (("seta_esq", (552, 606)), ("seta_dir", (1060, 1114))):
        salvar(halo[436 - jy0:520 - jy0, sx0 - jx0:sx1 - jx0], nome_s + ".png")
    # brilho do anel em volta do botão (camada aditiva, sem setas): o menu
    # animado soma esta camada com intensidade variando ("respiração")
    anel_so = halo.copy()
    anel_so[setas] = 0
    salvar(anel_so, "brilho_anel.png")
    layout["setas"] = {"esq": [552, 0, 54, 84], "dir": [1060, 0, 54, 84],
                       "topo_rel": 436 - TOPO["jogar"]}

    # máscara das LETRAS do logotipo (metal claro, pouca saturação): o menu
    # passa um reflexo de luz só por cima delas
    lx0, ly0, lx1, ly1 = 360, 120, 1360, 345
    reg = arte[ly0:ly1, lx0:lx1]
    sat = reg.max(axis=2) - reg.min(axis=2)
    letras = (sat < 48) & (lum(reg) > 75)
    letras = ndimage.binary_opening(letras, iterations=1)
    letras = ndimage.binary_closing(letras, iterations=5)
    letras = ndimage.binary_fill_holes(letras)
    Image.fromarray((letras * 255).astype(np.uint8), "L").save(os.path.join(PASTA, "logo_mascara.png"))
    layout["logo"] = [lx0, ly0, lx1 - lx0, ly1 - ly0]
    layout["estrela"] = [833, 118]
    layout["sol"] = [1375, 455, 85]
    layout["fogos"] = [[145, 315, 3], [1367, 738, 3], [242, 827, 2], [432, 800, 2], [1152, 859, 1],
                       [470, 824, 1], [918, 861, 1], [1436, 440, 2], [326, 609, 1], [446, 518, 1],
                       [1124, 861, 1], [328, 506, 1], [1540, 712, 1], [1300, 748, 2]]
    layout["fumaca"] = [[200, 230, 1], [330, 120, 1], [1530, 300, 1], [1620, 140, 1], [1470, 60, 1]]

    # fundos das outras telas: arte desfocada (sem os botões competindo com
    # o conteúdo) e versão com o logotipo nítido no topo (créditos/diálogo)
    desf = ndimage.gaussian_filter(base, sigma=(9, 9, 0))
    salvar(desf, "fundo_desfocado.png")
    t = np.clip((np.arange(H)[:, None, None] - 360) / 65.0, 0, 1)
    salvar(base * (1 - t) + desf * 0.30 * t, "fundo_logo.png")
    layout["placa"] = {"margem": mg, "chanfro": CHANFRO + 12}

    with open(os.path.join(PASTA, "layout.json"), "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2)
    print("Camadas do menu geradas em", os.path.normpath(PASTA))


if __name__ == "__main__":
    main()
    sys.exit(0)
