import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_overlay_theme
from app.main import app
from app.services.theme import OverlayTheme


def test_theme_starts_dark_and_is_restored_after_a_restart(tmp_path):
    path = tmp_path / "theme.json"
    theme = OverlayTheme(path)
    assert theme.theme == "dark"

    theme.set("light")

    assert OverlayTheme(path).theme == "light"


@pytest.mark.parametrize("content", ["{oops", '"sepia"', "[]"])
def test_unreadable_file_starts_dark(tmp_path, content):
    path = tmp_path / "theme.json"
    path.write_text(content, encoding="utf-8")

    assert OverlayTheme(path).theme == "dark"


def test_control_switches_the_overlay_theme_through_the_websocket():
    theme = OverlayTheme()
    app.dependency_overrides[get_overlay_theme] = lambda: theme
    try:
        client = TestClient(app)
        with client.websocket_connect("/ws/game") as ws:
            first = [ws.receive_json() for _ in range(3)]
            changed = client.put("/api/control/theme", json={"theme": "light"})
            pushed = ws.receive_json()
        rejected = client.put("/api/control/theme", json={"theme": "sepia"})
        current = client.get("/api/control/theme").json()
    finally:
        app.dependency_overrides.clear()

    assert first[2] == {"type": "THEME", "theme": "dark"}
    assert changed.json() == {"theme": "light"}
    assert pushed == {"type": "THEME", "theme": "light"}
    assert rejected.status_code == 422
    assert current == {"theme": "light"}
    assert theme._listeners == []
