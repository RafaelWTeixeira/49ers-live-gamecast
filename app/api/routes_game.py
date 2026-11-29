from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import get_game_service, get_league_scores
from app.models.game import GameState
from app.services.game_service import GameService
from app.services.league_scores import LeagueGame, LeagueScores

router = APIRouter(prefix="/api")


@router.get("/game")
def get_game(service: Annotated[GameService, Depends(get_game_service)]) -> GameState:
    return service.state


@router.get("/league-scores")
async def get_league_games(
    scores: Annotated[LeagueScores, Depends(get_league_scores)],
) -> list[LeagueGame]:
    """Placar da rodada, para o letreiro do overlay."""
    return await scores.games()
