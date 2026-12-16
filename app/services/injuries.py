"""Relatório de lesões do jogo do Featured Team, para a tela de lesionados do Gamecast.

Vem da seção `injuries` do summary da ESPN. O jogo é achado no placar da rodada (LeagueScores),
ou é o GAMECAST_ESPN_EVENT, se houver. Fica em cache por alguns minutos: o relatório muda poucas
vezes por dia.
"""

import asyncio
import logging
import time
from typing import Any, Literal

import httpx2
from pydantic import BaseModel

from app.services.league_scores import BASE_URL, REQUEST_TIMEOUT_SECONDS, LeagueScores

logger = logging.getLogger(__name__)

Json = dict[str, Any]
InjuryStatus = Literal["OUT", "DOUBTFUL", "QUESTIONABLE", "IR", "PUP", "SUSPENDED", "OTHER"]

CACHE_SECONDS = 300.0

# Ordem na tela: quem certamente não joga primeiro.
STATUS_ORDER: tuple[InjuryStatus, ...] = (
    "OUT",
    "DOUBTFUL",
    "QUESTIONABLE",
    "IR",
    "PUP",
    "SUSPENDED",
    "OTHER",
)

_STATUS_BY_ESPN: dict[str, InjuryStatus] = {
    "out": "OUT",
    "doubtful": "DOUBTFUL",
    "questionable": "QUESTIONABLE",
    "injured reserve": "IR",
    "ir": "IR",
    "physically unable to perform": "PUP",
    "pup": "PUP",
    "suspension": "SUSPENDED",
    "suspended": "SUSPENDED",
}

# Quem a ESPN lista mas joga normalmente.
_IGNORED = {"active", "probable"}

_BODY_PARTS = {
    "abdomen": "Abdômen",
    "achilles": "Tendão de Aquiles",
    "ankle": "Tornozelo",
    "arm": "Braço",
    "back": "Costas",
    "biceps": "Bíceps",
    "calf": "Panturrilha",
    "chest": "Peito",
    "collarbone": "Clavícula",
    "concussion": "Concussão",
    "elbow": "Cotovelo",
    "eye": "Olho",
    "face": "Rosto",
    "finger": "Dedo",
    "foot": "Pé",
    "forearm": "Antebraço",
    "groin": "Virilha",
    "hamstring": "Posterior da coxa",
    "hand": "Mão",
    "head": "Cabeça",
    "heel": "Calcanhar",
    "hip": "Quadril",
    "illness": "Doença",
    "knee": "Joelho",
    "kneecap": "Patela",
    "leg": "Perna",
    "neck": "Pescoço",
    "oblique": "Oblíquo",
    "pectoral": "Peitoral",
    "personal": "Motivo pessoal",
    "quadriceps": "Quadríceps",
    "ribs": "Costelas",
    "shin": "Canela",
    "shoulder": "Ombro",
    "thigh": "Coxa",
    "thumb": "Polegar",
    "toe": "Dedo do pé",
    "triceps": "Tríceps",
    "wrist": "Punho",
}


class InjuredPlayer(BaseModel):
    name: str
    position: str | None = None
    jersey: str | None = None
    status: InjuryStatus
    # Parte do corpo, em português quando conhecida ("Tornozelo"); senão, como a ESPN escreve.
    injury: str | None = None
    headshot: str | None = None


class TeamInjuries(BaseModel):
    abbr: str
    players: list[InjuredPlayer]


def _status(injury: Json) -> InjuryStatus | None:
    text = str(injury.get("status") or "").strip().lower()
    if not text or text in _IGNORED:
        return None
    return _STATUS_BY_ESPN.get(text, "OTHER")


def _body_part(injury: Json) -> str | None:
    kind = str((injury.get("details") or {}).get("type") or "").strip()
    if not kind or kind.lower() == "undisclosed":
        return None
    # "Knee - MCL": traduz a parte do corpo e mantém o detalhe ("Joelho - MCL").
    part, _, detail = kind.partition(" - ")
    translated = _BODY_PARTS.get(part.strip().lower(), part.strip())
    return f"{translated} - {detail.strip()}" if detail else translated


def _player(injury: Json) -> InjuredPlayer | None:
    status = _status(injury)
    athlete = injury.get("athlete") or {}
    name = athlete.get("displayName") or athlete.get("fullName")
    if status is None or not name:
        return None
    return InjuredPlayer(
        name=name,
        position=(athlete.get("position") or {}).get("abbreviation"),
        jersey=athlete.get("jersey"),
        status=status,
        injury=_body_part(injury),
        headshot=(athlete.get("headshot") or {}).get("href"),
    )


def to_team_injuries(summary: Json) -> list[TeamInjuries]:
    teams = []
    for team in summary.get("injuries") or []:
        abbr = (team.get("team") or {}).get("abbreviation")
        if not abbr:
            continue
        players = [p for p in map(_player, team.get("injuries") or []) if p is not None]
        players.sort(key=lambda p: (STATUS_ORDER.index(p.status), p.name))
        teams.append(TeamInjuries(abbr=abbr, players=players))
    return teams


class InjuryReport:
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
        self._teams: list[TeamInjuries] = []
        self._fetched_at: float | None = None
        # Pedidos ao mesmo tempo (o preview do painel e a janela do StreamYard) esperam a mesma
        # busca, em vez de ler o cache ainda vazio.
        self._lock = asyncio.Lock()

    async def teams(self) -> list[TeamInjuries]:
        async with self._lock:
            return await self._fetch()

    async def _fetch(self) -> list[TeamInjuries]:
        now = self._clock()
        if self._fetched_at is not None and now - self._fetched_at < self._cache_seconds:
            return self._teams
        self._fetched_at = now
        event_id = self._event_id or await self._featured_event_id()
        if event_id is None:
            return self._teams
        try:
            async with httpx2.AsyncClient(
                timeout=REQUEST_TIMEOUT_SECONDS, transport=self._transport
            ) as client:
                response = await client.get(
                    f"{BASE_URL}/{self._league}/summary", params={"event": event_id}
                )
                response.raise_for_status()
                self._teams = to_team_injuries(response.json())
        except (httpx2.HTTPError, ValueError):
            # Sem ESPN, a tela segue com o último relatório que conseguiu.
            logger.exception("Falha ao buscar o relatório de lesões na ESPN")
        return self._teams

    async def _featured_event_id(self) -> str | None:
        for game in await self._league_scores.games():
            if game.has_team(self._featured):
                return game.event_id
        return None
