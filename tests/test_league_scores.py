import asyncio

import httpx2
from fastapi.testclient import TestClient

from app.dependencies import get_league_scores, get_rivals
from app.main import app
from app.services.league_scores import (
    LeagueGame,
    LeagueScores,
    LeagueTeam,
    outlook,
    to_league_games,
    to_ranks,
)
from app.services.rivals import Rivals


def competitor(home_away, abbr, name, score, winner=False):
    return {
        "homeAway": home_away,
        "score": score,
        "winner": winner,
        "team": {"abbreviation": abbr, "shortDisplayName": name},
    }


def event(state, away, home, name=None, period=0, clock=None, date=None):
    status = {"type": {"state": state, "name": name}, "period": period, "displayClock": clock}
    return {"date": date, "competitions": [{"status": status, "competitors": [home, away]}]}


SCOREBOARD = {
    "events": [
        event(
            "post",
            competitor("away", "GB", "Packers", "13"),
            competitor("home", "LAR", "Rams", "26", winner=True),
            period=5,
        ),
        event(
            "in",
            competitor("away", "NYG", "Giants", "34"),
            competitor("home", "IND", "Colts", "30"),
            name="STATUS_IN_PROGRESS",
            period=3,
            clock="5:12",
        ),
        event(
            "pre",
            competitor("away", "SEA", "Seahawks", "0"),
            competitor("home", "SF", "49ers", "0"),
            date="2026-12-14T21:25Z",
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


def test_translates_the_game_situation_to_portuguese():
    final, live, scheduled = to_league_games(SCOREBOARD)

    assert (final.detail, live.detail) == ("FINAL/OT", "Q3 5:12")
    assert (scheduled.detail, scheduled.start) == (None, "2026-12-14T21:25Z")


def game(away, away_score, home, home_score, status="in"):
    return LeagueGame(
        away=LeagueTeam(abbr=away, name=away, score=away_score),
        home=LeagueTeam(abbr=home, name=home, score=home_score),
        status=status,
    )


def test_outlook_is_good_when_the_rival_is_losing_and_bad_when_winning():
    assert outlook(game("CHI", 7, "GB", 10), {"CHI"}) == "good"
    assert outlook(game("CHI", 17, "GB", 10, "post"), {"CHI"}) == "bad"


def test_outlook_is_neutral_without_rival_tied_or_before_kickoff():
    assert outlook(game("NYG", 7, "IND", 10), {"CHI"}) == "neutral"
    assert outlook(game("CHI", 10, "GB", 10), {"CHI"}) == "neutral"
    assert outlook(game("CHI", None, "GB", None, "pre"), {"CHI"}) == "neutral"


def test_between_two_rivals_roots_against_the_better_placed():
    ranks = {"LAR": (-0.7, 2.0), "SEA": (-0.5, 6.0)}
    rams_losing = game("LAR", 10, "SEA", 20)

    assert outlook(rams_losing, {"LAR", "SEA"}, ranks) == "good"
    assert outlook(game("LAR", 30, "SEA", 20), {"LAR", "SEA"}, ranks) == "bad"
    assert outlook(rams_losing, {"LAR", "SEA"}, {}) == "neutral"


STANDINGS = {
    "children": [
        {
            "standings": {
                "entries": [
                    {
                        "team": {"abbreviation": "LAR"},
                        "stats": [
                            {"name": "winPercent", "value": 0.75},
                            {"name": "playoffSeed", "value": 1.0},
                        ],
                    }
                ]
            }
        }
    ]
}


def test_ranks_by_win_percent_then_seed():
    assert to_ranks(STANDINGS) == {"LAR": (-0.75, 1.0)}


def counting_transport(calls, status=200):
    def handle(request):
        calls.append(request.url.path)
        body = STANDINGS if request.url.path.endswith("/standings") else SCOREBOARD
        return httpx2.Response(status, json=body)

    return httpx2.MockTransport(handle)


def test_caches_between_calls_and_keeps_last_result_on_failure():
    calls, now = [], [0.0]
    scores = LeagueScores(transport=counting_transport(calls), clock=lambda: now[0])

    first = asyncio.run(scores.games())
    asyncio.run(scores.games())
    assert len(first) == 3 and len(calls) == 2  # placar e classificação

    scores._transport = counting_transport(calls, status=500)
    now[0] = 1000.0
    assert asyncio.run(scores.games()) == first
    assert len(calls) == 4


def test_endpoint_returns_the_other_games_with_outlook():
    scores = LeagueScores(transport=counting_transport([]))
    app.dependency_overrides[get_league_scores] = lambda: scores
    app.dependency_overrides[get_rivals] = lambda: Rivals("SF")
    try:
        body = TestClient(app).get("/api/league-scores").json()
    finally:
        app.dependency_overrides.clear()

    # Sem o jogo do SF; o Rams (divisão do SF) venceu: ruim para o SF.
    assert [g["status"] for g in body] == ["post", "in"]
    assert body[0]["home"] == {"abbr": "LAR", "name": "Rams", "score": 26, "winner": True}
    assert [g["outlook"] for g in body] == ["bad", "neutral"]


def test_concurrent_requests_wait_for_the_same_fetch():
    calls = []
    scores = LeagueScores(transport=counting_transport(calls))

    async def both():
        return await asyncio.gather(scores.games(), scores.standings())

    games, standings = asyncio.run(both())
    assert len(games) == 3 and standings == STANDINGS and len(calls) == 2
