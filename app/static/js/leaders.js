// Tela de destaques: no lugar dos QBs e do campo, quando o operador escolhe no painel. Uma linha
// por categoria (passe, corrida, recepção, sacks, tackles), frente a frente: adversário à esquerda,
// Featured Team à direita, como no placar. Os números ficam no meio, e o maior da linha se destaca.
// Vem do Game State: no jogo, anda com o mesmo atraso do Gamecast; antes do kickoff, é a temporada.
import { showLogo } from "./field.js";

const CATEGORIES = {
  passing: "Passe",
  rushing: "Corrida",
  receiving: "Recepção",
  sacks: "Sacks",
  tackles: "Tackles",
};

function bind(root, name) {
  return root.querySelector(`[data-bind="${name}"]`);
}

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

// "2,312" -> 2312; "1.5" -> 1.5.
const numeric = (leader) => (leader ? Number(String(leader.value).replace(/,/g, "")) : NaN);

function playerCard(leader, side, best) {
  const card = element("div", `leader leader--${side}`);
  if (!leader) {
    card.classList.add("is-empty");
    card.append(element("span", "leader-none", "—"));
    return card;
  }
  const photo = element("img", "leader-photo");
  photo.alt = "";
  if (leader.headshot) {
    photo.src = leader.headshot;
    photo.onerror = () => (photo.style.visibility = "hidden");
  } else {
    photo.style.visibility = "hidden";
  }

  const who = element("div", "leader-who");
  who.append(element("span", "leader-name", leader.name));
  const meta = [leader.position, leader.jersey && `#${leader.jersey}`].filter(Boolean).join(" · ");
  who.append(element("span", "leader-meta", [meta, leader.detail].filter(Boolean).join(" — ")));

  const stat = element("div", "leader-stat");
  stat.classList.toggle("is-best", best);
  stat.append(element("span", "leader-value", leader.value), element("span", "leader-label", leader.label));

  card.append(photo, who, stat);
  return card;
}

function row(category, opponent, featured) {
  const line = element("div", "leaders-row");
  const a = numeric(opponent);
  const b = numeric(featured);
  line.append(
    playerCard(opponent, "opponent", a > b || (Number.isNaN(b) && !Number.isNaN(a))),
    element("span", "leaders-category", CATEGORIES[category]),
    playerCard(featured, "featured", b > a || (Number.isNaN(a) && !Number.isNaN(b))),
  );
  return line;
}

export function createLeadersScreen(section) {
  let state = null;

  function render() {
    if (!state) return;
    for (const side of ["opponent", "featured"]) {
      const block = section.querySelector(`[data-leaders-team="${side}"]`);
      showLogo(bind(block, "logo"), state[side].abbr);
      bind(block, "name").textContent = state[side].name;
    }
    bind(section, "title").textContent =
      state.phase === "PRE_GAME" ? "Destaques da temporada" : "Destaques do jogo";

    const byCategory = (team) => Object.fromEntries((team.leaders ?? []).map((l) => [l.category, l]));
    const opponent = byCategory(state.opponent);
    const featured = byCategory(state.featured);
    const rows = Object.keys(CATEGORIES)
      .filter((category) => opponent[category] || featured[category])
      .map((category) => row(category, opponent[category], featured[category]));
    section
      .querySelector(".leaders-rows")
      .replaceChildren(...(rows.length ? rows : [element("p", "leaders-empty", "Destaques indisponíveis")]));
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
