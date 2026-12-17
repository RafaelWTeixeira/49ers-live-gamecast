import json
from pathlib import Path

from app.models.game import GameState
from app.models.team import Team
from app.providers.espn_provider import team_leaders

FIXTURES = Path(__file__).parent / "fixtures" / "espn"
# Destaques reais do LAR @ SF (27-12, 2026, semana 15), enxugados.
FINAL = json.loads((FIXTURES / "leaders_lar_at_sf_final.json").read_text(encoding="utf-8"))


def test_one_leader_per_category_in_screen_order():
    sf = team_leaders(FINAL)["25"]

    assert [(leader.category, leader.name) for leader in sf] == [
        ("passing", "Brock Purdy"),
        ("rushing", "Christian McCaffrey"),
        ("receiving", "Deebo Samuel Sr."),
        ("sacks", "Osa Odighizuwa"),
        ("tackles", "Ji'Ayir Brown"),
    ]
    assert (sf[0].position, sf[0].jersey) == ("QB", "13")
    assert sf[0].headshot.endswith("/4361741.png")


def test_stat_lines_are_translated():
    lar = {leader.category: leader for leader in team_leaders(FINAL)["14"]}

    assert (lar["passing"].value, lar["passing"].label) == ("236", "jardas")
    assert lar["passing"].detail == "20/34, 2 INT"
    assert lar["rushing"].detail == "11 corridas"
    assert lar["receiving"].detail == "3 recepções"
    assert (lar["sacks"].value, lar["sacks"].label, lar["sacks"].detail) == ("1", "sack", None)
    assert (lar["tackles"].label, lar["tackles"].detail) == ("tackles", "9 solo")


def test_season_numbers_keep_the_espn_format_and_missing_categories_are_skipped():
    summary = {
        "leaders": [
            {
                "team": {"id": "25"},
                "leaders": [
                    {
                        "name": "passingYards",
                        "leaders": [
                            {
                                "mainStat": {"value": "3,149", "label": "YDS"},
                                "summary": "251/352, 29 TD, 5 INT",
                                "athlete": {"displayName": "Brock Purdy"},
                            }
                        ],
                    },
                    {
                        "name": "rushingYards",
                        "leaders": [
                            {
                                "mainStat": {"value": "787", "label": "YDS"},
                                "summary": "171 CAR, 11 TD",
                                "athlete": {"displayName": "Christian McCaffrey"},
                            }
                        ],
                    },
                    {"name": "receivingYards", "leaders": []},
                    {"name": "puntYards", "leaders": [{"athlete": {"displayName": "X"}}]},
                ],
            }
        ]
    }

    purdy, mccaffrey = team_leaders(summary)["25"]
    assert (purdy.value, purdy.detail) == ("3,149", "251/352, 29 TD, 5 INT")
    # Na temporada vem vírgula depois da palavra: "171 CAR, 11 TD".
    assert mccaffrey.detail == "171 corridas, 11 TD"


def test_no_leaders_from_espn():
    assert team_leaders({}) == {}


def test_manual_mode_drops_the_leaders():
    leaders = team_leaders(FINAL)
    state = GameState(
        featured=Team(
            abbr="SF",
            name="49ers",
            primary_color="#AA0000",
            secondary_color="#B3995D",
            leaders=leaders["25"],
        ),
        opponent=Team(
            abbr="LAR",
            name="Rams",
            primary_color="#003594",
            secondary_color="#FFA300",
            leaders=leaders["14"],
        ),
    )

    manual = state.without_provider_stats()
    assert manual.featured.leaders == manual.opponent.leaders == []
