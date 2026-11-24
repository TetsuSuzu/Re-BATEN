"""保存テスト: テーマ反映以外の振る舞いは変わらない。

**Property 2: Preservation**
**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**

修正前のコードで通り、修正後も通る。探索テスト（test_theme_alignment.py）は修正前に失敗させ続けるため、
別ファイルにしている。AI と画像モデルは patch.object で差し替える。
"""

import base64
import json
import os
import uuid
from unittest.mock import patch

os.environ.pop("BATTOEN_TABLE", None)

from fastapi.testclient import TestClient  # noqa: E402
from hypothesis import given, settings, strategies as st  # noqa: E402

from app import ai, image  # noqa: E402
from app.main import app, store  # noqa: E402
from app.presets import DEFAULT_PENCIL  # noqa: E402
from app.schemas import Character, Pencil  # noqa: E402

client = TestClient(app)

_text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=1)
themes = _text.map(lambda s: s[:40])
instructions = _text.map(lambda s: s[:200])


@st.composite
def pencils(draw):
    return Pencil(
        name="テスト鉛筆",
        character=Character(
            name=draw(_text.map(lambda s: s[:20])),
            description=draw(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=120)),
        ),
        hp=100,
        faces=DEFAULT_PENCIL.faces,
    )


def _legacy_pencil_id(pencil: Pencil) -> str:
    """修正前の形式（theme キーなし）で保存する。"""
    pencil_id = uuid.uuid4().hex
    store.put(f"pencil#{pencil_id}", {"pencil": pencil.model_dump(), "revise_count": 0})
    return pencil_id


def _legacy_pencil_json(pencil: Pencil) -> str:
    return json.dumps(pencil.model_dump(), ensure_ascii=False)


def _ok_image(bodies: list):
    def fake(body: dict) -> dict:
        bodies.append(body)
        return {"images": [base64.b64encode(b"jpeg").decode("ascii")], "finish_reasons": [None]}

    return fake


def _failing_ai(system: str, prompt: str) -> str:
    raise RuntimeError("AI失敗")


# --- build_prompt / generate_image（3.3, 3.5） ---


@settings(max_examples=25, deadline=None)
@given(pencil=pencils())
def test_build_prompt_without_theme_is_unchanged(pencil):
    expected = (
        "Illustration of a character for a 1990s Japanese battle pencil toy: "
        f"{pencil.character.name}. {pencil.character.description}. "
        "colorful, cute, anime style, centered, plain background"
    )
    assert image.build_prompt(pencil) == expected


@settings(max_examples=25, deadline=None)
@given(pencil=pencils())
def test_generate_image_body_format_is_unchanged(pencil):
    bodies: list = []
    result = image.generate_image(pencil, invoke=_ok_image(bodies))
    assert result == b"jpeg"
    body = bodies[-1]
    assert body["aspect_ratio"] == "1:1"
    assert body["output_format"] == "jpeg"
    assert body["negative_prompt"] == image.NEGATIVE_PROMPT == "text, letters, watermark, signature, blurry, low quality"
    assert body["prompt"] == image.build_prompt(pencil)


# --- 旧データ（theme なし）の画像生成・改造（3.5） ---


@settings(max_examples=15, deadline=None)
@given(pencil=pencils())
def test_legacy_item_image_generation_works(pencil):
    bodies: list = []
    pencil_id = _legacy_pencil_id(pencil)
    with patch.object(ai, "bedrock_invoke", _failing_ai), patch.object(
        image, "_bedrock_invoke_image", _ok_image(bodies)
    ):
        res = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert res.status_code == 200
    assert res.json()["image"].startswith("data:image/jpeg;base64,")
    assert bodies[-1]["prompt"] == image.build_prompt(pencil)


@settings(max_examples=15, deadline=None)
@given(pencil=pencils(), instruction=instructions)
def test_legacy_item_revise_message_is_unchanged(pencil, instruction):
    calls: list = []
    pencil_id = _legacy_pencil_id(pencil)
    reply = json.dumps(DEFAULT_PENCIL.model_dump(), ensure_ascii=False)

    def fake(system: str, prompt: str) -> str:
        calls.append((system, prompt))
        return reply

    with patch.object(ai, "bedrock_invoke", fake):
        res = client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": instruction})
    assert res.status_code == 200
    system, prompt = calls[-1]
    assert prompt == f"現在のバトエン：\n{_legacy_pencil_json(pencil)}\n\n指示：{instruction}"
    assert "テーマ：" not in prompt
    assert system == ai.REVISE_PROMPT


# --- 生成レスポンスの形（3.6） ---


@settings(max_examples=15, deadline=None)
@given(theme=themes)
def test_create_response_shape_is_unchanged(theme):
    reply = json.dumps(DEFAULT_PENCIL.model_dump(), ensure_ascii=False)
    with patch.object(ai, "bedrock_invoke", lambda system, prompt: reply):
        res = client.post("/api/battle-pencils", json={"theme": theme})
    assert res.status_code == 200
    data = res.json()
    assert set(data) == {"id", "pencil", "revise_count", "max_revise_count"}
    assert "theme" not in data
    assert "theme" not in data["pencil"]
    assert set(data["pencil"]) == {"name", "character", "hp", "faces"}
    assert data["revise_count"] == 0


# --- 検証・失敗系（3.2, 3.4, 3.7） ---


def test_empty_theme_is_422():
    assert client.post("/api/battle-pencils", json={"theme": ""}).status_code == 422


@settings(max_examples=10, deadline=None)
@given(theme=st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=41, max_size=80))
def test_too_long_theme_is_422(theme):
    assert client.post("/api/battle-pencils", json={"theme": theme}).status_code == 422


@settings(max_examples=10, deadline=None)
@given(theme=themes)
def test_ai_failure_falls_back_to_default_pencil(theme):
    with patch.object(ai, "bedrock_invoke", _failing_ai):
        res = client.post("/api/battle-pencils", json={"theme": theme})
    assert res.status_code == 200
    assert res.json()["pencil"] == DEFAULT_PENCIL.model_dump()


@settings(max_examples=10, deadline=None)
@given(pencil=pencils(), instruction=instructions)
def test_ai_failure_on_revise_returns_original_pencil(pencil, instruction):
    pencil_id = _legacy_pencil_id(pencil)
    with patch.object(ai, "bedrock_invoke", _failing_ai):
        res = client.post(f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": instruction})
    assert res.status_code == 200
    assert res.json()["pencil"] == pencil.model_dump()


@settings(max_examples=10, deadline=None)
@given(pencil=pencils())
def test_image_failure_is_502(pencil):
    pencil_id = _legacy_pencil_id(pencil)

    def boom(body: dict) -> dict:
        raise RuntimeError("画像失敗")

    with patch.object(ai, "bedrock_invoke", _failing_ai), patch.object(image, "_bedrock_invoke_image", boom):
        res = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert res.status_code == 502


def test_filtered_image_is_502():
    pencil_id = _legacy_pencil_id(DEFAULT_PENCIL)
    with patch.object(ai, "bedrock_invoke", _failing_ai), patch.object(
        image, "_bedrock_invoke_image", lambda body: {"images": [], "finish_reasons": ["CONTENT_FILTERED"]}
    ):
        res = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert res.status_code == 502


# --- 既存プロンプトのルール（3.1） ---


def test_system_prompt_keeps_existing_rules():
    p = ai.SYSTEM_PROMPT
    assert "faces は face が 1〜6 の6つをすべて含める" in p
    assert "type は attack / heal / miss / boost のいずれか" in p
    assert "attack は 0〜30、heal は 0〜20、boost は 0〜15、miss は 0" in p
    assert "バランスよく散らす" in p
    assert '"character": { "name": "キャラクター名", "description": "短い説明" }' in p


def test_revise_prompt_keeps_existing_rules():
    p = ai.REVISE_PROMPT
    assert "faces は1〜6をすべて含む、type と power の範囲を守る" in p
    assert "技名（name）と効果の説明（text）も内容に合わせて新しく付け直す" in p
    assert "技名は変更前と同じにしない" in p
    assert "変更しなかった面は、そのまま残す" in p
    assert "character の name と description も更新する" in p
