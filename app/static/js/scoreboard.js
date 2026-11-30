import { showLogo } from "./field.js";

const PHASE_LABELS = {
  PRE_GAME: "Pré-jogo",
  LIVE: "Ao vivo",
  HALFTIME: "Intervalo",
  FINAL: "Final",
};

export function quarterLabel(quarter) {
  return quarter >= 5 ? "OT" : `Q${quarter}`;
}

// Placar anterior de cada lado: quando sobe, o número salta e a caixa do time pisca.
const lastScores = {};

function bind(root, name) {
  return root.querySelector(`[data-bind="${name}"]`);
}

// Recomeça a animação da classe, mesmo que ela já esteja aplicada.
function replay(el, className) {
  el.classList.remove(className);
  void el.offsetWidth;
  el.classList.add(className);
}

// Três marcas; as dos timeouts já usados ficam apagadas. Sem dado do Provider, somem.
function renderTimeouts(el, left) {
  el.hidden = left === null || left === undefined;
  [...el.children].forEach((mark, i) => mark.classList.toggle("is-used", i >= left));
}

const REGULATION_PERIODS = 4;

function periodLabel(n) {
  if (n <= REGULATION_PERIODS) return String(n);
  return n === REGULATION_PERIODS + 1 ? "OT" : `OT${n - REGULATION_PERIODS}`;
}

function cell(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}

/*
 * Pontos por quarto, Opponent em cima (como no placar, à esquerda) e Featured Team embaixo.
 * Os quatro quartos aparecem sempre; os que não começaram ficam vazios. Prorrogação só se houver.
 */
function renderLinescore(table, state) {
  const rows = ["opponent", "featured"].map((side) => state[side]);
  const periods = Math.max(REGULATION_PERIODS, ...rows.map((team) => team.linescores.length));
  const hasData = rows.some((team) => team.linescores.length > 0);

  table.hidden = !hasData;
  table.closest(".game-clock").classList.toggle("has-linescore", hasData);
  if (!hasData) return;

  const head = document.createElement("tr");
  head.append(cell("th", ""));
  for (let n = 1; n <= periods; n++) {
    head.append(cell("th", periodLabel(n), n === state.quarter && state.phase === "LIVE" ? "is-current" : ""));
  }

  const body = rows.map((team) => {
    const row = document.createElement("tr");
    row.append(cell("th", team.abbr));
    for (let n = 1; n <= periods; n++) row.append(cell("td", team.linescores[n - 1] ?? ""));
    return row;
  });

  table.replaceChildren(head, ...body);
}

function renderTeam(el, team, side, hasPossession) {
  bind(el, "abbr").textContent = team.abbr;
  bind(el, "name").textContent = team.name;
  showLogo(bind(el, "logo"), team.abbr);
  bind(el, "score").textContent = team.score;
  el.classList.toggle("has-possession", hasPossession);
  renderTimeouts(bind(el, "timeouts"), team.timeouts);

  if (lastScores[side] !== undefined && team.score > lastScores[side]) {
    replay(bind(el, "score"), "score-pop");
    replay(el, "is-scoring");
  }
  lastScores[side] = team.score;
}

export function renderScoreboard(root, state) {
  for (const side of ["featured", "opponent"]) {
    const el = root.querySelector(`[data-team="${side}"]`);
    renderTeam(el, state[side], side, state.possession === side);
  }

  const phase = bind(root, "phase");
  phase.textContent = PHASE_LABELS[state.phase];
  phase.dataset.phase = state.phase;

  bind(root, "quarter").textContent = quarterLabel(state.quarter);
  bind(root, "clock").textContent = state.clock;
  renderLinescore(root.querySelector(".linescore"), state);
}
