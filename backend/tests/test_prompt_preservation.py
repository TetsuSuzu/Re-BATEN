"""Property 2: Preservation - プロンプト文字列を戻しても変わらないこと。

修正前のコードで通り、修正（9706b24~1 への差し戻し）後も通る。
Validates: Requirements 3.4, 3.6, 3.7
"""
import base64

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app import ai, image
from app.schemas import Character, Pencil
from app.presets import DEFAULT_PENCIL

NAME = st.text(min_size=1, max_size=20).filter(lambda s: s.strip())
DESC = st.text(max_size=120)


def _pencil(name: str, description: str) -> Pencil:
    return Pencil(
        name=DEFAULT_PENCIL.name,
        character=Character(name=name, description=description),
        hp=DEFAULT_PENCIL.hp,
        faces=DEFAULT_PENCIL.faces,
    )


@settings(max_examples=50, deadline=None)
@given(NAME, DESC)
def test_build_prompt_contains_name_and_description_verbatim(name, description):
    """**Validates: Requirements 3.6**"""
    prompt = image.build_prompt(_pencil(name, description))
    assert name in prompt
    assert description in prompt
    assert f"{name}. {description}." in prompt


@settings(max_examples=50, deadline=None)
@given(NAME, DESC)
def test_generate_image_body_parameters_unchanged(name, description):
    """**Validates: Requirements 3.6**"""
    captured = {}

    def invoke(body):
        captured.update(body)
        return {"images": [base64.b64encode(b"x").decode()], "finish_reasons": [None]}

    pencil = _pencil(name, description)
    image.generate_image(pencil, invoke=invoke)
    assert captured["aspect_ratio"] == "1:1"
    assert captured["output_format"] == "jpeg"
    assert captured["negative_prompt"] == "text, letters, watermark, signature, blurry, low quality"
    assert captured["prompt"] == image.build_prompt(pencil)


@settings(max_examples=20, deadline=None)
@given(NAME, DESC, st.sampled_from(["error", "filtered"]))
def test_generate_image_failure_still_raises(name, description, kind):
    """**Validates: Requirements 3.7**"""

    def invoke(body):
        if kind == "error":
            raise RuntimeError("boom")
        return {"images": [], "finish_reasons": ["Filter reason: prompt"]}

    with pytest.raises(image.ImageGenerationError):
        image.generate_image(_pencil(name, description), invoke=invoke)


SYSTEM_RULES = [
    '"faces"',
    '"type"',
    '"power"',
    "face が 1〜6 の6つをすべて含める",
    "attack / heal / miss / boost",
    "attack は 0〜30、heal は 0〜20、boost は 0〜15、miss は 0",
    "攻撃・回復・ミス・強化をバランスよく散らす",
]

REVISE_RULES = [
    "faces は1〜6をすべて含む",
    "type と power の範囲を守る",
    "変更した面は、技名（name）と効果の説明（text）も内容に合わせて新しく付け直す",
    "技名は変更前と同じにしない",
    "変更しなかった面は、そのまま残す",
    "character の name と description も更新する",
]


@pytest.mark.parametrize("rule", SYSTEM_RULES)
def test_system_prompt_keeps_faces_type_power_rules(rule):
    """**Validates: Requirements 3.4**"""
    assert rule in ai.SYSTEM_PROMPT


@pytest.mark.parametrize("rule", REVISE_RULES)
def test_revise_prompt_keeps_faces_rename_rules(rule):
    """**Validates: Requirements 3.4**"""
    assert rule in ai.REVISE_PROMPT
