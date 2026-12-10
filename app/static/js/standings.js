// Tela de classificação: AFC e NFC por seed, no lugar dos QBs e do campo, quando o operador
// escolhe no painel. Cada conferência mostra os playoffs (líderes de divisão, wild cards e quem
// ainda está na briga) e as quatro divisões. Cada time leva o seu jogo da rodada, para a tela
// ir mudando conforme os jogos terminam.
import { showLogo } from "./field.js";
import { kickoffLabel } from "./league-board.js";

const REFRESH_MS = 30 * 1000;
const PLAYOFF_SEEDS = 7;
const DIVISION_LEADERS = 4;
// Na briga: os próximos times não eliminados depois do seed 7.
const HUNT_LIMIT = 4;
const FEATURED = "SF";

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function record(team) {
  return team.ties ? `${team.wins}-${team.losses}-${team.ties}` : `${team.wins}-${team.losses}`;
}

function logo(abbr, className) {
  const img = element("img", `team-logo ${className}`);
  img.alt = "";
  showLogo(img, abbr);
  return img;
}

// O jogo da rodada do ponto de vista do time: "V 24-17", "21-17 Q3", "DOM 18:25", "FOLGA".
function gameChip(team) {
  const chip = element("span", "standings-game");
  const game = team.game;
  if (!game) {
    chip.textContent = team.bye ? "Folga" : "";
    chip.dataset.state = "bye";
    return chip;
  }
  const versus = `${game.home ? "vs" : "@"} ${game.opponent}`;
  if (game.status === "pre") {
    chip.dataset.state = "pre";
    chip.textContent = `${versus} · ${kickoffLabel(game.start)}`;
  } else if (game.status === "in") {
    chip.dataset.state = "live";
    chip.textContent = `${game.score}-${game.opponent_score} · ${game.detail ?? ""}`;
  } else {
    chip.dataset.state = game.result ?? "post";
    const letter = { W: "V", L: "D", T: "E" }[game.result] ?? "";
    chip.textContent = `${letter} ${game.score}-${game.opponent_score} ${versus}`.trim();
  }
  return chip;
}

function clincher(team) {
  const badge = element("span", "standings-clincher", team.clincher ?? "");
  badge.hidden = !team.clincher || team.clincher === "e";
  return badge;
}

function playoffRow(team) {
  const row = element("li", "standings-row");
  row.classList.toggle("standings-row--featured", team.abbr === FEATURED);
  row.append(
    element("span", "standings-seed", String(team.seed)),
    logo(team.abbr, "standings-logo"),
    element("span", "standings-name", team.name),
    clincher(team),
    element("span", "standings-record", record(team)),
    gameChip(team),
  );
  return row;
}

function groupLabel(text) {
  return element("li", "standings-group", text);
}

function playoffList(teams) {
  const list = element("ol", "standings-playoffs");
  const hunt = teams
    .slice(PLAYOFF_SEEDS)
    .filter((team) => team.clincher !== "e")
    .slice(0, HUNT_LIMIT);
  list.append(
    groupLabel("Líderes de divisão"),
    ...teams.slice(0, DIVISION_LEADERS).map(playoffRow),
    groupLabel("Wild card"),
    ...teams.slice(DIVISION_LEADERS, PLAYOFF_SEEDS).map(playoffRow),
  );
  if (hunt.length) list.append(groupLabel("Na briga"), ...hunt.map(playoffRow));
  return list;
}

function divisionBox(name, teams) {
  const box = element("div", "standings-division");
  box.append(element("span", "standings-division-name", name.split(" ")[1]));
  const list = element("ol", "standings-division-teams");
  for (const team of teams) {
    const row = element("li", "standings-division-team");
    row.classList.toggle("standings-row--featured", team.abbr === FEATURED);
    row.classList.toggle("standings-row--out", team.clincher === "e");
    row.append(
      logo(team.abbr, "standings-division-logo"),
      element("span", "standings-division-abbr", team.abbr),
      element("span", "standings-record", record(team)),
    );
    list.append(row);
  }
  box.append(list);
  return box;
}

function divisions(conference) {
  const grid = element("div", "standings-divisions");
  const byName = new Map();
  for (const team of conference.teams) {
    if (!team.division) continue;
    if (!byName.has(team.division)) byName.set(team.division, []);
    byName.get(team.division).push(team);
  }
  for (const suffix of ["East", "North", "South", "West"]) {
    const name = `${conference.abbr} ${suffix}`;
    if (byName.has(name)) grid.append(divisionBox(name, byName.get(name)));
  }
  return grid;
}

function conferenceColumn(conference) {
  const column = element("div", "standings-conference");
  column.dataset.conference = conference.abbr;
  const header = element("header", "standings-header");
  header.append(
    element("span", "standings-conference-name", conference.abbr),
    element("span", "standings-subtitle", "Panorama dos playoffs"),
  );
  const body = element("div", "standings-body");
  body.append(playoffList(conference.teams), divisions(conference));
  column.append(header, body);
  return column;
}

export function createStandingsScreen(section) {
  const columns = section.querySelector(".standings-columns");
  let timer = null;
  let current = "";

  function show(conferences) {
    const key = JSON.stringify(conferences);
    if (key === current) return;
    current = key;
    // A conferência do Featured Team à direita, como ele no placar.
    const ordered = [...conferences].sort(
      (a, b) =>
        Number(a.teams.some((t) => t.abbr === FEATURED)) -
        Number(b.teams.some((t) => t.abbr === FEATURED)),
    );
    columns.replaceChildren(
      ...(ordered.length
        ? ordered.map(conferenceColumn)
        : [element("p", "standings-empty", "Classificação indisponível")]),
    );
  }

  async function refresh() {
    try {
      const response = await fetch("/api/standings", { cache: "no-store" });
      if (response.ok) show(await response.json());
    } catch (error) {
      // Sem resposta, a tela mantém a última classificação.
      console.warn("Classificação indisponível", error);
    }
  }

  return {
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
