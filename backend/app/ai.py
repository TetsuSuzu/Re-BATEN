"""Amazon Bedrock（Claude）でバトエンの生成と改造を行う（基本設計書 7）。"""

import json
import logging
import os
from collections.abc import Callable

from app.i18n import normalize_locale
from app.pencil import normalize_pencil, validate_english_output
from app.presets import default_pencil_for
from app.schemas import Pencil

logger = logging.getLogger(__name__)

# 東京リージョンでは on-demand の直接指定ができないため、推論プロファイルを使う。
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "jp.anthropic.claude-haiku-5-5")

SYSTEM_PROMPT = """あなたは、平成初期の「バトル鉛筆（バトエン）」のキャラクターを作るアシスタントです。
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
- character の name と description に、テーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる。
"""

REVISE_PROMPT = """次のバトエンのJSONを、ユーザーの指示に従って改造してください。
変更後の全体を、同じJSON形式だけで出力してください。説明文は書かないでください。
ルールは生成時と同じです（faces は1〜6をすべて含む、type と power の範囲を守る）。

改造のルール:
- 指示に合わせて変更した面は、技名（name）と効果の説明（text）も内容に合わせて新しく付け直す。技名は変更前と同じにしない。
- 変更しなかった面は、そのまま残す。
- キャラクターの見た目や設定を変える指示のときは、character の name と description も更新する。
- ユーザーの指示でキャラクターの見た目や設定を変える場合を除き、character はテーマに沿ったまま保つ。
"""

SYSTEM_PROMPT_EN = """You are an assistant that creates characters for the early-Heisei-era Japanese "Battle Pencil" (Batoen) game.
From the theme, create a character and the moves on the 6 faces of a hexagonal pencil, and output only the following JSON. Do not write any explanation.

{
  "name": "Batoen name",
  "character": { "name": "Character name", "description": "Short description" },
  "hp": 100,
  "faces": [
    { "face": 1, "name": "Move name", "type": "attack", "power": 15, "text": "Effect description" }
  ]
}

Rules:
- faces must include all six faces numbered 1 to 6.
- type must be one of attack / heal / miss / boost (keep these English keywords as they are).
- power is an integer. attack is 0-30, heal is 0-20, boost is 0-15, miss is 0.
- Spread attack, heal, miss and boost in a balanced way so the game is fun to play.
- Include elements of the theme (kind, traits, occupation, attribute, etc.) in the character's name and description, and stay faithful to the theme.
- Write every text value in English only: the pencil "name", the character "name" and "description", every move "name", and every effect "text". Do not use Japanese characters (hiragana, katakana, kanji) in any of them, even if the theme is written in Japanese; translate the theme's ideas into English instead.
"""

REVISE_PROMPT_EN = """Revise the following Batoen JSON according to the user's instruction.
Output the whole result after the change, in the same JSON format only. Do not write any explanation.
The rules are the same as for generation (faces must include all of 1 to 6; keep type and power within their ranges).

Revision rules:
- For each face you changed to match the instruction, also give it a new move name (name) and effect description (text) that fit the new content. Do not reuse the old move name.
- Leave faces you did not change exactly as they are.
- When the instruction changes the character's look or setting, also update the character's name and description.
- Unless the user's instruction changes the character's look or setting, keep the character faithful to the theme.
- Write every text value in English only: the pencil "name", the character "name" and "description", every move "name", and every effect "text". Do not use Japanese characters (hiragana, katakana, kanji) in any of them, even for faces you leave unchanged or when the instruction is in Japanese. Keep the type keywords (attack / heal / miss / boost) as they are.
- Always change at least one face to reflect the instruction. Even when the instruction is about the character's look (for example "make it look stronger"), also change the moves to match it.
- Keep the output short: each move name at most 20 characters, each effect text at most 60 characters, the character description at most 120 characters.
- Output the JSON on a single line without indentation or code fences.
"""

SYSTEM_PROMPT_BY_LOCALE = {"ja": SYSTEM_PROMPT, "en": SYSTEM_PROMPT_EN}
REVISE_PROMPT_BY_LOCALE = {"ja": REVISE_PROMPT, "en": REVISE_PROMPT_EN}

InvokeFn = Callable[[str, str], str]


def generate_pencil(
    theme: str, invoke: InvokeFn | None = None, locale: str = "ja"
) -> Pencil:
    """テーマからバトエンを生成する。失敗時は Locale に応じた組み込みの初期バトエンを返す。"""
    invoke = invoke or bedrock_invoke
    loc = normalize_locale(locale)
    prompt = f"テーマ：{theme}" if loc == "ja" else f"Theme: {theme}"
    return _ask_with_retry(
        SYSTEM_PROMPT_BY_LOCALE[loc],
        prompt,
        invoke,
        fallback=default_pencil_for(loc),
        locale=loc,
    )


def revise_pencil(
    pencil: Pencil,
    instruction: str,
    invoke: InvokeFn | None = None,
    theme: str | None = None,
    locale: str = "ja",
) -> Pencil:
    """自然言語の指示でバトエンを改造する。失敗時は元のバトエンを返す。"""
    invoke = invoke or bedrock_invoke
    loc = normalize_locale(locale)
    current = json.dumps(pencil.model_dump(), ensure_ascii=False)
    if loc == "ja":
        prompt = f"現在のバトエン：\n{current}\n\n指示：{instruction}"
        if theme:
            prompt = f"テーマ：{theme}\n{prompt}"
    else:
        # 入力トークンを減らすため、英語では空白なしの JSON を渡す
        compact = json.dumps(pencil.model_dump(), ensure_ascii=False, separators=(",", ":"))
        prompt = f"Current Batoen:\n{compact}\n\nInstruction: {instruction}"
        if theme:
            prompt = f"Theme: {theme}\n{prompt}"
    return _ask_with_retry(
        REVISE_PROMPT_BY_LOCALE[loc], prompt, invoke, fallback=pencil, locale=loc
    )


TRANSLATE_THEME_PROMPT = (
    "次の日本語のテーマを、画像生成用の短い英語の名詞句に訳してください。"
    "訳だけを1行で出力してください。"
)
_THEME_EN_MAX = 120


def translate_theme(theme: str, invoke: InvokeFn | None = None) -> str | None:
    """テーマを画像生成用に英訳する。失敗または空の結果では None を返す（再試行しない）。"""
    invoke = invoke or bedrock_invoke
    try:
        text = invoke(TRANSLATE_THEME_PROMPT, theme)
    except Exception as error:
        logger.warning("テーマの英訳に失敗: %s", error)
        return None
    result = " ".join((text or "").split())[:_THEME_EN_MAX].strip()
    return result or None


def _ask_with_retry(
    system: str,
    prompt: str,
    invoke: InvokeFn,
    fallback: Pencil,
    locale: str = "ja",
) -> Pencil:
    # 1回の試行: invoke → JSON抽出 → 正規化 →（enのみ）英語検証。
    # どれかが失敗したら1回だけ再試行し、それでも失敗したら fallback を返す。
    for attempt in range(2):
        try:
            text = invoke(system, prompt)
            pencil = normalize_pencil(_extract_json(text), locale)
        except Exception as error:  # 外部呼び出しの失敗はすべてフォールバックへ
            # 応答本文や入力を含み得るため、例外の種類のみ記録する
            logger.warning("バトエン生成に失敗（%d回目）: %s", attempt + 1, type(error).__name__)
            continue
        if locale == "en":
            try:
                validate_english_output(pencil)
            except ValueError as error:
                # 例外メッセージはフィールド名のみを含む
                logger.warning("英語出力の検証に失敗（%d回目）: %s", attempt + 1, error)
                continue
        return pencil
    return fallback


def _extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("JSONが見つかりません")
    return json.loads(text[start : end + 1])


def bedrock_invoke(system: str, prompt: str) -> str:
    response = _client().converse(
        modelId=MODEL_ID,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        # temperature は、このモデルでは非推奨のため指定しない
        inferenceConfig={"maxTokens": 3000},
    )
    # モデルによっては推論ブロックが先頭に来るため、text ブロックだけを集める
    if response.get("stopReason") == "max_tokens":
        # 推論ブロックで上限を使い切ると JSON が欠けるため、原因を追えるよう記録する
        logger.warning("応答が maxTokens で打ち切られました")
    blocks = response["output"]["message"]["content"]
    return "".join(block["text"] for block in blocks if "text" in block)


_bedrock_client = None


def _client():
    global _bedrock_client
    if _bedrock_client is None:
        import boto3

        _bedrock_client = boto3.client(
            "bedrock-runtime", region_name=os.environ.get("AWS_REGION", "ap-northeast-1")
        )
    return _bedrock_client
