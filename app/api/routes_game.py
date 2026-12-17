from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import (
    FEATURED_TEAM,
    get_game_service,
    get_injury_report,
    get_league_scores,
    get_pregame_report,
    get_rivals,
)
from app.models.game import GameState
from app.services.game_service import GameService
from app.services.injuries import InjuryReport, TeamInjuries
from app.services.league_scores import LeagueGameView, LeagueScores
from app.services.pregame import Pregame, PregameReport
from app.services.rivals import Rivals
from app.services.standings import Conference, to_conferences, with_week_games

router = APIRouter(prefix="/api")


@router.get("/game")
def get_game(service: Annotated[GameService, Depends(get_game_service)]) -> GameState:
    return service.state


@router.get("/league-scores")
async def get_league_games(
    scores: Annotated[LeagueScores, Depends(get_league_scores)],
    rivals: Annotated[Rivals, Depends(get_rivals)],
) -> list[LeagueGameView]:
    """Os outros jogos da rodada, com o Outlook para o Featured Team: o quadro do overlay."""
    return await scores.board(FEATURED_TEAM, rivals.teams)


@router.get("/injuries")
async def get_injuries(
    report: Annotated[InjuryReport, Depends(get_injury_report)],
) -> list[TeamInjuries]:
    """Relatório de lesões do jogo do Featured Team: a tela de lesionados do overlay."""
    return await report.teams()


@router.get("/standings")
async def get_standings(
    scores: Annotated[LeagueScores, Depends(get_league_scores)],
) -> list[Conference]:
    """AFC e NFC por seed, cada time com o seu jogo da rodada: a tela de classificação."""
    conferences = to_conferences(await scores.standings())
    return with_week_games(conferences, await scores.games())


@router.get("/pregame")
async def get_pregame(
    report: Annotated[PregameReport, Depends(get_pregame_report)],
) -> Pregame | None:
    """Estádio, clima, forma recente e QBs na temporada: a tela de pré-jogo do overlay."""
    return await report.pregame()
