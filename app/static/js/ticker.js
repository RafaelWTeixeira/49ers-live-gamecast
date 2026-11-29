// Letreiro com o placar da rodada: rola da direita para a esquerda e atualiza a cada 5 minutos.
const REFRESH_MS = 5 * 60 * 1000;
const SPEED_PX_PER_SECOND = 120;

function teamText(team, withScore) {
  const name = team.winner ? `${team.name} (W)` : team.name;
  return withScore ? { name, score: team.score ?? 0 } : { name, score: null };
}

function gameText(game) {
  const withScore = game.status !== "pre";
  const away = teamText(game.away, withScore);
  const home = teamText(game.home, withScore);
  return withScore
    ? `${away.name} ${away.score} x ${home.score} ${home.name}`
    : `${away.name} x ${home.name}`;
}

// "Finalizados: … | Jogos não finalizados: … |", no formato usado na live.
export function tickerText(games) {
  const finished = games.filter((g) => g.status === "post").map(gameText);
  const pending = games.filter((g) => g.status !== "post").map(gameText);
  const parts = [];
  if (finished.length) parts.push(`Finalizados: ${finished.join(" - ")}`);
  if (pending.length) parts.push(`Jogos não finalizados: ${pending.join(" - ")}`);
  return parts.length ? `${parts.join(" | ")} |` : "";
}

export function startTicker(ticker) {
  const track = ticker.querySelector(".ticker-track");
  let current = "";

  function show(text) {
    ticker.hidden = !text;
    if (!text || text === current) return;
    current = text;
    // Duas cópias seguidas: quando a primeira sai pela esquerda, a segunda está no lugar dela.
    track.replaceChildren(
      ...[0, 1].map(() => Object.assign(document.createElement("span"), {
        className: "ticker-item",
        textContent: text,
      })),
    );
    track.style.animation = "none";
    requestAnimationFrame(() => {
      const distance = track.scrollWidth / 2;
      track.style.setProperty("--ticker-duration", `${distance / SPEED_PX_PER_SECOND}s`);
      track.style.animation = "";
    });
  }

  async function refresh() {
    try {
      const response = await fetch("/api/league-scores", { cache: "no-store" });
      if (response.ok) show(tickerText(await response.json()));
    } catch (error) {
      // Sem resposta, o letreiro mantém o último placar.
      console.warn("Placar da rodada indisponível", error);
    }
  }

  refresh();
  setInterval(refresh, REFRESH_MS);
}
