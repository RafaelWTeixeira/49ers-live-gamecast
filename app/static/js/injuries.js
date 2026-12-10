// Tela de lesionados: no lugar dos QBs e do campo, quando o operador escolhe no painel.
// Adversário à esquerda e Featured Team à direita, como no placar.
import { showLogo } from "./field.js";

const REFRESH_MS = 2 * 60 * 1000;
// Até aqui por time, uma coluna; até ROOMY_LIMIT, duas colunas com foto; acima, linhas
// compactas sem foto; acima de COMPACT_LIMIT, "+N".
const SINGLE_COLUMN_LIMIT = 7;
const ROOMY_LIMIT = 16;
const COMPACT_LIMIT = 24;

const STATUS_LABELS = {
  OUT: "Fora",
  DOUBTFUL: "Duvidoso",
  QUESTIONABLE: "Questionável",
  IR: "IR",
  PUP: "PUP",
  SUSPENDED: "Suspenso",
  OTHER: "Outro",
};

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function playerRow(player) {
  const row = element("li", "injury-player");

  const photo = element("img", "injury-photo");
  photo.alt = "";
  if (player.headshot) {
    photo.src = player.headshot;
    photo.onerror = () => (photo.style.visibility = "hidden");
  } else {
    photo.style.visibility = "hidden";
  }

  const who = element("div", "injury-who");
  who.append(element("span", "injury-name", player.name));
  const meta = [player.position, player.jersey && `#${player.jersey}`, player.injury].filter(Boolean);
  who.append(element("span", "injury-meta", meta.join(" · ")));

  const status = element("span", "injury-status", STATUS_LABELS[player.status] ?? player.status);
  status.dataset.status = player.status;

  row.append(photo, who, status);
  return row;
}

function renderTeam(column, team, players) {
  showLogo(column.querySelector('[data-bind="logo"]'), team.abbr);
  column.querySelector('[data-bind="name"]').textContent = team.name;
  column.querySelector('[data-bind="count"]').textContent =
    players === null ? "" : players.length === 1 ? "1 jogador" : `${players.length} jogadores`;

  const list = column.querySelector(".injury-list");
  const count = players?.length ?? 0;
  column.dataset.density =
    count > ROOMY_LIMIT ? "compact" : count > SINGLE_COLUMN_LIMIT ? "roomy" : "single";
  if (players === null) {
    list.replaceChildren(element("li", "injury-empty", "Relatório de lesões indisponível"));
  } else if (players.length === 0) {
    list.replaceChildren(element("li", "injury-empty", "Nenhum jogador no relatório de lesões"));
  } else {
    const shown = players.length > COMPACT_LIMIT ? players.slice(0, COMPACT_LIMIT - 1) : players;
    const rows = shown.map(playerRow);
    if (shown.length < players.length) {
      rows.push(element("li", "injury-more", `+${players.length - shown.length} jogadores`));
    }
    list.replaceChildren(...rows);
  }
}

export function createInjuryScreen(section) {
  let report = null; // null: ainda sem resposta da ESPN
  let state = null;
  let timer = null;

  function render() {
    if (!state) return;
    for (const side of ["opponent", "featured"]) {
      const team = state[side];
      const entry = report?.find((t) => t.abbr === team.abbr);
      const players = report === null ? null : entry?.players ?? [];
      renderTeam(section.querySelector(`[data-injury-team="${side}"]`), team, players);
    }
  }

  async function refresh() {
    try {
      const response = await fetch("/api/injuries", { cache: "no-store" });
      if (response.ok) {
        report = await response.json();
        render();
      }
    } catch (error) {
      // Sem resposta, a tela mantém o último relatório.
      console.warn("Relatório de lesões indisponível", error);
    }
  }

  return {
    setState(newState) {
      state = newState;
      render();
    },
    // Só busca enquanto a tela está à mostra.
    setVisible(visible) {
      clearInterval(timer);
      timer = null;
      if (!visible) return;
      refresh();
      timer = setInterval(refresh, REFRESH_MS);
    },
  };
}
