import os

os.environ.pop("BATTOEN_TABLE", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import ai  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _no_network(system: str, prompt: str) -> str:
    raise RuntimeError("テストではAIを呼ばない")


def _start_battle(monkeypatch) -> str:
    monkeypatch.setattr(ai, "bedrock_invoke", _no_network)
    pencil_id = client.post("/api/battle-pencils", json={"theme": "校長先生"}).json()["id"]
    return client.post("/api/battles", json={"pencil_id": pencil_id}).json()["id"]


def test_swap_pencil_is_allowed_once(monkeypatch):
    battle_id = _start_battle(monkeypatch)
    first = client.post(f"/api/battles/{battle_id}/command", json={"command": "swap_pencil"})
    assert first.status_code == 200
    assert first.json()["player_items"]["pencil_swap"] == 0

    second = client.post(f"/api/battles/{battle_id}/command", json={"command": "swap_pencil"})
    assert second.status_code == 400


def test_swap_does_not_advance_turn(monkeypatch):
    battle_id = _start_battle(monkeypatch)
    res = client.post(f"/api/battles/{battle_id}/command", json={"command": "swap_pencil"}).json()
    assert res["turn"] == 1


def test_surrender_ends_battle(monkeypatch):
    battle_id = _start_battle(monkeypatch)
    res = client.post(f"/api/battles/{battle_id}/command", json={"command": "surrender"}).json()
    assert res["result"] == "lose"
