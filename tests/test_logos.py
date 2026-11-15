from pathlib import Path

from app.models.game import GameState
from app.models.team import Team

LOGOS = Path(__file__).parent.parent / "app" / "static" / "img" / "logos"

# Siglas da ESPN: o overlay procura o logo por elas (field.js, logoUrl).
NFL_TEAMS = (
    "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC "
    "LV LAC LAR MIA MIN NE NO NYG NYJ PHI PIT SF SEA TB TEN WSH"
).split()


def test_every_team_has_a_logo():
    missing = [abbr for abbr in NFL_TEAMS if not (LOGOS / f"{abbr.lower()}.png").is_file()]
    assert missing == []


def test_home_team_defaults_to_the_featured_team():
    team = Team(abbr="SF", name="49ers", primary_color="#AA0000", secondary_color="#B3995D")
    assert GameState(featured=team, opponent=team).home_team == "featured"
