"""
Normaliza os quadros dos inimigos (assets/inimigos/<tipo>/).

Problemas que este script corrige (medidos nos PNGs originais):
  * quadros da MESMA animação desenhados em escalas diferentes
    (ex.: atirando_02 do atirador ~21% menor -> o robô "encolhia" ao atirar);
  * tronco do personagem em posições diferentes dentro de cada imagem
    (ex.: COLOSSO: recortes de 178 a 256 px de largura -> o chefe "deslizava"
    ~45 px para os lados a cada quadro, porque o jogo ancora pelo centro);
  * fragmentos soltos de quadros vizinhos da prancha original (divisor/mini);
  * cortes retos na lateral (divisor/mini) sem contorno;
  * clarões/bombas do COLOSSO cortados secos na borda da imagem.

Como mede: para cada quadro procura a escala e o deslocamento horizontal que
mais sobrepõem a silhueta dele à de um quadro de referência (pés alinhados).
Animações em que o corpo muda de forma de propósito (morte, desmonte) usam a
medida do PRIMEIRO quadro para a sequência inteira.

Saída: todos os quadros de um tipo no MESMO tamanho de imagem, personagem
olhando para a direita, tronco no mesmo x e pés na última linha. Os originais
ficam em _originais/inimigos/<tipo>/ (nunca são apagados).

Uso:  python ferramentas/normalizar_sprites.py
Requisitos (só para rodar este script): numpy, scipy, pillow
"""
import os
import re
import shutil
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENTRADA = os.path.join(RAIZ, "_originais", "inimigos")
SAIDA = os.path.join(RAIZ, "assets", "inimigos")

# política por animação:
#   "individual" = escala e posição medidas quadro a quadro
#   "fixa"       = escala original (1.0), só a posição é medida
#   "primeiro"   = escala/posição do 1º quadro valem para a sequência inteira
#   "ignorar"    = quadro(s) não copiados para o jogo (ver DESCARTAR)
TIPOS = {
    "atirador": dict(ref="andando_03", padrao="individual",
                     anims={"morrendo": "primeiro"}),
    "robo_comum_limpo": dict(ref="andando_03", padrao="individual",
                             anims={"morrendo": "primeiro", "pulando": "fixa"}),
    "divisor": dict(ref="andando_01", padrao="fixa", anims={"morrendo": "primeiro"},
                    limpar=True, contornar_corte=True),
    "mini": dict(ref="andando_01", padrao="fixa", limpar=True, contornar_corte=True),
    "chefe": dict(ref="parado_01", padrao="fixa", anims={"morrendo": "primeiro"},
                  suavizar_borda=True),
}
# Quadros que não entram no jogo (motivo no relatório):
#   divisor/morrendo_06: "fantasma" do robô inteiro semitransparente depois de
#   ele já ter encolhido -> o corpo "voltava" no fim da divisão.
DESCARTAR = {"divisor": {"morrendo_06"}}

LIMIAR = 60          # alfa mínimo para contar como corpo


# ----------------------------------------------------------------- medidas
def mascara(a):
    return a[..., 3] >= LIMIAR


def bbox(m):
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max(), ys.max()


def escalar_mask(m, s):
    h, w = m.shape
    im = Image.fromarray((m * 255).astype(np.uint8))
    im = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.BILINEAR)
    return np.asarray(im) >= 128


def _iou(ref, mov, dxs):
    """Alinha mov sobre ref pela base e pelo centro + dx; devolve (iou, dx)."""
    H = max(ref.shape[0], mov.shape[0])
    W = ref.shape[1] + mov.shape[1] + 2 * max(abs(d) for d in dxs) + 4
    A = np.zeros((H, W), bool)
    xr = (W - ref.shape[1]) // 2
    A[H - ref.shape[0]:, xr:xr + ref.shape[1]] = ref
    cref = xr + ref.shape[1] / 2
    melhor = (-1.0, 0)
    for dx in dxs:
        x = int(round(cref - mov.shape[1] / 2 + dx))
        B = np.zeros((H, W), bool)
        B[H - mov.shape[0]:, x:x + mov.shape[1]] = mov
        uni = (A | B).sum()
        v = (A & B).sum() / uni if uni else 0
        if v > melhor[0]:
            melhor = (v, dx)
    return melhor


def registrar(ref_m, m, escalas):
    """Melhor (escala, dx em px da referência) para alinhar m em ref_m."""
    x0, y0, x1, y1 = bbox(ref_m)
    ref = ref_m[y0:y1 + 1, x0:x1 + 1]
    x0, y0, x1, y1 = bbox(m)
    mov0 = m[y0:y1 + 1, x0:x1 + 1]
    faixa = int(ref.shape[1] * 0.45)
    grosso = list(range(-faixa, faixa + 1, 2))
    melhor = (-1, 1.0, 0)
    for s in escalas:
        v, dx = _iou(ref, escalar_mask(mov0, s), grosso)
        if v > melhor[0]:
            melhor = (v, s, dx)
    v, s, dx = melhor
    finos = [s] if len(escalas) == 1 else np.linspace(s - 0.02, s + 0.02, 9)
    for s2 in finos:
        v2, dx2 = _iou(ref, escalar_mask(mov0, s2), range(dx - 3, dx + 4))
        if v2 >= v:
            v, s, dx = v2, s2, dx2
    return float(s), int(dx), float(v)


# ----------------------------------------------------------------- limpeza
def limpar_fragmentos(a):
    """Remove pedaços soltos pequenos e afastados do corpo (sobras da prancha)."""
    vis = a[..., 3] > 8
    rot, n = ndimage.label(vis, structure=np.ones((3, 3)))
    if n <= 1:
        return a
    areas = ndimage.sum(vis, rot, range(1, n + 1))
    principal = int(np.argmax(areas)) + 1
    perto = ndimage.binary_dilation(rot == principal, iterations=4)
    a = a.copy()
    for k in range(1, n + 1):
        if k == principal:
            continue
        comp = rot == k
        if areas[k - 1] < 0.03 * areas[principal - 1] and not (comp & perto).any():
            a[comp] = 0
    return a


def contornar_corte(a, cor=(16, 8, 20)):
    """Cortes retos verticais (vários pixels opacos terminando na MESMA coluna)
    ganham um contorno escuro de 1 px, como o resto da silhueta."""
    a = a.copy()
    op = a[..., 3] >= 200
    h, w = op.shape
    for lado in ("dir", "esq"):
        fim = np.full(h, -1)
        for y in range(h):
            xs = np.where(op[y])[0]
            if len(xs):
                fim[y] = xs.max() if lado == "dir" else xs.min()
        # sequências de >= 8 linhas com a borda na mesma coluna
        y = 0
        while y < h:
            if fim[y] < 0:
                y += 1
                continue
            y2 = y
            while y2 + 1 < h and fim[y2 + 1] == fim[y]:
                y2 += 1
            if y2 - y + 1 >= 8:
                x = fim[y]
                for yy in range(y, y2 + 1):
                    a[yy, x, :3] = cor
                    a[yy, x, 3] = 255
            y = y2 + 1
    return a


def suavizar_borda(a):
    """Brilhos cortados na borda da imagem (clarão do canhão, bombas):
    o alfa cai em 8 px até a borda, em vez de terminar seco."""
    a = a.copy().astype(np.float32)
    h, w = a.shape[:2]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    brilho = (r > 170) & (b > 90) & (g < 190)          # rosa/magenta/vermelho claro
    for x in range(8):
        f = (x + 1) / 9.0
        for col in (x, w - 1 - x):
            sel = brilho[:, col]
            a[sel, col, 3] *= f
    for y in range(8):
        f = (y + 1) / 9.0
        sel = brilho[y, :]
        a[y, sel, 3] *= f
    return np.clip(a, 0, 255).astype(np.uint8)


# ----------------------------------------------------------------- principal
def carregar_tipo(pasta):
    quadros = {}
    for f in sorted(os.listdir(pasta)):
        m = re.match(r"([a-z]+)_(\d+)\.png$", f)
        if m:
            a = np.asarray(Image.open(os.path.join(pasta, f)).convert("RGBA"))
            quadros.setdefault(m.group(1), []).append((f[:-4], a))
    return quadros


def processar(tipo, cfg):
    entrada = os.path.join(ENTRADA, tipo)
    quadros = carregar_tipo(entrada)
    ref_nome = cfg["ref"]
    ref = next(a for anim in quadros.values() for n, a in anim if n == ref_nome)
    if cfg.get("limpar"):
        ref = limpar_fragmentos(ref)
    ref_m = mascara(ref)
    escalas_ind = list(np.linspace(0.80, 1.30, 26))
    descartar = DESCARTAR.get(tipo, set())

    medidas = {}          # nome -> (imagem tratada, escala, dx)
    relatorio = []
    for anim, lista in quadros.items():
        pol = cfg.get("anims", {}).get(anim, cfg["padrao"])
        primeiro = None
        for nome, a in lista:
            if nome in descartar:
                relatorio.append(f"  {nome}: descartado")
                continue
            if cfg.get("limpar"):
                a = limpar_fragmentos(a)
            if cfg.get("contornar_corte"):
                a = contornar_corte(a)
            if cfg.get("suavizar_borda"):
                a = suavizar_borda(a)
            m = mascara(a)
            if pol == "primeiro" and primeiro is not None:
                s, dx, v = primeiro[0], primeiro[1], -1
            else:
                escalas = [1.0] if pol in ("fixa",) else escalas_ind
                if pol == "primeiro" and cfg["padrao"] == "fixa":
                    escalas = [1.0]
                s, dx, v = registrar(ref_m, m, escalas)
                if primeiro is None:
                    primeiro = (s, dx)
            medidas[nome] = (a, s, dx)
            relatorio.append(f"  {nome:14s} escala x{s:.3f}  deslocamento {dx:+d}px"
                             + (f"  (sobreposição {v:.2f})" if v >= 0 else "  (do 1º quadro)"))

    # monta tudo num canvas comum: tronco em cx, pés na última linha
    pecas = []
    for nome, (a, s, dx) in medidas.items():
        m = mascara(a)
        vis = a[..., 3] > 0
        bx0, by0, bx1, by1 = bbox(m)
        vx0, vy0, vx1, vy1 = bbox(vis)
        recorte = Image.fromarray(a[vy0:vy1 + 1, vx0:vx1 + 1])
        w = max(1, round(recorte.width * s))
        h = max(1, round(recorte.height * s))
        if abs(s - 1.0) > 1e-3:
            recorte = recorte.resize((w, h), Image.LANCZOS)
        # posição do centro do corpo (bbox opaco) em relação ao recorte visível
        cb = ((bx0 + bx1 + 1) / 2.0 - vx0) * s
        base_vis = (by1 - vy0 + 1) * s            # pés (corpo opaco) dentro do recorte
        # x do recorte em coordenadas "tronco em 0"
        x_rel = -cb + dx
        pecas.append((nome, recorte, x_rel, base_vis))
    esq = min(x for _, _, x, _ in pecas)
    dir_ = max(x + r.width for _, r, x, _ in pecas)
    meia = int(np.ceil(max(-esq, dir_))) + 2
    larg = 2 * meia
    alt = int(np.ceil(max(b for *_, b in pecas))) + 2
    alt = max(alt, max(int(np.ceil(b + 0)) for *_, b in pecas))
    saida = os.path.join(SAIDA, tipo)
    os.makedirs(saida, exist_ok=True)
    for f in os.listdir(saida):
        if f.lower().endswith(".png"):
            os.remove(os.path.join(saida, f))
    for nome, rec, x_rel, base in pecas:
        tela = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
        x = int(round(meia + x_rel))
        y = int(round(alt - base))
        tela.alpha_composite(rec, (x, y)) if y >= 0 else tela.alpha_composite(
            rec.crop((0, -y, rec.width, rec.height)), (x, 0))
        tela.save(os.path.join(saida, nome + ".png"))
    print(f"{tipo}: {len(pecas)} quadros -> {larg}x{alt}")
    for linha in relatorio:
        print(linha)


def main():
    if not os.path.isdir(ENTRADA):
        # primeira execução: guarda os originais antes de qualquer mudança
        os.makedirs(ENTRADA)
        for tipo in TIPOS:
            shutil.copytree(os.path.join(SAIDA, tipo), os.path.join(ENTRADA, tipo))
        print("Originais copiados para", ENTRADA)
    for tipo, cfg in TIPOS.items():
        processar(tipo, cfg)


if __name__ == "__main__":
    main()
    sys.exit(0)
