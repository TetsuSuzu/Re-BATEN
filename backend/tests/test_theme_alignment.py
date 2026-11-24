"""バグ条件の探索テスト: テーマがキャラクターの名前・説明・画像・改造に反映されない。

**Property 1: Bug Condition**
**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**

修正前のコードでは失敗する（失敗がバグの存在を示す）。AI は非決定的なので、
`invoke` を差し替えて AI と画像モデルに渡るプロンプトを記録し、決定的な経路だけを検証する。
"""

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

client = TestClient(app)

# 1〜40文字の任意のテーマ（サロゲートは除く）
themes = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)), min_size=1, max_size=40
)

# 復活させてはならない 9706b24 の文言
FORBIDDEN_PHRASES = [
    "モンスター名",
    "人型に限らず",
    "人型に偏らせない",
    "見た目が絵にできる",
    "人型に寄せない",
    "creature or monster",
    "Follow the type and body shape",
    "generous margin",
]

PENCIL_JSON = json.dumps(DEFAULT_PENCIL.model_dump(), ensure_ascii=False)


def _recording_ai(calls: list):
    def fake(system: str, prompt: str) -> str:
        calls.append((system, prompt))
        return PENCIL_JSON

    return fake


def _failing_ai(system: str, prompt: str) -> str:
    raise RuntimeError("テストではAIを呼ばない")


def _recording_image(bodies: list):
    import base64

    def fake(body: dict) -> dict:
        bodies.append(body)
        return {"images": [base64.b64encode(b"jpeg").decode("ascii")], "finish_reasons": [None]}

    return fake


def _store_pencil_with_theme(theme: str) -> str:
    pencil_id = uuid.uuid4().hex
    store.put(
        f"pencil#{pencil_id}",
        {"pencil": DEFAULT_PENCIL.model_dump(), "revise_count": 0, "theme": theme},
    )
    return pencil_id


@settings(max_examples=15, deadline=None)
@given(theme=themes)
def test_generate_saves_theme(theme):
    """生成後、保存アイテムに入力どおりの theme がある（2.3）。"""
    original = ai.bedrock_invoke
    ai.bedrock_invoke = _recording_ai([])
    try:
        res = client.post("/api/battle-pencils", json={"theme": theme})
    finally:
        ai.bedrock_invoke = original
    assert res.status_code == 200
    item = store.get(f"pencil#{res.json()['id']}")
    assert item.get("theme") == theme


def test_system_prompt_has_theme_alignment_rule():
    """SYSTEM_PROMPT に、テーマの要素を name と description に含めるルールがある（2.1）。"""
    prompt = ai.SYSTEM_PROMPT
    assert "テーマ" in prompt.split("ルール:")[1], "ルール節にテーマ反映の指示がない"
    rules = prompt.split("ルール:")[1]
    assert "name" in rules and "description" in rules and "テーマ" in rules


@settings(max_examples=15, deadline=None)
@given(theme=themes)
def test_image_endpoint_prompt_contains_theme(theme):
    """保存したテーマが画像モデルへのプロンプトに入る（英訳失敗時は原文）（2.2）。"""
    bodies: list = []
    pencil_id = _store_pencil_with_theme(theme)
    # 英訳は失敗させ、原文を使う経路にする
    with patch.object(ai, "bedrock_invoke", _failing_ai), patch.object(
        image, "_bedrock_invoke_image", _recording_image(bodies)
    ):
        res = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert res.status_code == 200
    assert theme in bodies[-1]["prompt"]


@settings(max_examples=15, deadline=None)
@given(theme=themes)
def test_build_prompt_accepts_theme_and_keeps_style(theme):
    """build_prompt(pencil, theme=...) がテーマを含み、冒頭とスタイル指定を保つ（2.2, 2.6）。"""
    prompt = image.build_prompt(DEFAULT_PENCIL, theme=theme)
    assert theme in prompt
    assert prompt.startswith("Illustration of a character for a 1990s Japanese battle pencil toy")
    assert "colorful, cute, anime style, centered, plain background" in prompt


@settings(max_examples=15, deadline=None)
@given(theme=themes)
def test_revise_message_contains_theme(theme):
    """改造時の AI へのユーザーメッセージにテーマが入る（2.4）。"""
    calls: list = []
    pencil_id = _store_pencil_with_theme(theme)
    with patch.object(ai, "bedrock_invoke", _recording_ai(calls)):
        res = client.post(
            f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "もっと強く"}
        )
    assert res.status_code == 200
    assert theme in calls[-1][1]


def test_revise_prompt_has_keep_theme_rule():
    """REVISE_PROMPT に「character はテーマに沿ったまま保つ」ルールがある（2.4）。"""
    assert "テーマ" in ai.REVISE_PROMPT


def test_no_monster_diversity_phrases_in_any_prompt():
    """9706b24 のモンスター多様性の文言を、どのプロンプトにも復活させない（2.5）。"""
    prompts = [ai.SYSTEM_PROMPT, ai.REVISE_PROMPT, image.build_prompt(DEFAULT_PENCIL)]
    try:
        prompts.append(image.build_prompt(DEFAULT_PENCIL, theme="炎を操る猫"))
    except TypeError:
        pass  # 修正前は theme 引数がない
    for prompt in prompts:
        for phrase in FORBIDDEN_PHRASES:
            assert phrase not in prompt


# ---------------------------------------------------------------------------
# 追加テスト: translate_theme の整形、英訳のフォールバックとキャッシュ、結合
# **Validates: Requirements 2.2, 2.3, 2.4, 3.4, 3.5**
# ---------------------------------------------------------------------------


def _routing_ai(calls: list, translation: str | None = "a cat who controls fire"):
    """翻訳の呼び出しとバトエン生成・改造の呼び出しを振り分けて記録する。"""

    def fake(system: str, prompt: str) -> str:
        calls.append((system, prompt))
        if system == ai.TRANSLATE_THEME_PROMPT:
            if translation is None:
                raise RuntimeError("英訳の失敗")
            return translation
        return PENCIL_JSON

    return fake


def _translate_calls(calls: list) -> list:
    return [c for c in calls if c[0] == ai.TRANSLATE_THEME_PROMPT]


def test_translate_theme_strips_newlines_and_whitespace():
    result = ai.translate_theme("猫", invoke=lambda s, p: "  a fire\ncat \n")
    assert result == "a fire cat"
    assert "\n" not in result


def test_translate_theme_cuts_to_120_chars():
    result = ai.translate_theme("猫", invoke=lambda s, p: "x" * 500)
    assert result == "x" * 120


def test_translate_theme_returns_none_on_failure():
    def boom(s, p):
        raise RuntimeError("fail")

    assert ai.translate_theme("猫", invoke=boom) is None


def test_translate_theme_returns_none_on_empty_result():
    assert ai.translate_theme("猫", invoke=lambda s, p: " \n ") is None
    assert ai.translate_theme("猫", invoke=lambda s, p: "") is None


@settings(max_examples=15, deadline=None)
@given(text=st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300))
def test_translate_theme_output_is_single_line_and_bounded(text):
    result = ai.translate_theme("猫", invoke=lambda s, p: text)
    if result is not None:
        assert result == result.strip()
        assert len(result) <= 120
        assert "\n" not in result and "\r" not in result


def test_image_falls_back_to_japanese_theme_when_translation_fails():
    bodies: list = []
    pencil_id = _store_pencil_with_theme("炎を操る猫")
    with patch.object(ai, "bedrock_invoke", _routing_ai([], translation=None)), patch.object(
        image, "_bedrock_invoke_image", _recording_image(bodies)
    ):
        res = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert res.status_code == 200
    assert res.json()["image"].startswith("data:image/jpeg;base64,")
    assert "炎を操る猫" in bodies[-1]["prompt"]
    # 失敗した英訳は保存されない
    assert "theme_en" not in store.get(f"pencil#{pencil_id}")


def test_theme_en_is_cached_after_first_image():
    calls: list = []
    bodies: list = []
    pencil_id = _store_pencil_with_theme("炎を操る猫")
    with patch.object(ai, "bedrock_invoke", _routing_ai(calls)), patch.object(
        image, "_bedrock_invoke_image", _recording_image(bodies)
    ):
        first = client.post(f"/api/battle-pencils/{pencil_id}/image")
        second = client.post(f"/api/battle-pencils/{pencil_id}/image")
    assert first.status_code == 200 and second.status_code == 200
    assert len(_translate_calls(calls)) == 1
    assert store.get(f"pencil#{pencil_id}")["theme_en"] == "a cat who controls fire"
    assert all("a cat who controls fire" in b["prompt"] for b in bodies)


@settings(max_examples=10, deadline=None)
@given(theme=themes, instruction=st.text(min_size=1, max_size=50))
def test_generate_image_revise_image_flow(theme, instruction):
    """生成 → 画像 → 改造 → 画像。各段階でテーマが AI と画像モデルに渡り、改造後も保存値が変わらない。"""
    calls: list = []
    bodies: list = []
    translation = "themed english phrase"
    with patch.object(ai, "bedrock_invoke", _routing_ai(calls, translation)), patch.object(
        image, "_bedrock_invoke_image", _recording_image(bodies)
    ):
        created = client.post("/api/battle-pencils", json={"theme": theme})
        assert created.status_code == 200
        pencil_id = created.json()["id"]
        # 生成: テーマが AI に渡る
        assert calls[-1] == (ai.SYSTEM_PROMPT, f"テーマ：{theme}")

        assert client.post(f"/api/battle-pencils/{pencil_id}/image").status_code == 200
        assert translation in bodies[-1]["prompt"]
        stored = store.get(f"pencil#{pencil_id}")
        assert stored["theme"] == theme and stored["theme_en"] == translation

        revised = client.post(
            f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": instruction}
        )
        assert revised.status_code == 200
        # 改造: テーマが AI のメッセージに入る
        assert calls[-1][0] == ai.REVISE_PROMPT
        assert calls[-1][1].startswith(f"テーマ：{theme}\n")
        # 改造後も theme と theme_en は変わらない
        after = store.get(f"pencil#{pencil_id}")
        assert after["theme"] == theme and after["theme_en"] == translation
        assert after["revise_count"] == 1

        n_translate = len(_translate_calls(calls))
        assert client.post(f"/api/battle-pencils/{pencil_id}/image").status_code == 200
        assert translation in bodies[-1]["prompt"]
        # 改造後の画像生成でも再翻訳しない
        assert len(_translate_calls(calls)) == n_translate == 1


def test_legacy_item_without_theme_works_for_image_and_revise():
    calls: list = []
    bodies: list = []
    pencil_id = uuid.uuid4().hex
    store.put(
        f"pencil#{pencil_id}",
        {"pencil": DEFAULT_PENCIL.model_dump(), "revise_count": 0},
    )
    with patch.object(ai, "bedrock_invoke", _routing_ai(calls)), patch.object(
        image, "_bedrock_invoke_image", _recording_image(bodies)
    ):
        img = client.post(f"/api/battle-pencils/{pencil_id}/image")
        rev = client.post(
            f"/api/battle-pencils/{pencil_id}/revise", json={"instruction": "もっと強く"}
        )
    assert img.status_code == 200 and rev.status_code == 200
    # 翻訳は呼ばれず、画像プロンプトにテーマ句はなく、改造メッセージにテーマ行がない
    assert _translate_calls(calls) == []
    assert "Theme:" not in bodies[-1]["prompt"]
    assert "テーマ：" not in calls[-1][1]
    saved = store.get(f"pencil#{pencil_id}")
    assert "theme" not in saved and "theme_en" not in saved
