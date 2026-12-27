import { logoUrl } from "./field.js";
import { connectGameUpdates } from "./websocket.js";

const STATUS_POLL_MS = 3000;
const TOAST_MS = 3500;

const EVENT_NAMES = {
  TOUCHDOWN: "Touchdown",
  FIELD_GOAL: "Field goal",
  EXTRA_POINT: "Extra point",
  TWO_POINT_CONVERSION: "Conversão de 2",
  SAFETY: "Safety",
  TURNOVER: "Turnover",
  TIMEOUT: "Timeout",
  FLAG: "Flag",
};

const form = document.querySelector('[data-form="game"]');
const fields = form.elements;
const delayForm = document.querySelector('[data-form="delay"]');

let currentState = null;
let mode = null;
let dirty = false;
let delayDirty = false;

function bindAll(name) {
  return document.querySelectorAll(`[data-bind="${name}"]`);
}

function bindOne(name) {
  return document.querySelector(`[data-bind="${name}"]`);
}

// ---------- Comunicação com o backend ----------

function errorMessage(data, status) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc.slice(1).join(".") || "jogo"}: ${d.msg}`).join("; ");
  }
  return `Erro ${status}`;
}

async function api(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorMessage(data, response.status));
  return data;
}

let toastTimer = null;

function toast(message, kind = "ok") {
  const el = bindOne("toast");
  el.textContent = message;
  el.dataset.kind = kind;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), TOAST_MS);
}

async function run(action, successMessage) {
  try {
    await action();
    if (successMessage) toast(successMessage);
  } catch (error) {
    toast(error.message, "error");
  } finally {
    refreshControl();
  }
}

// ---------- Posição da bola: Yardline <-> "campo de X, jarda N" ----------

function toSpot(yardline) {
  if (yardline === null) return { side: "featured", yard: "" };
  return yardline <= 50
    ? { side: "featured", yard: yardline }
    : { side: "opponent", yard: 100 - yardline };
}

function toYardline(side, yard) {
  return side === "featured" ? yard : 100 - yard;
}

// ---------- Formulário ----------

function setDirty(value) {
  dirty = value;
  bindOne("dirty-note").hidden = !value;
}

function renderTeams(state) {
  for (const side of ["featured", "opponent"]) {
    const abbr = state[side].abbr;
    bindAll(`${side}-abbr`).forEach((el) => (el.textContent = abbr));
    bindAll(`${side}-option`).forEach((el) => (el.textContent = abbr));
  }
  const where = state.field_direction === "left" ? "à esquerda" : "à direita";
  bindOne("field-direction").textContent = `${state.featured.abbr} defende ${where}`;
}

function fillForm(state) {
  fields.featured_score.value = state.featured.score;
  fields.opponent_score.value = state.opponent.score;
  fields.phase.value = state.phase;
  fields.quarter.value = String(state.quarter);
  fields.clock.value = state.clock;
  fields.possession.value = state.possession ?? "";
  fields.down.value = state.down ?? "";
  fields.distance.value = state.distance ?? "";

  const spot = toSpot(state.yardline);
  fields.spot_side.value = spot.side;
  fields.spot_yard.value = spot.yard;

  fields.last_play_description.value = state.last_play?.description ?? "";
  fields.last_play_yards.value = state.last_play?.yards ?? "";
  setDirty(false);
}

function numberOrNull(value) {
  return value === "" ? null : Number(value);
}

// Monta os campos de entrada do Game State (sem os derivados, que o backend calcula).
function readForm() {
  const yard = numberOrNull(fields.spot_yard.value);
  const description = fields.last_play_description.value.trim();
  return {
    phase: fields.phase.value,
    quarter: Number(fields.quarter.value),
    clock: fields.clock.value.trim(),
    featured: { ...currentState.featured, score: Number(fields.featured_score.value) },
    opponent: { ...currentState.opponent, score: Number(fields.opponent_score.value) },
    home_team: currentState.home_team,
    possession: fields.possession.value || null,
    yardline: yard === null ? null : toYardline(fields.spot_side.value, yard),
    down: numberOrNull(fields.down.value),
    distance: numberOrNull(fields.distance.value),
    opening_field_direction: currentState.opening_field_direction,
    second_half_field_direction: currentState.second_half_field_direction,
    overtime_field_direction: currentState.overtime_field_direction,
    last_play: description
      ? { description, yards: numberOrNull(fields.last_play_yards.value) }
      : null,
  };
}

// Períodos que começam com os lados escolhidos de novo: o 2º tempo e a prorrogação.
const FIELD_CHECK_PERIODS = { 3: "Começou o 2º tempo", 5: "Começou a prorrogação" };

function checkFieldDirection(previous, state) {
  const label = FIELD_CHECK_PERIODS[state.quarter];
  if (!previous || !label || previous.quarter >= state.quarter) return;
  bindOne("field-check-text").textContent =
    `${label}: confira com a TV o lado do campo. ${state.featured.abbr} defende ` +
    `${state.field_direction === "left" ? "à esquerda" : "à direita"}.`;
  bindOne("field-check").hidden = false;
}

function onState(state) {
  checkFieldDirection(currentState, state);
  const featuredChanged = currentState?.featured.abbr !== state.featured.abbr;
  currentState = state;
  renderTeams(state);
  if (featuredChanged) renderRivals();
  // Não atropela o que o operador está digitando.
  if (!dirty) fillForm(state);
}

// ---------- Control Mode e status ----------

function renderControl(status) {
  mode = status.mode;
  document.body.dataset.mode = mode;
  document.querySelectorAll("[data-mode]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
  });
  document.querySelectorAll("[data-manual-only]").forEach((el) => {
    el.disabled = mode !== "MANUAL";
  });
  document.querySelector('[data-action="undo"]').disabled = mode !== "MANUAL" || !status.can_undo;

  bindOne("mode-hint").textContent =
    mode === "MANUAL"
      ? "Modo MANUAL: você controla o jogo. O Provider está sendo ignorado."
      : "Modo AUTO: o Provider controla o jogo. Mude para MANUAL para editar.";

  const pill = document.querySelector('[data-status="provider"]');
  const { name, healthy, last_error: lastError, last_success_at: lastSuccess } = status.provider;
  pill.dataset.state = healthy ? "ok" : lastError ? "error" : "";
  pill.textContent = `${name}: ${healthy ? "OK" : lastError ? "falhando" : "aguardando"}`;
  pill.title = lastError ?? (lastSuccess ? `Última resposta: ${lastSuccess}` : "");

  // Um servidor de versão anterior não tem atraso: o controle some.
  delayForm.hidden = !status.delay;
  if (status.delay) renderDelay(status.delay);

  if (mode !== "MANUAL" && dirty && currentState) fillForm(currentState);
}

function renderDelay({ seconds, pending }) {
  // Não atropela o valor digitado e ainda não aplicado.
  if (!delayDirty) delayForm.elements.seconds.value = seconds;
  const pill = document.querySelector('[data-status="delay"]');
  pill.dataset.state = seconds > 0 ? "warn" : "";
  pill.textContent = seconds > 0 ? `Atraso ativo: ${seconds}s` : "Sem atraso";
  if (seconds > 0 && mode === "AUTO" && pending > 0) pill.textContent += ` · ${pending} na fila`;
  bindOne("delay-pending").textContent = delayDirty ? "valor digitado ainda não aplicado" : "";
}

async function refreshControl() {
  try {
    renderControl(await api("GET", "/api/control"));
  } catch (error) {
    console.error("Falha ao ler o status do controle:", error);
  }
}

function requireCleanForm() {
  if (!dirty) return true;
  toast("Envie ou descarte as alterações do formulário antes.", "error");
  return false;
}

// ---------- Ações ----------

document.querySelectorAll("[data-mode]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = button.dataset.mode;
    if (target === mode) return;
    if (target === "AUTO" && dirty && !confirm("Descartar as alterações não enviadas?")) return;
    run(
      () => api("PUT", "/api/control/mode", { mode: target }),
      target === "MANUAL" ? "Modo MANUAL: você controla o jogo." : "Modo AUTO: o Provider assumiu.",
    );
  });
});

form.addEventListener("input", () => setDirty(true));

form.addEventListener("submit", (submit) => {
  submit.preventDefault();
  if (!currentState || !form.reportValidity()) return;
  run(async () => {
    await api("PUT", "/api/control/game", readForm());
    setDirty(false);
  }, "Jogo atualizado.");
});

document.querySelector('[data-action="discard"]').addEventListener("click", () => {
  if (currentState) fillForm(currentState);
});

document.querySelectorAll("[data-event]").forEach((button) => {
  button.addEventListener("click", () => {
    if (!requireCleanForm()) return;
    const side = button.closest("[data-side]").dataset.side;
    const kind = button.dataset.event;
    const team = currentState?.[side]?.abbr ?? side;
    run(
      () => api("POST", "/api/control/events", { kind, side }),
      `${EVENT_NAMES[kind]} ${team} registrado.`,
    );
  });
});

document.querySelector('[data-action="undo"]').addEventListener("click", () => {
  if (!requireCleanForm()) return;
  run(() => api("POST", "/api/control/undo"), "Última alteração desfeita.");
});

document.querySelectorAll('[data-action="flip-field"]').forEach((button) => {
  button.addEventListener("click", () => {
    if (mode === "MANUAL" && !requireCleanForm()) return;
    bindOne("field-check").hidden = true;
    run(() => api("POST", "/api/control/flip-field"), "Lado do campo invertido.");
  });
});

delayForm.addEventListener("submit", (submit) => {
  submit.preventDefault();
  if (!delayForm.reportValidity()) return;
  const seconds = Number(delayForm.elements.seconds.value);
  run(async () => {
    await api("PUT", "/api/control/delay", { seconds });
    delayDirty = false;
  }, seconds ? `Atraso de ${seconds}s.` : "Sem atraso.");
});

delayForm.addEventListener("input", () => (delayDirty = true));

document.querySelector('[data-action="field-check-ok"]').addEventListener("click", () => {
  bindOne("field-check").hidden = true;
});

// ---------- Tela do Gamecast ----------

const SCREEN_NAMES = {
  field: "Campo",
  pregame: "Pré-jogo",
  probability: "Probabilidade de vitória",
  leaders: "Destaques",
  injuries: "Lesionados",
  standings: "Classificação",
};
let screen = null;

function renderScreen(value) {
  screen = value;
  document.querySelectorAll("[data-screen]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.screen === value));
  });
}

document.querySelectorAll("[data-screen]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = button.dataset.screen;
    if (target === screen) return;
    run(async () => {
      renderScreen((await api("PUT", "/api/control/screen", { screen: target })).screen);
    }, `Gamecast mostrando: ${SCREEN_NAMES[target]}.`);
  });
});

// ---------- Tema: claro ou escuro ----------

const THEME_NAMES = { dark: "escuro", light: "claro" };
const PANEL_THEME_KEY = "gamecast-panel-theme";
let gamecastTheme = null;

function pressTheme(attribute, value) {
  document.querySelectorAll(`[${attribute}]`).forEach((button) => {
    button.setAttribute("aria-pressed", String(button.getAttribute(attribute) === value));
  });
}

// O do Gamecast é do servidor: muda a transmissão.
function renderGamecastTheme(value) {
  gamecastTheme = value;
  pressTheme("data-gamecast-theme", value);
}

document.querySelectorAll("[data-gamecast-theme]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = button.dataset.gamecastTheme;
    if (target === gamecastTheme) return;
    run(async () => {
      renderGamecastTheme((await api("PUT", "/api/control/theme", { theme: target })).theme);
    }, `Gamecast no modo ${THEME_NAMES[target]}.`);
  });
});

// O do painel é só deste navegador; control.html já o aplica antes de desenhar a página.
function setPanelTheme(value) {
  document.documentElement.dataset.theme = value;
  pressTheme("data-panel-theme", value);
}

document.querySelectorAll("[data-panel-theme]").forEach((button) => {
  button.addEventListener("click", () => {
    setPanelTheme(button.dataset.panelTheme);
    try {
      localStorage.setItem(PANEL_THEME_KEY, button.dataset.panelTheme);
    } catch {
      // Navegador sem armazenamento: o tema vale até recarregar.
    }
  });
});

setPanelTheme(document.documentElement.dataset.theme === "light" ? "light" : "dark");

// ---------- QBs do pré-jogo ----------

const PREGAME_REFRESH_MS = 2 * 60 * 1000;
const qbSelects = [...document.querySelectorAll("[data-pregame-qb]")];

function qbOption(qb) {
  const s = qb.season;
  const numbers = s ? ` (${s.yards.toLocaleString("en-US")} jds, ${s.touchdowns} TD)` : "";
  return new Option(`${qb.jersey ? `#${qb.jersey} ` : ""}${qb.name}${numbers}`, qb.id);
}

// Adversário à esquerda e Featured Team à direita, como no overlay; sem pré-jogo, desabilitado.
function renderPregameQbs(pregame) {
  const teams = pregame?.teams ?? [];
  const featured = teams.findIndex((t) => t.abbr === currentState?.featured.abbr);
  const ordered = featured === 0 ? [...teams].reverse() : teams;
  qbSelects.forEach((select, index) => {
    const team = ordered[index];
    select.closest("label").querySelector('[data-bind="pregame-qb-abbr"]').textContent = team?.abbr ?? "—";
    select.dataset.abbr = team?.abbr ?? "";
    select.replaceChildren(...(team?.quarterbacks ?? []).map(qbOption));
    select.value = team?.quarterback?.id ?? "";
    select.disabled = !team || team.quarterbacks.length < 2;
  });
}

async function loadPregameQbs() {
  try {
    renderPregameQbs(await api("GET", "/api/pregame"));
  } catch {
    renderPregameQbs(null);
  }
}

qbSelects.forEach((select) => {
  select.addEventListener("change", () => {
    const name = select.selectedOptions[0]?.textContent.replace(/ \(.*\)$/, "");
    run(async () => {
      const body = { abbr: select.dataset.abbr, athlete_id: select.value };
      renderPregameQbs(await api("PUT", "/api/control/pregame-qb", body));
    }, `QB do pré-jogo (${select.dataset.abbr}): ${name}.`);
  });
});

loadPregameQbs();
setInterval(loadPregameQbs, PREGAME_REFRESH_MS);

// ---------- Rivais do quadro da rodada ----------

const NFL_TEAMS = (
  "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC " +
  "LV LAC LAR MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WSH"
).split(" ");

const rivalGrid = bindOne("rival-grid");
let rivals = null;

function renderRivals() {
  if (!rivals) return;
  const featured = currentState?.featured.abbr;
  rivalGrid.replaceChildren(
    ...NFL_TEAMS.filter((abbr) => abbr !== featured).map((abbr) => {
      const division = rivals.division.includes(abbr);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "rival";
      button.dataset.team = abbr;
      button.disabled = division;
      button.title = division ? `${abbr}: rival de divisão (sempre conta)` : abbr;
      button.setAttribute("aria-pressed", String(division || rivals.marked.includes(abbr)));
      const logo = Object.assign(document.createElement("img"), { src: logoUrl(abbr), alt: "" });
      button.append(logo, abbr);
      return button;
    }),
  );
}

async function loadRivals() {
  try {
    rivals = await api("GET", "/api/control/rivals");
    renderRivals();
  } catch (error) {
    console.error("Falha ao ler os rivais:", error);
  }
}

rivalGrid.addEventListener("click", (click) => {
  const button = click.target.closest("[data-team]");
  if (!button || button.disabled || !rivals) return;
  const abbr = button.dataset.team;
  const marked = rivals.marked.includes(abbr)
    ? rivals.marked.filter((team) => team !== abbr)
    : [...rivals.marked, abbr];
  run(async () => {
    rivals = await api("PUT", "/api/control/rivals", { marked });
    renderRivals();
  }, marked.includes(abbr) ? `${abbr} marcado como rival.` : `${abbr} não é mais rival.`);
});

// ---------- Início ----------

const connectionPill = document.querySelector('[data-status="connection"]');

connectGameUpdates({
  onState,
  onEvent: () => {},
  onScreen: renderScreen,
  onTheme: renderGamecastTheme,
  onPregame: loadPregameQbs,
  onStatus: (status) => {
    connectionPill.dataset.state = status === "connected" ? "ok" : "error";
    connectionPill.textContent = status === "connected" ? "Conectado" : "Sem conexão";
  },
});

refreshControl();
setInterval(refreshControl, STATUS_POLL_MS);
loadRivals();
