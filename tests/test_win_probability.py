import json
from pathlib import Path

from app.models.game import GameState
from app.models.team import Team
from app.providers.espn_provider import Matchup, win_probability

FIXTURES = Path(__file__).parent / "fixtures" / "espn"
# Série real do LAR @ SF (27-12, 2026, semana 15), com as jogadas enxugadas. O `predictor` foi
# acrescentado à mão: a ESPN só o manda antes do jogo.
FINAL = json.loads((FIXTURES / "winprobability_lar_at_sf_final.json").read_text(encoding="utf-8"))
SF_AT_HOME = Matchup(featured_id="25", featured_is_home=True)


def test_series_runs_through_the_game_clock():
    probability = win_probability(FINAL, SF_AT_HOME)

    assert probability.pregame == 0.648
    elapsed = [p.elapsed for p in probability.points]
    assert elapsed == sorted(elapsed)
    assert (elapsed[0], elapsed[-1]) == (0, 3600)
    assert probability.points[-1].featured == 1.0


def test_scoring_plays_add_up_to_the_final_score():
    # Os marcadores de fim de quarto vêm com 0-0: não podem virar um placar novo.
    points = win_probability(FINAL, SF_AT_HOME).points

    scored = {"featured": 0, "opponent": 0}
    for point in points:
        if point.scoring_side:
            scored[point.scoring_side] += point.points
    assert scored == {"featured": 27, "opponent": 12}


def test_away_featured_team_takes_the_complement_without_the_tie():
    summary = {
        "winprobability": [{"homeWinPercentage": 0.7, "tiePercentage": 0.02, "playId": "1"}],
        "drives": {
            "previous": [
                {"plays": [{"id": "1", "period": {"number": 2}, "clock": {"displayValue": "9:48"}}]}
            ]
        },
        "predictor": {"homeTeam": {"id": "24", "gameProjection": "13.9"}},
    }
    probability = win_probability(summary, Matchup(featured_id="25", featured_is_home=False))

    (point,) = probability.points
    assert point.elapsed == 900 + 312
    assert round(point.featured, 2) == 0.28
    # Só veio a projeção do mandante: a do Featured Team fica sem.
    assert probability.pregame is None


def test_overtime_starts_after_regulation_and_missing_data_is_skipped():
    plays = [
        {"id": "1", "period": {"number": 5}, "clock": {"displayValue": "8:00"}},
        {"id": "2", "period": {"number": 5}, "clock": {}},
    ]
    summary = {
        "winprobability": [
            {"homeWinPercentage": 0.5, "playId": "1"},
            {"homeWinPercentage": 0.6, "playId": "2"},
            {"homeWinPercentage": 0.6, "playId": "99"},
        ],
        "drives": {"current": {"plays": plays}},
    }

    (point,) = win_probability(summary, SF_AT_HOME).points
    assert point.elapsed == 3600 + 120


def test_nothing_from_espn_means_no_win_probability():
    assert win_probability({}, SF_AT_HOME) is None


def test_manual_mode_drops_the_win_probability():
    state = GameState(
        featured=Team(abbr="SF", name="49ers", primary_color="#AA0000", secondary_color="#B3995D"),
        opponent=Team(abbr="LAR", name="Rams", primary_color="#003594", secondary_color="#FFA300"),
        win_probability=win_probability(FINAL, SF_AT_HOME),
    )

    assert state.without_provider_stats().win_probability is None
