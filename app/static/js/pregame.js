// Tela de pré-jogo: no lugar dos QBs e do campo, quando o operador escolhe no painel.
// Em cima, kickoff, estádio e clima; embaixo, cada time com a campanha, o QB na temporada e os
// últimos 5 jogos. Adversário à esquerda e Featured Team à direita, como no placar.
import { showLogo } from "./field.js";
import { kickoffLabel } from "./league-board.js";

const REFRESH_MS = 2 * 60 * 1000;
const RESULT_LABELS = { W: "V", L: "D", T: "E" };

// Formato americano, como no card dos QBs do jogo: "3,149" e "120.3".
const number = (value) => value.toLocaleString("en-US");
const decimal = (value) =>
  value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function infoItem(label, value) {
  const item = element("div", "pregame-info-item");
  item.append(element("span", "pregame-info-label", label), element("span", "pregame-info-value", value));
  return item;
}

function renderInfo(container, info) {
  if (!info) {
    container.replaceChildren(element("span", "pregame-empty", "Informações do jogo indisponíveis"));
    return;
  }
  const items = [infoItem("Kickoff", kickoffLabel(info.start) || "—")];
  if (info.venue) {
    items.push(infoItem("Estádio", [info.venue, info.city].filter(Boolean).join(" · ")));
  }
  if (info.grass !== null) items.push(infoItem("Gramado", info.grass ? "Natural" : "Sintético"));
  const weather = info.weather;
  if (weather) {
    const sky = [weather.temperature_c !== null && `${weather.temperature_c} °C`, weather.condition];
    items.push(infoItem("Clima", sky.filter(Boolean).join(" · ") || "—"));
    const extra = [
      weather.precipitation !== null && `Chuva ${weather.precipitation}%`,
      weather.gust_kmh !== null && `Rajadas ${weather.gust_kmh} km/h`,
    ].filter(Boolean);
    if (extra.length) items.push(infoItem("Vento e chuva", extra.join(" · ")));
  }
  container.replaceChildren(...items);
}

function stat(label, value, className = "") {
  const box = element("div", `pregame-stat ${className}`.trim());
  box.append(element("dt", "", label), element("dd", "", value));
  return box;
}

function statLine(label, stats) {
  const parts = [`${number(stats.yards)} jds`, `${stats.touchdowns} TD`, `${stats.interceptions} INT`];
  if (stats.rating !== null) parts.push(`rating ${decimal(stats.rating)}`);
  const line = element("p", "pregame-qb-line");
  line.append(element("b", "", label), ` ${parts.join(" · ")}`);
  return line;
}

function renderQuarterback(container, qb, season) {
  if (!qb) {
    container.replaceChildren(element("span", "pregame-empty", "QB indisponível"));
    return;
  }
  const photo = element("img", "pregame-qb-photo");
  photo.alt = "";
  if (qb.headshot) {
    photo.src = qb.headshot;
    photo.onerror = () => (photo.style.visibility = "hidden");
  } else {
    photo.style.visibility = "hidden";
  }

  const body = element("div", "pregame-qb-body");
  const heading = element("div", "pregame-qb-heading");
  heading.append(element("span", "pregame-qb-name", qb.name));
  heading.append(element("span", "pregame-qb-meta", [qb.jersey && `#${qb.jersey}`, "QB"].filter(Boolean).join(" · ")));
  heading.append(element("span", "pregame-qb-season", season ? `Temporada ${season}` : "Temporada"));
  body.append(heading);

  const s = qb.season;
  if (!s) {
    body.append(element("span", "pregame-empty", "Sem números na temporada"));
  } else {
    const stats = element("dl", "pregame-stats");
    stats.append(
      stat("Passes", `${s.completions}/${s.attempts}`),
      stat("Aprov.", `${decimal(s.completion_pct)}%`),
      stat("Jardas", number(s.yards)),
      stat("TD", s.touchdowns),
      stat("INT", s.interceptions),
      stat("Rating", s.rating === null ? "—" : decimal(s.rating), "pregame-stat--rating"),
    );
    body.append(stats);
    const extra = element("div", "pregame-qb-extra");
    if (s.rush_yards !== null) {
      const rush = element("p", "pregame-qb-line");
      rush.append(element("b", "", "Corrida"), ` ${number(s.rush_yards)} jds · ${s.rush_touchdowns ?? 0} TD`);
      extra.append(rush);
    }
    if (qb.last_five) extra.append(statLine("Últimos 5", qb.last_five));
    body.append(extra);
  }
  container.replaceChildren(photo, body);
}

function gameChip(game) {
  const chip = element("li", "pregame-game");
  chip.dataset.result = game.result ?? "";
  chip.append(element("span", "pregame-game-result", RESULT_LABELS[game.result] ?? "—"));
  const logo = element("img", "team-logo pregame-game-logo");
  logo.alt = "";
  showLogo(logo, game.opponent);
  const where = element("span", "pregame-game-opponent", `${game.home ? "vs" : "@"} ${game.opponent}`);
  const score =
    game.points === null || game.opponent_points === null ? "" : `${game.points}-${game.opponent_points}`;
  chip.append(logo, where, element("span", "pregame-game-score", score));
  return chip;
}

function renderTeam(column, team, entry, pregame) {
  showLogo(column.querySelector('[data-bind="logo"]'), team.abbr);
  column.querySelector('[data-bind="name"]').textContent = team.name;
  column.querySelector('[data-bind="record"]').textContent = entry?.record ? `Campanha ${entry.record}` : "";

  const qb = column.querySelector(".pregame-qb");
  const games = column.querySelector(".pregame-games");
  if (pregame === null) {
    qb.replaceChildren(element("span", "pregame-empty", "Pré-jogo indisponível"));
    games.replaceChildren();
    return;
  }
  renderQuarterback(qb, entry?.quarterback ?? null, pregame.season);
  const recent = entry?.recent_games ?? [];
  games.replaceChildren(
    ...(recent.length ? recent.map(gameChip) : [element("li", "pregame-empty", "Sem jogos recentes")]),
  );
}

export function createPregameScreen(section) {
  let pregame = null; // null: ainda sem resposta da ESPN
  let state = null;
  let timer = null;

  function render() {
    if (!state) return;
    renderInfo(section.querySelector(".pregame-info"), pregame?.info ?? null);
    for (const side of ["opponent", "featured"]) {
      const team = state[side];
      const entry = pregame?.teams.find((t) => t.abbr === team.abbr);
      renderTeam(section.querySelector(`[data-pregame-team="${side}"]`), team, entry, pregame);
    }
  }

  async function refresh() {
    try {
      const response = await fetch("/api/pregame", { cache: "no-store" });
      if (response.ok) {
        pregame = await response.json();
        render();
      }
    } catch (error) {
      // Sem resposta, a tela mantém o último pré-jogo.
      console.warn("Pré-jogo indisponível", error);
    }
  }

  return {
    // Busca de novo agora, se estiver à mostra (o operador trocou um QB no painel).
    reload() {
      if (timer !== null) refresh();
    },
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
