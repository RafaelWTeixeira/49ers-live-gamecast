from fastapi.testclient import TestClient

from app.dependencies import get_rivals
from app.main import app
from app.services.rivals import Rivals


def test_division_rivals_always_count(tmp_path):
    rivals = Rivals("SF", tmp_path / "rivals.json")

    assert rivals.division == {"ARI", "LAR", "SEA"}
    assert rivals.teams == {"ARI", "LAR", "SEA"}


def test_marked_rivals_are_saved_and_restored(tmp_path):
    path = tmp_path / "rivals.json"
    Rivals("SF", path).set_marked(["chi", "DET", "SEA", "SF"])

    restored = Rivals("SF", path)
    assert restored.marked == {"CHI", "DET"}
    assert restored.teams == {"ARI", "LAR", "SEA", "CHI", "DET"}


def test_unreadable_file_starts_without_marked_rivals(tmp_path):
    path = tmp_path / "rivals.json"
    path.write_text("{oops", encoding="utf-8")

    assert Rivals("SF", path).marked == set()


def test_control_endpoints_mark_rivals_and_reject_unknown_teams():
    rivals = Rivals("SF")
    app.dependency_overrides[get_rivals] = lambda: rivals
    try:
        client = TestClient(app)
        changed = client.put("/api/control/rivals", json={"marked": ["CHI"]})
        rejected = client.put("/api/control/rivals", json={"marked": ["XYZ"]})
        current = client.get("/api/control/rivals").json()
    finally:
        app.dependency_overrides.clear()

    assert changed.json() == {"division": ["ARI", "LAR", "SEA"], "marked": ["CHI"]}
    assert rejected.status_code == 422
    assert current["marked"] == ["CHI"]
