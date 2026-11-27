# FUTURAME — Relatório da revisão completa (versão 6)

> Nota: relatório das revisões anteriores (v6 e v7), feito quando o código ainda estava em `main.py` e
> `menu.py`. Hoje esses trechos vivem no pacote `futurame/` (ver `LEIA-ME.txt`).

Base revisada: o projeto enviado em 25/11/2026 (`jogo salvar`). Nenhum
personagem foi redesenhado e a direção de arte foi mantida: todas as correções
de sprite trabalham sobre os PNGs existentes. Os originais estão em
`_originais/`.

---

## 1. Como a revisão foi feita

1. **Leitura completa do código** (`main.py`, `menu.py`, `caminhos.py`, ferramentas).
2. **Medição quadro a quadro** de todas as animações: tamanho do corpo, alinhamento
   dos pés, bordas cortadas, fragmentos soltos, quadros duplicados e escala real
   (por sobreposição de silhuetas, não pela altura da caixa).
3. **Correção** nos PNGs (ferramenta reprodutível) e no código.
4. **Testes automatizados** rodando o jogo de verdade (sem janela), com teclado e
   mouse simulados, mais um "jogador robô" para medir o equilíbrio do chefe.

---

## 2. Problemas encontrados e resolvidos

### Animações

| # | Problema | Causa medida | Correção |
|---|----------|--------------|----------|
| A1 | **Atirador "encolhia/agachava" ao atirar** | `atirando_02` foi desenhado ~21% menor; `atirando_01` ~7% menor e `03` ~5% maior. A correção antiga esticava só a altura (deformava o sprite) | Escala uniforme medida por sobreposição de silhuetas: todos os quadros agora têm o mesmo tamanho (teste: 74 px em todos) |
| A2 | **COLOSSO "deslizava" para os lados** | Recortes de largura diferente (178–256 px): o tronco mudava até **~47 px** de posição entre quadros, e o jogo ancorava pelo centro da imagem | Todos os quadros no mesmo canvas (350×194) com o tronco no centro |
| A3 | COLOSSO usava quadros errados | A rajada mostrava o quadro das **bombas**; a carga alternava canhão e bombas; o preparo do salto usava o canhão; os quadros de aterrissagem nunca apareciam | Cada estado com seu quadro: canhão 1–2 (mira/carga), 3 (clarão no instante do tiro), 4–6 (bombas), pulando 1 (agachar), 2 (impulso), 3 (subida), 4–5 (queda), 6 (aterrissagem) |
| A4 | Tiros do COLOSSO saíam do peito | Ponto de disparo ~100 px atrás da boca do canhão | Boca medida no sprite (`CHEFE_BOCA`); teste confirma origem exata |
| A5 | Tiro do atirador fora do cano | Ponto fixo genérico | Boca medida no sprite (`BOCA_ATIRADOR`), erro < 5 px |
| A6 | Sequência de tiro do atirador | O clarão aparecia 4 quadros **antes** do projétil existir; o recuo durava 6 quadros e podia ser pulado | Mira (aviso) → clarão no quadro em que o tiro nasce → recuo; o robô fica firme e dá um pequeno coice |
| A7 | Robô comum mudava de tamanho entre caminhar, socar e morrer | Soco 3–10% menor, morte 12% menor (só a caminhada era corrigida) | Escala uniforme em todas as animações |
| A8 | Divisor/minis "tropeçavam" ao andar | Caminhada A,B,A,B,A,**A** (só 2 poses, com uma repetida) | Quadros repetidos removidos no carregamento |
| A9 | Divisor "socava" com a pose parada | `socando_01..05` são **cópias exatas** de `parado_01..05` | Não é mais usado como soco (ver seção 5) |
| A10 | Mini "morria em pé" | `mini/morrendo` são 6 poses em pé | Não usado; o mini explode em partículas (ver seção 5) |
| A11 | Divisor voltava como "fantasma" | `morrendo_06` = robô inteiro semitransparente depois de encolher | Quadro descartado; o corpo some logo após a divisão |
| A12 | Animação de dano do divisor nunca era usada | O código não lia `dano_*` | Reação ao tiro com os 4 quadros de dano |
| A13 | Sprites do divisor/mini cortados | Corte reto na lateral direita + fragmentos de quadros vizinhos (ex.: barra escura no `dano_02`) | Fragmentos removidos e contorno de 1 px no corte |
| A14 | Clarão do canhão e bombas cortados na borda | Brilho terminava seco na borda da imagem | Transparência gradual nos últimos 8 px |
| A15 | Robô andando de costas fazia "moonwalk" | Atirador recuando tocava a caminhada para a frente | Ciclo invertido ao recuar |
| A16 | Sprites dos inimigos ruidosos | Redução 160×200 → ~70 px por "vizinho mais próximo" | Média até 2× o tamanho final + último passo nítido (contornos preservados) |

### Jogabilidade, colisões e inimigos

| # | Problema | Correção |
|---|----------|----------|
| J1 | Na fase 2, o 3º robô de cada leva **caía em cima do jogador** no começo (x=80–120 vs jogador em x≈101–139) | Robôs nunca nascem a menos de 90 px do jogador; se não houver espaço de um lado, nascem do outro |
| J2 | Robô caindo do alto dava dano de contato sem aviso | Contato só causa dano depois que o robô pousa |
| J3 | Minis nasciam colados no jogador e davam dano no mesmo instante | 40 quadros sem dano de contato ao nascer; posição sempre dentro do mundo |
| J4 | Tiros na cabeça dos robôs **atravessavam** (desenho 20% mais alto que a área de acerto) | Área de acerto acompanha o desenho; o dano de contato continua no corpo (mais justo) |
| J5 | Tiros no COLOSSO atravessavam braços/cabos (área de 92 px, desenho de ~200 px) | Área de acerto de 150 px que acompanha o desenho |
| J6 | Atirador podia atirar "para trás" ou na vertical com o canhão na horizontal | Tiro sempre para a frente, até 40° de inclinação |
| J7 | COLOSSO previsível (sempre rajada → salto) e chuva só na fúria | Ataque sorteado sem repetir o anterior; chuva também na fase normal (3 bombas; 5 na fúria) |
| J8 | **COLOSSO fácil demais** (ver seção 4) | Vida 100→180; pausas entre ataques menores; especial carrega mais devagar no chefe |
| J9 | Divisor sumia sem efeito de "divisão" | Som próprio, faíscas e minis saindo um para cada lado |

### Código, desempenho e estabilidade

| # | Problema | Correção |
|---|----------|----------|
| C1 | **Em PC lento o jogo inteiro ficava em câmera lenta** (lógica presa ao FPS) | Laço com passo fixo de 1/60 s: a ~30 FPS a lógica roda 2× por quadro (testado: 1,93×); a 60 FPS roda 1× sem alternar 0/2 |
| C2 | Animações usavam o relógio do sistema: continuavam "andando" na pausa e saíam de sincronia com a lógica | Relógio da partida (`Relogio`), que só anda quando a lógica roda |
| C3 | Cada "tentar de novo" relia os PNGs do jogador do disco | Animações e pontos da arma carregados uma vez |
| C4 | Remoção de cadáveres dentro do código de desenho | Movida para a lógica |
| C5 | Créditos duplicados: a vitória mostrava "Equipe do projeto" e o menu mostrava os nomes reais | Uma lista só (`CREDITOS_EQUIPE` no `menu.py`) |
| C6 | Código morto (`texto_display`, `texto_sombra`, `MIRA_BOCA`) e a correção de escala por quadro | Removidos (a normalização dos PNGs substitui a correção) |
| C7 | LEIA-ME pedia `requirements.txt`, que não existia | Arquivo criado |

### Interface

- Barra do COLOSSO com **marca nos 50%** (onde ele entra em fúria).
- **Aviso de vida baixa**: bordas vermelhas pulsando com 1 coração ou menos.
- Créditos da vitória com os nomes da equipe.

---

## 3. Áudio: identidade sonora nova

Todos os sons foram refeitos em `ferramentas/gerar_sons.py`, **100% sintetizados
por código** (originais, sem direitos de terceiros), em 44,1 kHz (antes 22 kHz).

**Direção:** máquinas de guerra. Cada som é montado em camadas:
1. Ataque: estalo ou clique metálico.
2. Corpo: grave com queda de altura, que dá peso.
3. Textura: ressonâncias metálicas inarmônicas, servos, eletricidade e ruído filtrado.
4. Cauda: reverberação de cidade destruída.

| Grupo | Sons |
|-------|------|
| Jogador | tiro (fuzil de energia), recarga (pente + servo), especial (carga + canhão), dash (propulsor), pulo (servo), **passos** (novo), dano (impacto na armadura), escudo, sobrecarga, reparo (coração) |
| Robô comum | investida (pistão hidráulico), **morte própria** (curto-circuito + servo) |
| Atirador | canhão de plasma, **morte própria** (reator do canhão estoura) |
| Divisor / mini | **divisão** (metal rasgando + estalo, novo), **morte do mini** (novo) |
| COLOSSO | tiro de canhão (estrondo distorcido), carga, **passos** (novos, sincronizados com a caminhada), pisada, **rugido** (novo), **lançamento de bombas** (novo), sirene, derrota em cadeia |
| Interface | navegar, confirmar, voltar, fase concluída, game over, vitória |

**Músicas** (OGG, loop sem emenda):
- **Menu:** atmosfera sombria a 72 BPM, com pad lento, drone grave, batidas metálicas distantes e arpejo com eco.
- **Fases 1–2:** combate tenso a 118 BPM em Mi menor, com baixo pulsante, bateria industrial, pad e tema de arpejo. Tem 4 seções.
- **COLOSSO:** 138 BPM em Ré menor, com trítono, bumbo duplo, baixo distorcido, coro sintético e "metais" ameaçadores. Tem uma seção em meio-tempo e o motivo da sirene no clímax.

**Mixagem:**
- Cada efeito tem um alvo de volume percebido (tabela `VOLUMES`), na mesma hierarquia da versão anterior: o que se repete muito fica mais baixo.
- As músicas ficam no mesmo nível das antigas (−19 dB RMS).
- As emendas dos loops foram verificadas numericamente.

---

## 4. Equilíbrio do COLOSSO (medido)

Um "jogador robô" mirou, atirou, pulou as ondas, fugiu das bombas e usou as
habilidades. Foram 6 lutas por versão, com o jogador imortal para medir o dano
total recebido:

| Versão | Duração média da luta | Dano recebido |
|--------|----------------------|---------------|
| Original (vida 100) | 19,6 s (~16 s de combate) | 0,5 coração |
| Nova (vida 180) | 31,8 s (~28 s de combate) | 1,8 coração |

O robô de teste **não erra tiros** e atira sem parar. Um jogador humano deve
levar perto de 1 minuto e receber mais dano. Os números ficam no começo do
`main.py`: `CHEFE_VIDA`, `CHEFE_PAUSA`, `ENERGIA_POR_ACERTO_CHEFE`,
`CHEFE_MISSEIS`. **Este é o ajuste mais "de gosto" da revisão**: jogue e
calibre.

As fases 1 e 2 não tiveram números alterados (só as correções de justiça J1–J4).

---

## 5. Sprites que faltam (o jogo funciona sem eles)

| Item | Situação | Proposta |
|------|----------|----------|
| `divisor/socando` | Cópia de `parado` | Desenhar 4–5 quadros de soco/esmagada; depois apagar a linha em `ANIMS_INADEQUADAS` |
| `mini/morrendo` | Poses em pé | Desenhar 4–6 quadros de desmonte |
| Caminhada do divisor e do mini | Só 2 poses | 4–6 poses para uma caminhada fluida |
| Lateral direita do divisor/mini | Corte reto da prancha | Redesenhar sem o corte (hoje mitigado com contorno) |
| Robô comum `pulando_04` | Pose com partes faltando (usada só na queda, raramente visível) | Revisar o quadro |

Detalhes em `docs/ESPECIFICACAO_SPRITES.txt`.

---

## 6. Testes executados

**Bateria automatizada** (`70/70` verificações). Rodei o jogo de verdade, sem janela, com teclado e mouse simulados. A bateria cobre:

- **Recursos:** os 35 efeitos, as 3 músicas e os 5 designs de inimigo carregam, sem nenhum aviso no terminal.
- **Fases:** as 3 fases abrem.
- **Controles:** andar, pular, agachar, atirar, recarregar, dash, sobrecarga e especial.
- **Atirador:** a sequência mira → disparo → recuo, a origem e a direção do tiro, e o tamanho constante entre quadros.
- **Divisor e minis:** a divisão em 2 minis, minis dentro do mundo, sem dano ao nascer, pousando e desenhados inteiros, e o mini morrendo com explosão.
- **Robôs:** o aviso antes da investida, o tiro na cabeça que acerta e robôs que não nascem em cima do jogador.
- **Pausa:** congela inimigos e animações.
- **COLOSSO:** passou por todos os estados até a vitória (queda, rugido, carga, rajada, agachar, salto, chuva, fúria, morte), com tiros saindo da boca do canhão.
- **Desempenho:** fase 2 cheia em 1920×1080, com média de 4,05 ms por quadro (orçamento de 16,7 ms) e pior quadro de 17 ms. O cache de sprites e as partículas ficam limitados.
- **Passo fixo:** comportamento correto simulado a 30 e a 60 FPS.

**Menu** (bateria da versão anterior, adaptada): 46/47 verificações. A única diferença vem da premissa do teste: ele supõe volume geral de 100%, e o seu `config.json` está em 65%.

**Não testado aqui (e por quê):**
- **Ouvir os sons:** não há saída de áudio neste ambiente. A qualidade foi verificada por medidas (volume percebido, energia de graves, brilho, picos, emendas de loop), mas o ouvido final é seu.
- **Jogar com as mãos:** o equilíbrio foi medido com o jogador robô, que é mais preciso que uma pessoa.
- **Windows/macOS reais e monitores específicos:** os testes rodaram em Linux sem janela. O código usa só recursos padrão do pygame 2.

---

## 7. Funcionalidades recomendadas (precisam da sua aprovação)

1. **Seleção de dificuldade (Fácil / Normal / Difícil):** multiplicadores de vida do chefe, dano recebido e cadência dos inimigos. Resolve a diferença entre jogadores sem mexer no design. *Esforço: pequeno.*
2. **Fase de transição entre a 2 e o chefe (mini-chefe ou onda final):** hoje a curva salta direto para o COLOSSO. *Esforço: médio.*
3. **Novo ataque do COLOSSO na fúria, como um varredor de laser rente ao chão** (pule ou agache): dá mais variedade à 2ª metade da luta. *Esforço: médio, precisa de 3–4 quadros novos.*
4. **Placar e tempo recorde** salvos em `dados/` e mostrados na vitória: dá rejogabilidade. *Esforço: pequeno.*
5. **Remapeamento de teclas e suporte a controle (gamepad)** nas Configurações. *Esforço: médio.*
6. **Tutorial curto na fase 1** (balões nas primeiras ações) em vez das dicas soltas. *Esforço: pequeno.*

---

## 8. Como voltar atrás

- **Sprites originais:** `_originais/inimigos/`. Copie de volta para `assets/inimigos/`.
- **Sons e gerador antigos:** `_originais/sons/` e `_originais/ferramentas/gerar_sons_v1.py`.
- **Projeto inteiro anterior:** o seu próprio arquivo `jogo_salvar.zip`.


---

# Versão 7: fonte pixel, interface pixel e menu animado

## Fonte
- **Fonte pixel original** (`fonte_pixel.py`), desenhada para o jogo no estilo da
  referência enviada (o desenho das letras não foi copiado da imagem).
- **Estilo:** maiúsculas grossas com traço de 2 px, preenchimento em 4 faixas de cor
  (claro em cima, escuro embaixo), contorno escuro e degrau 3D.
- **Cobertura:** A–Z, 0–9, todos os acentos do português, Ç e os símbolos usados
  (· ‹ › « » ← ↑ → ↓ ∞ ° % etc.).
- **Onde vale:** em todo o jogo (HUD, menus, pausa, avisos, game over, vitória,
  créditos), por um único ponto (`Jogo._txt`).
- **Nitidez:** cada pixel da fonte vira um número inteiro de pixels da tela, então
  o texto fica nítido em qualquer resolução. No mínimo 2 px a partir de 720p.
- **Cores:** os títulos usam a paleta dourada; GAME OVER usa a vermelha.

## Interface
- **Ícones de habilidade:** placas de pixel com cantos cortados que enchem de baixo
  para cima e acendem a borda quando prontas.
- **Barras:** progresso da fase em blocos; barra do COLOSSO com moldura, brilho e
  sombra, e a marca dos 50%.
- **Mira:** em pixel, com o arco de recarga em pixel.
- **Volume:** em blocos (1 bloco = 5%).
- **Linha dos títulos:** em pixel, com um losango no meio.

## Menu animado (`menu_animado.py`)
- **Abertura:** a tela se revela em blocos de pixel, a estrela dá um clarão, um
  reflexo passa pelas letras e os botões ligam em sequência. Qualquer tecla pula.
- **Ambiente:**
  - brasas subindo dos focos de fogo da arte;
  - fogo tremulando;
  - fumaça subindo;
  - explosões distantes no horizonte;
  - sol pulsando;
  - estrela do logo cintilando;
  - reflexo metálico nas letras a cada ~7 s.
- **Botão selecionado:** brilho "respirando" e setas balançando.
- **Arte original:** não foi alterada. As camadas novas (faixas sem setas, anel de
  brilho, máscara das letras) são geradas a partir dela por `gerar_menu.py`.

## Animações e correções
- **Robô comum, `pulando_04`:** quadro com o topo do capacete cortado e partes
  transparentes. Fica fora da animação (lista `QUADROS_DEFEITUOSOS`); a descida
  usa o quadro do ápice.
- **Protagonista:** revisado quadro a quadro. Pés alinhados e centralização
  estável. O quadro 3 da corrida é uma passada baixa, não um erro de escala
  (o capuz difere só 5–8%), então foi mantido. É pixel art 1:1, e reescalar
  deformaria os pixels.
- **Bug corrigido no menu:** a pré-simulação criava 240 nuvens de fumaça de uma vez.
- **Bug corrigido na vitória:** o acento de VITÓRIA encostava em "MISSÃO CUMPRIDA".

## Desempenho (1920×1080, medido)
| Cena | Média | Pior quadro |
|------|-------|-------------|
| Menu animado | 2,5 ms | 6,2 ms |
| Fase 2 cheia (com perfil ligado) | 4,3 ms | — |
| Luta com o chefe (com perfil ligado) | 3,8 ms | — |

O orçamento é de 16,7 ms (60 FPS).

- **Cache dos brilhos do menu:** tamanhos e intensidades arredondados, o que
  eliminou um pico de 17 ms.
- **HUD:** a mira e a barra da fase ficam em cache.
- **Abertura e memória:** o jogo abre em ~0,5 s e o pico de memória é de ~157 MB.

## Testes da versão 7
- **Bateria completa:** 76/76. Inclui a cobertura da fonte para todos os caracteres
  dos textos, a abertura animada, pular a abertura sem acionar botão e o menu vivo.
- **Bateria de menus:** 47/47.
- **Tour visual:** todas as telas capturadas em 960×540, 1280×720 e 1920×1080.
