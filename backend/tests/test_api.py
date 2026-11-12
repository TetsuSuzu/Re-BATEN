import os

# テストではメモリ保存とAIのフォールバックを使う（AWSに接続しない）
os.environ.pop("BATTOEN_TABLE", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import ai  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _no_network(system: str, prompt: str) -> str:
    raise RuntimeError("テストではAIを呼ばない")


def test_create_pencil_falls_back_when_ai_fails(monkeypatch):
    monkeypatch.setattr(ai, "bedrock_invoke", _no_network)
    res = client.post("/api/battle-pencils", json={"theme": "校長先生"})
    assert res.status_code == 200
    body = res.json()
    assert body["pencil"]["name"] == "校長先生ペンシル"
    assert len(body["pencil"]["faces"]) == 6


def test_battle_flow_until_result():
    pencil_id = client.post("/api/battle-pencils", json={"theme": "x"}).json()["id"]
    battle = client.post("/api/battles", json={"pencil_id": pencil_id}).json()
    battle_id = battle["id"]

    result = None
    for _ in range(300):
        res = client.post(f"/api/battles/{battle_id}/roll")
        assert res.status_code == 200
        result = res.json()["result"]
        if result is not None:
            break
    assert result in {"win", "lose", "draw"}

    # 終了後の転がしは 409
    assert client.post(f"/api/battles/{battle_id}/roll").status_code == 409


def test_lambda_handler_accepts_http_api_event():
    # Lambda では Mangum 経由で動くため、API Gateway（HTTP API v2）形式のイベントで確認する
    from app.main import handler

    event = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": "/api/battles/nope",
        "rawQueryString": "",
        "headers": {},
        "requestContext": {
            "http": {"method": "GET", "path": "/api/battles/nope", "sourceIp": "127.0.0.1", "userAgent": "test"},
            "stage": "$default",
            "requestId": "test",
            "time": "01/Jan/2026:00:00:00 +0000",
            "timeEpoch": 0,
        },
        "isBase64Encoded": False,
    }
    response = handler(event, None)
    assert response["statusCode"] == 404


def test_unknown_ids_return_404():
    assert client.post("/api/battles", json={"pencil_id": "nope"}).status_code == 404
    assert client.get("/api/battles/nope").status_code == 404


def test_revise_keeps_pencil_when_ai_fails(monkeypatch):
    monkeypatch.setattr(ai, "bedrock_invoke", _no_network)
    pencil_id = client.post("/api/battle-pencils", json={"theme": "x"}).json()["id"]
    before = client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "強くして"})
    assert before.status_code == 200
    assert before.json()["pencil"]["name"] == "校長先生ペンシル"


# ---- Bug condition exploration (pencil-sharpen-remodel-limit, Property 1) ----
# 未修正コードでは失敗する（失敗がバグの存在を示す）。Validates: Requirements 1.6, 2.6


def _success_invoke(system: str, prompt: str) -> str:
    import json

    from app.presets import DEFAULT_PENCIL

    data = DEFAULT_PENCIL.model_dump()
    data["name"] = "改造済みペンシル"
    return json.dumps(data, ensure_ascii=False)


def test_revise_ai_failure_does_not_consume_count(monkeypatch):
    monkeypatch.setattr(ai, "bedrock_invoke", _no_network)
    pencil_id = client.post("/api/battle-pencils", json={"theme": "x"}).json()["id"]
    res = client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "強くして"})
    assert res.status_code == 200
    assert res.json()["revise_count"] == 0


def test_revise_succeeds_after_three_ai_failures(monkeypatch):
    monkeypatch.setattr(ai, "bedrock_invoke", _no_network)
    pencil_id = client.post("/api/battle-pencils", json={"theme": "x"}).json()["id"]
    for _ in range(3):
        client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "強くして"})

    monkeypatch.setattr(ai, "bedrock_invoke", _success_invoke)
    res = client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "強くして"})
    assert res.status_code == 200
    assert res.json()["revise_count"] == 1
