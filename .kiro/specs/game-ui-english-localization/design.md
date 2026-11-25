# Design Document

## Overview

本機能は、Re-BATEN のゲーム画面（タイトル〜結果）を日本語（`ja`）と英語（`en`）の両方で表示できるようにする。フロントエンドには言語を切り替える `Localizer` モジュールと、両言語の文言を保持する `Message_Catalog` を追加する。バックエンドには、リクエストの `locale` に応じて対戦ログ・APIメッセージ・CPU鉛筆・AI生成指示を切り替える仕組みを追加する。

設計の基本方針は次の4点である。

1. **既存の日本語動作を変えない**：`ja` のときは、英語化導入前と同一の文言・同一のログ・同一の判定結果を返す（要件11）。
2. **表示とロジックを分離する**：技種別やCPU行動の判定はコードに埋め込まれた日本語文字列（例：ログの `"強化"` という部分一致）に依存させず、`type` などの構造化フィールドに依存させる（要件6）。
3. **純粋関数として切り出す**：Locale決定、Message_Catalogの検証、動的文言の組み立て、Language_Switcherの表示判定、Play_Sessionの状態の初期化はDOMやネットワークに依存しない関数として実装し、単体テストおよびプロパティベーステストの対象にする（要件11.5）。
4. **言語はタイトル画面でだけ選ぶ**：Language_SwitcherはTitle_Screenの中にだけ置き、他のScreenとLoading_Overlay表示中には表示しない（要件1.2〜1.4）。Localeが変わるのはTitle_Screen表示中だけなので、1つのPlay_Sessionの間Localeは固定される（要件1.8、9.4）。そのため、対戦中や演出中のLocale切り替え、動的文言の再描画（旧 `refreshDynamic`）は設計から除く。動的文言は描画時に現在のLocaleでCatalogを参照するだけでよい（要件4.6）。Title_Screenが表示されるたびに、前のPlay_Sessionの生成済みデータを破棄する（要件9.1）。

## Architecture

```mermaid
flowchart TB
    subgraph Frontend
        LS[Language_Switcher UI タイトル画面内のみ]
        LOC[Localizer]
        SES[session.js Play_Session状態の初期化]
        CAT[Message_Catalog ja/en]
        APP[app.js 画面制御・対戦演出]
        BP[battle-plan.js 演出計画]
        LS --> LOC
        LOC --> CAT
        LOC --> APP
        APP -- "Title_Screen表示時" --> SES
        APP --> BP
    end

    subgraph Backend
        MAIN[main.py REST API]
        ENGINE[engine.py Battle_Engine]
        PRESETS[presets.py Preset_Pencil ja/en]
        AI[ai.py 生成・改造プロンプト・再試行]
        PENCIL[pencil.py normalize_pencil + English_Output_Validator]
        I18N[i18n.py バックエンド用Message_Catalog]
    end

    APP -- "fetch(..., locale)" --> MAIN
    MAIN --> I18N
    MAIN --> ENGINE
    ENGINE --> I18N
    MAIN --> PRESETS
    MAIN --> AI
    AI --> PENCIL
    AI --> PRESETS
    AI --> I18N
```

### 主要な設計判断

- **Localeの受け渡しはクエリパラメータ**：既存のPOSTエンドポイントのボディ型を壊さず追加できるよう、`locale` はクエリパラメータ（`?locale=en`）として渡す。これにより既存の `ThemeIn` / `RevisionIn` / `BattleIn` / `CommandIn` のスキーマを変更せずに済み、要件11.1〜11.2（`ja`での既存動作維持）を満たしやすい。
- **バックエンドの文言もキー方式に統一**：`backend/app/engine.py` の `_describe` / `main.py` の `detail` 文字列を、`i18n.py` に集約したキー＋テンプレートに置き換える。フロントエンドの `Message_Catalog` とキーの命名規則を揃える（例：`log.action.attack`）が、実装ファイルはフロントエンドとバックエンドで分離する（共有ランタイムを持たないため）。
- **技種別はすでに構造化フィールドがある**：`/api/battles/{id}/roll` の応答は `player.type` / `cpu.type` を含んでいる。問題は `/command` の `use_item` 応答と `battle-plan.js` の `planCommand` で、CPU行動の種別をログ文字列の部分一致 (`lastLog.includes("強化")`) から推測している点である（要件6）。本設計では `main.py` の `/command` 応答に `cpu_face_type`（`attack`/`heal`/`boost`/`miss`）を追加し、`battle-plan.js` はその値を使うように変更する。これによりログ文言の言語を変えても演出判定が壊れない。
- **Preset_Pencilの多言語化**：`Pencil` / `Character` / `Face` に日本語の文言を直接持たせる現行構造から、`presets.py` 内部でロケール別データを保持する構造に変える。スキーマ（`schemas.py`）自体は変更せず、API応答・保存データは常に単一言語の確定済み `Pencil` を使う（要件7.4のゲームバランス：技種別・威力はLocaleに依らず同一）。
- **AI生成**：`ai.py` のシステムプロンプトをLocaleごとに用意する（`SYSTEM_PROMPT_EN` / `REVISE_PROMPT_EN` は実装済み）。プロンプトの指示だけでは英語出力を保証できないため、`en` のときは応答を `normalize_pencil` に通した後、`English_Output_Validator` で5種類のDisplay_Text_FieldsにJapanese_Scriptが含まれないことを検証する（要件8.3〜8.5）。検証失敗は、JSON解析失敗と同じ再試行の対象とし、合計2回の呼び出しまでに制限する（要件8.6）。再試行後も失敗したときは、生成では `en` 版の `Preset_Pencil`、改造では改造前の鉛筆を返す（要件8.7、8.8）。
- **検証は正規化後の値に対して行う**：検証対象は、画面に実際に表示される値（`normalize_pencil` が文字数制限と代替値の補完を終えた `Pencil`）とする。これにより、AIの応答で欠けた値が英語の代替値で補われた結果も、同じ検証を通る（要件8.9）。`type` と `power` は文言ではないため検証しない（要件8.13）。
- **Localeによる分岐は `en` に限定する**：`ja` ではEnglish_Output_Validatorを適用せず、`normalize_pencil` の代替値も従来の日本語のままにする（要件8.10、11.1）。スキーマ検証（面の数、技種別、威力、文字数制限）はLocaleによらず同一である（要件8.12）。
- **Play_Sessionとプレイ状態の扱い**：Generated_Contentは翻訳しない（要件9.2）。言語を変えられるのはTitle_Screenだけであり、Title_Screenが表示されるたびに生成済みの鉛筆、改造回数、改造前後の差分、イラスト、対戦状態、結果を破棄する（要件9.1）。これにより、前のPlay_Sessionの別言語の鉛筆が新しいPlay_Sessionに混ざらない。破棄する状態の初期化は、DOMに依存しない純粋関数 `Session.resetPlayState(state)` として切り出す。
- **結果画面からタイトルへ戻る経路**：現状、タイトルへ戻る経路はテーマ入力画面の「もどる」だけで、結果画面の「もう一度」は `screen-theme` へ直接遷移する。言語を変えるには結果画面からTitle_Screenへ戻れる必要があるため、結果画面に「タイトルへ」ボタン（`data-go="screen-title"`）を追加する（要件1.7）。「もう一度」は従来どおり同じPlay_Sessionのままテーマ入力画面へ遷移し、Localeも維持する（要件9.5）。

## Components and Interfaces

### Frontend: `i18n.js`（新規ファイル）

ブラウザ・Node（Vitest）の両方から参照できる、DOMに依存しない純粋モジュール（`battle-plan.js` と同じIIFEパターンで `window.I18n` / `module.exports` を公開する）。

```js
// 主なエクスポート
I18n.LOCALES              // ["ja", "en"]
I18n.CATALOG              // { ja: {...}, en: {...} } 識別キー→文言（テンプレート文字列）
I18n.resolveInitialLocale({ storedLocale, navigatorLanguages }) -> "ja" | "en"
I18n.normalizeLocale(value) -> "ja" | "en"           // 不正値は null、"ja"/"en" はそのまま
I18n.validateCatalog(catalog) -> { ok: boolean, missingKeys: [...], placeholderMismatches: [...] }
I18n.t(locale, key, params) -> string                // キー欠損時は ja にフォールバックし console.warn
I18n.format(locale, key, params) -> string           // 数値プレースホルダーの差し込み（{n} 形式）
I18n.isSwitcherVisible({ activeScreen, loading }) -> boolean
                                                     // activeScreen === "screen-title" かつ loading === false のときだけ true
```

- `isSwitcherVisible` は要件1.2〜1.4の表示規則をDOMなしで表現する。`app.js` は画面遷移とLoading_Overlayの表示・非表示のたびにこの関数を呼び、`#lang-switcher` の `hidden` 属性を更新する。

- `resolveInitialLocale` は要件2.1〜2.4のロジックを、`localStorage` や `navigator` に直接触れずに（呼び出し側が値を渡す形で）実装する。これによりDOMなしで単体テスト・プロパティテストが可能になる（要件11.5）。
- `validateCatalog` は要件3.5・11.3（キー集合の一致、プレースホルダー名の一致）を検証する。
- `t` / `format` はテンプレート文字列中の `{name}` 形式のプレースホルダーに `params` の値を差し込む。Locale固有の語順に対応するため、プレースホルダーは位置ではなく名前で解決する（要件4.5）。

### Frontend: `Localizer`（`app.js` 内に実装する薄いレイヤー）

```js
const Localizer = {
  current: "ja",
  init(),                      // 起動時に resolveInitialLocale を呼び、適用する
  setLocale(locale),           // Stored_Locale 保存 + apply()
  apply(),                     // 現在の Locale で静的UI(data-i18n属性)・<html lang>・<title> を更新
};
```

- 静的文言は `index.html` の要素に `data-i18n="<key>"`（テキスト）、`data-i18n-attr="placeholder:<key>,aria-label:<key>"` のような属性を付け、`apply()` が一括で書き換える。`apply()` は起動時と、Title_Screenでの切り替え時に呼ばれる。他のScreenの静的文言も同じ `apply()` が更新するため、Title_Screenから先へ進んだ時点で選択済みのLocaleの文言になっている（要件1.8）。
- `localStorage` の読み書きは `try/catch` で囲み、失敗時はメモリ上の変数 `Localizer.current` のみで動作を継続する（要件2.6）。
- Localeを変えられるのはTitle_Screenだけなので、対戦中・演出中・Loading_Overlay表示中にLocaleが変わることはない。動的文言（技種別バッジ、残り改造回数、改造差分、ターンバナー、Skill_Popup、結果文言）は、描画のたびに現在のPlay_SessionのLocaleで `I18n.t` を呼んで組み立てる（要件4.6）。表示済みの要素を後から書き換える再描画処理（旧 `refreshDynamic`）は設けない。
- Battle_APIを呼ぶ共通関数 `api()` は、`Localizer.current` を `locale` クエリパラメータとして常に付ける。Play_Sessionの間 `Localizer.current` は変わらないため、すべてのリクエストが同じLocaleを含む（要件5.1、9.4）。

### Frontend: `session.js`（新規ファイル、DOM非依存）

```js
Session.initialPlayState()             // pencil=null, 改造回数=初期値, diff=null, image=null, battle=null, result=null
Session.resetPlayState(state) -> state // Play_Sessionで蓄積される項目を初期値へ戻した新しい状態を返す。locale は変更しない
```

- `app.js` の `show(id)` は、`id === "screen-title"` のとき `Session.resetPlayState` の結果で `pencil`、改造回数、改造前後の差分、イラスト、`battle`、結果を置き換え、対戦・結果画面のDOMも空に戻す（要件9.1）。生成済みの鉛筆は翻訳せず破棄するだけである（要件9.2）。
- `data-go="screen-title"` を持つボタン（テーマ入力画面の「もどる」、結果画面に追加する「タイトルへ」）はいずれも `show("screen-title")` を通るため、同じ破棄処理が走る。
- 「もう一度」（`#again-btn`）は `screen-theme` へ遷移し、`show("screen-title")` を通らない。そのためLocaleとPlay_Sessionは維持される（要件9.5）。実装時に `app.js` の実際の状態変数名を確認し、`resetPlayState` の対象に漏れがないようにする。

### Frontend: `Language_Switcher`（`index.html` + `app.js` + `styles.css`）

- `#lang-switcher` を `#screen-title` の内側に移す。`.app` の外に置いていた現状のコメント（「全画面で操作可能」）と、`styles.css` の `.lang-switcher` の全画面前提の固定配置は、タイトル画面の中に収まる配置へ書き換える（要件1.2）。
- 画面遷移（`show(id)`）とLoading_Overlayの表示・非表示のたびに `I18n.isSwitcherVisible({ activeScreen, loading })` を評価し、`#lang-switcher` の `hidden` 属性を更新する。Title_Screen以外のScreenとLoading_Overlay表示中は、非表示かつ操作不能になる（要件1.3、1.4）。
- 選択中Localeをボタンの `aria-pressed` / `.active` クラスで視覚的に示す（要件1.6）。
- 幅360px以上のビューポートで、Language_Switcherが `#screen-title` の幅からはみ出さないようにする（要件10.1）。

### Frontend: `battle-plan.js` の変更

- `planCommand` のCPU行動種別判定を、ログ文字列の部分一致 (`lastLog.includes("強化")`) から、応答に追加された `cpu_face_type` フィールドを使う方式に変更する（要件6.2、6.3）。
- `ACTOR_LABEL` / `UNKNOWN_TEXT` / `BOOST_LABEL` / `effectText` のUI文言はハードコードされた日本語をやめ、`I18n` 経由で取得する関数（`skillPopupOf(actor, r, locale)` のように locale を受け取る形、または呼び出し側の `app.js` が文言を注入する形）に変更する。既存のテスト（`tests/pencil-mount-preservation.test.js` 等）との互換性を保つため、`battle-plan.js` のAPI形状（関数名・戻り値の構造）は変えず、文言の文字列値だけを locale 依存にする。

### Backend: `i18n.py`（新規ファイル）

```python
Locale = Literal["ja", "en"]

def normalize_locale(value: str | None) -> Locale:
    """ja/en 以外、または None は ja を返す（要件5.4）。"""

def t(locale: Locale, key: str, **params) -> str:
    """キーに対応するテンプレートへ params を差し込んで返す。"""

CATALOG: dict[Locale, dict[str, str]]
```

- `engine.py` の `_describe` は `t(locale, "log.action", side=..., face=..., name=..., detail=...)` のような呼び出しに置き換える。`_judge` の戻り値（`"win"/"lose"/"draw"`）はLocaleに依存しないキーのままとし、表示用文言への変換はフロントエンド（または応答を返す直前の `main.py`）で行う。
- 対戦ログの数値（ダメージ量・回復量）は言語に関わらず同一の計算結果を使う（要件5.6）。`_describe` 系関数はテンプレートの文言だけをLocale依存にし、数値計算には触れない。

### Backend: `main.py` の変更

- 各エンドポイントに `locale: str | None = None`（クエリパラメータ）を追加し、`i18n.normalize_locale(locale)` で確定させる。
- `HTTPException(detail=...)` は `i18n.t(locale, "error.xxx")` を使う。
- `/api/battles` 開始時、CPU鉛筆は `presets.cpu_pencils_for(locale)` から選ぶ。
- `/api/battles/{id}/command` の `use_item` 分岐で、CPU行動を `cpu_face_type` フィールドとして応答に追加する。
- `/api/battles/{id}/command` の `swap_pencil` 分岐で、交換先の鉛筆も `locale` に対応するプリセット集合から選ぶ。

### Backend: `presets.py` の変更

```python
def cpu_pencils_for(locale: Locale) -> list[Pencil]: ...
def default_pencil_for(locale: Locale) -> Pencil: ...
```

- 内部データ構造は `_PENCILS_JA` / `_PENCILS_EN`（それぞれ3体）に分け、技種別・威力は両言語で完全に一致させる（要件7.4）。文字数制限（技名20字・鉛筆名30字・キャラクター名20字・キャラクター説明120字・技説明60字）は英語データ作成時にも守る（要件7.5）。英語は1文字1字として数える（`len()`）。

### Backend: `ai.py` の変更

```python
SYSTEM_PROMPT_BY_LOCALE: dict[Locale, str]   # 既存
REVISE_PROMPT_BY_LOCALE: dict[Locale, str]   # 既存

def generate_pencil(theme: str, invoke=None, locale: str = "ja") -> Pencil: ...
def revise_pencil(pencil, instruction, invoke=None, theme=None, locale: str = "ja") -> Pencil: ...
def _ask_with_retry(system, prompt, invoke, fallback: Pencil, locale: Locale = "ja") -> Pencil: ...
```

- 既存のシグネチャ（`invoke` が `locale` より前）を変更しない。`_ask_with_retry` に `locale` を追加し、呼び出し側（`generate_pencil` / `revise_pencil`）が正規化済みのLocaleを渡す。
- `en` のシステムプロンプトと改造プロンプトには、鉛筆名、キャラクター名・説明、技名、効果の説明を含むすべての文字列値を英語で書く指示を含める（要件8.3）。現状の `*_EN` プロンプトは「Write all text values ... in English」を持つため、鉛筆名（`name`）が対象に含まれることが明確になるよう文言を調整する。`type` の英語キーワードは変えない。
- `_ask_with_retry` の1回の試行は次の順に進む。`invoke` 呼び出し → `_extract_json` → `normalize_pencil(raw, locale)` → `locale == "en"` のときのみ `validate_english_output(pencil)`。いずれかが例外を投げたら、その試行は失敗とし、次の試行（最大2回目）へ進む。2回とも失敗したら `fallback` を返す。呼び出し回数はJSON解析失敗と英語検証失敗を合わせて最大2回である（要件8.5、8.6）。
- フォールバックは、生成では `presets.default_pencil_for(locale)`（`en` では英語版Preset_Pencil）、改造では改造前の `pencil` をそのまま返す（要件8.7、8.8）。
- プレイヤーが入力したテーマ・改造指示の文字列は変更せずAIに渡す。入力が日本語であっても、English_Output_Validatorは入力ではなく応答のDisplay_Text_Fieldsだけを検証する（要件8.11）。
- 改造の `prompt` には現在の鉛筆のJSONを埋め込むため、改造前の鉛筆が日本語でも、`en` の応答側の検証には影響しない。ただし、`en` の改造でモデルが日本語の面を変更せずにそのまま返した場合は、検証に失敗して再試行の対象になる。再試行後も失敗すれば改造前の鉛筆を返す（要件8.8）。

### Backend: `pencil.py` の変更（English_Output_Validatorと代替値）

```python
_JAPANESE_SCRIPT = re.compile("[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff\uff66-\uff9f]")

def contains_japanese_script(text: str) -> bool: ...
def display_text_fields(pencil: Pencil) -> list[str]:
    """name, character.name, character.description, faces[].name, faces[].text を返す。"""
def validate_english_output(pencil: Pencil) -> None:
    """Display_Text_FieldsにJapanese_Scriptが含まれるとき ValueError を送出する。"""

def normalize_pencil(raw: dict, locale: Locale = "ja") -> Pencil: ...
```

- `contains_japanese_script` は、ひらがな（U+3040〜U+309F）、カタカナ（U+30A0〜U+30FF）、CJK統合漢字（U+4E00〜U+9FFF）、半角カタカナ（U+FF66〜U+FF9F）のいずれかを含むかを判定する。これはGlossaryのJapanese_Scriptの定義と一致させる。全角記号や句読点（U+3000〜U+303F）、全角英数字（U+FF00〜U+FF65）は対象外とする。
- `display_text_fields` は、鉛筆名（1件）、キャラクター名（1件）、キャラクター説明（1件）、各面の技名（6件）、各面の効果説明（6件）の15個の文字列を返す。5種類のフィールドすべてを漏れなく含める（要件8.4）。`type` と `power` は含めない（要件8.13）。
- `validate_english_output` は、どのフィールドで検出したかを例外メッセージに含め、ログから原因を追えるようにする。応答の本文全体はログに出さない。
- `normalize_pencil` は `locale` を受け取り、AIの応答で値が欠けたときの代替値を次のとおり切り替える（要件8.9、8.10）。`ja` の既存の代替値と、`ja` のときのスキーマ検証の結果は変えない。

  | 項目 | `ja`（従来どおり） | `en` |
  |---|---|---|
  | 技名（`faces[].name`） | `技{N}` | `Move {N}` |
  | キャラクター名（`character.name`、`name` も欠損時） | `名無し` | `Nameless` |
  | 鉛筆名（`name` 欠損時） | `{キャラクター名}ペンシル` | `{character.name}'s Pencil` |

  `en` の鉛筆名の代替値は、文字数制限（30文字）で切り詰められても英語のままである。`i18n.py` のCATALOG（`pencil.default.face_name` など）にテンプレートを置き、`normalize_pencil` が `t(locale, key, ...)` で取得する。
- 文字数制限、面1〜6の検査、`type` の補正、`power` の上限は、Localeによらず同一の処理を通す（要件8.12）。

## Data Models

### Message_Catalog（フロントエンド）

```js
{
  "ja": {
    "title.heading": "バトエン復活",
    "battle.turnBanner.player": "あなたのターン！",
    "battle.result.win": "勝ち！",
    "battle.faceLabel.attack": "攻撃",
    "confirm.pencilLength.remaining": "残り{count}回",
    // ...
  },
  "en": {
    "title.heading": "Re-BATEN",
    "battle.turnBanner.player": "Your turn!",
    "battle.result.win": "You win!",
    "battle.faceLabel.attack": "Attack",
    "confirm.pencilLength.remaining": "{count} left",
    // ...
  }
}
```

- キー集合は `ja` と `en` で完全一致（要件3.5）。
- `{count}` のようなプレースホルダー名の集合も両言語で一致させる（要件11.3）。語順はテンプレート文字列側で言語ごとに変えられる（要件4.5、例："{count}ダメージ" vs "{count} damage"）。

### Stored_Locale

- キー：`"re-baten:locale"`
- 値：`"ja"` または `"en"` の文字列。

### i18n.CATALOG（バックエンド）

```python
{
    "ja": {
        "log.action": "{side}の{face}面「{name}」：{detail}",
        "log.action.detail.attack": "{damage}ダメージ",
        "log.action.detail.heal": "HP{heal}回復",
        "log.action.detail.boost": "次の攻撃を強化",
        "log.action.detail.miss": "何も起こらない",
        "log.side.player": "あなた",
        "log.side.cpu": "CPU",
        "error.pencil_not_found": "バトエンが見つかりません",
        "error.battle_not_found": "対戦が見つかりません",
        "error.battle_finished": "対戦は既に終了しています",
        "pencil.default.face_name": "技{n}",
        "pencil.default.character_name": "名無し",
        "pencil.default.pencil_name": "{character}ペンシル",
        # ...
    },
    "en": {
        "log.action": "{side}'s face {face} \"{name}\": {detail}",
        "log.action.detail.attack": "{damage} damage",
        "log.action.detail.heal": "Healed {heal} HP",
        "log.action.detail.boost": "Boosts the next attack",
        "log.action.detail.miss": "Nothing happens",
        "log.side.player": "You",
        "log.side.cpu": "CPU",
        "error.pencil_not_found": "Battle pencil not found",
        "error.battle_not_found": "Battle not found",
        "error.battle_finished": "The battle has already ended",
        "pencil.default.face_name": "Move {n}",
        "pencil.default.character_name": "Nameless",
        "pencil.default.pencil_name": "{character}'s Pencil",
        # ...
    },
}
```

### Preset_Pencil（多言語化後）

実行時に使う型（`schemas.Pencil`）は変更しない。`presets.py` 内部でロケール別データを保持し、`cpu_pencils_for(locale)` で確定済みの `Pencil` を返す。各言語版で `faces[i].face` / `faces[i].type` / `faces[i].power` は一致させ、`faces[i].name` / `faces[i].text`、`name`、`character.name` / `character.description` のみ言語ごとに異なる文言を持つ。

### `/command` レスポンスの拡張（`use_item`）

```json
{
  "message": "...",
  "player_hp": 70,
  "cpu_hp": 85,
  "cpu_face_type": "boost",
  "turn": 4,
  "result": null,
  "log": ["...", "..."],
  "player_items": {"heal_potion": 1, "power_stone": 1, "pencil_swap": 1},
  "player": {...},
  "player_boost": 20,
  "cpu_boost": 0
}
```

- `cpu_face_type` は `attack` / `heal` / `boost` / `miss` のいずれか。`surrender` / `swap_pencil` 応答には含めない（CPUが行動しないため）。

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Language_Switcherの表示はTitle_Screenかつ非ローディングのときだけ

*For any* Screen（`screen-title`、`screen-theme`、確認・改造、対戦、結果の各ID）と *any* のLoading_Overlayの表示状態（真偽）に対し、`I18n.isSwitcherVisible({ activeScreen, loading })` は、`activeScreen` が `screen-title` で、かつ `loading` が偽のときに限り真を返す。

**Validates: Requirements 1.2, 1.3, 1.4**

### Property 2: 初期Locale決定ロジックの網羅性

*For all* `storedLocale`（`"ja"`、`"en"`、不正な文字列、`null`/未設定のいずれか）と *all* `navigatorLanguages` の組み合わせに対し、`resolveInitialLocale` は次の規則に従う：`storedLocale` が `"ja"` または `"en"` ならその値を返す。それ以外で `navigatorLanguages` の先頭が `"en"` で始まるなら `"en"` を返す。それ以外なら `"ja"` を返す。

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

### Property 3: Locale保存のラウンドトリップ

*For any* Locale値（`"ja"` または `"en"`）で `setLocale` を呼んだ後、Stored_Localeとして読み出される値は渡した値と一致する。

**Validates: Requirements 2.5**

### Property 4: html lang属性の反映

*For any* Localeへの切り替えに対し、切り替え後の `<html>` 要素の `lang` 属性は選択されたLocaleの値と一致する。

**Validates: Requirements 3.3**

### Property 5: titleの反映

*For any* Localeへの切り替えに対し、切り替え後の `<title>` の文言はMessage_Catalogの該当Localeの `title` キーの文言と一致する。

**Validates: Requirements 3.4**

### Property 6: 動的文言はLocaleのCatalogに従う

*For any* 動的文言を組み立てる関数（技種別ラベル、残り改造回数の文言、改造差分の文言、Skill_Popupの効果文、ターンバナー、ブーストラベル、結果文言・結果詳細）への入力（技種別・数値・結果種別など）と、描画時点のPlay_SessionのLocale（`ja` または `en`）に対し、出力文字列はそのLocaleのMessage_Catalogに対応するキーのテンプレートへ同じパラメータを差し込んだ結果と一致する。

**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.6**

### Property 7: テンプレートのプレースホルダー差し込み

*For any* テンプレート文字列と *any* パラメータの集合に対し、`I18n.format`（および `i18n.t`）が返す文字列は、テンプレート中の `{name}` をパラメータの対応する値に置き換えたものと一致する。

**Validates: Requirements 4.5**

### Property 8: バックエンドのメッセージテンプレート適用

*For any* Locale と *any* キー・パラメータの組み合わせに対し、`i18n.t(locale, key, **params)` はそのLocaleのCATALOG中のテンプレートへパラメータを差し込んだ文字列を返す。

**Validates: Requirements 5.2, 5.3**

### Property 9: Locale正規化

*For any* 文字列値に対し、`normalize_locale` は値が `"ja"` または `"en"` のときその値をそのまま返し、それ以外の値（空文字列、他の言語コード、`None` など）のときは `"ja"` を返す。

**Validates: Requirements 5.4**

### Property 10: use_item応答のCPU技種別フィールドの正確性

*For any* 対戦状態とCPUの手持ちの面の組み合わせに対し、`use_item` コマンド実行後の応答に含まれる `cpu_face_type` は、実際にCPUが出した面の `type` と一致する。

**Validates: Requirements 6.1**

### Property 11: 演出判定はログ文字列に依存しない

*For any* `use_item` 応答と、その応答の `log` フィールドを任意の無関係な文字列に置き換えたバリエーションに対し、`planCommand` が導出するCPU手番の `fx.type`（および `boost` ラベルの有無）は変化しない。`cpu_face_type` が `"boost"` のとき、Localeが `ja` でも `en` でも同じブースト演出（`fx.type === "boost"`）が選ばれる。

**Validates: Requirements 6.2, 6.3**

### Property 12: Preset_PencilのLocale別選択

*For any* Locale（`ja`/`en`）に対し、対戦開始（`start_battle`）が選ぶCPU鉛筆、および鉛筆交換（`swap_pencil`）が選ぶ交換先鉛筆は、そのLocaleに対応するプリセットデータ集合（`cpu_pencils_for(locale)`）に含まれる鉛筆であり、他方のLocaleのデータと混在しない。

**Validates: Requirements 7.2, 7.3**

### Property 13: Preset_Pencilのゲームバランス一致

*For all* プリセット鉛筆の `ja` 版と `en` 版の対応するペアと、*all* 面番号（1〜6）に対し、`type` と `power` は両Locale間で一致する。

**Validates: Requirements 7.4**

### Property 14: AI生成時のLocale別プロンプト選択

*For any* Locale（`ja`/`en`）に対し、`generate_pencil` / `revise_pencil` が内部で呼ぶ `invoke` に渡されるシステムプロンプトは、そのLocaleに対応する `SYSTEM_PROMPT_BY_LOCALE[locale]` / `REVISE_PROMPT_BY_LOCALE[locale]` と一致する。

**Validates: Requirements 8.1, 8.2, 8.3**

### Property 15: 生成失敗時のLocale別フォールバック

*For any* Locale（`ja`/`en`）と、2回の `invoke` 呼び出しがいずれも例外を投げる、解析不能な文字列を返す、または（`en` のみ）Display_Text_FieldsにJapanese_Scriptを含む応答を返すケースに対し、`generate_pencil` が返す鉛筆はそのLocaleの `default_pencil_for(locale)` と一致し、`revise_pencil` が返す鉛筆は改造前の鉛筆と一致する。

**Validates: Requirements 8.7, 8.8**

### Property 16: ユーザー入力文字列の非改変

*For any* テーマ文字列・改造指示文字列（任意の言語・任意の文字種を含む）に対し、`invoke` に渡されるプロンプト文字列は入力文字列をそのまま（変更せず）含む。

**Validates: Requirements 8.11**

### Property 17: Message_Catalogのプレースホルダー名の一致

*For all* Message_Catalogの識別キーに対し、`ja` のテンプレートから抽出したプレースホルダー名の集合と `en` のテンプレートから抽出したプレースホルダー名の集合は一致する。

**Validates: Requirements 11.3**

### Property 18: キー欠損時のjaフォールバック

*For any* Locale（`ja`/`en`）と *any* Message_Catalogに存在しないキーに対し、`I18n.t` はCatalogの `ja` 側に該当キーが存在すればその文言を返し、コンソールに警告を1回記録する。

**Validates: Requirements 10.3**

### Property 19: Battle_Engineの決定性

*For any* 乱数シードと *any* 操作列（roll／アイテム使用／鉛筆交換／降参の組み合わせ）に対し、`locale="ja"` で実行した場合と `locale="en"` で実行した場合で、各ターン後のプレイヤーHP・CPU HP・ターン番号・勝敗結果の数値系列は完全に一致する。

**Validates: Requirements 5.6, 11.4**

### Property 20: Japanese_Script検出の網羅性

*For any* 英数字と記号だけの文字列 `s`、*any* 挿入位置、および *any* Japanese_Script の文字 `c`（ひらがな・カタカナ・CJK統合漢字・半角カタカナ）に対し、`contains_japanese_script(s)` は偽であり、`s` に `c` を1文字挿入した文字列に対しては真である。

**Validates: Requirements 8.4, 8.5**

### Property 21: 英語出力の検証は5種類すべてのフィールドを対象にする

*For any* Japanese_Scriptを含まない `Pencil` と、*any* 5種類のDisplay_Text_Fields（`name`、`character.name`、`character.description`、`faces[].name`、`faces[].text`）から選んだ1つのフィールド（`faces` は面番号も任意）に対し、そのフィールドにJapanese_Scriptを1文字挿入すると `validate_english_output` は `ValueError` を送出する。挿入前の `Pencil` に対しては例外を送出しない。

**Validates: Requirements 8.4, 8.5**

### Property 22: `type` と `power` は英語検証の対象外

*For any* Display_Text_FieldsにJapanese_Scriptを含まない `Pencil` と *any* の `type` / `power` の値に対し、`validate_english_output` は例外を送出しない。

**Validates: Requirements 8.13**

### Property 23: 英語検証失敗は再試行され、呼び出しは最大2回

*For any* Localeが `en` の `generate_pencil` / `revise_pencil` と、*any* の応答列（各応答は「英語として有効なJSON」「Japanese_Scriptを含むJSON」「解析不能な文字列」のいずれか）に対し、`invoke` の呼び出し回数は2回以下である。1回目の応答が有効でなければ呼び出しは2回行われ、1回目が有効ならば1回で終わる。2回目の応答が有効ならば、その応答から正規化した鉛筆が返る。

**Validates: Requirements 8.5, 8.6**

### Property 24: `en` の代替値は英語である

*For any* 面・名前・キャラクターの一部または全部が欠けた（`None`、空文字列、キーなし）AI応答のdictで、有効な6面を含むものに対し、`normalize_pencil(raw, "en")` が返す鉛筆のDisplay_Text_FieldsはJapanese_Scriptを含まない。ただし、欠けていないフィールドの値が英語であることを前提とする。

**Validates: Requirements 8.9**

### Property 25: `ja` の挙動は変わらない

*For any* AI応答のdictと、*any* Display_Text_FieldsにJapanese_Scriptを含む応答に対し、`normalize_pencil(raw, "ja")` は、Locale引数を導入する前の `normalize_pencil(raw)` と同一の `Pencil` を返す。また `locale="ja"` の `_ask_with_retry` は、日本語を含む応答を英語検証で拒否せず、1回目の応答がJSONとして有効であれば呼び出し1回で結果を返す。

**Validates: Requirements 8.10, 11.1**

### Property 26: スキーマ検証はLocaleによらず同一

*For any* 英語として有効なAI応答のdict（Japanese_Scriptを含まない）に対し、`normalize_pencil(raw, "ja")` と `normalize_pencil(raw, "en")` は、`type`、`power`、`hp`、面の並び、および切り詰め後の文字数制限（技名20・鉛筆名30・キャラクター名20・キャラクター説明120・技説明60）について同じ結果を返す。面1〜6が欠けた応答は、どちらのLocaleでも `ValueError` になる。

**Validates: Requirements 8.12**

### Property 27: Title_Screen表示でPlay_Sessionの状態が破棄される

*For any* Play_Sessionの状態（生成済みの鉛筆、改造回数、改造前後の差分、イラスト、対戦状態、結果の任意の値）と *any* Locale に対し、`Session.resetPlayState(state)` が返す状態は `Session.initialPlayState()` の値と一致し、Locale（および保存済みのStored_Locale）は変更されない。

**Validates: Requirements 9.1, 9.2, 1.8**

### Property 28: Play_Sessionの間、すべてのAPIリクエストに同じLocaleが含まれる

*For any* Locale（`ja`/`en`）と *any* のBattle_API呼び出し列（生成、改造、対戦開始、roll、command、状態取得の任意の並び）に対し、Title_Screenを表示せずに実行した場合、生成されるすべてのリクエストURLの `locale` クエリパラメータは、Play_Session開始時に選択されたLocaleと一致する。

**Validates: Requirements 5.1, 9.3, 9.4**

## Error Handling

- **localStorage不可**：`Localizer` の `init()` / `setLocale()` 内の `localStorage.getItem` / `setItem` は `try/catch` で囲む。例外発生時はエラーをユーザーに表示せず、メモリ上の `Localizer.current` のみで動作を継続する（要件2.6）。
- **Message_Catalogのキー欠損**：`I18n.t(locale, key)` でキーが存在しない場合、`ja` 側のキーにフォールバックする。`ja` 側にも存在しない場合は、キー名をそのまま文字列として返し、`console.warn` で警告する（要件10.3）。
- **Battle_APIのエラー応答（detailなし）**：`app.js` の `api()` がネットワークエラーまたは `detail` を含まないエラー応答を受けたとき、現在のLocaleに対応する `I18n.t(locale, "error.network", { status })` のような汎用メッセージとHTTPステータスコードを含むトーストを表示する（要件5.5）。
- **不正な `locale` クエリパラメータ**：バックエンドの全エンドポイントは `i18n.normalize_locale(locale)` を通し、`"ja"` / `"en"` 以外（欠損・不正値含む）は `"ja"` として処理する（要件5.4）。これにより、クライアントの実装不備や旧バージョンのフロントエンドからのリクエストでもエラーにならず、既存の日本語動作にフォールバックする。
- **AI生成・改造の失敗**：`ai.py` の `_ask_with_retry` は、`invoke` の例外、JSON解析の失敗、`normalize_pencil` のスキーマ違反、および `en` のときの `validate_english_output` の失敗（Display_Text_FieldsにJapanese_Scriptを含む）を、すべて同じ「試行の失敗」として扱う。1回再試行（合計2回の呼び出し）しても成功しなかった場合、生成では要求されたLocaleに対応する `presets.default_pencil_for(locale)`（`en` では英語版）を、改造では改造前の鉛筆を、変更せずに返す（要件8.5〜8.8）。呼び出し元のAPIは失敗をエラー応答にせず、通常の応答として返す。
- **英語検証の失敗ログ**：検証失敗は `logger.warning` に、試行回数と検出したフィールド名だけを記録する。応答の本文やプレイヤーの入力は記録しない。
- **英語検証の限界**：English_Output_Validatorは、Japanese_Scriptを含まないことだけを確認する。中国語の簡体字など、CJK統合漢字の範囲に含まれる文字は拒否され、ローマ字表記の日本語や他の言語（フランス語など）は受理される。英語であることの完全な保証は、プロンプトの指示に依存する。この限界は要件8の検証方法の表のとおり、実機での目視確認で補う。
- **`en` の改造で元の鉛筆に日本語が残る場合**：改造前の鉛筆が日本語（`ja` で生成）で、`en` で改造を要求した場合、モデルが変更しない面を日本語のまま返すと検証に失敗する。プロンプトの「Write all text values in English」により、全体を英語で書き直すことを期待する。再試行後も失敗した場合は改造前の鉛筆を返す（要件8.8）。
- **Preset_Pencilデータの不整合防止**：`presets.py` の `_PENCILS_JA` / `_PENCILS_EN` は、起動時（モジュール読み込み時）に面数・技種別・威力の一致を検証するアサーションを持たせ、データ投入ミスを早期に検出する。本番コードパスでは例外を投げず、テストコードから直接データの整合性を検証する。
- **Title_Screen以外でのLocale切り替え**：Language_SwitcherはTitle_Screenの外とLoading_Overlay表示中には存在しない（`hidden`）ため、対戦中や演出中にLocaleが変わる経路はない。念のため `Localizer.setLocale` は、Language_Switcherのクリックハンドラからのみ呼ぶ。演出再生中のDOM要素を書き換える処理は不要で、Skill_Popupは従来の配置規則（机の中央、余白8px）のまま現在のLocaleの文言で生成される（要件10.2）。
- **状態の破棄漏れ**：Title_Screenへ戻る経路が複数あっても（「もどる」「タイトルへ」）、すべて `show("screen-title")` を通る。破棄処理を `show()` に一本化し、個別のボタンのハンドラには持たせない（要件9.1）。

## Testing Strategy

### Unit Tests（バックエンド・Python / pytest）

- `i18n.normalize_locale`：`"ja"`、`"en"`、`None`、空文字列、`"fr"` などの代表値での戻り値確認。
- `i18n.t`：キー・パラメータ指定時の文言生成の具体例（`ja`/`en` それぞれ1〜2例）。
- `presets.cpu_pencils_for` / `default_pencil_for`：`ja`/`en` それぞれで期待する鉛筆数・名前が返ることの具体例確認。
- `main.py` の各エンドポイント：`locale=en` 指定時に英語の `detail` / `message` が返ることの統合テスト（既存の `test_api.py` に追加）。
- `ai.py`：`SYSTEM_PROMPT_BY_LOCALE` / `REVISE_PROMPT_BY_LOCALE` の具体的な文言に日本語・英語の指示が含まれることの確認（モック `invoke` を使用）。`en` のプロンプトに、鉛筆名、キャラクター名・説明、技名、効果の説明のすべてを英語で書く指示が含まれることを確認する（要件8.3）。
- `ai.py` の再試行：スタブ `invoke` が1回目に日本語、2回目に英語を返すとき、英語の鉛筆が返り呼び出し回数が2であること。2回とも日本語のとき、生成は `default_pencil_for("en")` と一致し、改造は改造前の鉛筆と一致すること。1回目がJSON解析失敗、2回目が英語の場合も同様に確認する（要件8.5〜8.8）。
- `pencil.py` の English_Output_Validator：5種類のDisplay_Text_Fieldsのそれぞれに日本語（ひらがな・カタカナ・漢字・半角カタカナの代表例）を入れた応答が拒否されること、英数字と記号だけの応答が受理されること、`type` / `power` が検証対象外であることを具体例で確認する（要件8.4、8.13）。
- `pencil.py` の代替値：`en` で `name`、`character.name`、`faces[].name` が欠けた応答を `normalize_pencil` に渡し、`Move N` / `Nameless` / `Nameless's Pencil` となり、Japanese_Scriptを含まないこと。`ja` では `技N` / `名無し` / `名無しペンシル` のままであること（要件8.9、8.10）。
- `ja` の維持：日本語の応答が、`locale="ja"` で従来どおり受理され、呼び出し1回で返ること。既存の `test_ai.py`、`test_bug_condition.py`、`test_preservation.py` が変更なく通ること（要件8.10、11.1）。
- 実機の確認（自動テストに含めない）：Bedrockを実際に呼び出し、`en` の生成と改造の結果で、画面のキャラクター名、技名、効果の説明が英語であることを目視で確認する（要件8.3）。
- 既存の `ja` 動作の回帰確認（要件11.1、11.2）：`locale` を指定しない場合の既存エンドポイントの応答が、本機能導入前のテスト（`test_api.py`、`test_engine.py` など）でそのまま通ることを確認する。

### Unit Tests（フロントエンド・JavaScript / Vitest）

- `I18n.resolveInitialLocale`：代表的な `storedLocale` / `navigatorLanguages` の組み合わせでの具体例確認（プロパティテストと補完）。
- `Localizer.apply()` のDOM反映：`data-i18n` 属性を持つ要素が実際に書き換わることのjsdomベースの確認（要件1.3、3.1、3.2、3.6の例示的検証）。
- Language_Switcherの配置（jsdom）：`#lang-switcher` が `#screen-title` の内側にあること、`show()` で各Screenへ遷移したとき、およびLoading_Overlayの表示中に `hidden` になることの確認（要件1.2〜1.4）。
- 結果画面に `data-go="screen-title"` を持つ「タイトルへ」ボタンがあり、押すとTitle_Screenが表示されることの確認（要件1.7）。
- Title_Screen表示時の破棄（jsdom）：鉛筆の生成後に「もどる」または「タイトルへ」でTitle_Screenへ戻ると、鉛筆、改造回数、差分、イラスト、対戦・結果の表示が初期状態になっていることの確認（要件9.1）。
- 「もう一度」でテーマ入力画面へ進んだとき、Localeと `<html lang>` が変わらず、Language_Switcherが非表示のままであることの確認（要件9.5）。
- Title_Screenでの切り替え後にテーマ入力画面へ進むと、静的文言が選択したLocaleになっていることの確認（要件1.5、1.8）。
- 幅360pxのビューポート（Playwrightなどのブラウザ確認、自動化しない場合は目視）で、`en` のLanguage_Switcher、ボタン、HPエリア、コマンド領域、Skill_Popupがコンテナからはみ出さないこと、Skill_Popupが従来の配置規則（机の中央、余白8px）で表示されることの確認（要件10.1、10.2）。
- `localStorage` 例外時のフォールバック動作（要件2.6）。
- 既存の `pencil-mount-preservation.test.js` などの既存テストが、本機能導入後も変更なく通ることを確認する（回帰防止）。

### Property-Based Tests

- **言語**：JavaScript側は既存の `fast-check`（`frontend/package.json` に既存依存）を使用する。Python側は `hypothesis` を新規に追加する（`backend/requirements.txt` に追記。既存の `.hypothesis` ディレクトリの存在から、プロジェクトは既に `hypothesis` を利用している）。
- 各プロパティは最低100イテレーションで実行する。
- 各テストには設計文書のプロパティを参照するコメントを付ける。タグ形式：**Feature: game-ui-english-localization, Property {number}: {property_text}**
- 各正当性プロパティにつき、単一のプロパティベーステストを実装する。

| Property | テストファイル（想定） | 言語 |
|---|---|---|
| 1 | `frontend/tests/i18n-switcher-visibility.test.js` | JS/fast-check |
| 2 | `frontend/tests/i18n-initial-locale.test.js` | JS/fast-check |
| 3 | `frontend/tests/i18n-initial-locale.test.js` | JS/fast-check |
| 4, 5 | `frontend/tests/i18n-localizer-dom.test.js` | JS/fast-check |
| 6, 7 | `frontend/tests/i18n-dynamic-messages.test.js` | JS/fast-check |
| 8, 9 | `backend/tests/test_i18n.py` | Python/hypothesis |
| 10, 11 | `frontend/tests/battle-plan-cpu-face-type.test.js` | JS/fast-check |
| 12, 13 | `backend/tests/test_presets_locale.py` | Python/hypothesis |
| 14, 15, 16 | `backend/tests/test_ai_locale.py` | Python/hypothesis |
| 17 | `frontend/tests/i18n-catalog-validate.test.js` | JS/fast-check |
| 18 | `frontend/tests/i18n-catalog-validate.test.js` | JS/fast-check |
| 19 | `backend/tests/test_engine_locale_determinism.py` | Python/hypothesis |
| 20, 21, 22 | `backend/tests/test_english_output_validator.py` | Python/hypothesis |
| 23 | `backend/tests/test_ai_locale.py` | Python/hypothesis |
| 24, 25, 26 | `backend/tests/test_pencil_locale.py` | Python/hypothesis |
| 27 | `frontend/tests/session-reset.test.js` | JS/fast-check |
| 28 | `frontend/tests/i18n-api-locale.test.js`（`fetch` をスタブして `api()` のURLを検査） | JS/fast-check |

Property 20〜26 のジェネレーターは、次の方針で作る。英語として有効な文字列は、ASCII印字可能文字（U+0020〜U+007E）から生成する。Japanese_Scriptの文字は、4つの範囲（U+3040〜U+309F、U+30A0〜U+30FF、U+4E00〜U+9FFF、U+FF66〜U+FF9F）から生成する。Property 23 の応答列は、「英語として有効なJSON」「Japanese_Scriptを含むJSON」「解析不能な文字列」の3種類から2件を選び、スタブ `invoke` に順に返させる。実際のBedrockは呼び出さない。

Unit testsは、具体的な画面・エンドポイントの表示内容確認と、エラー条件・UIタイミングに依存する検証に集中する。Property testsは、Locale決定・メッセージ組み立て・Preset選択・AIプロンプト選択・対戦ロジックの決定性という、入力空間が広く普遍的性質を持つロジックに集中する。両者は補完関係にあり、重複するテストケースを過剰に増やさない。
