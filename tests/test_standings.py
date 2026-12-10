import httpx2
from fastapi.testclient import TestClient

from app.dependencies import get_league_scores
from app.main import app
from app.models.team import NFL_TEAMS, division_of
from app.services.league_scores import LeagueGame, LeagueScores, LeagueTeam
from app.services.standings import to_conferences, with_week_games


def entry(abbr, name, seed, wins, losses, ties=0, clincher=None):
    stats = [
        {"name": "playoffSeed", "value": float(seed)},
        {"name": "wins", "value": float(wins)},
        {"name": "losses", "value": float(losses)},
        {"name": "ties", "value": float(ties)},
        {"name": "winPercent", "value": wins / max(wins + losses + ties, 1)},
    ]
    if clincher:
        stats.append({"name": "clincher", "value": 0.0, "displayValue": clincher})
    return {"team": {"abbreviation": abbr, "shortDisplayName": name}, "stats": stats}


STANDINGS = {
    "children": [
        {
            "abbreviation": "NFC",
            "standings": {
                "entries": [
                    entry("ARI", "Cardinals", 14, 4, 9, clincher="e"),
                    entry("SF", "49ers", 1, 11, 1, clincher="x"),
                    entry("NYG", "Giants", 3, 7, 4, ties=1),
                    entry("LAR", "Rams", 9, 7, 5),
                ]
            },
        },
        {"abbreviation": "AFC", "standings": {"entries": [entry("BUF", "Bills", 1, 10, 2)]}},
    ]
}


def game(status, away, home, away_score=None, home_score=None):
    return LeagueGame(
        away=LeagueTeam(abbr=away, name=away, score=away_score),
        home=LeagueTeam(abbr=home, name=home, score=home_score),
        status=status,
        detail="FINAL" if status == "post" else "Q3 5:12" if status == "in" else None,
    )


def test_orders_each_conference_by_seed_with_record_clincher_and_division():
    nfc, afc = to_conferences(STANDINGS)
    assert nfc.abbr == "NFC" and afc.abbr == "AFC"
    assert [t.abbr for t in nfc.teams] == ["SF", "NYG", "LAR", "ARI"]
    sf, nyg, _, ari = nfc.teams
    assert (sf.seed, sf.wins, sf.losses, sf.clincher, sf.division) == (1, 11, 1, "x", "NFC West")
    assert nyg.ties == 1 and nyg.clincher is None
    assert ari.eliminated


def test_each_team_carries_its_week_game_from_its_own_side():
    games = [game("post", "LAR", "SF", 17, 24), game("in", "NYG", "ARI", 21, 10)]
    (nfc, afc) = with_week_games(to_conferences(STANDINGS), games)
    sf, nyg, lar, ari = nfc.teams
    assert (sf.game.opponent, sf.game.home, sf.game.result, sf.game.score) == ("LAR", True, "W", 24)
    assert (lar.game.result, lar.game.score, lar.game.opponent_score) == ("L", 17, 24)
    assert nyg.game.status == "in" and nyg.game.result is None and not nyg.game.home
    assert afc.teams[0].game is None and afc.teams[0].bye  # BUF sem jogo: folga


def test_without_week_games_nobody_is_on_bye():
    (nfc, _) = with_week_games(to_conferences(STANDINGS), [])
    assert not any(team.bye for team in nfc.teams)


def test_every_team_has_a_division():
    assert all(division_of(abbr) for abbr in NFL_TEAMS)
    assert division_of("XYZ") is None


def test_endpoint_returns_the_conferences_with_week_games():
    def handle(request):
        if request.url.path.endswith("/standings"):
            return httpx2.Response(200, json=STANDINGS)
        return httpx2.Response(200, json={"events": []})

    app.dependency_overrides[get_league_scores] = lambda: LeagueScores(
        transport=httpx2.MockTransport(handle)
    )
    try:
        with TestClient(app) as client:
            body = client.get("/api/standings").json()
    finally:
        app.dependency_overrides.clear()
    assert [c["abbr"] for c in body] == ["NFC", "AFC"]
    assert body[0]["teams"][0]["abbr"] == "SF"
