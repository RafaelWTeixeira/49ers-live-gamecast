# Plano

Painel gráfico ao vivo dos jogos do San Francisco 49ers para lives no YouTube: placar, campo, situação do drive,
última jogada e QBs, atualizados em tempo real e exibidos ao lado das câmeras.

## Arquitetura

```text
  Provider (Mock ou ESPN)
          │  ProviderUpdate: Game State + Game Events
          ▼
  ┌──────────────────────────────┐          ┌────────────────────┐
  │ FastAPI                      │  REST    │ /control           │
  │  GameService (Control Mode,  │◄────────►│ painel do operador │
  │  snapshot, undo)             │          └────────────────────┘
  │  WebSocket /ws/game          │
  └──────────────┬───────────────┘
                 │  GAME_STATE / GAME_EVENT
                 ▼
  Gamecast (/overlay) numa janela do navegador
                 │  compartilhamento de tela
                 ▼
  StreamYard: câmeras + Gamecast no layout ──► YouTube
```

- **Provider:** o resto do sistema não conhece a fonte de dados. Cada Provider traduz a sua fonte para o Game State
  (ver `GLOSSARY.md` e `docs/adr/0001`).
- **Control Mode:** AUTO (o Provider no comando) ou MANUAL (o operador no comando), nunca os dois ao mesmo tempo
  (`docs/adr/0002`). Se a API cair, a live continua em MANUAL.
- **StreamYard:** compõe a live. O Gamecast entra como compartilhamento de tela, sem OBS (`docs/adr/0003`).
- **ESPN:** o Provider de jogo real usa a API pública da ESPN (`docs/adr/0005`). O lado do campo é sempre do
  operador (`docs/adr/0006`).

## Princípios

- Primeiro o estado correto, depois a animação.
- Funciona com dados simulados antes de depender de uma API real.
- O frontend é uma tela única que recebe estado e renderiza: HTML, CSS e JavaScript puros, sem framework.
- Valores derivados (Line to Gain, Field Position Label, Passer Rating…) são calculados no backend, nunca informados.

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.13, FastAPI, Uvicorn, Pydantic |
| Tempo real | WebSocket |
| Frontend | HTML, CSS Grid/Flexbox, JavaScript (módulos ES) |
| Testes e lint | pytest, Ruff |
| Dependências | uv |
| Transmissão | navegador → compartilhamento de tela → StreamYard → YouTube |

## Roadmap

| Versão | Capacidade | Status |
|---|---|---|
| 0.1 | Layout estático | ✅ |
| 0.2 | Campo dinâmico | ✅ |
| 0.3 | FastAPI + Game State | ✅ |
| 0.4 | MockProvider + snapshot | ✅ |
| 0.5 | WebSocket | ✅ |
| 0.6 | Painel de controle e Control Mode | ✅ |
| 0.7 | Estatísticas dos QBs (só em AUTO, `docs/adr/0004`) | ✅ |
| **0.8** | **Gamecast no StreamYard: layout para compartilhamento de tela e guia de operação. MVP utilizável.** | ✅ |
| **0.9** | **Provider da ESPN (`docs/adr/0005`)** | ✅ live real no DEN @ SF, 04/10 |
| 1.0 | Live real com a API | ✅ DEN @ SF, 04/10, toda em AUTO |
| **1.1** | **Animações dos Game Events** | ✅ |
| **1.2** | **Executável para Windows, para outra pessoa operar a live** | ✅ |
| **1.3** | **Atraso do Provider ajustável no painel** | ✅ WSH @ SF, 19/10 |
| **1.4** | **Logos dos times e campo inclinado** | ✅ |
| **1.6** | **Visual inspirado no Game Center da NFL.com: balão da última jogada e luz de estádio** | ✅ |
| **1.7** | **Timeouts restantes e pontos por quarto no placar** | ✅ |
| **1.8** | **Drive chart sobre o campo** | ✅ |
| **1.9** | **Quadro da rodada com Rivais (verde/vermelho), no lugar do letreiro** | ✅ |
| **1.10** | **Tela de lesionados, trocada pelo operador no painel** | ✅ |
| **1.11** | **Tela de classificação: AFC, NFC e panorama dos playoffs** | ✅ |
| **1.12** | **Tela de pré-jogo: estádio, clima, forma recente e os QBs na temporada** | ✅ |
| **1.13** | **Tela de probabilidade de vitória, com o gráfico do jogo** | ✅ |
| **1.14** | **Tela de destaques: os líderes de cada time, frente a frente** | ✅ |
| **1.15** | **Tema claro e escuro, no Gamecast e no painel** | ✅ |

O MVP é a 0.8: com ela já é possível fazer uma live real com o placar em MANUAL.

### 0.8 em detalhe

- Gamecast só com o painel do jogo, em 16:9 e com fundo opaco: o compartilhamento de tela não tem transparência, e
  quem posiciona as câmeras (numa faixa ao lado) e o banner é o StreamYard.
- O canvas de 1920×1080 se ajusta à janela compartilhada, sem cortes.
- `docs/STREAMYARD.md` com a operação da live.
- Validada numa transmissão de teste no StreamYard.

### 0.9 em detalhe

- `EspnProvider`: placar, fase, relógio, situação ao vivo, última jogada, QBs e Game Events, a partir do scoreboard
  e do summary da ESPN, com proteção contra respostas atrasadas e gravação de tudo que chega.
- Validado com jogos encerrados da NFL e com jogos ao vivo de college football (mesmo formato).
- Primeira live real no DEN @ SF (04/10, 24 x 14), toda em AUTO. Com as 863 gravações do jogo:
  - placar e fase sem erro, sem voltar para trás; 21 respostas atrasadas da ESPN foram ignoradas;
  - corrigidos: time errado em timeouts, turnovers perdidos ou com o time errado (FG bloqueado, fumble no punt),
    flag sem time ("Penalty on" em minúsculas) e o lado do campo no 2º tempo (`docs/adr/0006`);
  - a ESPN mostra cada jogada, em mediana, 36s depois de ela acontecer (p90 56s).

### 1.1 em detalhe

- Estilo vibrante, nas cores do time protagonista:
  - touchdown toma o painel inteiro: faixas varrendo a tela, letras caindo uma a uma, onda de choque e "+6";
  - field goal, safety, extra point e 2 pontos entram com impacto sobre o campo, com brilho e borda pulsando;
  - turnover entra num chicote lateral e treme; flag é amarela e cai balançando; timeout é uma faixa rápida;
  - quando um time pontua, o placar dele salta e a caixa do time pisca.
- Os eventos entram numa fila e aparecem um de cada vez. Se a fila encher, saem primeiro os sem pontos.
- `/overlay?demo` repete todas as animações (ou `?demo=touchdown`, só uma), para conferir antes da live.

### 1.2 em detalhe

- `Gamecast.exe` (PyInstaller): sobe o servidor com ESPN em AUTO, escolhe uma porta livre a partir da 8000 e abre o
  painel no navegador. Dados numa pasta `dados` ao lado do `.exe`.
- O painel ganhou atalhos para abrir o Gamecast e a demo das animações.
- `scripts/build.ps1` gera `dist\Gamecast-<versão>.zip` com o `LEIA-ME.txt`, o guia de quem opera a live.
- As estatísticas avançadas, planejadas antes para a 1.2, foram descartadas: as atuais bastam.

### 1.3 em detalhe

- O operador ajusta no `/control` quantos segundos (0 a 120) cada atualização da ESPN espera antes de ir para o
  Gamecast, para não adiantar a transmissão. Vale na hora, mantém a ordem e não descarta nada: com menos atraso, o
  que já esperou sai na hora.
- Só segura o Provider: as ações do operador (MANUAL, inverter o campo, desfazer) continuam instantâneas, e o que
  está na fila não sobrescreve o MANUAL. A saúde do Provider no painel continua sem atraso.
- O painel mostra "Atraso ativo: Ns" e as jogadas na fila, ou "Sem atraso". O valor inicial vem de
  `GAMECAST_DELAY_SECONDS` e o do painel não sobrevive a um reinício.
- Usado na live do WSH @ SF (19/10, 23 x 17), com 8 a 10s.

### 1.4 em detalhe

- Os logos dos 32 times vão empacotados com o app (`app/static/img/logos/<sigla da ESPN>.png`, versão da ESPN
  para fundo escuro): não dependem da internet nem do Provider. Uma sigla sem logo só esconde a imagem.
- Cada end zone mostra o logo (70% de opacidade) em cima e o nome embaixo; a fonte do nome diminui para nomes longos. O meio-campo mostra o logo do Home Team, que vem da
  ESPN (`home_team` no Game State) e, no mock, do `mock/game.json`.
- O campo é inclinado só com CSS (`perspective` + `rotateX`), como a câmera da TV. Three.js e React foram
  descartados: mais dependências e um build de frontend sem ganho visual para um campo inclinado.
- 1.4.1: a interface (`/overlay`, `/control`, `/static/`) sai com `Cache-Control: no-cache`. Sem isso o navegador
  do StreamYard seguia com o CSS e o JS antigos depois de atualizar o app.
- 1.4.2: o `no-cache` não alcançava o que o navegador já tinha guardado. Agora `/overlay` e `/control` pedem CSS, JS
  e imagens em `/assets/<versão>/`, com a versão calculada do conteúdo de `app/static`: arquivo mudou, endereço muda.
  O placar também ganhou o logo de cada time, na borda de fora, ao lado da sigla.

### 1.6 em detalhe

Primeira etapa do visual inspirado no Game Center da NFL.com (as de menor esforço):

- A "Última jogada" saiu do rodapé e virou um balão claro sobre o campo, ao lado da bola e com a ponta apontando
  para ela. Fica atrás da bola (de onde a jogada veio) e, sem espaço, vai para a frente, depois da seta do ataque.
  Sem posse, fica centralizado no alto do campo. A posição da bola na tela é calculada em `last-play.js` com a mesma
  inclinação e perspectiva do `field.css`.
- Fundo com luz de estádio atrás do campo; placar com brilho de vidro e o nome do time em itálico acima da sigla;
  quarto e relógio num cartão claro no centro do placar.

### 1.7 em detalhe

- Placar com os timeouts restantes de cada time (três barras, as usadas apagadas) e a linescore no cartão central:
  pontos por quarto, com o quarto em andamento em destaque e colunas de prorrogação só quando houver.
- Vêm da ESPN: `situation.homeTimeouts`/`awayTimeouts` (só com o jogo em andamento) e `competitors[].linescores`.
- Como os QBs, só o Provider mantém: no MANUAL saem do Game State (`without_provider_stats`), porque congelados
  enganariam. Sem dados, o placar volta ao layout da 1.6.

### 1.8 em detalhe

- Drive chart: as jogadas do Drive em andamento (`drives.current` da ESPN) desenhadas em SVG dentro do campo
  inclinado, na cor do time com a posse. Corrida é barra, passe é arco, incompleto é arco curto tracejado, penalidade
  é tracejado amarelo, chute é arco alto tracejado; recuo e turnover em vermelho. A jogada mais recente fica na
  altura da bola e as anteriores sobem; cabem as últimas 8.
- O balão da última jogada passou para baixo da bola, com a ponta para cima, para não cobrir o drive chart.
- Só com o jogo ao vivo e só do Provider: no MANUAL sai do Game State.

### 1.9 em detalhe

- O letreiro rolando saiu; no lugar, embaixo do campo, uma linha de caixas com os outros jogos da rodada (sem o do
  Featured Team): logos, placar e situação ("Q3 5:12", "INTERVALO", "FINAL"; antes do kickoff, dia e hora no fuso
  de quem compartilha a tela). O overlay busca a cada 30 s; o backend guarda a ESPN em cache por 60 s.
- Outlook de cada jogo para o Featured Team (`league_scores.outlook`): verde se o Rival está perdendo, vermelho se
  está ganhando, neutro sem Rival, empatado ou antes do kickoff. Com dois Rivais, conta o melhor colocado na
  classificação da ESPN (aproveitamento, depois seed da conferência).
- Rivais: os da divisão do Featured Team sempre; os demais marcados no `/control` (`/api/control/rivals`), gravados em
  `data/rivals.json`.
- Para o campo não perder altura demais, os espaços verticais do overlay ficaram mais enxutos e o balão da última
  jogada, mais largo (quebra menos linhas).

### 1.10 em detalhe

- Segunda tela do Gamecast, no lugar dos QBs e do campo: o relatório de lesões dos dois times (seção `injuries` do
  summary da ESPN do jogo do Featured Team, achado no placar da rodada), agrupado por status e com a parte do corpo
  em português. Placar e quadro da rodada continuam.
- O operador troca entre "Campo" e "Lesionados" no `/control` (`PUT /api/control/screen`); a troca vai ao overlay
  pelo WebSocket (mensagem `SCREEN`). Não é gravada: ao reiniciar, volta ao campo.
- Titulares e inativos do dia ficaram de fora: o depth chart da ESPN não fecha 11 por lado e não é a escalação do dia.

### 1.11 em detalhe

- Terceira tela do Gamecast, na mesma troca da 1.10 ("Classificação" no `/control`): AFC e NFC lado a lado, a
  conferência do Featured Team à direita. Em cada uma, os seeds 1 a 7 (líderes de divisão e wild cards), até
  quatro times ainda na briga e as quatro divisões, com campanha e Clincher.
- Vem da classificação da ESPN por conferência (já com os critérios de desempate), buscada junto com o placar da
  rodada a cada minuto (`GET /api/standings`). A ordem por seed também dá a ordem dentro de cada divisão.
- Cada time mostra o seu jogo da rodada: horário, placar ao vivo, V/D/E no final ou folga. Assim a tela muda assim
  que um jogo termina, mesmo antes de a ESPN atualizar campanha e seeds (o que leva alguns minutos).
- Buscas simultâneas no placar da rodada agora esperam a mesma resposta: antes, a primeira carga podia ler o cache
  ainda vazio e mostrar "Classificação indisponível".

### 1.12 em detalhe

- Quarta tela do Gamecast, na mesma troca da 1.10 ("Pré-jogo" no `/control`). Em cima, kickoff, estádio e cidade,
  gramado (natural ou sintético) e clima (°C, céu, chance de chuva e rajadas em km/h). Embaixo, cada time com a
  campanha, o card do QB na temporada e os últimos 5 jogos (V/D, adversário, casa ou fora e placar).
- Vem do summary da ESPN (`gameInfo`, `lastFiveGames`, `leaders` e a campanha do `header`), buscado a cada
  5 minutos (`GET /api/pregame`). Os QBs de cada time vêm do elenco da ESPN (menos os do IR), cada um com os
  números da temporada do overview do atleta (passes, aproveitamento, jardas, TD, INT, rating, corrida e últimos
  5 jogos).
- O card mostra o líder do time em jardas de passe. Se o titular for outro (lesão, troca), o operador escolhe o QB
  de cada time em "QBs do pré-jogo", no `/control` (`PUT /api/control/pregame-qb`); o overlay troca na hora, pela
  mensagem `PREGAME` do WebSocket. A escolha não é gravada: ao reiniciar o servidor, volta o líder em passes.
- Números no formato americano ("3,149", "120.3"), como no card dos QBs do jogo.

### 1.13 em detalhe

- Quinta tela do Gamecast, na mesma troca da 1.10 ("Probabilidade" no `/control`): a chance de vitória de cada
  time agora (número grande e barra dividida) e o gráfico do jogo inteiro, com o Featured Team em cima, as
  divisões dos quartos (e da prorrogação, se houver) e um selo "+7", "+3" na jogada de cada pontuação.
- Vem do summary que o Provider já busca (`winprobability`, cruzado com as jogadas para saber o quarto, o relógio
  e quem pontuou) e entra no Game State (`win_probability`). Assim anda com o mesmo atraso do resto do Gamecast:
  o gráfico nunca mostra uma jogada antes da TV. Antes do kickoff, mostra a projeção da ESPN (`predictor`).
- Como os QBs e o drive chart, é do Provider: no MANUAL some.
- Os marcadores de fim de quarto da ESPN vêm com placar 0-0; placar que desce é ignorado, senão a jogada seguinte
  viraria uma pontuação falsa.

### 1.14 em detalhe

- Sexta tela do Gamecast, na mesma troca da 1.10 ("Destaques" no `/control`): uma linha por categoria (passe,
  corrida, recepção, sacks, tackles), com o líder de cada time frente a frente (foto, posição, número e a linha
  de estatísticas). O maior número da linha fica em dourado.
- Vem de `leaders` no summary que o Provider já busca e entra no Game State (`Team.leaders`): no jogo, anda com o
  mesmo atraso do Gamecast. Antes do kickoff a ESPN manda os líderes da temporada, e a tela diz "Destaques da
  temporada"; com a bola rolando, "Destaques do jogo".
- Linhas traduzidas ("16 CAR" vira "16 corridas"), números no formato americano. Como os QBs, some no MANUAL.

### 1.15 em detalhe

- Dois seletores "Escuro / Claro" no `/control`: "Painel", no topo, e "Tema do Gamecast", no card do preview. São
  independentes porque o segundo muda a transmissão. O padrão dos dois continua sendo o escuro.
- O do Gamecast é do servidor (`PUT /api/control/theme`, mensagem `THEME` no WebSocket), vale para todas as telas e
  fica em `data/theme.json`: um reinício no meio da live não troca as cores. O do painel fica no navegador.
- As cores do tema são variáveis em `overlay.css` e `control.css`. Placar, campo e avisos de evento, que usam as cores
  dos times, são iguais nos dois temas.
- Os logos são a versão para fundo escuro; no claro, os que ficam sobre o fundo da página ganham um contorno.

## Fora do escopo, por enquanto

Banco de dados, Docker, deploy em servidor, autenticação, múltiplos jogos simultâneos, histórico da temporada,
fantasy, aplicativo mobile e estatísticas avançadas (além do placar, situação, última jogada e QBs).
