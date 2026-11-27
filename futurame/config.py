"""Constantes do jogo: tamanhos, balanceamento do jogador e do chefe, cores e textos."""

LARGURA, ALTURA, FPS = 960, 540, 60
GRAVIDADE = 0.6
# Linha da calçada no fundo.png, medida na imagem: a borda clara da calçada fica
# em y=651 de 819 px; escalado para a altura de 540 px isso dá y ~ 429-432.
# Os pés do personagem ficam nessa linha. AJUSTE FINO se precisar:
#   - pés dentro da terra  -> diminua (431, 430...)
#   - personagem flutuando -> aumente (433, 434...)
CHAO_Y = 432
# Divisão do fundo: acima = cidade (parallax lento), abaixo = calçada e terra
# (rolam junto com a câmera, 1:1, para os pés não "escorregarem" no chão).
FUNDO_DIVISAO_Y = 429
# O layout original das plataformas foi feito para o chão em y=480.
# DESLOC sobe plataformas e corações junto com o chão para manter os mesmos pulos.
DESLOC = 480 - CHAO_Y
JANELA_LARGURA, JANELA_ALTURA = 1280, 720
# Os sprites do Sentinela Negro (assets/inimigos/sentinela_negro) olham para a ESQUERDA.
# Se na tela ele aparecer andando "de costas", troque para False.
ROBO_OLHA_ESQUERDA = True
# Os quadros do robô comum (assets/inimigos/robo_comum_limpo) olham para a DIREITA.
# Se ele aparecer andando "de costas", troque para False.
ROBO_COMUM_OLHA_DIREITA = True
CURA_CORACAO = 1
VIDA_JOGADOR = 6
# Hitbox do jogador (o sprite é desenhado SEMPRE ancorado nos pés = rect.bottom)
LARGURA_JOGADOR = 38
ALTURA_EM_PE = 68
ALTURA_AGACHADO = 50
# Sprites: todos os quadros têm 58x84, escala 1:1 e os pés na última linha.
SPRITE_LARG, SPRITE_ALT = 58, 84
# --- Mira (mouse) -------------------------------------------------------
MIRA_ANGULO_MAX = 80      # graus acima/abaixo da horizontal que o tiro pode inclinar
MIRA_ZONA_MORTA = 18      # px: mouse colado no personagem não muda a mira
MIRA_FRAMES_ATIVA = 24    # após atirar, o personagem fica virado para a mira
MIRA_OMBRO_EM_PE = 34     # altura do "ombro/arma" acima dos pés (em pé)
MIRA_OMBRO_AGACHADO = 24
# --- Arma (desenhada por código sobre o corpo, gira para a mira) ----------
ARMA_BOCA = 19            # px da empunhadura até a ponta do cano
ARMA_RECUO = 5.0          # px que a arma "puxa" para trás a cada tiro
ARMA_RECUO_ESPECIAL = 8.0
ARMA_RECUO_DECAI = 0.70   # a cada frame, recuo *= isto
ARMA_CHAMA_FRAMES = 3     # duração do clarão na boca do cano
ARMA_EMPINADA_GRAUS = 3.2 # o cano "sobe" este tanto de graus por px de recuo
TICKS_CORRIDA = 6        # ticks (1/60 s) por quadro ao correr
TICKS_DASH = 4
TICKS_PARADO = 9
TICKS_AGACHADO = 10
PENTE_MAX = 20
RECARGA_FRAMES = 90
CD_TIRO_FRAMES = 11
DASH_VELOCIDADE = 15
DASH_DURACAO = 10
DASH_RECARGA = 60
DASH_INVENC_EXTRA = 20
ENERGIA_MAX = 10
ENERGIA_POR_ROBO = {"comum": 2, "divisor": 3, "atirador": 3, "mini": 1}
ENERGIA_POR_ACERTO_CHEFE = 0.4   # 10 / 0.4 = 25 acertos no chefe para encher o especial
DANO_ESPECIAL = 5
# Por alguns segundos: tiro quase 2x mais rápido, munição infinita e um escudo
# que bloqueia o primeiro golpe recebido.
SOBRECARGA_DURACAO = 270       # quadros (4,5 s)
SOBRECARGA_RECARGA = 1080      # quadros (18 s) contados depois que o efeito acaba
SOBRECARGA_CD_TIRO = 6         # intervalo entre tiros durante a sobrecarga (normal: 11)
SOBRECARGA_DANO = 1
RAIO_ESPECIAL = 120
BRANCO = (240, 240, 240)
PRETO = (15, 15, 20)
CINZA = (90, 90, 100)
AZUL = (60, 130, 230)
VERMELHO = (220, 60, 60)
AMARELO = (240, 210, 70)
ROXO = (150, 70, 200)
LARANJA = (230, 130, 40)
VERDE_ESC = (40, 140, 90)
# Textos que aparecem no menu, nas fases e nos créditos: edite à vontade.
TITULO_JOGO = "FUTURAME"
# Os nomes dos créditos ficam em interface/menu.py (CREDITOS_EQUIPE): uma lista só,
# usada na tela CRÉDITOS e no final do jogo.
CREDITOS_AGRADECIMENTO = "Obrigado por jogar!"
CHEFE_NOME = "COLOSSO"
CHEFE_SUBTITULO = "Comandante da invasão robô"
CHEFE_VIDA = 180
# Balanceamento (quadros a 60 FPS). Pares = (normal, fúria).
CHEFE_VEL = (1.2, 1.8)               # velocidade andando (px/quadro)
CHEFE_PAUSA = ((75, 105), (55, 80))  # quadros andando entre um ataque e outro
CHEFE_AVISO_RAJADA = (56, 42)        # quadros com o canhão brilhando antes de atirar
CHEFE_RAJADA_TIROS = (3, 2)          # disparos por rajada (na fúria cada um é um leque de 3)
CHEFE_RAJADA_INTERVALO = (20, 22)    # quadros entre os disparos da rajada
CHEFE_VEL_BALA = 5.0
CHEFE_AVISO_SALTO = (40, 30)         # quadros agachado soltando poeira antes de pular
CHEFE_VEL_ONDA = (4.0, 5.0)          # ondas de choque (pule por cima)
CHEFE_MISSEIS = (3, 5)               # bombas na chuva (normal, fúria)
CHEFE_AVISO_MISSIL = 75              # quadros da marca no chão até o 1º míssil cair
CHEFE_VEL_MISSIL = 7
CHEFE_LARG, CHEFE_ALT = 92, 150      # corpo (empurra e causa dano de contato)
CHEFE_ALT_SPRITE = CHEFE_ALT * 1.25  # altura do desenho na tela
CHEFE_ALVO_LARG = 150                # área que recebe tiros (o desenho é largo)
# Pontos medidos nos sprites, em frações da altura do desenho (olhando p/ direita):
CHEFE_BOCA = (0.62, 0.44)            # boca do canhão (atacando_02/03)
CHEFE_NUCLEO = (0.08, 0.45)          # núcleo laranja do peito
INTRO_FASE = 110        # frames do cartão "FASE N" (jogo parado)
ALARME_CHEFE = 100      # frames de alarme antes do chefe cair
FIM_FASE = 150          # frames do "FASE CONCLUÍDA" antes da próxima fase
CURA_ENTRE_FASES = 1    # corações recuperados ao passar de fase
# Paleta única usada na interface, nas telas e nos efeitos.
UI_TEXTO = (240, 232, 220)      # branco quente
UI_SUAVE = (172, 162, 152)      # texto secundário
UI_DESTAQUE = (255, 194, 96)    # âmbar (cor de destaque do jogo)
UI_PERIGO = (232, 74, 62)
UI_FRIO = (132, 210, 255)       # dash / escudo
UI_OURO = (255, 206, 92)        # sobrecarga
UI_TRILHO = (24, 20, 26)        # fundo das barras
UI_TITULO = UI_DESTAQUE         # títulos: fonte pixel em faixas douradas
COR_FUMACA = (54, 42, 50)       # fumaça puxada para o roxo do céu
