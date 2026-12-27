# Operação no StreamYard

Como colocar o Gamecast na live: o StreamYard compõe a cena e o Gamecast entra como compartilhamento de tela
(`docs/adr/0003`). Os dados vêm da ESPN em modo AUTO; o MANUAL é o plano B.

## Como o Gamecast se comporta na tela

- Ele é desenhado em 16:9 (1920×1080) e se ajusta ao tamanho da janela, sem cortar nada. Se a janela não for 16:9,
  sobram faixas escuras nas bordas.
- O fundo é opaco: escuro, com uma luz de estádio atrás do campo, ou claro ("Tema do Gamecast", no card do preview do
  `/control`; a troca aparece na live na hora e fica gravada). Não há áreas de câmera nem banner: câmeras e
  banners são do StreamYard.

O que aparece, de cima para baixo (visual inspirado no Game Center da NFL.com, versões 1.6 a 1.8):

- **Placar**: logo, nome e sigla de cada time, com três barras amarelas para os **timeouts** restantes (as usadas
  ficam apagadas). No centro, um cartão claro com quarto, relógio e os **pontos por quarto** (o quarto em andamento
  em vermelho; colunas de prorrogação só se houver).
- **QBs**: as estatísticas de passe de cada quarterback, com a logo do **49ers Mil Grau** no meio.
- **Campo inclinado**, com a bola, a linha de scrimmage (azul) e a do first down (amarela), e por cima o **drive
  chart**: as jogadas do drive atual na cor do time com a bola. Corrida é barra, passe é arco, incompleto é arco curto
  tracejado, penalidade é tracejado amarelo, punt e field goal são arcos altos tracejados; sack e turnover ficam em
  vermelho. A jogada mais recente fica na altura da bola e as anteriores sobem (cabem as últimas 8).
- **Última jogada**: um balão claro logo abaixo da bola, apontando para ela. Sem posse (pré-jogo, depois de um
  placar, intervalo, final), fica centralizado no alto do campo.
- **Quadro da rodada**: os outros jogos da semana numa linha de caixas (logos, placar e quarto/relógio; antes do
  kickoff, dia e hora). Jogo com Rival do 49ers fica **verde** se o Rival está perdendo e **vermelho** se está
  ganhando. Os rivais de divisão (NFC West) contam sempre; os que disputam seed ou wild card são marcados no card
  "Rivais no quadro da rodada" do `/control`, e ficam gravados para as próximas lives. Com dois rivais no mesmo jogo,
  vale o melhor colocado na classificação da ESPN. Atualiza a cada minuto, mais ou menos.
- Embaixo do quadro, posse, down & distance e posição da bola.
- **Tela de pré-jogo**: "Pré-jogo", no mesmo lugar, mostra kickoff, estádio, gramado e clima e, para cada time, a
  campanha, o QB na temporada e os últimos 5 jogos. Atualiza a cada 2 minutos. O QB de cada time começa como o
  líder em jardas de passe; se o titular for outro, troque em "QBs do pré-jogo", logo abaixo, e o Gamecast muda na
  hora. Ao reiniciar o servidor, volta o líder em passes.
- **Tela de probabilidade de vitória**: "Probabilidade", no mesmo lugar, mostra a chance de vitória de cada time
  (da ESPN) e o gráfico do jogo inteiro, com um selo em cada pontuação. Antes do kickoff, mostra a projeção da ESPN.
  Anda com o mesmo atraso do Gamecast e some no MANUAL.
- **Tela de destaques**: "Destaques", no mesmo lugar, mostra o líder de cada time em passe, corrida, recepção,
  sacks e tackles, frente a frente. Antes do kickoff, os líderes da temporada; no jogo, os do jogo, com o mesmo
  atraso do Gamecast. Some no MANUAL.
- **Tela de lesionados**: no `/control`, em "Tela do Gamecast" (card do preview), "Lesionados" troca os QBs e o
  campo pelo relatório de lesões da ESPN dos dois times (Fora, Duvidoso, Questionável, IR), com foto, posição e
  lesão; "Campo" volta. Placar e quadro da rodada continuam. Vale em AUTO e em MANUAL; ao reiniciar o servidor,
  volta para o campo. É o relatório da ESPN, não a lista oficial de inativos do dia.
- **Tela de classificação**: "Classificação", no mesmo lugar, mostra AFC e NFC (a NFC à direita) com os seeds 1 a 7,
  quem ainda está na briga e as quatro divisões. Cada time mostra o seu jogo da rodada: horário, placar ao vivo em
  amarelo, vitória em verde e derrota em vermelho. Atualiza a cada 30 segundos; campanha e seeds mudam quando a ESPN
  atualiza a classificação, alguns minutos depois do fim de cada jogo.

Timeouts, pontos por quarto e drive chart só aparecem com o jogo em andamento: no pré-jogo, no intervalo e no final
eles somem, e é normal.

Em MANUAL somem os QBs (a faixa inteira, com a logo do Mil Grau, e o campo ocupa o espaço; `docs/adr/0004`), os
timeouts, os pontos por quarto e o drive chart: só a ESPN mantém esses dados, e congelados enganariam.

## 1. Antes da live

> Quem opera a live pelo `Gamecast.exe` (sem o código) segue o `LEIA-ME.txt` que vem no `.zip`: o executável faz
> sozinho o que este passo descreve e abre o painel no navegador.

Suba o servidor com os dados da ESPN:

```powershell
.\scripts\live.ps1
```

O script roda sem `--reload` (um arquivo salvo por engano não reinicia o servidor no meio do jogo) e encontra
sozinho o jogo do 49ers em andamento ou o próximo. Se o servidor reiniciar, o Gamecast reconecta sozinho e o jogo é
retomado do snapshot.

Abra no navegador:

- `http://localhost:8000/control`: painel do operador, numa aba ou janela qualquer.
- `http://localhost:8000/overlay`: o Gamecast, numa **janela separada**, usada só para ele.

Para conferir as animações dos Game Events no StreamYard antes do jogo, abra `http://localhost:8000/overlay?demo`
numa janela à parte: ela repete todas as animações. Na live, use sempre `/overlay`, sem `?demo`.

No painel, confira:

- **AUTO** selecionado e o indicador do Provider verde, com o jogo certo (ex.: `ESPN DEN @ SF: OK`).
- **Pré-jogo** e times certos no preview.

## 2. Janela do Gamecast

- Para aproveitar a resolução toda, deixe a janela em tela cheia (F11), de preferência num monitor 16:9. Numa janela
  comum também funciona, mas sobram faixas nas bordas.
- Não use essa janela para mais nada. O compartilhamento mostra exatamente o que estiver nela.

## 3. Compartilhar no StreamYard

No estúdio do StreamYard:

1. **Compartilhar tela** → escolha a **janela** ou a **aba** do Gamecast.
2. Não compartilhe o áudio da aba: o Gamecast não tem som.
3. Use o layout com a **tela compartilhada grande e as câmeras numa faixa ao lado** (2 ou 3 câmeras).
4. Coloque o banner ("Deixa o like e se inscreva") pelos banners do StreamYard.
5. Desligue os elementos do StreamYard que cobririam o Gamecast, como nomes sobre a tela.

A resolução do compartilhamento depende do plano do StreamYard.

## 4. Durante a live

**Lado do campo.** No kickoff, compare o campo do Gamecast com a TV. Se o 49ers estiver defendendo o lado oposto,
clique em **⇄ Inverter lado do campo** (no card do preview; funciona em AUTO). As trocas do 1º para o 2º quarto e do
3º para o 4º são automáticas. No intervalo e na prorrogação os lados são escolhidos de novo: o painel mostra um
aviso amarelo para conferir com a TV. Inverta se precisar ou clique em **Está certo**.

**AUTO (normal).** A ESPN atualiza placar, timeouts, pontos por quarto, relógio, situação, drive chart, última
jogada, QBs e eventos sozinha.

- O placar e a situação chegam primeiro. As estatísticas dos QBs podem chegar alguns segundos depois e, às vezes,
  com até um minuto de atraso.
- O Gamecast segue a ESPN, que mostra cada jogada cerca de 30 a 60 segundos depois de ela acontecer (medido no
  DEN @ SF). É normal o Gamecast ficar atrás da TV.
- **Atraso.** Se o Gamecast estiver adiantando o que a transmissão mostra, coloque os segundos no campo **Atraso**
  (topo do painel) e clique em **Aplicar**. Vale na hora e só segura a ESPN; as ações do painel continuam
  instantâneas. Ao lado aparece **Atraso ativo: Ns** (e quantas jogadas estão na fila) ou **Sem atraso**. Se o
  servidor reiniciar, o atraso volta a 0: aplique de novo.

**Quando passar para MANUAL.** Use quando:

- o indicador do Provider ficar vermelho ("falhando") por mais de alguns segundos;
- o jogo ficar travado ou visivelmente errado.

Em MANUAL você edita o placar, a situação e os eventos pelo painel. Somem do Gamecast os QBs (com a logo do Mil
Grau), os timeouts, os pontos por quarto e o drive chart. Quando a ESPN voltar, clique em **AUTO**: o Provider assume
de novo e tudo volta.

**Correções.** Em AUTO não é possível editar o jogo. Para corrigir algo, passe para MANUAL, corrija e volte para
AUTO quando a ESPN alcançar.

## 5. Depois do jogo

As respostas da ESPN ficam gravadas em `data/recordings/<id do jogo>/`. Guarde essa pasta: ela serve para reproduzir
o jogo e ajustar o Provider.

## 6. Checklist

- [ ] `.\scripts\live.ps1` rodando
- [ ] Painel em AUTO, com `ESPN <jogo>: OK`
- [ ] Times e fase conferidos no preview
- [ ] Janela do Gamecast dedicada e em tela cheia
- [ ] Compartilhamento ativo, layout com câmeras ao lado e banner configurado no StreamYard
- [ ] No kickoff: lado do campo conferido com a TV
- [ ] Prévia do StreamYard mostrando o Gamecast inteiro e legível (placar, linescore no centro e drive chart)
