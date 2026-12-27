import asyncio
import json
from pathlib import Path

import httpx2
from fastapi.testclient import TestClient

from app.dependencies import get_pregame_report
from app.main import app
from app.services.league_scores import LeagueGame, LeagueScores, LeagueTeam
from app.services.pregame import (
    PregameReport,
    UnknownQuarterbackError,
    to_pregame,
    to_quarterback_stats,
    to_roster_quarterbacks,
)

FIXTURES = Path(__file__).parent / "fixtures" / "espn"
# Summary real do SF @ LAC antes do kickoff (2026, semana 15), enxugado.
SUMMARY = json.loads((FIXTURES / "summary_sf_at_lac_pre.json").read_text(encoding="utf-8"))
OVERVIEW = json.loads((FIXTURES / "athlete_overview_purdy.json").read_text(encoding="utf-8"))
# Elenco real do SF, só com QBs e RBs.
ROSTER = json.loads((FIXTURES / "roster_sf.json").read_text(encoding="utf-8"))


def test_game_info_converts_weather_to_celsius_and_kmh():
    info = to_pregame(SUMMARY).info

    assert info.start == "2026-12-18T01:15Z"
    assert (info.venue, info.city, info.grass) == ("SoFi Stadium", "Inglewood, CA", False)
    assert info.weather.model_dump() == {
        "temperature_c": 20,
        "condition": "Predomínio de céu limpo",
        "precipitation": 0,
        "gust_kmh": 10,
    }


def test_recent_games_are_scored_from_the_team_side():
    teams = {t.abbr: t for t in to_pregame(SUMMARY).teams}
    lac = teams["LAC"]

    assert lac.record == "2-11"
    # Vitória fora (23-20 em BAL) e derrota em casa (24-27 para NYJ).
    first, second = lac.recent_games[:2]
    assert (first.home, first.opponent, first.result, first.points, first.opponent_points) == (
        False,
        "BAL",
        "W",
        23,
        20,
    )
    assert (second.home, second.opponent, second.result, second.points) == (True, "NYJ", "L", 24)
    assert [g.result for g in teams["SF"].recent_games] == ["W"] * 5


def test_passing_leader_is_the_quarterback_card():
    teams = {t.abbr: t for t in to_pregame(SUMMARY).teams}

    purdy = teams["SF"].quarterbacks[0]
    assert (purdy.id, purdy.name, purdy.jersey) == ("4361741", "Brock Purdy", "13")
    assert teams["LAC"].quarterbacks[0].name == "Justin Herbert"


def test_roster_quarterbacks_skip_other_positions():
    assert [qb.name for qb in to_roster_quarterbacks(ROSTER)] == ["Mac Jones", "Brock Purdy"]


def test_season_and_last_five_from_the_athlete_overview():
    season, last_five = to_quarterback_stats(OVERVIEW)

    assert season.model_dump() == {
        "completions": 251,
        "attempts": 352,
        "completion_pct": 71.3,
        "yards": 3149,
        "touchdowns": 29,
        "interceptions": 5,
        "rating": 120.3,
        "rush_yards": 260,
        "rush_touchdowns": 2,
    }
    assert (last_five.yards, last_five.touchdowns) == (1401, 14)


class FixedScores(LeagueScores):
    async def games(self):
        await asyncio.sleep(0)
        sf, lac = LeagueTeam(abbr="SF", name="49ers"), LeagueTeam(abbr="LAC", name="Chargers")
        return [LeagueGame(event_id="401873124", away=sf, home=lac, status="pre")]


# Overview de mentira para o reserva: menos jardas que o Purdy.
BACKUP = json.loads(json.dumps(OVERVIEW).replace('"3,149"', '"412"'))


def espn(calls, overview_status=200):
    def handle(request):
        path = request.url.path
        calls.append(path.rsplit("/", 2)[-2:])
        if path.endswith("/summary"):
            return httpx2.Response(200, json=SUMMARY)
        if path.endswith("/sf/roster"):
            return httpx2.Response(200, json=ROSTER)
        if path.endswith("/roster"):
            return httpx2.Response(200, json={"athletes": []})
        overview = BACKUP if "/4241464/" in path else OVERVIEW
        return httpx2.Response(overview_status, json=overview)

    return httpx2.MockTransport(handle)


def test_fetches_everything_once_with_the_passing_leader_as_default():
    calls = []
    report = PregameReport("SF", FixedScores(), transport=espn(calls))

    async def twice():
        return await asyncio.gather(report.pregame(), report.pregame())

    first, second = asyncio.run(twice())

    assert first == second
    assert sorted(calls) == [
        ["4038941", "overview"],
        ["4241464", "overview"],
        ["4361741", "overview"],
        ["lac", "roster"],
        ["nfl", "summary"],
        ["sf", "roster"],
    ]
    sf = next(t for t in first.teams if t.abbr == "SF")
    assert [qb.name for qb in sf.quarterbacks] == ["Brock Purdy", "Mac Jones"]
    assert (sf.quarterback.name, sf.quarterback.season.yards) == ("Brock Purdy", 3149)
    assert sf.quarterbacks[1].season.yards == 412


def test_operator_chooses_another_quarterback_and_listeners_hear_it():
    report = PregameReport("SF", FixedScores(), transport=espn([]))
    heard = []
    report.subscribe(lambda: heard.append(True))

    chosen = asyncio.run(report.choose("SF", "4241464"))
    again = asyncio.run(report.pregame())

    for pregame in (chosen, again):
        teams = {t.abbr: t for t in pregame.teams}
        assert teams["SF"].quarterback.name == "Mac Jones"
        assert teams["LAC"].quarterback.name == "Justin Herbert"
    assert heard == [True]


def test_rejects_a_quarterback_from_another_team():
    report = PregameReport("SF", FixedScores(), transport=espn([]))

    try:
        asyncio.run(report.choose("LAC", "4361741"))
    except UnknownQuarterbackError:
        pass
    else:
        raise AssertionError("Purdy não é QB do LAC")


def test_quarterback_card_survives_a_failed_overview():
    report = PregameReport("SF", FixedScores(), transport=espn([], overview_status=503))
    pregame = asyncio.run(report.pregame())

    sf = next(t for t in pregame.teams if t.abbr == "SF")
    assert (sf.quarterback.name, sf.quarterback.season) == ("Brock Purdy", None)


def test_endpoints_return_the_pregame_and_push_the_choice_to_the_overlay():
    report = PregameReport("SF", FixedScores(), transport=espn([]))
    app.dependency_overrides[get_pregame_report] = lambda: report
    client = TestClient(app)
    try:
        body = client.get("/api/pregame").json()
        with client.websocket_connect("/ws/game") as ws:
            ws.receive_json()
            ws.receive_json()
            ws.receive_json()
            chosen = client.put(
                "/api/control/pregame-qb", json={"abbr": "SF", "athlete_id": "4241464"}
            )
            pushed = ws.receive_json()
        wrong = client.put("/api/control/pregame-qb", json={"abbr": "SF", "athlete_id": "1"})
    finally:
        app.dependency_overrides.clear()

    assert body["season"] == 2026
    assert body["info"]["venue"] == "SoFi Stadium"
    assert [t["abbr"] for t in body["teams"]] == ["LAC", "SF"]
    assert chosen.json()["teams"][1]["quarterback"]["name"] == "Mac Jones"
    assert pushed == {"type": "PREGAME"}
    assert wrong.status_code == 422
