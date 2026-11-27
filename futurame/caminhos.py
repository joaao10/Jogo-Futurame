"""
Caminhos de pastas e arquivos do jogo.

Todo o código do pacote pega os caminhos daqui. Se mudar uma pasta
de lugar, é só ajustar este arquivo.
"""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- dados (configurações, progresso e medidas da arma)
DADOS = os.path.join(RAIZ, "dados")
ARQ_CONFIG = os.path.join(DADOS, "config.json")        # criado/atualizado pelo jogo
ARQ_SAVE = os.path.join(DADOS, "save.json")            # criado pelo jogo ao salvar progresso
ARQ_PONTOS_ARMA = os.path.join(DADOS, "pontos_arma.json")

# ---- arte e som
ASSETS = os.path.join(RAIZ, "assets")
CENARIOS = os.path.join(ASSETS, "cenarios")            # fundo.png, cenario_cidade.png
JOGADOR = os.path.join(ASSETS, "jogador")              # spritesheet_*.png
INIMIGOS = os.path.join(ASSETS, "inimigos")            # uma subpasta por tipo de inimigo
SENTINELA_NEGRO = os.path.join(INIMIGOS, "sentinela_negro")
TIRO = os.path.join(ASSETS, "projeteis", "normal")
TIRO_ESPECIAL = os.path.join(ASSETS, "projeteis", "especial")
EFEITOS = os.path.join(ASSETS, "efeitos")              # chama_*, brasas_*, fumaca_*
MENU = os.path.join(ASSETS, "menu")
SONS = os.path.join(ASSETS, "sons")
