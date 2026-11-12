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
