"""Preservation (pencil-sharpen-remodel-limit, Property 2)。

未修正コードで通る＝既存の改造 API 契約の基準線。修正後も通り続けること。
Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7
"""

import json
import os

os.environ.pop("BATTOEN_TABLE", None)

from fastapi.testclient import TestClient  # noqa: E402
from hypothesis import HealthCheck, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from app import ai, image  # noqa: E402
from app.main import app  # noqa: E402
from app.presets import DEFAULT_PENCIL  # noqa: E402

client = TestClient(app)
PBT = settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


def _success_invoke(system: str, prompt: str) -> str:
    data = DEFAULT_PENCIL.model_dump()
    data["name"] = "改造済みペンシル"
    return json.dumps(data, ensure_ascii=False)


def _new_pencil(monkeypatch) -> str:
    monkeypatch.setattr(ai, "bedrock_invoke", _success_invoke)
    return client.post("/api/battle-pencils", json={"theme": "x"}).json()["id"]


def _revise(pencil_id: str, instruction: str = "強くして"):
    return client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": instruction})


def test_new_pencil_has_zero_count_and_max_three(monkeypatch):
    monkeypatch.setattr(ai, "bedrock_invoke", _success_invoke)
    body = client.post("/api/battle-pencils", json={"theme": "x"}).json()
    assert body["revise_count"] == 0
    assert body["max_revise_count"] == 3


def test_ai_success_revise_increments_and_saves(monkeypatch):
    pencil_id = _new_pencil(monkeypatch)
    res = _revise(pencil_id)
    assert res.status_code == 200
    body = res.json()
    assert body["revise_count"] == 1
    assert body["max_revise_count"] == 3
    assert body["pencil"]["name"] == "改造済みペンシル"
    # 保存されていること（次の改造で 2 になる）
    assert _revise(pencil_id).json()["revise_count"] == 2


def test_fourth_revise_after_three_successes_is_409_and_pencil_unchanged(monkeypatch):
    pencil_id = _new_pencil(monkeypatch)
    for _ in range(3):
        assert _revise(pencil_id).status_code == 200
    from app.main import _load_pencil_meta

    before = _load_pencil_meta(pencil_id)
    # 別内容を返す AI でも上限後は変わらない
    monkeypatch.setattr(ai, "bedrock_invoke", lambda s, p: json.dumps({**DEFAULT_PENCIL.model_dump(), "name": "別"}))
    res = _revise(pencil_id)
    assert res.status_code == 409
    assert _load_pencil_meta(pencil_id) == before


def test_unknown_id_revise_is_404():
    assert _revise("nope").status_code == 404


def test_empty_and_too_long_instruction_are_422(monkeypatch):
    pencil_id = _new_pencil(monkeypatch)
    assert _revise(pencil_id, "").status_code == 422
    assert _revise(pencil_id, "あ" * 201).status_code == 422
    assert _revise(pencil_id, "あ" * 200).status_code == 200


@PBT
@given(st.text(max_size=250))
def test_instruction_length_boundary_property(monkeypatch, instruction):
    pencil_id = _new_pencil(monkeypatch)
    res = _revise(pencil_id, instruction)
    expected = 200 if 1 <= len(instruction) <= 200 else 422
    assert res.status_code == expected


@PBT
@given(st.integers(min_value=0, max_value=6))
def test_success_sequence_count_clamps_at_three(monkeypatch, n):
    pencil_id = _new_pencil(monkeypatch)
    last_ok = 0
    for i in range(n):
        res = _revise(pencil_id)
        if i < 3:
            assert res.status_code == 200
            last_ok = res.json()["revise_count"]
            assert last_ok == i + 1
        else:
            assert res.status_code == 409
    assert last_ok == min(n, 3)


def test_after_limit_battle_image_and_display_still_work(monkeypatch):
    pencil_id = _new_pencil(monkeypatch)
    for _ in range(3):
        assert _revise(pencil_id).status_code == 200
    assert _revise(pencil_id).status_code == 409

    battle = client.post("/api/battles", json={"pencil_id": pencil_id})
    assert battle.status_code == 200
    assert battle.json()["player"]["name"] == "改造済みペンシル"

    monkeypatch.setattr(image, "generate_image", lambda pencil: b"\xff\xd8\xff")
    img = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert img.status_code == 200
    assert img.json()["image"].startswith("data:image/jpeg;base64,")
