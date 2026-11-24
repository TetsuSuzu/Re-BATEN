"""Amazon Bedrock（Claude）でバトエンの生成と改造を行う（基本設計書 7）。"""

import json
import logging
import os
from collections.abc import Callable

from app.pencil import normalize_pencil
from app.presets import DEFAULT_PENCIL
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

InvokeFn = Callable[[str, str], str]


def generate_pencil(theme: str, invoke: InvokeFn | None = None) -> Pencil:
    """テーマからバトエンを生成する。失敗時は組み込みの初期バトエンを返す。"""
    invoke = invoke or bedrock_invoke
    prompt = f"テーマ：{theme}"
    return _ask_with_retry(SYSTEM_PROMPT, prompt, invoke, fallback=DEFAULT_PENCIL)


def revise_pencil(
    pencil: Pencil,
    instruction: str,
    invoke: InvokeFn | None = None,
    theme: str | None = None,
) -> Pencil:
    """自然言語の指示でバトエンを改造する。失敗時は元のバトエンを返す。"""
    invoke = invoke or bedrock_invoke
    current = json.dumps(pencil.model_dump(), ensure_ascii=False)
    prompt = f"現在のバトエン：\n{current}\n\n指示：{instruction}"
    if theme:
        prompt = f"テーマ：{theme}\n{prompt}"
    return _ask_with_retry(REVISE_PROMPT, prompt, invoke, fallback=pencil)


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


def _ask_with_retry(system: str, prompt: str, invoke: InvokeFn, fallback: Pencil) -> Pencil:
    # JSONとして解析できない場合は1回だけ再生成し、それでも失敗したら fallback を返す。
    for attempt in range(2):
        try:
            text = invoke(system, prompt)
            return normalize_pencil(_extract_json(text))
        except Exception as error:  # 外部呼び出しの失敗はすべてフォールバックへ
            logger.warning("バトエン生成に失敗（%d回目）: %s", attempt + 1, error)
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
        inferenceConfig={"maxTokens": 1200},
    )
    # モデルによっては推論ブロックが先頭に来るため、text ブロックだけを集める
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
