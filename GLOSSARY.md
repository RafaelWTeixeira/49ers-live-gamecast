# 49ers Live Gamecast

Painel gráfico que acompanha jogos do San Francisco 49ers em tempo real, exibido ao lado das câmeras numa live no YouTube.

## Language

### Times

**Featured Team**:
O time em torno do qual o Gamecast é organizado: sempre o San Francisco 49ers. Ocupa a posição de destaque no layout, seja ele mandante ou visitante.
_Avoid_: home team, our team, SF (como conceito)

**Rival**:
Um time que disputa algo com o Featured Team na temporada: título de divisão, seed ou wild card. Os da divisão são sempre Rivais; os demais o operador marca no painel.
_Avoid_: concorrente, inimigo

**Opponent**:
O time que enfrenta o Featured Team no jogo exibido.
_Avoid_: away team, adversário, visitor

**Home Team**:
O mandante do jogo exibido: o Featured Team ou o Opponent. Só decide qual logo vai no meio-campo; o layout continua organizado pelo Featured Team.
_Avoid_: dono da casa, featured (como sinônimo)

### Jogo

**Game State**:
A fotografia completa e atual do jogo exibido: placar, fase, relógio, posse, down & distance, posição da bola e última jogada.
_Avoid_: game data, status

**Game Phase**:
O estágio duradouro em que o jogo se encontra; o jogo está sempre em exatamente uma fase (Pre-Game, Live, Halftime, Final).
_Avoid_: status, state

**Game Event**:
Um acontecimento pontual e efêmero (Touchdown, Field Goal, Turnover, Flag, Timeout) que é anunciado e não faz parte do Game State.
_Avoid_: state, phase

**Passer Rating**:
A nota de eficiência do QB no jogo (0 a 158.3), pela fórmula oficial da NFL. É sempre derivada de completions, attempts, jardas, TDs e INTs; nunca é informada por Provider ou operador.
_Avoid_: QB rating, RTG (como conceito)

**Game Clock**:
O tempo restante no quarto atual.
_Avoid_: timer, cronômetro

### Campo

**Yardline**:
A posição da bola expressa como um número de 0 a 100, medido a partir da goal line defendida pelo Featured Team (0 = goal line do Featured Team, 50 = meio-campo, 100 = goal line do Opponent).
_Avoid_: yard_line + side, field position (como dado)

**Line to Gain**:
A Yardline que o time com a posse precisa alcançar para conquistar um novo first down.
_Avoid_: first down line, marker

**Goal to Go**:
Situação em que a Line to Gain coincide com a goal line adversária: não há first down possível, só touchdown.
_Avoid_: red zone (é outra coisa)

**Field Direction**:
Para qual lado da tela fica a goal line defendida pelo Featured Team no quarto atual. Ela se inverte sozinha do Q1 para o Q2 e do Q3 para o Q4. No intervalo e na prorrogação os lados são escolhidos de novo, então o operador confere com a TV. É escolha do operador e nenhum Provider a altera.
_Avoid_: orientation, lado

**Drive**:
A posse de bola em andamento de um time: a sequência de jogadas de scrimmage, cada uma com a Yardline de início e de fim. É o que o drive chart desenha sobre o campo.
_Avoid_: série, campanha

**Field Position Label**:
A forma convencional de ler a Yardline, com o time dono daquela metade e a jarda (ex.: "DEN 34", "50").
_Avoid_: spot

### Operação

**Control Mode**:
Quem tem autoridade para alterar o Game State num dado momento: o Provider (Auto) ou o operador pelo painel (Manual). Nunca os dois ao mesmo tempo.
_Avoid_: override, source

**Provider**:
Uma fonte de dados de jogo (simulada ou real) que produz Game State.
_Avoid_: API, adapter, feed

### Telas

**Tela de Lesionados**:
A segunda tela do Gamecast, no lugar dos QBs e do campo: o relatório de lesões da ESPN dos dois times. O operador troca entre ela e o campo pelo painel.
_Avoid_: inativos, IR (como nome da tela)

**Tela de Pré-jogo**:
Uma tela do Gamecast no lugar dos QBs e do campo: kickoff, estádio e clima, e de cada time a campanha, os últimos 5 jogos e o QB na temporada (o líder do time em jardas de passe, ou o QB que o operador escolher no painel). O operador troca de tela pelo painel.
_Avoid_: preview (já é o card do painel)

**Tela de Probabilidade de Vitória**:
Uma tela do Gamecast no lugar dos QBs e do campo: a chance de vitória de cada time segundo a ESPN e o gráfico dela no jogo inteiro, do ponto de vista do Featured Team. Antes do kickoff, a projeção da ESPN. Só o Provider mantém (some no MANUAL).
_Avoid_: odds, aposta

**Destaques**:
O líder de cada time em passe, corrida, recepção, sacks e tackles, segundo a ESPN: no jogo ou, antes do kickoff, na temporada. A **Tela de Destaques** os mostra frente a frente, no lugar dos QBs e do campo. Só o Provider mantém (somem no MANUAL).
_Avoid_: leaders, melhores

**Tela de Classificação**:
A terceira tela do Gamecast, no lugar dos QBs e do campo: AFC e NFC por seed, com os playoffs (líderes de divisão, wild cards e quem ainda está na briga) e as quatro divisões de cada conferência. Cada time mostra o seu jogo da rodada, que vai mudando conforme os jogos terminam.
_Avoid_: tabela, ranking

**Clincher**:
A marca da ESPN para o que o time já garantiu: x classificado, y campeão da divisão, z folga na 1ª rodada dos playoffs, * mando de campo até o Super Bowl, e eliminado.

### Rodada

**Quadro da Rodada**:
Os outros jogos da semana da NFL, embaixo do campo, cada um numa caixa com os logos, o placar e a situação. O jogo do Featured Team não entra (já está no placar).
_Avoid_: letreiro, ticker

**Outlook**:
O que o placar de um outro jogo significa para o Featured Team: bom (o Rival em campo está perdendo; caixa verde), ruim (o Rival está ganhando; vermelha) ou neutro (sem Rival, empatado ou antes do kickoff). Com dois Rivais no mesmo jogo, conta o melhor colocado na classificação.
_Avoid_: favorável, torcida
