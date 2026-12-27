import os
from functools import lru_cache
from pathlib import Path

from app.models.control import ControlMode
from app.providers.base import Provider
from app.providers.espn_provider import EspnProvider
from app.providers.mock_provider import MockProvider
from app.services.game_service import GameService
from app.services.injuries import InjuryReport
from app.services.league_scores import LeagueScores
from app.services.pregame import PregameReport
from app.services.provider_sync import ProviderDelay, ProviderHealth
from app.services.rivals import Rivals
from app.services.screen import OverlayScreen
from app.services.theme import OverlayTheme

ROOT_DIR = Path(__file__).parent.parent
MOCK_GAME_PATH = ROOT_DIR / "mock" / "game.json"
MOCK_PLAYS_PATH = ROOT_DIR / "mock" / "plays.json"
# Snapshot e gravações. O executável aponta para uma pasta ao lado do .exe (app/launcher.py).
DATA_DIR = Path(os.getenv("GAMECAST_DATA_DIR") or ROOT_DIR / "data")
SNAPSHOT_PATH = DATA_DIR / "game_state.json"
RECORDINGS_DIR = DATA_DIR / "recordings"
# Rivais marcados no painel, além dos de divisão (app/services/rivals.py).
RIVALS_PATH = DATA_DIR / "rivals.json"
# Tema do Gamecast escolhido no painel (app/services/theme.py).
THEME_PATH = DATA_DIR / "theme.json"

SYNC_INTERVAL_SECONDS = float(os.getenv("GAMECAST_SYNC_INTERVAL", "3"))
# Atraso inicial do Provider, em segundos; o operador ajusta no painel (/control).
DELAY_SECONDS = float(os.getenv("GAMECAST_DELAY_SECONDS", "0"))
# Modo inicial quando não há snapshot; com snapshot, vale o modo gravado.
DEFAULT_CONTROL_MODE = ControlMode(os.getenv("GAMECAST_CONTROL_MODE", "AUTO").upper())

# "mock" (padrão, desenvolvimento) ou "espn" (jogo real). Ver README.
PROVIDER = os.getenv("GAMECAST_PROVIDER", "mock").lower()
FEATURED_TEAM = os.getenv("GAMECAST_FEATURED_TEAM", "SF").upper()
# Sem evento, a ESPN usa o jogo do Featured Team em andamento ou o próximo.
ESPN_EVENT = os.getenv("GAMECAST_ESPN_EVENT") or None
ESPN_LEAGUE = os.getenv("GAMECAST_ESPN_LEAGUE", "nfl")


@lru_cache
def get_game_service() -> GameService:
    return GameService.restore(SNAPSHOT_PATH, MOCK_GAME_PATH, DEFAULT_CONTROL_MODE)


@lru_cache
def get_provider() -> Provider:
    if PROVIDER == "espn":
        return EspnProvider(FEATURED_TEAM, ESPN_EVENT, ESPN_LEAGUE, record_root=RECORDINGS_DIR)
    if PROVIDER == "mock":
        return MockProvider.from_files(MOCK_GAME_PATH, MOCK_PLAYS_PATH)
    raise ValueError(f"GAMECAST_PROVIDER inválido: {PROVIDER!r} (use 'mock' ou 'espn')")


@lru_cache
def get_provider_health() -> ProviderHealth:
    return ProviderHealth()


@lru_cache
def get_provider_delay() -> ProviderDelay:
    return ProviderDelay(DELAY_SECONDS)


@lru_cache
def get_league_scores() -> LeagueScores:
    return LeagueScores(ESPN_LEAGUE)


@lru_cache
def get_rivals() -> Rivals:
    return Rivals(FEATURED_TEAM, RIVALS_PATH)


@lru_cache
def get_injury_report() -> InjuryReport:
    return InjuryReport(FEATURED_TEAM, get_league_scores(), ESPN_LEAGUE, ESPN_EVENT)


@lru_cache
def get_pregame_report() -> PregameReport:
    return PregameReport(FEATURED_TEAM, get_league_scores(), ESPN_LEAGUE, ESPN_EVENT)


@lru_cache
def get_overlay_screen() -> OverlayScreen:
    return OverlayScreen()


@lru_cache
def get_overlay_theme() -> OverlayTheme:
    return OverlayTheme(THEME_PATH)
