"""Bug Condition 探索テスト（モンスター生成の人型固定・画像の見切れ）。

修正前のコードでは失敗することが期待される。修正後に通れば期待動作を満たす。
**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**
"""

import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from app import ai, image
from app.presets import DEFAULT_PENCIL

CSS_PATH = Path(__file__).resolve().parents[2] / "frontend" / "styles.css"

HUMANOID_WORDS = ["humanoid", "human", "person", "boy", "girl"]
# 人型の語を含まない安全な文字列（description の素材）
safe_text = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyz 0123456789あいうえおドラゴン炎", min_size=1, max_size=40
).filter(lambda s: s.strip() != "")


def _pencil(name: str, description: str):
    pencil = DEFAULT_PENCIL.model_copy(deep=True)
    pencil.character.name = name.strip()[:20] or "x"
    pencil.character.description = description.strip()[:120] or "x"
    return pencil


@settings(max_examples=30, deadline=None)
@given(name=safe_text, description=safe_text)
def test_build_prompt_is_neutral_and_asks_full_body_with_margin(name, description):
    pencil = _pencil(name, description)
    prompt = image.build_prompt(pencil)
    lower = prompt.lower()
    assert pencil.character.description in prompt
    for word in HUMANOID_WORDS:
        assert not re.search(rf"\b{word}\b", lower), f"humanoid word {word!r} in prompt"
    assert "a character" not in lower
    assert "whole body" in lower or "full body" in lower
    assert "margin" in lower
    assert "centered" in lower


DIVERSITY_KINDS = ["獣", "鳥", "爬虫類", "昆虫", "植物", "無機物", "幻獣"]


def test_system_prompt_requires_diverse_monsters():
    for kind in DIVERSITY_KINDS:
        assert kind in ai.SYSTEM_PROMPT, f"SYSTEM_PROMPT lacks {kind}"
    assert "種類" in ai.SYSTEM_PROMPT and "体型" in ai.SYSTEM_PROMPT
    assert "見た目" in ai.SYSTEM_PROMPT


def test_revise_prompt_requires_diverse_monsters():
    assert "種類" in ai.REVISE_PROMPT and "体型" in ai.REVISE_PROMPT


def _declarations(selector: str) -> str:
    css = CSS_PATH.read_text(encoding="utf-8")
    match = re.search(rf"(?m)^{re.escape(selector)}\s*\{{([^}}]*)\}}", css)
    assert match, f"selector {selector} not found"
    return match.group(1)


def test_confirm_stage_has_art_uses_contain():
    body = _declarations(".confirm-stage.has-art")
    assert "cover" not in body
    assert "contain" in body
    assert "no-repeat" in body


def test_char_image_uses_contain():
    body = _declarations(".char-image")
    assert "cover" not in body
    assert "object-fit: contain" in body


def test_fighter_avatar_uses_contain():
    body = _declarations(".fighter-char-mini .avatar")
    assert "cover" not in body
    assert "contain" in body


APP_JS_PATH = Path(__file__).resolve().parents[2] / "frontend" / "app.js"


def _function_body(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    brace = source.index("{", source.index(")", start))
    depth = 0
    for i in range(brace, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[brace : i + 1]
    raise AssertionError(f"unterminated function {name}")


def test_set_pencil_does_not_mount_pencil_view_on_confirm_stage():
    """確認画面（#stage-confirm）に鉛筆の3D canvas をマウントしない。

    **Validates: Requirements 1.6, 2.7**
    """
    body = _function_body(APP_JS_PATH.read_text(encoding="utf-8"), "setPencil")
    assert not re.search(r"pencilView\.mount\([^)]*stage-confirm", body), (
        "setPencil mounts pencilView on #stage-confirm"
    )
