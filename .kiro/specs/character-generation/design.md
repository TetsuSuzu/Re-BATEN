# Design Document

## Overview

キャラクター生成は、テキスト（Claude）と画像（Stable Image Core）の 2 つの AI 呼び出しからなる。どちらも失敗してもゲームを遊べるように、フォールバックを持つ。

```text
POST /api/battle-pencils            ThemeIn(1〜40) → ai.generate_pencil → pencil#<id> {pencil, revise_count:0, theme}
POST /api/battle-pencils/{id}/revise  RevisionIn(1〜200) → ai.revise_pencil(theme) → revise_count+1
POST /api/battle-pencils/{id}/image   theme_en を用意 → image.generate_image(pencil, theme) → data URL
```

## 保存データ

`store.py` の `Store`（DynamoDB `battoen-state` または メモリ）に、キー `pencil#<pencil_id>` で次を保存する。DynamoDB では `body` 属性に JSON 文字列で入れる。

```json
{ "pencil": { ... }, "revise_count": 0, "theme": "炎を操る猫", "theme_en": "a cat that controls fire" }
```

- `theme` は生成時に保存する。`theme_en` は最初の画像生成で保存する（無ければ省く）。
- 旧データには `theme` も `theme_en` も無い。`main._load_item` は `None` を返し、画像生成と改造はテーマなしで動く。
- 改造時は `theme` と `theme_en` を保ったまま保存し直す。
- 画像は保存しない。

## バックエンド

### `ai.py`

- `generate_pencil(theme, invoke=None, locale="ja")`: `SYSTEM_PROMPT` とユーザーメッセージ `テーマ：{theme}` で `_ask_with_retry` を呼ぶ。失敗時は `default_pencil_for(locale)`。
- `revise_pencil(pencil, instruction, invoke=None, theme=None, locale="ja")`: ユーザーメッセージは、`theme` があれば先頭に `テーマ：{theme}` を付け、`現在のバトエン：{JSON}`、`指示：{instruction}` を続ける。失敗時は元の `pencil`。
- `translate_theme(theme, invoke=None)`: `TRANSLATE_THEME_PROMPT` で英訳する。`" ".join(text.split())[:120].strip()`。失敗と空の結果は `None`。リトライなし。
- `bedrock_invoke`: `converse`、`inferenceConfig` は `maxTokens: 1200` のみ。応答の `text` ブロックだけを連結する。クライアントはプロセス内で再利用する。
- `SYSTEM_PROMPT` は、キャラクター名と説明をテーマに沿わせるルールを持つ。`REVISE_PROMPT` は、「指示で見た目や設定を変える場合を除き、character はテーマに沿ったまま保つ」というルールを持つ。どちらもモンスター多様性の文言は持たない。

### `pencil.py`

`normalize_pencil(raw, locale)` が検証と補正を担う（要件 2）。定数は `MAX_HP`、`POWER_CAP`、`BOOST_STACK_CAP`。

### `image.py`

```python
PROMPT_HEAD  = 'Product illustration of a 1990s Japanese "Battle Pencil" (Batoen) toy: a hexagonal pencil topped with a small collectible character figure, retro 1990s Japanese stationery toy. The character: '
PROMPT_STYLE = 'retro 1990s Japanese toy and sticker illustration style, flat vivid colors, bold outlines, cel shading, hexagonal pencil, centered, plain background'

build_prompt(pencil, theme=None) =
    PROMPT_HEAD + f"{name}. {description}. " + (f"Theme: {theme}. " if theme else "") + PROMPT_STYLE
```

`generate_image(pencil, invoke=None, theme=None)`: 本文は `{prompt, negative_prompt, aspect_ratio: "1:1", output_format: "jpeg"}`。`invoke` を引数で差し替えられる。失敗、`finish_reasons`、空の `images` は `ImageGenerationError`。`_bedrock_invoke_image` は `invoke_model`（us-west-2 の別クライアント）。

### `main.py`

`create_pencil_image` が、Theme があって `theme_en` が無いときに `ai.translate_theme` を呼び、成功したら保存する。`generate_image` には `theme_en or theme` を渡す。`ImageGenerationError` は 502 に変換する。

## フロントエンド

| 場所 | 内容 |
|---|---|
| `generate-btn` のハンドラ | 生成 → `setPencil` → `show("screen-confirm")` → `autoArt()` なら `requestArt()` |
| `setPencil(p, {prev})` | 鉛筆名、キャラクター、面の一覧（`renderFaces`）、鉛筆の長さ（`renderLength`）を描く。3D 鉛筆は取り付けない |
| `requestArt()` | `artToken` を増やし、応答のトークンが古ければ捨てる。成功で `setArt`、失敗で `confirm.art.failed` |
| `setArt(url)` | `#stage-confirm` の `--art` と `has-art` クラスを切り替える |
| `faceDiff` / `renderFaces` | 改造前後の差分と「改」のタグ。文字列は `textContent` で設定する |
| `show("screen-confirm")` | `pencilView.unmount()` |
| `fillFighter(side, p, art)` | 対戦画面のアバター（画像があれば `background-image`、なければ頭文字） |
| `start-btn` のハンドラ | `pencilView.setShave(reviseCount)` |

スタイル: `.confirm-stage.has-art` は `background-size: contain; background-position: center; background-repeat: no-repeat; background-color: #1f1b38`。`.char-image` は `object-fit: contain`。`.fighter-char-mini .avatar` の背景は `center / contain no-repeat`。

## Correctness properties

| # | 性質 | 検証の観点 |
|---|---|---|
| P1 | どのプロンプトにも、モンスター多様性の文言が含まれない | `test_no_monster_diversity_phrases_in_any_prompt`、`test_forbidden_phrases_are_not_revived` |
| P2 | `build_prompt` は Theme が無いとき、名前と説明だけを含む。Theme があるときは `Theme: … ` の節だけが増える | `test_build_prompt_with_theme_differs_only_by_theme_clause` |
| P3 | 画像リクエストの本文は `{prompt, negative_prompt, aspect_ratio: 1:1, output_format: jpeg}` | `test_generate_image_request_body_is_preserved` |
| P4 | 画像の失敗は 502、テーマが無い旧データは画像生成と改造がエラーにならない | `test_theme_preservation.py` |
| P5 | `translate_theme` の結果は 1 行で 120 文字以内。失敗と空は `None` | `test_theme_alignment.py` |
| P6 | `theme_en` は最初の画像生成の後に保存され、再利用される | `test_theme_en_is_cached_after_first_image` |
| P7 | AI 失敗時の生成は Fallback_Pencil、改造は元の Pencil | `test_ai.py`、`test_preservation.py` |
| P8 | 画像の CSS は `contain` を使う。確認画面で `pencilView.mount` を呼ばない | `test_bug_condition.py`、`test_preservation.py` |

## Known issues and differences

- `backend/tests/test_prompt_revert.py` のファイル名と docstring は、過去のコミットとの比較を前提とした表現で、検証している内容と合っていない。
- 改造の AI 呼び出しが失敗したときも、`revise_count` は 1 増える。
- 英訳のプロンプト（`TRANSLATE_THEME_PROMPT`）は日本語のテーマを前提として書かれている。
- 画像プロンプトのテーマ（米国リージョンで処理される）には、キャラクター名と説明に加え、プレイヤーが入力したテーマの英訳も含まれる。
