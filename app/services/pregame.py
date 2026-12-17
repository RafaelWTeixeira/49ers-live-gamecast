"""Pré-jogo do jogo do Featured Team, para a tela de pré-jogo do Gamecast.

Do summary da ESPN vêm `gameInfo` (estádio, gramado, clima), `lastFiveGames` (forma recente),
a campanha de cada time e `leaders`. Os QBs de cada time vêm do elenco da ESPN, com os números
da temporada do overview de cada atleta. O card mostra o líder do time em jardas de passe, até o
operador escolher outro no painel (a escolha não é gravada). O jogo é achado no placar da rodada
(LeagueScores), ou é o GAMECAST_ESPN_EVENT, se houver. Fica em cache por alguns minutos.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any, Literal

import httpx2
from pydantic import BaseModel

from app.services.league_scores import BASE_URL, REQUEST_TIMEOUT_SECONDS, LeagueScores

logger = logging.getLogger(__name__)

Json = dict[str, Any]
GameResult = Literal["W", "L", "T"]

CACHE_SECONDS = 300.0
ATHLETE_URL = "https://site.web.api.espn.com/apis/common/v3/sports/football"

# Ícones de clima da AccuWeather, que a ESPN repassa em `weather.conditionId`.
_CONDITIONS = {
    1: "Ensolarado",
    2: "Predomínio de sol",
    3: "Sol entre nuvens",
    4: "Nuvens passageiras",
    5: "Sol com névoa",
    6: "Predomínio de nuvens",
    7: "Nublado",
    8: "Encoberto",
    11: "Neblina",
    12: "Pancadas de chuva",
    13: "Nublado com pancadas",
    14: "Sol com pancadas",
    15: "Tempestade",
    16: "Nublado com trovoadas",
    17: "Sol com trovoadas",
    18: "Chuva",
    19: "Neve fraca",
    20: "Nublado com neve fraca",
    21: "Sol com neve fraca",
    22: "Neve",
    23: "Nublado com neve",
    24: "Gelo",
    25: "Granizo fino",
    26: "Chuva congelante",
    29: "Chuva e neve",
    30: "Calor",
    31: "Frio",
    32: "Ventania",
    33: "Céu limpo",
    34: "Predomínio de céu limpo",
    35: "Parcialmente nublado",
    36: "Nuvens passageiras",
    37: "Lua entre névoa",
    38: "Predomínio de nuvens",
    39: "Nublado com pancadas",
    40: "Nublado com pancadas",
    41: "Nublado com trovoadas",
    42: "Nublado com trovoadas",
    43: "Nublado com neve fraca",
    44: "Nublado com neve",
}


class Weather(BaseModel):
    temperature_c: int | None = None
    condition: str | None = None
    # Chance de chuva, em %.
    precipitation: int | None = None
    gust_kmh: int | None = None


class GameInfo(BaseModel):
    # Kickoff (ISO 8601, UTC), para o overlay mostrar no fuso de quem assiste.
    start: str | None = None
    venue: str | None = None
    city: str | None = None
    grass: bool | None = None
    weather: Weather | None = None


class RecentGame(BaseModel):
    week: int | None = None
    home: bool
    opponent: str
    result: GameResult | None = None
    # Placar do ponto de vista do time.
    points: int | None = None
    opponent_points: int | None = None


class QuarterbackStats(BaseModel):
    completions: int
    attempts: int
    completion_pct: float
    yards: int
    touchdowns: int
    interceptions: int
    rating: float | None = None
    rush_yards: int | None = None
    rush_touchdowns: int | None = None


class QuarterbackCard(BaseModel):
    id: str
    name: str
    jersey: str | None = None
    headshot: str | None = None
    # None: o overview da ESPN não respondeu; o card mostra só nome e foto.
    season: QuarterbackStats | None = None
    last_five: QuarterbackStats | None = None


class PregameTeam(BaseModel):
    abbr: str
    record: str | None = None
    recent_games: list[RecentGame]
    # O QB do card: o escolhido no painel ou, sem escolha, o líder em jardas de passe.
    quarterback: QuarterbackCard | None = None
    # Todos os QBs do elenco, do que mais passou para o que menos passou: as opções do painel.
    quarterbacks: list[QuarterbackCard] = []


class Pregame(BaseModel):
    season: int | None = None
    info: GameInfo
    teams: list[PregameTeam]


def _int(value: Any) -> int | None:
    try:
        return round(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _weather(weather: Json | None) -> Weather | None:
    if not weather:
        return None
    fahrenheit = _float(weather.get("temperature"))
    gust_mph = _float(weather.get("gust"))
    return Weather(
        temperature_c=None if fahrenheit is None else round((fahrenheit - 32) * 5 / 9),
        condition=_CONDITIONS.get(_int(weather.get("conditionId")) or 0),
        precipitation=_int(weather.get("precipitation")),
        gust_kmh=None if gust_mph is None else round(gust_mph * 1.609),
    )


def to_game_info(summary: Json) -> GameInfo:
    info = summary.get("gameInfo") or {}
    venue = info.get("venue") or {}
    address = venue.get("address") or {}
    city = ", ".join(part for part in (address.get("city"), address.get("state")) if part)
    competition = ((summary.get("header") or {}).get("competitions") or [{}])[0]
    return GameInfo(
        start=competition.get("date"),
        venue=venue.get("fullName"),
        city=city or None,
        grass=venue.get("grass"),
        weather=_weather(info.get("weather")),
    )


def _recent_game(team_id: str, event: Json) -> RecentGame | None:
    opponent = (event.get("opponent") or {}).get("abbreviation")
    if not opponent:
        return None
    home = str(event.get("homeTeamId")) == team_id
    home_points, away_points = _int(event.get("homeTeamScore")), _int(event.get("awayTeamScore"))
    result = event.get("gameResult")
    return RecentGame(
        week=_int(event.get("week")),
        home=home,
        opponent=opponent,
        result=result if result in ("W", "L", "T") else None,
        points=home_points if home else away_points,
        opponent_points=away_points if home else home_points,
    )


def to_recent_games(summary: Json) -> dict[str, list[RecentGame]]:
    """Os últimos jogos de cada time, do mais antigo ao mais recente."""
    recent = {}
    for entry in summary.get("lastFiveGames") or []:
        team = entry.get("team") or {}
        if not team.get("abbreviation"):
            continue
        games = (_recent_game(str(team.get("id")), e) for e in entry.get("events") or [])
        recent[team["abbreviation"]] = [g for g in games if g is not None]
    return recent


def to_records(summary: Json) -> dict[str, str]:
    records = {}
    for competition in (summary.get("header") or {}).get("competitions") or []:
        for competitor in competition.get("competitors") or []:
            abbr = (competitor.get("team") or {}).get("abbreviation")
            total = next(
                (r for r in competitor.get("record") or [] if r.get("type") == "total"), None
            )
            if abbr and total and total.get("summary"):
                records[abbr] = total["summary"]
    return records


def to_passing_leaders(summary: Json) -> dict[str, Json]:
    """O atleta líder em jardas de passe de cada time, por sigla: o QB do card."""
    leaders = {}
    for entry in summary.get("leaders") or []:
        abbr = (entry.get("team") or {}).get("abbreviation")
        category = next(
            (c for c in entry.get("leaders") or [] if c.get("name") == "passingYards"), None
        )
        top = ((category or {}).get("leaders") or [None])[0]
        athlete = (top or {}).get("athlete") or {}
        if abbr and athlete.get("id") and athlete.get("displayName"):
            leaders[abbr] = top["athlete"]
    return leaders


def _split_stats(names: list[str], values: list[Any]) -> QuarterbackStats | None:
    stats = dict(zip(names, values, strict=False))
    passing = {
        "completions": _int(stats.get("completions")),
        "attempts": _int(stats.get("passingAttempts")),
        "completion_pct": _float(stats.get("completionPct")),
        "yards": _int(stats.get("passingYards")),
        "touchdowns": _int(stats.get("passingTouchdowns")),
        "interceptions": _int(stats.get("interceptions")),
    }
    if any(value is None for value in passing.values()):
        return None
    return QuarterbackStats(
        **passing,
        rating=_float(stats.get("QBRating")),
        rush_yards=_int(stats.get("rushingYards")),
        rush_touchdowns=_int(stats.get("rushingTouchdowns")),
    )


def to_quarterback_stats(overview: Json) -> tuple[QuarterbackStats | None, QuarterbackStats | None]:
    """Temporada regular e últimos 5 jogos, do overview do atleta."""
    statistics = overview.get("statistics") or {}
    names = statistics.get("names") or []
    splits = {s.get("displayName"): s.get("stats") or [] for s in statistics.get("splits") or []}
    season = splits.get("Regular Season")
    last_five = splits.get("Last 5 Games")
    return (
        _split_stats(names, season) if season else None,
        _split_stats(names, last_five) if last_five else None,
    )


def to_quarterback_card(athlete: Json) -> QuarterbackCard:
    return QuarterbackCard(
        id=str(athlete["id"]),
        name=athlete["displayName"],
        jersey=athlete.get("jersey"),
        headshot=(athlete.get("headshot") or {}).get("href"),
    )


def to_roster_quarterbacks(roster: Json) -> list[QuarterbackCard]:
    """Os QBs do elenco, menos os da lista de lesionados (IR), que não jogam."""
    cards = []
    for group in roster.get("athletes") or []:
        if group.get("position") == "injuredReserveOrOut":
            continue
        for athlete in group.get("items") or []:
            position = (athlete.get("position") or {}).get("abbreviation")
            if position == "QB" and athlete.get("id") and athlete.get("displayName"):
                cards.append(to_quarterback_card(athlete))
    return cards


def _passing_yards(card: QuarterbackCard) -> int:
    return card.season.yards if card.season else -1


class UnknownQuarterbackError(LookupError):
    """O QB escolhido no painel não está entre os QBs do time no pré-jogo."""


def to_pregame(summary: Json) -> Pregame:
    """O pré-jogo só com o líder em passes de cada time como QB, ainda sem números da temporada
    (o elenco e o overview de cada QB vêm depois)."""
    recent = to_recent_games(summary)
    records = to_records(summary)
    leaders = to_passing_leaders(summary)
    teams = [
        PregameTeam(
            abbr=abbr,
            record=records.get(abbr),
            recent_games=recent.get(abbr, []),
            quarterbacks=[to_quarterback_card(leaders[abbr])] if abbr in leaders else [],
        )
        for abbr in dict.fromkeys([*records, *recent])
    ]
    season = ((summary.get("header") or {}).get("season") or {}).get("year")
    return Pregame(season=_int(season), info=to_game_info(summary), teams=teams)


class PregameReport:
    def __init__(
        self,
        featured: str,
        league_scores: LeagueScores,
        league: str = "nfl",
        event_id: str | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
        cache_seconds: float = CACHE_SECONDS,
        clock=time.monotonic,
    ) -> None:
        self._featured = featured
        self._league_scores = league_scores
        self._league = league
        self._event_id = event_id
        self._transport = transport
        self._cache_seconds = cache_seconds
        self._clock = clock
        self._pregame: Pregame | None = None
        self._fetched_at: float | None = None
        # QB escolhido no painel, por time: id do atleta. Vale até reiniciar o servidor.
        self._chosen: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []
        # Pedidos ao mesmo tempo (o preview do painel e a janela do StreamYard) esperam a mesma
        # busca, em vez de ler o cache ainda vazio.
        self._lock = asyncio.Lock()

    async def pregame(self) -> Pregame | None:
        async with self._lock:
            return self._with_chosen(await self._fetch())

    async def choose(self, abbr: str, athlete_id: str) -> Pregame:
        """Troca o QB do card de um time e avisa quem acompanha (o overlay)."""
        pregame = await self.pregame()
        team = next((t for t in pregame.teams if t.abbr == abbr), None) if pregame else None
        if team is None or all(qb.id != athlete_id for qb in team.quarterbacks):
            raise UnknownQuarterbackError(f"{athlete_id} não é QB de {abbr} no pré-jogo")
        self._chosen[abbr] = athlete_id
        for listener in list(self._listeners):
            listener()
        return self._with_chosen(pregame)

    def subscribe(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _with_chosen(self, pregame: Pregame | None) -> Pregame | None:
        if pregame is None:
            return None
        teams = []
        for team in pregame.teams:
            default = team.quarterbacks[0] if team.quarterbacks else None
            chosen = next(
                (qb for qb in team.quarterbacks if qb.id == self._chosen.get(team.abbr)), None
            )
            teams.append(team.model_copy(update={"quarterback": chosen or default}))
        return pregame.model_copy(update={"teams": teams})

    async def _fetch(self) -> Pregame | None:
        now = self._clock()
        if self._fetched_at is not None and now - self._fetched_at < self._cache_seconds:
            return self._pregame
        self._fetched_at = now
        event_id = self._event_id or await self._featured_event_id()
        if event_id is None:
            return self._pregame
        try:
            async with httpx2.AsyncClient(
                timeout=REQUEST_TIMEOUT_SECONDS, transport=self._transport
            ) as client:
                response = await client.get(
                    f"{BASE_URL}/{self._league}/summary", params={"event": event_id}
                )
                response.raise_for_status()
                pregame = to_pregame(response.json())
                await asyncio.gather(*(self._add_quarterbacks(client, t) for t in pregame.teams))
                self._pregame = pregame
        except (httpx2.HTTPError, ValueError):
            # Sem ESPN, a tela segue com o último pré-jogo que conseguiu.
            logger.exception("Falha ao buscar o pré-jogo na ESPN")
        return self._pregame

    async def _add_quarterbacks(self, client: httpx2.AsyncClient, team: PregameTeam) -> None:
        """Junta ao líder em passes os outros QBs do elenco e busca a temporada de cada um."""
        try:
            response = await client.get(
                f"{BASE_URL}/{self._league}/teams/{team.abbr.lower()}/roster"
            )
            response.raise_for_status()
            known = {qb.id for qb in team.quarterbacks}
            team.quarterbacks += [
                qb for qb in to_roster_quarterbacks(response.json()) if qb.id not in known
            ]
        except (httpx2.HTTPError, ValueError):
            # Sem o elenco, fica só o líder em passes.
            logger.exception("Falha ao buscar o elenco de %s na ESPN", team.abbr)
        await asyncio.gather(*(self._add_season(client, qb) for qb in team.quarterbacks))
        # O líder em passes continua primeiro (é o padrão do card); os outros, por jardas.
        leader, *others = team.quarterbacks or [None]
        if leader is not None:
            team.quarterbacks = [leader, *sorted(others, key=_passing_yards, reverse=True)]

    async def _add_season(self, client: httpx2.AsyncClient, card: QuarterbackCard) -> None:
        try:
            response = await client.get(f"{ATHLETE_URL}/{self._league}/athletes/{card.id}/overview")
            response.raise_for_status()
            card.season, card.last_five = to_quarterback_stats(response.json())
        except (httpx2.HTTPError, ValueError):
            # Sem os números, o card fica com nome e foto.
            logger.exception("Falha ao buscar a temporada do QB %s na ESPN", card.id)

    async def _featured_event_id(self) -> str | None:
        for game in await self._league_scores.games():
            if game.has_team(self._featured):
                return game.event_id
        return None
