"""プロンプトが 9706b24~1 と同一であることの検証（本 spec の追加分を除く）。

9706b24 で追加されたモンスター向けの文言は復活させない。
character-theme-alignment-fix の追加分だけが 9706b24~1 との差である。
  - SYSTEM_PROMPT: テーマ反映のルール 1 行
  - REVISE_PROMPT: character をテーマに沿わせるルール 1 行
  - build_prompt: theme があるときだけ入る `Theme: {theme}. ` の句
追加分を取り除くと 9706b24~1 の文字列と完全に一致することを確かめる。

**Validates: Requirements 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 2.5**
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from app import ai, image
from app.presets import DEFAULT_PENCIL

text = st.text(min_size=1, max_size=40).filter(lambda s: s.strip() != "")

# 9706b24~1 の backend/app/ai.py の SYSTEM_PROMPT / REVISE_PROMPT。
PRE_SYSTEM_PROMPT = """あなたは、平成初期の「バトル鉛筆（バトエン）」のキャラクターを作るアシスタントです。
テーマから、キャラクターと六角形の鉛筆の6面の技を作り、次のJSON形式だけを出力してください。説明文は書かないでください。

{
  "name": "バトエン名",
  "character": { "name": "キャラクター名", "description": "短い説明" },
  "hp": 100,
  "faces": [
    { "face": 1, "name": "技名", "type": "attack", "power": 15, "text": "効果の説明" }
  ]
}

ルール:
- faces は face が 1〜6 の6つをすべて含める。
- type は attack / heal / miss / boost のいずれか。
- power は整数。attack は 0〜30、heal は 0〜20、boost は 0〜15、miss は 0。
- 遊べるよう、攻撃・回復・ミス・強化をバランスよく散らす。
"""
PRE_REVISE_PROMPT = """次のバトエンのJSONを、ユーザーの指示に従って改造してください。
変更後の全体を、同じJSON形式だけで出力してください。説明文は書かないでください。
ルールは生成時と同じです（faces は1〜6をすべて含む、type と power の範囲を守る）。

改造のルール:
- 指示に合わせて変更した面は、技名（name）と効果の説明（text）も内容に合わせて新しく付け直す。技名は変更前と同じにしない。
- 変更しなかった面は、そのまま残す。
- キャラクターの見た目や設定を変える指示のときは、character の name と description も更新する。
"""

THEME_RULE_LINE = (
    "- character の name と description に、テーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる。\n"
)
REVISE_THEME_RULE_LINE = (
    "- ユーザーの指示でキャラクターの見た目や設定を変える場合を除き、character はテーマに沿ったまま保つ。\n"
)

FORBIDDEN_PROMPT_PHRASES = [
    "モンスター名",
    "人型に限らず",
    "人型に偏らせない",
    "見た目が絵にできる",
    "人型に寄せない",
]
FORBIDDEN_IMAGE_PHRASES = [
    "creature or monster",
    "Follow the type and body shape",
    "generous margin",
]


def _pencil(name: str, description: str):
    pencil = DEFAULT_PENCIL.model_copy(deep=True)
    pencil.character.name = name
    pencil.character.description = description
    return pencil


def _pre_build_prompt(name: str, description: str) -> str:
    return (
        f"Illustration of a character for a 1990s Japanese battle pencil toy: "
        f"{name}. {description}. "
        f"colorful, cute, anime style, centered, plain background"
    )


@settings(max_examples=30, deadline=None)
@given(name=text, description=text)
def test_build_prompt_matches_pre_9706b24(name, description):
    pencil = _pencil(name, description)
    expected = _pre_build_prompt(name, description)
    assert image.build_prompt(pencil) == expected
    assert image.build_prompt(pencil, theme=None) == expected


@settings(max_examples=30, deadline=None)
@given(name=text, description=text, theme=text)
def test_build_prompt_with_theme_differs_only_by_theme_clause(name, description, theme):
    prompt = image.build_prompt(_pencil(name, description), theme=theme)
    clause = f"Theme: {theme}. "
    assert prompt.count(clause) >= 1
    # 名前・説明の直後に1度だけ差し込まれた句を取り除くと、9706b24~1 と一致する。
    head = f"Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. "
    assert prompt.startswith(head + clause)
    assert prompt.replace(head + clause, head, 1) == _pre_build_prompt(name, description)


def test_system_prompt_is_pre_9706b24_plus_one_theme_line():
    prompt = ai.SYSTEM_PROMPT
    assert prompt.count(THEME_RULE_LINE) == 1
    assert prompt.replace(THEME_RULE_LINE, "", 1) == PRE_SYSTEM_PROMPT
    # 追加行は 1 行だけ。
    assert len(prompt.splitlines()) == len(PRE_SYSTEM_PROMPT.splitlines()) + 1
    assert "キャラクター名" in prompt
    assert "短い説明" in prompt


def test_revise_prompt_is_pre_9706b24_plus_one_theme_line():
    prompt = ai.REVISE_PROMPT
    assert prompt.count(REVISE_THEME_RULE_LINE) == 1
    assert prompt.replace(REVISE_THEME_RULE_LINE, "", 1) == PRE_REVISE_PROMPT
    assert len(prompt.splitlines()) == len(PRE_REVISE_PROMPT.splitlines()) + 1


def test_forbidden_phrases_are_not_revived():
    for phrase in FORBIDDEN_PROMPT_PHRASES:
        assert phrase not in ai.SYSTEM_PROMPT
        assert phrase not in ai.REVISE_PROMPT
    prompt = image.build_prompt(_pencil("名前", "説明"), theme="theme")
    for phrase in FORBIDDEN_IMAGE_PHRASES + FORBIDDEN_PROMPT_PHRASES:
        assert phrase not in prompt
        assert phrase not in ai.SYSTEM_PROMPT
        assert phrase not in ai.REVISE_PROMPT
