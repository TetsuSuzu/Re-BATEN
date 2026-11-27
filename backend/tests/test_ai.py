import json

from app import ai
from app.presets import DEFAULT_PENCIL


class _FakeClient:
    def __init__(self, blocks):
        self._blocks = blocks

    def converse(self, **kwargs):
        assert "temperature" not in kwargs["inferenceConfig"]
        return {"output": {"message": {"content": self._blocks}}}


def test_bedrock_invoke_skips_reasoning_block(monkeypatch):
    blocks = [
        {"reasoningContent": {"reasoningText": {"text": "考え中"}}},
        {"text": "{\"faces\": []}"},
    ]
    monkeypatch.setattr(ai, "_client", lambda: _FakeClient(blocks))
    assert ai.bedrock_invoke("sys", "prompt") == "{\"faces\": []}"


def test_generate_uses_model_output_when_valid(monkeypatch):
    raw = DEFAULT_PENCIL.model_dump()
    raw["name"] = "炎の猫ペンシル"
    text = "こちらです。\n" + json.dumps(raw, ensure_ascii=False)
    pencil = ai.generate_pencil("炎を操る猫", invoke=lambda s, p: text)
    assert pencil.name == "炎の猫ペンシル"


def test_generate_retries_then_falls_back(monkeypatch):
    calls = []

    def bad(system, prompt):
        calls.append(prompt)
        return "JSONではありません"

    pencil = ai.generate_pencil("x", invoke=bad)
    assert len(calls) == 2
    assert pencil == DEFAULT_PENCIL


def test_revise_prompt_asks_to_rename_changed_faces():
    # 改造で技名が変わるよう、プロンプトで指示していること（要件②）
    assert "技名" in ai.REVISE_PROMPT
    assert "新しく付け直す" in ai.REVISE_PROMPT


def test_revise_en_sends_compact_json_and_asks_for_short_output():
    # 英語の改造は応答が欠けないよう、入力を詰めた JSON にし、短い出力を求める
    from app.presets import default_pencil_for

    pencil = default_pencil_for("en")
    calls = []

    def fake(system, prompt):
        calls.append((system, prompt))
        raw = pencil.model_dump()
        raw["faces"][0]["name"] = "Mega Slash"
        return json.dumps(raw)

    result = ai.revise_pencil(pencil, "Make it look stronger", invoke=fake, locale="en")
    system, prompt = calls[0]
    assert system == ai.REVISE_PROMPT_EN
    compact = json.dumps(pencil.model_dump(), ensure_ascii=False, separators=(",", ":"))
    assert prompt == f"Current Batoen:\n{compact}\n\nInstruction: Make it look stronger"
    assert "single line" in ai.REVISE_PROMPT_EN
    assert "at least one face" in ai.REVISE_PROMPT_EN
    assert result.faces[0].name == "Mega Slash"
