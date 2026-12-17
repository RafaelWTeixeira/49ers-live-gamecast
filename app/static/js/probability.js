// Tela de probabilidade de vitória: no lugar dos QBs e do campo, quando o operador escolhe no
// painel. Em cima, a chance de cada time agora; embaixo, o gráfico do jogo inteiro (Featured Team
// em cima, adversário embaixo), com as divisões dos quartos e as jogadas que valeram pontos.
// Vem do Game State (win_probability), então anda com o mesmo atraso do resto do Gamecast.
import { showLogo } from "./field.js";

const QUARTER_SECONDS = 900;
const REGULATION_SECONDS = 4 * QUARTER_SECONDS;
const OVERTIME_SECONDS = 600;
const WIDTH = 1000;
const HEIGHT = 100;

function bind(root, name) {
  return root.querySelector(`[data-bind="${name}"]`);
}

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

// "86%"; perto dos extremos, sem cravar 100% ou 0% antes da hora.
function percent(chance, final) {
  const value = chance * 100;
  if (!final && value > 99 && value < 100) return ">99%";
  if (!final && value < 1 && value > 0) return "<1%";
  return `${Math.round(value)}%`;
}

// Fim do eixo: o tempo normal ou, com prorrogação, até o fim dela.
function totalSeconds(points) {
  const last = points.at(-1)?.elapsed ?? 0;
  if (last <= REGULATION_SECONDS) return REGULATION_SECONDS;
  return REGULATION_SECONDS + Math.ceil((last - REGULATION_SECONDS) / OVERTIME_SECONDS) * OVERTIME_SECONDS;
}

const x = (elapsed, total) => (elapsed / total) * WIDTH;
const y = (chance) => (1 - chance) * HEIGHT;

function renderGrid(svg, total) {
  const grid = svg.querySelector(".probability-grid");
  const lines = [];
  const labels = [];
  const periods = [];
  for (let start = 0; start < total; ) {
    const length = start < REGULATION_SECONDS ? QUARTER_SECONDS : OVERTIME_SECONDS;
    const number = periods.length + 1;
    periods.push({ start, length, label: number <= 4 ? `${number}º Q` : number === 5 ? "Prorr." : `Prorr. ${number - 4}` });
    start += length;
  }
  for (const period of periods) {
    if (period.start > 0) {
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("class", "probability-period-line");
      line.setAttribute("x1", x(period.start, total));
      line.setAttribute("x2", x(period.start, total));
      line.setAttribute("y1", 0);
      line.setAttribute("y2", HEIGHT);
      lines.push(line);
    }
    const label = element("span", "probability-period", period.label);
    label.style.left = `${((period.start + period.length / 2) / total) * 100}%`;
    labels.push(label);
  }
  grid.replaceChildren(...lines);
  return labels;
}

function renderSeries(svg, points, total) {
  const coords = points.map((p) => `${x(p.elapsed, total).toFixed(2)},${y(p.featured).toFixed(2)}`);
  const line = coords.length ? `M${coords.join("L")}` : "";
  const area = coords.length
    ? `M${x(points[0].elapsed, total)},50L${coords.join("L")}L${x(points.at(-1).elapsed, total)},50Z`
    : "";
  svg.querySelector(".probability-line").setAttribute("d", line);
  for (const path of svg.querySelectorAll(".probability-area")) path.setAttribute("d", area);
}

// As jogadas que valeram pontos: um selo com "+7" na cor de quem pontuou.
function scoringMarks(points, total) {
  return points
    .filter((p) => p.scoring_side && p.points)
    .map((p) => {
      const mark = element("span", "probability-score", `+${p.points}`);
      mark.dataset.side = p.scoring_side;
      mark.style.left = `${(p.elapsed / total) * 100}%`;
      mark.style.top = `${(1 - p.featured) * 100}%`;
      return mark;
    });
}

export function createProbabilityScreen(section) {
  let state = null;

  function render() {
    if (!state) return;
    const probability = state.win_probability;
    const points = probability?.points ?? [];
    const final = state.phase === "FINAL";
    const current = points.at(-1)?.featured ?? probability?.pregame ?? null;

    for (const side of ["opponent", "featured"]) {
      const team = state[side];
      const block = section.querySelector(`[data-probability-team="${side}"]`);
      showLogo(bind(block, "logo"), team.abbr);
      bind(block, "name").textContent = team.name;
      const chance = current === null ? null : side === "featured" ? current : 1 - current;
      bind(block, "percent").textContent = chance === null ? "—" : percent(chance, final);
    }
    section.style.setProperty("--featured-share", current === null ? 0.5 : current);
    section.classList.toggle("is-empty", current === null);

    const pregame = probability?.pregame;
    const note =
      points.length === 0
        ? pregame != null
          ? "Projeção da ESPN antes do jogo"
          : ""
        : pregame != null
          ? `Antes do jogo: ${state.featured.abbr} ${percent(pregame, false)}`
          : "";
    bind(section, "note").textContent = note;

    const svg = section.querySelector(".probability-svg");
    const total = totalSeconds(points);
    const periodLabels = renderGrid(svg, total);
    renderSeries(svg, points, total);
    section.querySelector(".probability-marks").replaceChildren(...periodLabels, ...scoringMarks(points, total));
    bind(section, "featured-axis").textContent = `${state.featured.abbr} vence`;
    bind(section, "opponent-axis").textContent = `${state.opponent.abbr} vence`;

    const empty = bind(section, "empty");
    empty.hidden = points.length > 0;
    empty.textContent =
      current === null ? "Probabilidade de vitória indisponível" : "O gráfico começa no kickoff";
  }

  return {
    setState(newState) {
      state = newState;
      render();
    },
    // Tudo vem do Game State: não há o que buscar ao aparecer.
    setVisible(visible) {
      if (visible) render();
    },
  };
}
