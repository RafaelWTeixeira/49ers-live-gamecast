import { toScreenPercent } from "./field.js";

const SVG_NS = "http://www.w3.org/2000/svg";

// Só as últimas jogadas cabem acima da bola; as mais antigas do drive saem do desenho.
const MAX_PLAYS = 8;
// Alturas em % do campo (viewBox 0–100): a jogada mais recente fica na altura da bola
// (field.css, .ball { top: 42% }) e as anteriores sobem, uma faixa por jogada.
const NEWEST_LANE = 42;
const TOP_LANE = 4;
const MAX_LANE_STEP = 8;
// O passe incompleto não anda: vira um arco curto, tracejado, para a frente.
const INCOMPLETE_YARDS = 6;

let lastDrawnKey = null;

function el(name, attrs) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

// Arco de x1 a x2 com o topo `height` acima da faixa; corrida e penalidade ficam retas.
function playPath(kind, x1, x2, y, height) {
  if (kind === "run" || kind === "penalty" || kind === "turnover") return `M ${x1} ${y} L ${x2} ${y}`;
  return `M ${x1} ${y} Q ${(x1 + x2) / 2} ${y - height * 2} ${x2} ${y}`;
}

// Recuo: corrida ou sack que terminou atrás de onde começou.
function isLoss(play, attackSign) {
  return play.kind === "run" && (play.end - play.start) * attackSign < 0;
}

function drawPlay(svg, play, { y, step, direction, attackSign, newest }) {
  let { start, end } = play;
  if (play.kind === "incomplete") end = start + attackSign * INCOMPLETE_YARDS;
  const x1 = toScreenPercent(start, direction);
  const x2 = toScreenPercent(Math.min(Math.max(end, 0), 100), direction);
  // Arcos altos, como no Game Center da NFL.com: podem passar por cima das faixas de cima.
  const height = play.kind === "kick" ? step * 2.6 : step * 1.8;
  const d = playPath(play.kind, x1, x2, y, height);

  const classes = ["drive-play", `drive-play--${play.kind}`];
  if (isLoss(play, attackSign)) classes.push("drive-play--loss");
  if (newest) classes.push("drive-play--newest");

  const group = el("g", { class: classes.join(" ") });
  // Contorno claro por baixo, para a cor do time aparecer sobre o gramado.
  group.append(el("path", { class: "drive-play-outline", d, "vector-effect": "non-scaling-stroke" }));
  group.append(el("path", { class: "drive-play-line", d, pathLength: 1, "vector-effect": "non-scaling-stroke" }));
  // Ponto onde a jogada terminou.
  if (play.kind !== "incomplete") {
    group.append(el("path", { class: "drive-play-end", d: `M ${x2} ${y} L ${x2} ${y}`, "vector-effect": "non-scaling-stroke" }));
  }
  svg.append(group);
}

/*
 * Drive chart: as jogadas do Drive em andamento sobre o campo, na cor do time com a posse.
 * Corrida é uma barra, passe completo é um arco, chute é um arco alto e tracejado. Fica dentro
 * do .playing-field, então ganha a mesma inclinação do campo sem conta nenhuma.
 */
export function renderDriveChart(svg, state) {
  const drive = state.drive;
  const plays = drive ? drive.plays.slice(-MAX_PLAYS) : [];

  // SVGElement não tem a propriedade `hidden` (é de HTMLElement): só o atributo funciona.
  svg.toggleAttribute("hidden", plays.length === 0);
  svg.dataset.side = drive?.team ?? "";
  if (plays.length === 0) {
    svg.replaceChildren();
    lastDrawnKey = null;
    return;
  }

  // O Featured Team ataca rumo à Yardline 100; o Opponent, rumo à 0.
  const attackSign = drive.team === "featured" ? 1 : -1;
  const step = plays.length > 1 ? Math.min(MAX_LANE_STEP, (NEWEST_LANE - TOP_LANE) / (plays.length - 1)) : MAX_LANE_STEP;

  svg.replaceChildren();
  plays.forEach((play, i) => {
    const lanesAbove = plays.length - 1 - i;
    drawPlay(svg, play, {
      y: NEWEST_LANE - lanesAbove * step,
      step,
      direction: state.field_direction,
      attackSign,
      newest: lanesAbove === 0,
    });
  });

  // A jogada nova é desenhada com animação só quando chega, não a cada atualização do estado.
  const key = `${drive.team}:${drive.plays.length}:${JSON.stringify(plays.at(-1))}`;
  svg.classList.toggle("is-new-play", key !== lastDrawnKey);
  lastDrawnKey = key;
}
