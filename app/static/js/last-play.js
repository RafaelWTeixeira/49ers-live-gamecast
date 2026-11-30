import { isAttackingRight, toScreenPercent } from "./field.js";

// Mesmos valores do field.css: perspective do .field-area e rotateX do .field.
const PERSPECTIVE_PX = 1600;
const FIELD_TILT_RAD = (26 * Math.PI) / 180;

/*
 * Onde a bola aparece na tela, em px do .field-area. O campo é desenhado reto e inclinado por
 * CSS (rotateX em torno da borda de baixo, perspectiva vista do topo e centro do .field-area);
 * aqui a mesma conta é feita à mão, a partir da posição final da bola e não da que está no meio
 * da transição.
 */
function ballOnScreen(fieldArea, state) {
  const field = fieldArea.querySelector(".field");
  const playing = field.querySelector(".playing-field");
  const ball = field.querySelector('[data-marker="ball"]');

  const percent = toScreenPercent(state.yardline, state.field_direction) / 100;
  const x = field.offsetLeft + field.clientLeft + playing.offsetLeft + playing.clientLeft + percent * playing.clientWidth;
  const y = field.offsetTop + field.clientTop + playing.offsetTop + ball.offsetTop;

  // Altura acima da borda de baixo do campo, que é o eixo da inclinação.
  const height = field.offsetTop + field.offsetHeight - y;
  const depth = height * Math.sin(FIELD_TILT_RAD);
  const shrink = PERSPECTIVE_PX / (PERSPECTIVE_PX + depth);
  const originX = fieldArea.clientWidth / 2;

  return {
    x: originX + (x - originX) * shrink,
    y: (field.offsetTop + field.offsetHeight - height * Math.cos(FIELD_TILT_RAD)) * shrink,
    halfWidth: (ball.offsetWidth / 2) * shrink,
  };
}

// Folga entre a bola e o balão (a ponta do balão ocupa esse espaço); na frente da bola, soma a
// seta do sentido do ataque.
const GAP_PX = 30;
const ARROW_PX = 44;

/*
 * O balão fica atrás da bola, do lado de onde a jogada veio. Se ali não couber (bola perto da
 * end zone de trás), vai para a frente, depois da seta.
 */
function balloonSide(ball, boxWidth, areaWidth, attackingRight) {
  const behind = attackingRight ? "left" : "right";
  const room = behind === "left" ? ball.x - ball.halfWidth - GAP_PX : areaWidth - ball.x - ball.halfWidth - GAP_PX;
  return room >= boxWidth ? { side: behind, gap: GAP_PX } : { side: behind === "left" ? "right" : "left", gap: GAP_PX + ARROW_PX };
}

function formatYards(yards) {
  if (yards === null || yards === undefined) return "";
  return `${yards > 0 ? "+" : ""}${yards} jardas`;
}

/*
 * Balão da última jogada, ao lado da bola sobre o campo, com a ponta apontando para ela. Sem
 * posse (pré-jogo, intervalo, final), fica centralizado no alto do campo e sem a ponta.
 */
export function renderLastPlay(fieldArea, state) {
  const balloon = fieldArea.querySelector(".last-play");
  const play = state.last_play;

  balloon.hidden = !play;
  if (!play) return;

  balloon.querySelector('[data-bind="last-play"]').textContent = play.description;
  balloon.querySelector('[data-bind="last-play-yards"]').textContent = formatYards(play.yards);

  const anchored = state.possession !== null;
  balloon.classList.toggle("last-play--anchored", anchored);
  if (!anchored) return;

  const ball = ballOnScreen(fieldArea, state);
  const box = balloon.querySelector(".last-play-box");
  const { side, gap } = balloonSide(
    ball,
    box.offsetWidth,
    fieldArea.clientWidth,
    isAttackingRight(state.possession, state.field_direction),
  );
  const edge = side === "left" ? ball.x - ball.halfWidth - gap - box.offsetWidth : ball.x + ball.halfWidth + gap;

  balloon.dataset.side = side;
  balloon.style.setProperty("--box-left", `${edge}px`);
  balloon.style.setProperty("--anchor-y", `${ball.y}px`);
}
