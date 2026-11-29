import asyncio

import httpx2
from fastapi.testclient import TestClient

from app.dependencies import get_league_scores
from app.main import app
from app.services.league_scores import LeagueScores, to_league_games


def competitor(home_away, abbr, name, score, winner=False):
    return {
        "homeAway": home_away,
        "score": score,
        "winner": winner,
        "team": {"abbreviation": abbr, "shortDisplayName": name},
    }


def event(state, away, home):
    return {"competitions": [{"status": {"type": {"state": state}}, "competitors": [home, away]}]}


SCOREBOARD = {
    "events": [
        event(
            "post",
            competitor("away", "GB", "Packers", "13"),
            competitor("home", "LAR", "Rams", "26", winner=True),
        ),
        event(
            "in",
            competitor("away", "NYG", "Giants", "34"),
            competitor("home", "IND", "Colts", "30"),
        ),
        event(
            "pre",
            competitor("away", "SEA", "Seahawks", "0"),
            competitor("home", "SF", "49ers", "0"),
        ),
    ]
}


def test_translates_each_game_status_and_winner():
    final, live, scheduled = to_league_games(SCOREBOARD)

    assert (final.status, final.away.name, final.away.score) == ("post", "Packers", 13)
    assert final.home.winner and not final.away.winner
    assert (live.status, live.away.score, live.home.score) == ("in", 34, 30)
    assert not live.away.winner
    assert scheduled.status == "pre"
    assert scheduled.away.score is None and scheduled.home.score is None


def counting_transport(calls, status=200):
    def handle(request):
        calls.append(request.url.path)
        return httpx2.Response(status, json=SCOREBOARD)

    return httpx2.MockTransport(handle)


def test_caches_between_calls_and_keeps_last_result_on_failure():
    calls, now = [], [0.0]
    scores = LeagueScores(transport=counting_transport(calls), clock=lambda: now[0])

    first = asyncio.run(scores.games())
    asyncio.run(scores.games())
    assert len(first) == 3 and len(calls) == 1

    scores._transport = counting_transport(calls, status=500)
    now[0] = 1000.0
    assert asyncio.run(scores.games()) == first
    assert len(calls) == 2


def test_endpoint_returns_league_games():
    scores = LeagueScores(transport=counting_transport([]))
    app.dependency_overrides[get_league_scores] = lambda: scores
    try:
        body = TestClient(app).get("/api/league-scores").json()
    finally:
        app.dependency_overrides.clear()

    assert [g["status"] for g in body] == ["post", "in", "pre"]
    assert body[0]["home"] == {"abbr": "LAR", "name": "Rams", "score": 26, "winner": True}
