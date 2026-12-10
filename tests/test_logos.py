from pathlib import Path

from app.models.game import GameState
from app.models.team import NFL_DIVISIONS, NFL_TEAMS, Team

LOGOS = Path(__file__).parent.parent / "app" / "static" / "img" / "logos"


def test_every_team_has_a_logo():
    missing = [abbr for abbr in NFL_TEAMS if not (LOGOS / f"{abbr.lower()}.png").is_file()]
    assert missing == []


def test_home_team_defaults_to_the_featured_team():
    team = Team(abbr="SF", name="49ers", primary_color="#AA0000", secondary_color="#B3995D")
    assert GameState(featured=team, opponent=team).home_team == "featured"


def test_divisions_cover_every_team_once():
    assert sorted(t for division in NFL_DIVISIONS for t in division) == sorted(NFL_TEAMS)
