from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import (
    get_game_service,
    get_overlay_screen,
    get_overlay_theme,
    get_pregame_report,
    get_provider,
    get_provider_delay,
    get_provider_health,
    get_rivals,
)
from app.models.control import ControlMode
from app.models.event import GameEvent
from app.models.game import GameState
from app.providers.base import Provider
from app.services.game_service import ControlModeError, GameService, NothingToUndoError
from app.services.pregame import Pregame, PregameReport, UnknownQuarterbackError
from app.services.provider_sync import MAX_DELAY_SECONDS, ProviderDelay, ProviderHealth
from app.services.rivals import Rivals
from app.services.screen import OverlayScreen, Screen
from app.services.theme import OverlayTheme, Theme

# Rotas async: rodam no mesmo event loop da sincronização, sem concorrência entre threads.
router = APIRouter(prefix="/api/control")

Service = Annotated[GameService, Depends(get_game_service)]
Health = Annotated[ProviderHealth, Depends(get_provider_health)]
ProviderDep = Annotated[Provider, Depends(get_provider)]
Delay = Annotated[ProviderDelay, Depends(get_provider_delay)]
RivalsDep = Annotated[Rivals, Depends(get_rivals)]
ScreenDep = Annotated[OverlayScreen, Depends(get_overlay_screen)]
ThemeDep = Annotated[OverlayTheme, Depends(get_overlay_theme)]
PregameDep = Annotated[PregameReport, Depends(get_pregame_report)]


class ModeChange(BaseModel):
    mode: ControlMode


class DelayChange(BaseModel):
    seconds: float = Field(ge=0, le=MAX_DELAY_SECONDS)


class ScreenChange(BaseModel):
    screen: Screen


class ThemeChange(BaseModel):
    theme: Theme


class QuarterbackChoice(BaseModel):
    abbr: str
    athlete_id: str


class RivalsChange(BaseModel):
    marked: list[str]


def rivals_status(rivals: Rivals) -> dict[str, list[str]]:
    return {"division": sorted(rivals.division), "marked": sorted(rivals.marked)}


def control_status(
    service: GameService, health: ProviderHealth, provider: Provider, delay: ProviderDelay
) -> dict[str, Any]:
    return {
        "mode": service.control_mode,
        "can_undo": service.can_undo,
        "delay": {"seconds": delay.seconds, "pending": delay.pending},
        "provider": {
            "name": provider.name,
            "healthy": health.healthy,
            "last_success_at": health.last_success_at,
            "last_error": health.last_error,
            "last_error_at": health.last_error_at,
        },
    }


def run_manual(action) -> None:
    try:
        action()
    except (ControlModeError, NothingToUndoError) as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except ValueError as error:  # inclui ValidationError do Pydantic
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error


@router.get("")
async def get_control(
    service: Service, health: Health, provider: ProviderDep, delay: Delay
) -> dict[str, Any]:
    return control_status(service, health, provider, delay)


@router.put("/mode")
async def change_mode(
    change: ModeChange, service: Service, health: Health, provider: ProviderDep, delay: Delay
) -> dict[str, Any]:
    service.set_control_mode(change.mode)
    return control_status(service, health, provider, delay)


@router.put("/delay")
async def change_delay(
    change: DelayChange, service: Service, health: Health, provider: ProviderDep, delay: Delay
) -> dict[str, Any]:
    """Atraso entre o Provider e o Gamecast, para casar com a transmissão. Só pesa em AUTO."""
    delay.seconds = change.seconds
    return control_status(service, health, provider, delay)


@router.put("/game")
async def edit_game(state: GameState, service: Service) -> GameState:
    run_manual(lambda: service.apply_manual(state))
    return service.state


@router.post("/events")
async def register_event(event: GameEvent, service: Service) -> GameState:
    run_manual(lambda: service.announce_manual(event))
    return service.state


@router.post("/undo")
async def undo(service: Service) -> GameState:
    run_manual(service.undo)
    return service.state


@router.post("/flip-field")
async def flip_field(service: Service) -> GameState:
    """Inverte a Field Direction, para casar com a TV. Vale em AUTO e em MANUAL (docs/adr/0006)."""
    service.flip_field_direction()
    return service.state


@router.get("/rivals")
async def get_rivals_list(rivals: RivalsDep) -> dict[str, list[str]]:
    """Rivais do Featured Team: os de divisão (fixos) e os marcados pelo operador."""
    return rivals_status(rivals)


@router.put("/rivals")
async def change_rivals(change: RivalsChange, rivals: RivalsDep) -> dict[str, list[str]]:
    try:
        rivals.set_marked(change.marked)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return rivals_status(rivals)


@router.get("/screen")
async def get_screen(screen: ScreenDep) -> ScreenChange:
    return ScreenChange(screen=screen.screen)


@router.put("/screen")
async def change_screen(change: ScreenChange, screen: ScreenDep) -> ScreenChange:
    """Troca a tela do Gamecast (campo, pré-jogo, lesionados, classificação). Vale em AUTO e em
    MANUAL."""
    screen.set(change.screen)
    return ScreenChange(screen=screen.screen)


@router.get("/theme")
async def get_theme(theme: ThemeDep) -> ThemeChange:
    return ThemeChange(theme=theme.theme)


@router.put("/theme")
async def change_theme(change: ThemeChange, theme: ThemeDep) -> ThemeChange:
    """Troca o Gamecast entre o tema claro e o escuro. Vale em AUTO e em MANUAL."""
    theme.set(change.theme)
    return ThemeChange(theme=theme.theme)


@router.put("/pregame-qb")
async def choose_pregame_quarterback(choice: QuarterbackChoice, report: PregameDep) -> Pregame:
    """Troca o QB do card de um time na tela de pré-jogo. Não é gravado: ao reiniciar, volta o
    líder do time em jardas de passe."""
    try:
        return await report.choose(choice.abbr, choice.athlete_id)
    except UnknownQuarterbackError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
