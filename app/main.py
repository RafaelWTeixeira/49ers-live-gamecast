import asyncio
import hashlib
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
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


def asset_version(static_dir: Path) -> str:
    """Muda sempre que algum arquivo da interface muda."""
    digest = hashlib.sha256()
    for path in sorted(p for p in static_dir.rglob("*") if p.is_file()):
        digest.update(path.relative_to(static_dir).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


# As páginas pedem CSS, JS e imagens em /assets/<versão>/: cada versão do app tem endereços novos,
# então o navegador do StreamYard não tem como reaproveitar arquivos de uma versão anterior.
ASSETS_PREFIX = f"/assets/{asset_version(STATIC_DIR)}"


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
app.mount(ASSETS_PREFIX, StaticFiles(directory=STATIC_DIR), name="assets")
app.include_router(routes_game.router)
app.include_router(routes_ws.router)
app.include_router(routes_control.router)

# Páginas e arquivos da interface: o navegador sempre confere com o servidor antes de usar o que
# guardou (304 quando nada mudou).
NO_CACHE_PREFIXES = ("/static/", "/assets/", "/overlay", "/control")


@app.middleware("http")
async def revalidate_interface_files(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(NO_CACHE_PREFIXES):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def health() -> dict[str, str]:
    return {"status": "ok"}


def page(name: str) -> HTMLResponse:
    html = (STATIC_DIR / name).read_text(encoding="utf-8")
    return HTMLResponse(html.replace('"/static/', f'"{ASSETS_PREFIX}/'))


@app.get("/overlay", include_in_schema=False)
def overlay() -> HTMLResponse:
    return page("overlay.html")


@app.get("/control", include_in_schema=False)
def control() -> HTMLResponse:
    return page("control.html")
