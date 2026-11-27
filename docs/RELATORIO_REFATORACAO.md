# FUTURAME: relatório da refatoração

Base: `jogo_salvar_1.zip` (26/11/2026). Já trazia o pacote `futurame/`, criado
numa refatoração anterior a partir do `main.py` da v7 (3.642 linhas). Essa
refatoração anterior não tinha rodado o jogo (o ambiente não tinha pygame).
Nesta rodada o jogo foi executado de verdade e comparado quadro a quadro com a v7.

## Como foi verificado

| Verificação | Resultado |
|---|---|
| Compilação de todos os `.py` (jogo, testes, ferramentas) | OK |
| Lint (pyflakes, pycodestyle e bugbear via ruff) | sem avisos |
| Imports circulares no pacote | nenhum (21 módulos) |
| **Comparação com a v7:** roteiro fixo de 3.181 quadros (menu, fases 1, 2 e 3 com COLOSSO, pausa e game over). O estado lógico de cada quadro e os pixels a cada 5 quadros foram comparados | **idênticos** nos 3.181 estados e nas 636 imagens |
| Cenário gerado por código (quando falta `fundo.png`), v7 contra a versão nova | pixels idênticos |
| Bateria da v7 adaptada ao pacote (76 verificações: sprites, áudio, fases, inimigos, COLOSSO, desempenho) | 76/76 |
| Bateria do menu da v7 (47 verificações: navegação, opções, créditos, save, pausa) | 47/47 |
| `python -m unittest discover -s tests` | 14/14 |
| `python main.py` no laço real por 10 s | sem erros |
| `dados/config.json` | byte a byte igual ao original |

Tudo rodou em modo sem janela (SDL "dummy") e sem placa de som, então o áudio
não foi ouvido. O que foi conferido é que todos os efeitos e as músicas carregam.
Ninguém jogou com teclado e mouse de verdade: as entradas foram simuladas.

## Problemas encontrados

1. **Bug: a tela OPÇÕES quebrava** (`ModuleNotFoundError: ui_pixel`).
   `interface/menu.py` fazia `import ui_pixel` dentro do desenho dos medidores
   de volume, ou seja, importava a cópia antiga da raiz do projeto, não a do
   pacote. Só funcionava porque essa cópia antiga continuava na pasta. Sem ela,
   abrir Opções derrubava o jogo. O novo `tests/test_jogo.py` reproduz o erro
   no código anterior e passa no atual.
2. **Cópias antigas na raiz:** `caminhos.py`, `fonte_pixel.py`, `menu.py`,
   `menu_animado.py` e `ui_pixel.py` duplicavam os módulos do pacote, e quatro
   deles já tinham diferenças. Havia também `jogo salvar/jogo salvar/main.py`
   (monolito antigo, 3.340 linhas), a pasta vazia `menuanim/` e `__pycache__/`.
3. **`Jogo` com 1.529 linhas**, misturando lógica e desenho no mesmo arquivo.
4. **Sorteios visuais no `random` da lógica:** o tremor da tela e a tremida do
   sprite do COLOSSO consumiam o mesmo gerador aleatório da partida. Por isso o
   resultado dos sorteios do jogo (ataques do chefe, nascimento dos robôs)
   dependia de quantos quadros o computador conseguia desenhar.
5. **Na vitória, o primeiro quadro não era desenhado:** a lógica mudava para
   "vitória", mas aquele quadro só desenhava o game over.
6. **Código sem uso:** `Jogo.chamas` (redimensionava todos os quadros de chama
   ao iniciar e nunca era usado), as superfícies `vermelho` e `dourado`, o
   parâmetro `rotulo_esquerda` (recebido e ignorado), variáveis sem uso nas
   ferramentas e `getattr(self, "fogos", None)` para um atributo que nem sempre
   existia.
7. **Estado gravado durante o desenho:** `desenhar_fundo` reatribuía
   `bg_cidade`, `bg_chao` e `bg_largura` a cada quadro.
8. **Repetição e padronização:** o dicionário de estatísticas aparecia em três
   lugares. O cenário gerado por código usava nomes em inglês (`sky_surf`,
   `block_size`, `window_lights`) no meio de um código todo em português. Havia
   linhas com espaços sobrando, `lambda` atribuída a variável, laços com
   variável sem uso e nomes ambíguos (`l`).
9. **Documentação:** quatro arquivos `.diff` em `docs/` descreviam mudanças no
   antigo `main.py`, que não existe mais.

## Alterações

- **`futurame/desenho.py` (novo):** os métodos de desenho do `Jogo` (vídeo,
  cenário, mundo, HUD, mira e telas de fim) foram movidos para a classe
  `DesenhoJogo`, que o `Jogo` herda. A lógica ficou em `jogo.py` (759 linhas) e o
  desenho em `desenho.py` (849 linhas). Os nomes dos métodos não mudaram, e o
  menu continua chamando `j.texto`, `j._ls` etc. normalmente.
- `menu.py`: `ui_pixel` agora é importado do pacote (`from . import menu_animado, ui_pixel`).
- `desenho.py` e `chefe.py` têm um gerador próprio (`_RNG_VISUAL`) para os
  sorteios só visuais. Com ele, a lógica fica determinística para uma mesma
  semente. O roteiro de comparação, refeito com esses sorteios apontando de
  volta para o `random` global, deu resultado idêntico à v7. Logo, essa é a
  única diferença.
- `Jogo.quadro`: depois da lógica, o quadro é desenhado conforme o estado
  atual, o que inclui o primeiro quadro da vitória.
- Funções `stats_zeradas()` e `self.fogos = []` no `__init__`.
- Removidos os itens listados em (6). O cenário gerado por código ficou com
  nomes em português e docstring.
- Imports ordenados e padronizados (isort via ruff). Linhas em branco e espaços
  sobrando corrigidos. Comentários que contavam histórico ("antes, ...")
  reescritos para descrever o código atual.
- **`tests/test_jogo.py` (novo):** abre o jogo sem janela e percorre menu,
  opções, créditos, pausa, fases 1 e 2, COLOSSO até a vitória, game over e
  continuar. Redireciona `config.json` e `save.json` para uma pasta temporária.
- LEIA-ME atualizado (estrutura e testes). `RELATORIO_REVISAO.md` ganhou uma
  nota dizendo que descreve o código antes da divisão em pacote.

Nada de balanceamento, arte, som, textos ou designs foi alterado.

## Arquivos removidos ou alterados

| Arquivo | O que aconteceu | Motivo |
|---|---|---|
| `caminhos.py`, `fonte_pixel.py`, `menu.py`, `menu_animado.py`, `ui_pixel.py` (raiz) | removidos | cópias antigas dos módulos de `futurame/`. O jogo não as usa mais (o único uso era o bug 1) |
| `jogo salvar/jogo salvar/main.py` | removido | monolito antigo, sem a descida com S |
| `menuanim/`, `__pycache__/` | removidos | pasta vazia e cache gerado |
| `docs/mudancas_*.diff` (4) | removidos | diffs do `main.py` antigo, que não batem com o código atual |
| `futurame/desenho.py`, `tests/test_jogo.py`, `ruff.toml` | novos | desenho separado da lógica, teste com pygame real, configuração do lint |
| `futurame/jogo.py`, `interface/menu.py`, `interface/menu_animado.py`, `interface/fonte_pixel.py`, `chefe.py`, `inimigos.py`, `relogio.py` | alterados | itens acima |
| `ferramentas/gerar_sons.py`, `ferramentas/normalizar_sprites.py` | alterados | variáveis calculadas e nunca usadas (a saída das ferramentas não muda) |

`_nao_usados/` (18 MB) e `_originais/` (7,8 MB) foram mantidos. São arte e
backups seus, e apagar é irreversível. O jogo não carrega nada dessas pastas
(`ferramentas/normalizar_sprites.py` lê `_originais/inimigos/`).

## Melhorias futuras sugeridas

1. Os rastros do dash (`Jogador.desenhar`) e os confetes da vitória
   (`apresentar_vitoria`) ainda mudam estado durante o desenho. O efeito é que,
   num PC lento, o rastro dura alguns quadros a mais. Mover isso para
   `atualizar` muda um pouco o visual, por isso não foi feito sem você aprovar.
2. Trocar `self.estado` (texto) por uma enumeração.
3. Passar o balanceamento (`ROBOS_FASE`, `CHEFE_*`) para um JSON, para ajustar
   sem mexer no código.
4. Decidir se `_nao_usados/` sai do projeto: o ZIP diminui cerca de 18 MB.
5. Fixar a versão do pygame no `requirements.txt` e documentar o empacotamento
   (PyInstaller), que precisa incluir `assets/`, `dados/` e `futurame/`.
