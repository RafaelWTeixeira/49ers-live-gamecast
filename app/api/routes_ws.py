import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.dependencies import get_game_service, get_overlay_screen, get_pregame_report
from app.models.event import GameEvent
from app.models.game import GameState
from app.services.game_service import GameService
from app.services.pregame import PregameReport
from app.services.screen import OverlayScreen

router = APIRouter()


class PregameChanged:
    """O operador trocou um QB do pré-jogo: o overlay busca o pré-jogo de novo."""


Update = GameState | GameEvent | str | PregameChanged


def to_message(item: Update) -> dict[str, Any]:
    if isinstance(item, PregameChanged):
        return {"type": "PREGAME"}
    if isinstance(item, GameEvent):
        return {"type": "GAME_EVENT", "event": item.model_dump(mode="json")}
    if isinstance(item, str):
        return {"type": "SCREEN", "screen": item}
    return {"type": "GAME_STATE", "game": item.model_dump(mode="json")}


@router.websocket("/ws/game")
async def game_updates(
    websocket: WebSocket,
    service: Annotated[GameService, Depends(get_game_service)],
    screen: Annotated[OverlayScreen, Depends(get_overlay_screen)],
    pregame: Annotated[PregameReport, Depends(get_pregame_report)],
) -> None:
    """Envia o Game State e a tela atuais ao conectar e, depois, cada mudança, cada Game Event
    e cada troca de tela ou de QB do pré-jogo."""
    await websocket.accept()

    # O GameService pode ser atualizado de outra thread (rotas síncronas), daí o threadsafe.
    loop = asyncio.get_running_loop()
    outbox: asyncio.Queue[Update] = asyncio.Queue()

    def enqueue(item: Update) -> None:
        loop.call_soon_threadsafe(outbox.put_nowait, item)

    unsubscribers = [
        service.subscribe(enqueue),
        screen.subscribe(enqueue),
        pregame.subscribe(lambda: enqueue(PregameChanged())),
    ]

    async def send_updates() -> None:
        await websocket.send_json(to_message(service.state))
        await websocket.send_json(to_message(screen.screen))
        while True:
            await websocket.send_json(to_message(await outbox.get()))

    sender = asyncio.create_task(send_updates())
    try:
        # O overlay não envia nada; ler serve para perceber a desconexão.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        for unsubscribe in unsubscribers:
            unsubscribe()
        sender.cancel()
