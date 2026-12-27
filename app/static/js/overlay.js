import { renderDriveChart } from "./drive-chart.js";
import { createEventPresenter, EVENT_KINDS, eventPoints } from "./events.js";
import { renderField } from "./field.js";
import { createInjuryScreen } from "./injuries.js";
import { createLeadersScreen } from "./leaders.js";
import { renderLastPlay } from "./last-play.js";
import { startLeagueBoard } from "./league-board.js";
import { createPregameScreen } from "./pregame.js";
import { createProbabilityScreen } from "./probability.js";
import { renderQuarterbacks } from "./quarterbacks.js";
import { renderScoreboard } from "./scoreboard.js";
import { createStandingsScreen } from "./standings.js";
import { connectGameUpdates } from "./websocket.js";

const root = document.querySelector(".overlay");
const events = createEventPresenter(root);
const injuries = createInjuryScreen(root.querySelector(".injuries"));
const standings = createStandingsScreen(root.querySelector(".standings"));
const pregame = createPregameScreen(root.querySelector(".pregame"));
const probability = createProbabilityScreen(root.querySelector(".probability"));
const leaders = createLeadersScreen(root.querySelector(".leaders"));
let currentState = null;

const CANVAS_WIDTH = 1920;
const CANVAS_HEIGHT = 1080;

// Encaixa o canvas de 1920×1080 na janela compartilhada, mantendo 16:9.
function fitToWindow() {
  const scale = Math.min(innerWidth / CANVAS_WIDTH, innerHeight / CANVAS_HEIGHT);
  root.style.setProperty("--scale", scale);
}

function bind(name) {
  return root.querySelector(`[data-bind="${name}"]`);
}

function ordinal(n) {
  return { 1: "1st", 2: "2nd", 3: "3rd", 4: "4th" }[n];
}

function renderSituation(state) {
  const team = state[state.possession];
  root.classList.toggle("no-possession", !team);
  if (!team) return;

  bind("possession").textContent = `${team.abbr} com a bola`;
  bind("down").textContent = `${ordinal(state.down)} & ${state.goal_to_go ? "Goal" : state.distance}`;
  bind("spot").textContent = state.field_position_label;
}

export function render(state) {
  currentState = state;
  root.style.setProperty("--opp-primary", state.opponent.primary_color);
  root.style.setProperty("--opp-secondary", state.opponent.secondary_color);

  renderScoreboard(root, state);
  renderQuarterbacks(root, state);
  renderField(root.querySelector(".field"), state);
  renderDriveChart(root.querySelector(".drive-chart"), state);
  renderSituation(state);
  renderLastPlay(root.querySelector(".field-area"), state);
  injuries.setState(state);
  pregame.setState(state);
  probability.setState(state);
  leaders.setState(state);
}

// Campo, pré-jogo, probabilidade, destaques, lesionados ou classificação, como o operador escolheu
// no painel.
const SCREENS = { pregame, probability, leaders, injuries, standings };

function showScreen(screen) {
  for (const [name, view] of Object.entries(SCREENS)) {
    const visible = screen === name;
    root.classList.toggle(`screen-${name}`, visible);
    root.querySelector(`.${name}`).hidden = !visible;
    view.setVisible(visible);
  }
  // O campo volta a aparecer: o balão da última jogada precisa medir de novo.
  if (screen === "field" && currentState) {
    renderLastPlay(root.querySelector(".field-area"), currentState);
  }
}

// /overlay?demo repete as animações de todos os Game Events (ou ?demo=TOUCHDOWN, só uma),
// alternando os times, para conferir no StreamYard antes da live. Pontos sobem só na tela.
const DEMO_GAP_MS = 1200;

function startDemo(only) {
  const kinds = only ? [only] : EVENT_KINDS;
  let step = 0;

  function next() {
    if (!currentState) return setTimeout(next, 500);
    const kind = kinds[step % kinds.length];
    const side = step % 2 === 0 ? "featured" : "opponent";
    step += 1;
    const points = eventPoints(kind);
    if (points) {
      const team = currentState[side];
      render({ ...currentState, [side]: { ...team, score: team.score + points } });
    }
    events.show({ kind, side }, currentState);
    setTimeout(next, DEMO_GAP_MS + (kind === "TOUCHDOWN" ? 5600 : 4000));
  }

  next();
}

fitToWindow();
addEventListener("resize", fitToWindow);
startLeagueBoard(root.querySelector(".league-board"));

const demo = new URLSearchParams(location.search).get("demo");
if (demo !== null) startDemo(demo.toUpperCase() || null);

// Sem conexão, o overlay mantém o último estado na tela: nada de aviso de erro na live.
connectGameUpdates({
  onState: render,
  onEvent: (event) => events.show(event, currentState),
  onScreen: showScreen,
  // Claro ou escuro, como o operador escolheu no painel (cores em overlay.css).
  onTheme: (theme) => (document.documentElement.dataset.theme = theme),
  // O operador trocou um QB do pré-jogo no painel.
  onPregame: () => pregame.reload(),
  onStatus: (status) => {
    if (status === "disconnected") console.warn("Gamecast desconectado; tentando reconectar…");
  },
});
