import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_control, routes_game, routes_ws
from app.dependencies import (
    SYNC_INTERVAL_SECONDS,
    get_game_service,
    get_provider,
    get_provider_delay,
    get_provider_health,
)
from app.services.provider_sync import release_forever, sync_forever

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    service, delay = get_game_service(), get_provider_delay()
    tasks = [
        asyncio.create_task(
            sync_forever(
                get_provider(), service, get_provider_health(), SYNC_INTERVAL_SECONDS, delay
            )
        ),
        asyncio.create_task(release_forever(delay, service)),
    ]
    yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="49ers Live Gamecast", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(routes_game.router)
app.include_router(routes_ws.router)
app.include_router(routes_control.router)

# Páginas e arquivos da interface: o navegador sempre confere com o servidor antes de usar o que
# guardou (304 quando nada mudou). Sem isso, depois de atualizar o app o navegador do StreamYard
# continuava mostrando o CSS e o JS antigos.
NO_CACHE_PREFIXES = ("/static/", "/overlay", "/control")


@app.middleware("http")
async def revalidate_interface_files(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(NO_CACHE_PREFIXES):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/overlay", include_in_schema=False)
def overlay() -> FileResponse:
    return FileResponse(STATIC_DIR / "overlay.html")


@app.get("/control", include_in_schema=False)
def control() -> FileResponse:
    return FileResponse(STATIC_DIR / "control.html")
