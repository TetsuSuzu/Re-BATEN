"""Amazon Bedrock（Stability AI Stable Image Core）でバトエンのキャラクター画像を生成する。

画像生成モデルは東京リージョンに無いため、別リージョン（既定 us-west-2）のクライアントを使う。
Lambda の予約変数 AWS_REGION は東京に固定されるので、専用の環境変数で指定する。
"""

import base64
import json
import logging
import os
from collections.abc import Callable

from app.schemas import Pencil

logger = logging.getLogger(__name__)

IMAGE_MODEL_ID = os.environ.get("IMAGE_MODEL_ID", "stability.stable-image-core-v1:1")
IMAGE_REGION = os.environ.get("IMAGE_BEDROCK_REGION", "us-west-2")

NEGATIVE_PROMPT = (
    "text, letters, watermark, signature, blurry, low quality, "
    "modern 3D render, photorealistic, realistic photo"
)

# 90年代のバトル鉛筆（バトエン）らしさを出すため、トイとしての見た目と画風を明示する。
PROMPT_HEAD = (
    'Product illustration of a 1990s Japanese "Battle Pencil" (Batoen) toy: '
    "a hexagonal pencil topped with a small collectible character figure, "
    "retro 1990s Japanese stationery toy. The character: "
)
PROMPT_STYLE = (
    "retro 1990s Japanese toy and sticker illustration style, flat vivid colors, "
    "bold outlines, cel shading, hexagonal pencil, centered, plain background"
)

# body(dict) を受け取り、レスポンス body(dict) を返す。テストで差し替えられる。
InvokeImageFn = Callable[[dict], dict]


class ImageGenerationError(Exception):
    """画像生成に失敗した（フィルタで除外された場合を含む）。"""


def build_prompt(pencil: Pencil, theme: str | None = None) -> str:
    # Stable Image Core は英語プロンプトが得意だが、まずは日本語の説明文をそのまま使う。
    theme_part = f"Theme: {theme}. " if theme else ""
    return (
        f"{PROMPT_HEAD}"
        f"{pencil.character.name}. {pencil.character.description}. "
        f"{theme_part}"
        f"{PROMPT_STYLE}"
    )


def generate_image(
    pencil: Pencil, invoke: InvokeImageFn | None = None, theme: str | None = None
) -> bytes:
    """キャラクター画像（JPEG。PNGより大幅に小さい）のバイト列を返す。失敗時は ImageGenerationError。"""
    invoke = invoke or _bedrock_invoke_image
    body = {
        "prompt": build_prompt(pencil, theme),
        "negative_prompt": NEGATIVE_PROMPT,
        "aspect_ratio": "1:1",
        "output_format": "jpeg",
    }
    try:
        result = invoke(body)
    except Exception as error:  # 外部呼び出しの失敗はまとめて扱う
        logger.warning("画像生成に失敗: %s", error)
        raise ImageGenerationError("画像生成に失敗しました") from error

    finish = (result.get("finish_reasons") or [None])[0]
    images = result.get("images") or []
    if finish or not images:
        # コンテンツフィルタ等で除外された場合は finish_reasons に理由が入る
        logger.warning("画像が生成されませんでした: finish_reason=%s", finish)
        raise ImageGenerationError("画像を生成できませんでした")
    return base64.b64decode(images[0])


def _bedrock_invoke_image(body: dict) -> dict:
    response = _client().invoke_model(
        modelId=IMAGE_MODEL_ID,
        body=json.dumps(body),
        accept="application/json",
        contentType="application/json",
    )
    return json.loads(response["body"].read())


_image_client = None


def _client():
    global _image_client
    if _image_client is None:
        import boto3

        _image_client = boto3.client("bedrock-runtime", region_name=IMAGE_REGION)
    return _image_client
