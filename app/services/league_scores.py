"""Placar da rodada inteira da NFL, para o quadro da rodada do Gamecast.

Vem do scoreboard da ESPN da semana atual (o mesmo endpoint do EspnProvider) e fica em cache
por um minuto: o quadro não precisa ser ao vivo, e vários overlays abertos não multiplicam
as chamadas.

Cada jogo leva um Outlook para o Featured Team: com um Rival em campo, "good" se o Rival está
perdendo e "bad" se está ganhando (ver GLOSSARY.md).
"""

import asyncio
import logging
import time
from typing import Any, Literal

import httpx2
from pydantic import BaseModel

logger = logging.getLogger(__name__)

Json = dict[str, Any]
GameStatus = Literal["pre", "in", "post"]
Outlook = Literal["good", "bad", "neutral"]

BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/football"
STANDINGS_URL = "https://site.api.espn.com/apis/v2/sports/football"
REQUEST_TIMEOUT_SECONDS = 5.0
CACHE_SECONDS = 60.0


class LeagueTeam(BaseModel):
    abbr: str
    name: str
    score: int | None = None
    winner: bool = False


class LeagueGame(BaseModel):
    # Id do jogo na ESPN (o relatório de lesões busca o summary por ele).
    event_id: str | None = None
    away: LeagueTeam
    home: LeagueTeam
    status: GameStatus
    # Situação já em português ("Q3 5:12", "INTERVALO", "FINAL"); no pré-jogo, None e vale `start`.
    detail: str | None = None
    # Horário do kickoff (ISO 8601, UTC), para o overlay mostrar no fuso de quem assiste.
    start: str | None = None

    def has_team(self, abbr: str) -> bool:
        return abbr in (self.away.abbr, self.home.abbr)


class LeagueGameView(LeagueGame):
    outlook: Outlook = "neutral"


# Posição na classificação: quanto menor, melhor (aproveitamento, depois seed da conferência).
Rank = tuple[float, float]


def _rival_to_root_against(game: LeagueGame, rivals: set[str], ranks: dict[str, Rank]):
    sides = [team for team in (game.away, game.home) if team.abbr in rivals]
    if len(sides) == 1:
        return sides[0]
    if len(sides) == 2:
        # Dois Rivais: secar o melhor colocado. Sem classificação ou empatados, nenhum.
        away, home = (ranks.get(team.abbr) for team in sides)
        if away is None or home is None or away == home:
            return None
        return sides[0] if away < home else sides[1]
    return None


def outlook(game: LeagueGame, rivals: set[str], ranks: dict[str, Rank] | None = None) -> Outlook:
    """Bom para o Featured Team quando o Rival do jogo está perdendo; ruim quando está ganhando.
    Com dois Rivais, vale o melhor colocado. Sem Rival, empatado ou antes do kickoff: neutro."""
    if game.status == "pre":
        return "neutral"
    rival = _rival_to_root_against(game, rivals, ranks or {})
    if rival is None:
        return "neutral"
    other = game.home if rival is game.away else game.away
    if rival.score is None or other.score is None or rival.score == other.score:
        return "neutral"
    return "bad" if rival.score > other.score else "good"


def to_ranks(standings: Json) -> dict[str, Rank]:
    ranks = {}
    for conference in standings.get("children") or []:
        for entry in (conference.get("standings") or {}).get("entries") or []:
            abbr = (entry.get("team") or {}).get("abbreviation")
            stats = {s.get("name"): s.get("value") for s in entry.get("stats") or []}
            if abbr and stats.get("winPercent") is not None:
                ranks[abbr] = (-float(stats["winPercent"]), float(stats.get("playoffSeed") or 99))
    return ranks


def _detail(status: Json, state: GameStatus) -> str | None:
    period = status.get("period") or 0
    period_label = f"Q{period}" if period <= 4 else "OT"
    name = (status.get("type") or {}).get("name")
    if state == "pre":
        return None
    if state == "post":
        return "FINAL/OT" if period > 4 else "FINAL"
    if name == "STATUS_HALFTIME":
        return "INTERVALO"
    if name == "STATUS_END_PERIOD":
        return f"FIM {period_label}"
    clock = status.get("displayClock")
    return f"{period_label} {clock}" if clock else period_label


def _team(competitor: Json, status: GameStatus) -> LeagueTeam:
    team = competitor.get("team") or {}
    abbr = team.get("abbreviation") or "?"
    score = competitor.get("score")
    return LeagueTeam(
        abbr=abbr,
        name=team.get("shortDisplayName") or team.get("name") or abbr,
        score=int(score) if status != "pre" and str(score or "").isdigit() else None,
        winner=bool(competitor.get("winner")) and status == "post",
    )


def to_league_games(scoreboard: Json) -> list[LeagueGame]:
    games = []
    for event in scoreboard.get("events") or []:
        competition = (event.get("competitions") or [{}])[0]
        status_json = competition.get("status") or {}
        status = (status_json.get("type") or {}).get("state", "pre")
        if status not in ("pre", "in", "post"):
            status = "pre"
        sides = {c.get("homeAway"): c for c in competition.get("competitors") or []}
        if "home" not in sides or "away" not in sides:
            continue
        games.append(
            LeagueGame(
                event_id=str(event["id"]) if event.get("id") else None,
                away=_team(sides["away"], status),
                home=_team(sides["home"], status),
                status=status,
                detail=_detail(status_json, status),
                start=event.get("date") or competition.get("date"),
            )
        )
    return games


class LeagueScores:
    def __init__(
        self,
        league: str = "nfl",
        transport: httpx2.AsyncBaseTransport | None = None,
        cache_seconds: float = CACHE_SECONDS,
        clock=time.monotonic,
    ) -> None:
        self._league = league
        self._transport = transport
        self._cache_seconds = cache_seconds
        self._clock = clock
        self._games: list[LeagueGame] = []
        self._ranks: dict[str, Rank] = {}
        self._standings: Json = {}
        self._fetched_at: float | None = None
        # Pedidos ao mesmo tempo esperam a mesma busca, em vez de ler o cache ainda vazio.
        self._lock = asyncio.Lock()

    async def games(self) -> list[LeagueGame]:
        await self._refresh()
        return self._games

    async def board(self, featured: str, rivals: set[str]) -> list[LeagueGameView]:
        """Os outros jogos da rodada (sem o do Featured Team), cada um com seu Outlook."""
        await self._refresh()
        return [
            LeagueGameView(**game.model_dump(), outlook=outlook(game, rivals, self._ranks))
            for game in self._games
            if not game.has_team(featured)
        ]

    async def standings(self) -> Json:
        """A classificação da ESPN como veio (a última que deu certo); vazia sem resposta."""
        await self._refresh()
        return self._standings

    async def _refresh(self) -> None:
        async with self._lock:
            await self._fetch()

    async def _fetch(self) -> None:
        now = self._clock()
        if self._fetched_at is not None and now - self._fetched_at < self._cache_seconds:
            return
        self._fetched_at = now
        async with httpx2.AsyncClient(
            timeout=REQUEST_TIMEOUT_SECONDS, transport=self._transport
        ) as client:
            try:
                response = await client.get(f"{BASE_URL}/{self._league}/scoreboard")
                response.raise_for_status()
                self._games = to_league_games(response.json())
            except (httpx2.HTTPError, ValueError):
                # Sem ESPN, o quadro segue com o último placar que conseguiu.
                logger.exception("Falha ao buscar o placar da rodada na ESPN")
            try:
                response = await client.get(f"{STANDINGS_URL}/{self._league}/standings")
                response.raise_for_status()
                standings = response.json()
                ranks = to_ranks(standings)
                if ranks:
                    self._ranks = ranks
                    self._standings = standings
            except (httpx2.HTTPError, ValueError):
                logger.exception("Falha ao buscar a classificação na ESPN")
