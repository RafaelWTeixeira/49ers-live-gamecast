"""Classificação da AFC e da NFC, para a tela de classificação do Gamecast.

Vem da classificação da ESPN por conferência: cada time com seed (1 a 16, já com os critérios
de desempate da ESPN), campanha e Clincher. A ordem por seed também dá a ordem dentro da
divisão, porque o líder da divisão sempre tem seed melhor que os outros três.

Cada time leva o seu jogo da rodada (do placar da rodada), para a tela mostrar quem está
jogando e quem já venceu ou perdeu enquanto a ESPN ainda não atualizou a campanha.
"""

from typing import Any, Literal

from pydantic import BaseModel

from app.models.team import division_of
from app.services.league_scores import GameStatus, LeagueGame

Json = dict[str, Any]
Result = Literal["W", "L", "T"]

# Clinchers da ESPN: x classificado, y campeão da divisão, z bye, * mando até o Super Bowl,
# e eliminado.
CLINCHERS = {"x", "y", "z", "*", "e"}


class TeamGame(BaseModel):
    """O jogo da rodada do ponto de vista do time."""

    opponent: str
    home: bool
    status: GameStatus
    detail: str | None = None
    start: str | None = None
    score: int | None = None
    opponent_score: int | None = None
    # Só no final: vitória, derrota ou empate.
    result: Result | None = None


class StandingsTeam(BaseModel):
    abbr: str
    name: str
    seed: int
    wins: int
    losses: int
    ties: int = 0
    clincher: str | None = None
    division: str | None = None
    game: TeamGame | None = None
    # Sem jogo na rodada (só faz sentido quando o placar da rodada veio).
    bye: bool = False

    @property
    def eliminated(self) -> bool:
        return self.clincher == "e"


class Conference(BaseModel):
    abbr: str
    # Do seed 1 ao 16.
    teams: list[StandingsTeam]


def _int(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def to_conferences(standings: Json) -> list[Conference]:
    conferences = []
    for child in standings.get("children") or []:
        teams = []
        for entry in (child.get("standings") or {}).get("entries") or []:
            team = entry.get("team") or {}
            abbr = team.get("abbreviation")
            if not abbr:
                continue
            stats = {s.get("name"): s for s in entry.get("stats") or []}
            clincher = (stats.get("clincher") or {}).get("displayValue")
            teams.append(
                StandingsTeam(
                    abbr=abbr,
                    name=team.get("shortDisplayName") or team.get("name") or abbr,
                    seed=_int((stats.get("playoffSeed") or {}).get("value")) or 99,
                    wins=_int((stats.get("wins") or {}).get("value")),
                    losses=_int((stats.get("losses") or {}).get("value")),
                    ties=_int((stats.get("ties") or {}).get("value")),
                    clincher=clincher if clincher in CLINCHERS else None,
                    division=division_of(abbr),
                )
            )
        if teams:
            teams.sort(key=lambda t: t.seed)
            conferences.append(Conference(abbr=child.get("abbreviation") or "?", teams=teams))
    return conferences


def team_game(game: LeagueGame, abbr: str) -> TeamGame:
    home = game.home.abbr == abbr
    team, other = (game.home, game.away) if home else (game.away, game.home)
    result = None
    if game.status == "post" and team.score is not None and other.score is not None:
        result = "W" if team.score > other.score else "L" if team.score < other.score else "T"
    return TeamGame(
        opponent=other.abbr,
        home=home,
        status=game.status,
        detail=game.detail,
        start=game.start,
        score=team.score,
        opponent_score=other.score,
        result=result,
    )


def with_week_games(conferences: list[Conference], games: list[LeagueGame]) -> list[Conference]:
    """Cada time com o seu jogo da rodada; sem jogo e com rodada conhecida, folga."""
    by_team = {abbr: game for game in games for abbr in (game.away.abbr, game.home.abbr)}
    return [
        Conference(
            abbr=conference.abbr,
            teams=[
                team.model_copy(
                    update={
                        "game": team_game(by_team[team.abbr], team.abbr)
                        if team.abbr in by_team
                        else None,
                        "bye": bool(games) and team.abbr not in by_team,
                    }
                )
                for team in conference.teams
            ],
        )
        for conference in conferences
    ]
