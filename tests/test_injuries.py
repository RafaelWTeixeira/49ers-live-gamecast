import asyncio

import httpx2
from fastapi.testclient import TestClient

from app.dependencies import get_injury_report
from app.main import app
from app.services.injuries import InjuryReport, to_team_injuries
from app.services.league_scores import LeagueGame, LeagueScores, LeagueTeam


def injury(name, status, part=None, position="WR"):
    return {
        "status": status,
        "athlete": {
            "displayName": name,
            "jersey": "7",
            "position": {"abbreviation": position},
            "headshot": {"href": f"https://espn/{name}.png"},
        },
        "details": {"type": part} if part else {},
    }


SUMMARY = {
    "injuries": [
        {
            "team": {"abbreviation": "SF"},
            "injuries": [
                injury("Zed", "Questionable", "Hamstring"),
                injury("Ana", "Injured Reserve", "Knee - MCL"),
                injury("Bia", "Out", "Undisclosed"),
                injury("Caio", "Active"),
                injury("Davi", "Doubtful", "Turf Toe"),
            ],
        },
        {"team": {"abbreviation": "LAR"}, "injuries": []},
    ]
}


def test_groups_by_status_translates_body_parts_and_skips_active_players():
    sf, lar = to_team_injuries(SUMMARY)

    assert [(p.name, p.status, p.injury) for p in sf.players] == [
        ("Bia", "OUT", None),
        ("Davi", "DOUBTFUL", "Turf Toe"),
        ("Zed", "QUESTIONABLE", "Posterior da coxa"),
        ("Ana", "IR", "Joelho - MCL"),
    ]
    assert sf.players[0].headshot == "https://espn/Bia.png"
    assert (lar.abbr, lar.players) == ("LAR", [])


class FixedScores(LeagueScores):
    async def games(self):
        team = LeagueTeam(abbr="SF", name="49ers")
        other = LeagueTeam(abbr="LAR", name="Rams")
        return [LeagueGame(event_id="401", away=other, home=team, status="pre")]


def test_finds_the_featured_game_and_caches_the_report():
    calls = []

    def handle(request):
        calls.append(request.url.params["event"])
        return httpx2.Response(200, json=SUMMARY)

    report = InjuryReport("SF", FixedScores(), transport=httpx2.MockTransport(handle))
    first = asyncio.run(report.teams())
    asyncio.run(report.teams())

    assert [t.abbr for t in first] == ["SF", "LAR"]
    assert calls == ["401"]


class SlowScores(FixedScores):
    async def games(self):
        await asyncio.sleep(0)
        return await super().games()


def test_concurrent_requests_wait_for_the_same_fetch():
    # O preview do painel e a janela do StreamYard pedem o relatório ao mesmo tempo.
    calls = []

    def handle(request):
        calls.append(request.url.params["event"])
        return httpx2.Response(200, json=SUMMARY)

    report = InjuryReport("SF", SlowScores(), transport=httpx2.MockTransport(handle))

    async def both():
        return await asyncio.gather(report.teams(), report.teams())

    first, second = asyncio.run(both())
    assert [t.abbr for t in first] == [t.abbr for t in second] == ["SF", "LAR"]
    assert calls == ["401"]


def test_endpoint_returns_the_report():
    report = InjuryReport(
        "SF",
        FixedScores(),
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, json=SUMMARY)),
    )
    app.dependency_overrides[get_injury_report] = lambda: report
    try:
        body = TestClient(app).get("/api/injuries").json()
    finally:
        app.dependency_overrides.clear()

    assert body[0]["players"][0] == {
        "name": "Bia",
        "position": "WR",
        "jersey": "7",
        "status": "OUT",
        "injury": None,
        "headshot": "https://espn/Bia.png",
    }
