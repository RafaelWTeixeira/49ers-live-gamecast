// Converte a Yardline (0 = goal line do Featured Team) em % da largura do campo na tela.
export function toScreenPercent(yardline, fieldDirection) {
  return fieldDirection === "left" ? yardline : 100 - yardline;
}

// O Featured Team sempre ataca rumo à Yardline 100; o Opponent, rumo à 0.
export function isAttackingRight(possession, fieldDirection) {
  return (possession === "featured") === (fieldDirection === "left");
}

function placeAt(el, yardline, fieldDirection) {
  const visible = yardline !== null && yardline !== undefined;
  el.hidden = !visible;
  if (visible) {
    el.style.setProperty("--y", toScreenPercent(yardline, fieldDirection));
  }
}

// Logos dos 32 times, empacotados com o app (static/img/logos/<sigla da ESPN>.png). O endereço é
// relativo a este arquivo, para seguir a versão dos assets (/assets/<versão>/, ver app/main.py).
export function logoUrl(abbr) {
  return new URL(`../img/logos/${abbr.toLowerCase()}.png`, import.meta.url).href;
}

// Sigla sem logo (ex.: time digitado errado): a imagem some e o resto do campo fica igual.
export function showLogo(img, abbr) {
  const src = logoUrl(abbr);
  if (img.getAttribute("src") === src) return;
  img.hidden = false;
  img.onerror = () => (img.hidden = true);
  img.src = src;
}

function renderEndzone(el, team, side) {
  const name = el.querySelector('[data-bind="name"]');
  name.textContent = team.name;
  name.style.setProperty("--name-chars", Math.max(team.name.length, 1));
  showLogo(el.querySelector('[data-bind="logo"]'), team.abbr);
  el.classList.toggle("endzone--featured", side === "featured");
  el.classList.toggle("endzone--opponent", side === "opponent");
}

export function renderField(fieldEl, state) {
  const direction = state.field_direction;
  const [leftSide, rightSide] =
    direction === "left" ? ["featured", "opponent"] : ["opponent", "featured"];

  renderEndzone(fieldEl.querySelector('[data-endzone="left"]'), state[leftSide], leftSide);
  renderEndzone(fieldEl.querySelector('[data-endzone="right"]'), state[rightSide], rightSide);
  showLogo(fieldEl.querySelector('[data-bind="midfield-logo"]'), state[state.home_team].abbr);

  const hasPossession = state.possession !== null;
  const ball = fieldEl.querySelector('[data-marker="ball"]');

  placeAt(ball, hasPossession ? state.yardline : null, direction);
  placeAt(fieldEl.querySelector('[data-marker="los"]'), hasPossession ? state.yardline : null, direction);
  placeAt(
    fieldEl.querySelector('[data-marker="first-down"]'),
    hasPossession && !state.goal_to_go ? state.line_to_gain : null,
    direction,
  );

  const attackingRight = isAttackingRight(state.possession, direction);
  ball.classList.toggle("ball--attacking-right", hasPossession && attackingRight);
  ball.classList.toggle("ball--attacking-left", hasPossession && !attackingRight);
}
