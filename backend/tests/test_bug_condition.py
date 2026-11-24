"""Bug Condition 探索テスト（モンスター生成の人型固定・画像の見切れ）。

修正前のコードでは失敗することが期待される。修正後に通れば期待動作を満たす。
**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**
"""

import re
from pathlib import Path

CSS_PATH = Path(__file__).resolve().parents[2] / "frontend" / "styles.css"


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
