// Quadro da rodada: os outros jogos da NFL embaixo do campo, cada um pintado pelo Outlook
// (verde: bom para o Featured Team; vermelho: ruim). O backend decide o Outlook pelos Rivais.
import { showLogo } from "./field.js";

const REFRESH_MS = 30 * 1000;

const WEEKDAYS = ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SÁB"];

// Kickoff no fuso de quem compartilha a tela: "DOM 18:25".
export function kickoffLabel(iso) {
  const date = iso ? new Date(iso) : null;
  if (!date || Number.isNaN(date.getTime())) return "";
  const time = date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return `${WEEKDAYS[date.getDay()]} ${time}`;
}

function teamRow(team, game) {
  const row = document.createElement("div");
  row.className = "board-team";
  // No final, o perdedor fica apagado.
  const decided = game.away.winner || game.home.winner;
  row.classList.toggle("board-team--lost", game.status === "post" && decided && !team.winner);

  const logo = document.createElement("img");
  logo.className = "board-logo";
  logo.alt = team.abbr;
  showLogo(logo, team.abbr);

  const score = document.createElement("span");
  score.className = "board-score";
  score.textContent = game.status === "pre" ? "" : String(team.score ?? 0);

  row.append(logo, score);
  return row;
}

function gameCard(game) {
  const card = document.createElement("article");
  card.className = "board-game";
  card.dataset.outlook = game.outlook ?? "neutral";
  card.dataset.status = game.status;

  const detail = document.createElement("span");
  detail.className = "board-detail";
  detail.textContent = game.status === "pre" ? kickoffLabel(game.start) : game.detail ?? "";

  card.append(teamRow(game.away, game), teamRow(game.home, game), detail);
  return card;
}

export function startLeagueBoard(board) {
  let current = "";

  function show(games) {
    const key = JSON.stringify(games);
    board.hidden = games.length === 0;
    if (key === current) return;
    current = key;
    board.style.setProperty("--board-games", games.length);
    board.replaceChildren(...games.map(gameCard));
  }

  async function refresh() {
    try {
      const response = await fetch("/api/league-scores", { cache: "no-store" });
      if (response.ok) show(await response.json());
    } catch (error) {
      // Sem resposta, o quadro mantém o último placar.
      console.warn("Placar da rodada indisponível", error);
    }
  }

  refresh();
  setInterval(refresh, REFRESH_MS);
}
