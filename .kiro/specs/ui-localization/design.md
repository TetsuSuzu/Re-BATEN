# Design Document

## Overview

Locale（`ja` / `en`）は、フロントエンドが選び、API の `locale` クエリでバックエンドへ伝える。ゲームの進行は Locale に依存せず、文言と AI への指示だけが変わる。

```text
Title_Screen の Language_Switcher
  → Localizer.setLocale → localStorage 保存 → apply()（静的文言、lang、title、BattlePlan.setLocale）
  → api() が全リクエストに ?locale=<current> を付ける
  → FastAPI: normalize_locale → app.i18n.t / presets / ai
```

## フロントエンド

### `frontend/i18n.js`（純粋ロジック。DOM に触れない）

| 公開名 | 役割 |
|---|---|
| `CATALOG` | `{ ja: {key: template}, en: {...} }`。プレースホルダーは `{name}` 形式 |
| `normalizeLocale(v)` | `ja` / `en` ならそのまま、他は `null` |
| `resolveInitialLocale({storedLocale, navigatorLanguages})` | 保存値 → ブラウザ優先言語の先頭が `en` 始まりなら `en` → `ja` |
| `validateCatalog(catalog)` | キー集合とプレースホルダー名集合の一致を検証し、`{ok, missingKeys, placeholderMismatches}` を返す |
| `t(locale, key, params)` / `format` | 文言を取得して差し込む。キーが無ければ `ja`、さらに無ければキー名。`ja` へのフォールバック時は `console.warn` |
| `isSwitcherVisible({activeScreen, loading})` | `activeScreen === "screen-title" && loading === false` |

### `frontend/session.js`

`initialPlayState()` と `resetPlayState()`。Play_Session で蓄積する状態（鉛筆 ID、鉛筆、改造回数、上限、差分、イラスト、対戦 ID、対戦、結果）だけを持ち、Locale は含まない。`resetPlayState` は引数の中身を使わず、常に新しい初期値を返す。

### `frontend/app.js`

- `Localizer`: `init()` が Stored_Locale と `navigator.languages` から Locale を決めてボタンのクリックを登録し、`apply()` を呼ぶ。`setLocale()` は保存してから `apply()`。`apply()` は `data-i18n` と `data-i18n-attr`（`属性:キー` のカンマ区切り）を更新する。生成済みの状態は触らない。
- `tr(key, params)`: `I18n.t(Localizer.current, ...)`。描画の時点で呼ぶ。
- `api(path, options)`: `new URL(path, location.origin)` に `locale` を設定してから `fetch`。失敗時は `body.detail`、なければ `error.network`（`{status}` 付き）で `Error` を投げる。
- `show(id)`: `screen-confirm` では `pencilView.unmount()`、`screen-title` では `discardPlaySession()` を呼ぶ。最後に `updateSwitcherVisibility()`。
- `withLoading(task)`: 開始と終了で `updateSwitcherVisibility()` を呼ぶ。

Language_Switcher は `#screen-title` の内側にあり、`.lang-switcher[hidden]` は `display: none !important`。

## バックエンド

### `app/i18n.py`

`CATALOG[locale][key]` に、対戦ログ（`log.*`）、コマンド応答（`message.*`）、`HTTPException` の `detail`（`error.*`）、`normalize_pencil` の代替値（`pencil.default.*`）を持つ。`t(locale, key, **params)` は `str.format` で差し込む。

### `app/presets.py`

`_PENCILS_JA` / `_PENCILS_EN`（CPU 用の 3 本）、`_DEFAULT_JA` / `_DEFAULT_EN`。`cpu_pencils_for(locale)` と `default_pencil_for(locale)` が Locale に対応するものを返す。`DEFAULT_PENCIL` と `CPU_PENCILS` は既存コード互換の日本語版。モジュール読み込み時に `_check_parity()` が、本数、面の数、HP、各面の `type` と `power` の一致を `assert` で検証する。

### `app/ai.py`

`SYSTEM_PROMPT_BY_LOCALE` と `REVISE_PROMPT_BY_LOCALE` で Locale ごとのプロンプトを選ぶ。`generate_pencil` と `revise_pencil` は、ユーザーメッセージも Locale で切り替える（`テーマ：` / `Theme:`）。

`_ask_with_retry(system, prompt, invoke, fallback, locale)`:

```text
for attempt in 0..1:
    text = invoke(system, prompt)
    pencil = normalize_pencil(_extract_json(text), locale)
    （失敗 → 例外の種類だけをログに出して次の試行）
    if locale == "en": validate_english_output(pencil)（失敗 → 次の試行）
    return pencil
return fallback
```

ログには応答本文や入力を含めない（例外の種類、検証に失敗したフィールド名だけ）。

### `app/pencil.py`

- `contains_japanese_script(text)`、`display_text_fields(pencil)`、`validate_english_output(pencil)`。メッセージにはフィールド名だけを含める。
- `normalize_pencil(raw, locale)`: 面の検証と補正は Locale によらず同じ。欠けた値の代替は `t(locale, "pencil.default.*")`。

### `app/main.py`

すべてのエンドポイントが `locale: str | None = None` を受け、`normalize_locale` を通す。`start_battle` と `swap_pencil` は `cpu_pencils_for(locale)`。`use_item` の応答には `cpu_face_type` を含める。

## Correctness properties

| # | 性質 | 検証の観点 |
|---|---|---|
| P1 | `I18n.CATALOG` の `ja` と `en` は、キー集合とプレースホルダー名集合が一致する | `validateCatalog` |
| P2 | `locale=en` で、検証を通った生成結果の Display_Text_Fields に Japanese_Script は含まれない | `validate_english_output`、`_ask_with_retry` |
| P3 | `_ask_with_retry` は `invoke` を最大 2 回しか呼ばない | スタブの `invoke` の呼び出し回数 |
| P4 | 同じ乱数シードと操作列で、`ja` と `en` の HP 推移、ターン、勝敗は同じ | `resolve_turn`（Locale は文言だけに使う） |
| P5 | Preset_Pencil の `ja` と `en` は、各面の `type` と `power` が同じ | `_check_parity` |
| P6 | Language_Switcher は、タイトル画面かつ非ローディングのときだけ表示される | `isSwitcherVisible` |

## Known issues and differences

- `frontend/tests/` に `i18n.js` と `session.js` の自動テストはない。バックエンドの Locale 関連のテストも、`backend/tests/` には専用のファイルがない。
- 英語の生成では、`character.description` と `faces[].text` が文字数の上限（120、60）で途中で切れることがある（`normalize_pencil` が切り詰める）。
- 実機の Bedrock で `locale=en` の生成と改造を確認する作業は、自動テストに含まれない。
