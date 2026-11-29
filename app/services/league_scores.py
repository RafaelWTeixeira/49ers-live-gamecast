"""Placar da rodada inteira da NFL, para o letreiro do Gamecast.

Vem do scoreboard da ESPN da semana atual (o mesmo endpoint do EspnProvider) e fica em cache
por alguns minutos: o letreiro não precisa ser ao vivo, e vários overlays abertos não multiplicam
as chamadas.
"""

import logging
import time
from typing import Any, Literal

import httpx2
from pydantic import BaseModel

logger = logging.getLogger(__name__)

Json = dict[str, Any]
GameStatus = Literal["pre", "in", "post"]

BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/football"
REQUEST_TIMEOUT_SECONDS = 5.0
CACHE_SECONDS = 60.0


class LeagueTeam(BaseModel):
    abbr: str
    name: str
    score: int | None = None
    winner: bool = False


class LeagueGame(BaseModel):
    away: LeagueTeam
    home: LeagueTeam
    status: GameStatus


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
        status = ((competition.get("status") or {}).get("type") or {}).get("state", "pre")
        if status not in ("pre", "in", "post"):
            status = "pre"
        sides = {c.get("homeAway"): c for c in competition.get("competitors") or []}
        if "home" not in sides or "away" not in sides:
            continue
        games.append(
            LeagueGame(
                away=_team(sides["away"], status), home=_team(sides["home"], status), status=status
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
        self._fetched_at: float | None = None

    async def games(self) -> list[LeagueGame]:
        now = self._clock()
        if self._fetched_at is not None and now - self._fetched_at < self._cache_seconds:
            return self._games
        try:
            async with httpx2.AsyncClient(
                base_url=f"{BASE_URL}/{self._league}",
                timeout=REQUEST_TIMEOUT_SECONDS,
                transport=self._transport,
            ) as client:
                response = await client.get("/scoreboard")
                response.raise_for_status()
                self._games = to_league_games(response.json())
        except (httpx2.HTTPError, ValueError):
            # Sem ESPN, o letreiro segue com o último placar que conseguiu.
            logger.exception("Falha ao buscar o placar da rodada na ESPN")
        self._fetched_at = now
        return self._games
