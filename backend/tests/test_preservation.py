"""Property 2: Preservation - 既存の生成・表示挙動（修正前後で変わらないこと）。

Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8
"""

import base64
import json
import re
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app import ai, image
from app.presets import DEFAULT_PENCIL
from app.schemas import Character, Face, Pencil

CSS = (Path(__file__).resolve().parents[2] / "frontend" / "styles.css").read_text(encoding="utf-8")

TEXT = st.text(min_size=1, max_size=15).filter(lambda s: s.strip())
DESC = st.text(max_size=100)

FACE_TYPES = ["attack", "heal", "miss", "boost"]


@st.composite
def pencils(draw):
    faces = [
        Face(
            face=n,
            name=draw(TEXT),
            type=(t := draw(st.sampled_from(FACE_TYPES))),
            power=0 if t == "miss" else draw(st.integers(0, 15)),
            text=draw(st.text(max_size=30)),
        )
        for n in range(1, 7)
    ]
    return Pencil(
        name=draw(TEXT),
        character=Character(name=draw(TEXT), description=draw(DESC)),
        hp=100,
        faces=faces,
    )


# ---- 画像生成リクエストの保持（3.5, 3.7） ----


@settings(max_examples=50, deadline=None)
@given(pencils())
def test_generate_image_request_body_is_preserved(pencil):
    captured = {}
    png = b"\x89PNG-fake"

    def invoke(body):
        captured.update(body)
        return {"images": [base64.b64encode(png).decode()], "finish_reasons": [None]}

    assert image.generate_image(pencil, invoke=invoke) == png
    assert captured["aspect_ratio"] == "1:1"
    assert captured["output_format"] == "jpeg"
    assert captured["negative_prompt"] == image.NEGATIVE_PROMPT
    assert set(captured) == {"prompt", "negative_prompt", "aspect_ratio", "output_format"}


@settings(max_examples=30, deadline=None)
@given(pencils(), st.sampled_from(["filtered", "empty", "error"]))
def test_generate_image_failures_raise_image_generation_error(pencil, kind):
    def invoke(body):
        if kind == "error":
            raise RuntimeError("boom")
        if kind == "filtered":
            return {"images": [], "finish_reasons": ["Filter reason: prompt"]}
        return {"images": [], "finish_reasons": [None]}

    with pytest.raises(image.ImageGenerationError):
        image.generate_image(pencil, invoke=invoke)


@settings(max_examples=30, deadline=None)
@given(pencils())
def test_build_prompt_keeps_name_and_description(pencil):
    # 3.1: description をそのまま引用する（人型の説明でも尊重される）
    prompt = image.build_prompt(pencil)
    assert pencil.character.name in prompt
    assert pencil.character.description in prompt


# ---- AI 応答の保持（3.2, 3.3, 3.4） ----


def _raw(pencil: Pencil) -> dict:
    return pencil.model_dump()


@settings(max_examples=50, deadline=None)
@given(pencils())
def test_valid_response_is_returned_with_valid_schema(pencil):
    text = "前置き\n" + json.dumps(_raw(pencil), ensure_ascii=False)
    calls = []

    def invoke(system, prompt):
        calls.append(1)
        return text

    result = ai.generate_pencil("テーマ", invoke=invoke)
    assert len(calls) == 1
    assert [f.face for f in result.faces] == [1, 2, 3, 4, 5, 6]
    caps = {"attack": 30, "heal": 20, "boost": 15, "miss": 0}
    for f in result.faces:
        assert f.type in caps
        assert 0 <= f.power <= caps[f.type]
    assert result.hp == 100


@settings(max_examples=40, deadline=None)
@given(
    st.lists(st.integers(1, 6), unique=True, max_size=5),
    st.integers(-100, 500),
    st.text(max_size=8),
)
def test_out_of_range_values_are_clamped_or_rejected(face_numbers, power, bad_type):
    # 面が6つ揃わない応答は不正として再試行→フォールバック
    faces = [{"face": n, "name": "技", "type": "attack", "power": 1, "text": ""} for n in face_numbers]
    text = json.dumps({"name": "x", "character": {"name": "c", "description": "d"}, "faces": faces})
    calls = []

    def invoke(system, prompt):
        calls.append(1)
        return text

    assert ai.generate_pencil("t", invoke=invoke) == DEFAULT_PENCIL
    assert len(calls) == 2

    # 6面が揃っていて type / power が範囲外なら補正される
    faces = [
        {"face": n, "name": "技", "type": bad_type if n == 1 else "attack", "power": power, "text": ""}
        for n in range(1, 7)
    ]
    result = ai.generate_pencil("t", invoke=lambda s, p: json.dumps({"name": "x", "faces": faces}))
    caps = {"attack": 30, "heal": 20, "boost": 15, "miss": 0}
    for f in result.faces:
        assert 0 <= f.power <= caps[f.type]


BAD_KINDS = st.sampled_from(["not_json", "no_faces", "exception"])


def _bad_invoker(kind, calls):
    def invoke(system, prompt):
        calls.append(prompt)
        if kind == "exception":
            raise RuntimeError("bedrock down")
        if kind == "no_faces":
            return json.dumps({"name": "x", "faces": []})
        return "JSONではありません"

    return invoke


@settings(max_examples=30, deadline=None)
@given(BAD_KINDS, TEXT)
def test_generate_retries_once_then_returns_default(kind, theme):
    calls = []
    result = ai.generate_pencil(theme, invoke=_bad_invoker(kind, calls))
    assert len(calls) == 2
    assert result == DEFAULT_PENCIL


@settings(max_examples=30, deadline=None)
@given(pencils(), BAD_KINDS, TEXT)
def test_revise_retries_once_then_returns_original(pencil, kind, instruction):
    calls = []
    result = ai.revise_pencil(pencil, instruction, invoke=_bad_invoker(kind, calls))
    assert len(calls) == 2
    assert result == pencil


@settings(max_examples=30, deadline=None)
@given(pencils(), st.sampled_from(range(1, 7)), TEXT)
def test_revise_keeps_unchanged_faces(pencil, changed, new_name):
    raw = _raw(pencil)
    raw["faces"][changed - 1]["name"] = new_name
    raw["faces"][changed - 1]["type"] = "heal"
    raw["faces"][changed - 1]["power"] = 5
    result = ai.revise_pencil(pencil, "指示", invoke=lambda s, p: json.dumps(raw, ensure_ascii=False))
    for n in range(1, 7):
        if n != changed:
            assert result.faces[n - 1] == pencil.faces[n - 1]
    assert result.faces[changed - 1].type == "heal"


def test_prompts_keep_json_template_and_rules():
    for key in ('"name"', '"character"', '"description"', '"hp"', '"faces"'):
        assert key in ai.SYSTEM_PROMPT
    assert "face が 1〜6 の6つをすべて含める" in ai.SYSTEM_PROMPT
    assert "attack / heal / miss / boost" in ai.SYSTEM_PROMPT
    assert "変更しなかった面は、そのまま残す" in ai.REVISE_PROMPT
    assert "新しく付け直す" in ai.REVISE_PROMPT


# ---- CSS の保持（3.6, 3.8） ----


def _rule(selector: str) -> str:
    match = re.search(rf"(?:^|\}}|\n){re.escape(selector)}\s*\{{([^}}]*)\}}", CSS)
    assert match, f"{selector} のルールが見つかりません"
    return match.group(1)


def test_css_default_stage_background_and_canvas_preserved():
    stage = _rule(".stage")
    assert "radial-gradient(circle at 50% 40%, #2a1f55, #0d0b1a 70%)" in stage
    assert "overflow: hidden" in stage
    assert "position: relative" in stage
    canvas = _rule(".stage canvas")
    assert "width: 100% !important" in canvas
    assert "height: 100% !important" in canvas


def test_css_has_art_overlay_gradient_and_art_var_preserved():
    rule = _rule(".confirm-stage.has-art")
    assert "linear-gradient(rgba(11, 10, 20, 0.15), rgba(11, 10, 20, 0.4))" in rule
    assert "var(--art)" in rule
    assert "background-position: center" in rule


def test_css_avatar_initial_style_preserved():
    avatar = _rule(".fighter-char-mini .avatar")
    for decl in ("display: grid", "place-items: center", "width: 44px", "height: 44px",
                 "border-radius: 50%", "font-weight: 800", "flex: none"):
        assert decl in avatar
    assert "linear-gradient(135deg, var(--neon), #6366f1)" in avatar
    cpu = _rule(".cpu-side .fighter-char-mini .avatar")
    assert "linear-gradient(135deg, #fb7185, #be123c)" in cpu


def test_css_char_image_other_rules_preserved():
    img = _rule(".char-image")
    assert "width: 100%" in img
    assert "max-width: 320px" in img
    assert "aspect-ratio: 1 / 1" in img
    assert "border-radius: 12px" in img
