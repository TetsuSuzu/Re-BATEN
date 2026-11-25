# Implementation Plan: Game UI English Localization

## Overview

設計書はJavaScript（フロントエンド）とPython（バックエンド）で記述されているため、実装言語はそれぞれJavaScriptとPythonとする。バックエンドの `i18n.py`、エンジン、プリセット、AI生成、`cpu_face_type` 追加を先に実装し、続いてフロントエンドの `i18n.js`、Localizer、動的文言、演出判定を実装する。`ja` の既存動作は変えない。`en` のAI生成には、日本語文字の検出による英語出力の検証、最大2回の呼び出しの再試行、英語版のフォールバック、`normalize_pencil` のLocale対応を含める。

## Tasks

- [x] 1. バックエンドのi18nモジュールを追加する
  - [x] 1.1 `backend/app/i18n.py` を作成する
    - `Locale` 型、`normalize_locale`、`t`、`CATALOG`（ja/en）を実装する
    - 対戦ログ、側ラベル、`HTTPException` の `detail` に使うキーを `ja` は現行文言と同一で登録する
    - `en` は同じキーとプレースホルダー名で登録する
    - _Requirements: 5.2, 5.3, 5.4, 11.2_

  - [ ]* 1.2 Write property tests for i18n.py
    - **Property 8: バックエンドのメッセージテンプレート適用**
    - **Property 9: Locale正規化**
    - `backend/tests/test_i18n.py` にhypothesisで実装する（Property 8とProperty 9はそれぞれ別のテスト関数にする）
    - **Validates: Requirements 5.2, 5.3, 5.4**

- [x] 2. 対戦エンジンとAPIをLocale対応にする
  - [x] 2.1 `backend/app/engine.py` の文言生成を `i18n.t` 経由にする
    - `_describe` などのログ生成関数に `locale` 引数（既定 `ja`）を追加する
    - ダメージ量、回復量、HP、ターン番号、勝敗の計算には手を入れない
    - _Requirements: 5.2, 5.6, 11.2, 11.4_

  - [x] 2.2 `backend/app/main.py` に `locale` クエリパラメータを追加する
    - 全エンドポイントで `normalize_locale` を通し、ログ、`message`、`HTTPException` の `detail` をLocaleに合わせる
    - `locale` 未指定時は `ja` で、導入前と同一の応答にする
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 11.2_

  - [ ]* 2.3 Write property test for engine determinism
    - **Property 19: Battle_Engineの決定性**
    - `backend/tests/test_engine_locale_determinism.py` に実装する
    - **Validates: Requirements 5.6, 11.4**

  - [ ]* 2.4 Write API unit tests for locale handling
    - `backend/tests/test_api.py` に追加する
    - `locale=en` で英語の `detail` と `message` が返ること、`locale` 未指定と不正値で日本語が返ることを確認する
    - _Requirements: 5.2, 5.3, 5.4, 11.2_

- [x] 3. 組み込み鉛筆を多言語化する
  - [x] 3.1 `backend/app/presets.py` に英語版データと選択関数を追加する
    - `_PENCILS_JA`（現行データ）と `_PENCILS_EN`（3体）に分ける
    - `cpu_pencils_for(locale)` と `default_pencil_for(locale)` を実装する
    - 面の `type` と `power` は両言語で一致させ、英語の文字数は `schemas.py` の制限内に収める
    - 起動時に面数、技種別、威力の一致を検証するアサーションを置く
    - _Requirements: 7.1, 7.4, 7.5_

  - [x] 3.2 `main.py` の対戦開始と鉛筆交換でLocale別プリセットを使う
    - `/api/battles` はCPU鉛筆を `cpu_pencils_for(locale)` から選ぶ
    - `swap_pencil` は同じLocaleのプリセットから選び、`message` と `player` を同じLocaleで返す
    - _Requirements: 7.2, 7.3_

  - [ ]* 3.3 Write property test for locale-specific preset selection
    - **Property 12: Preset_PencilのLocale別選択**
    - `backend/tests/test_presets_locale.py` に実装する
    - **Validates: Requirements 7.2, 7.3**

  - [ ]* 3.4 Write property test for preset game balance parity
    - **Property 13: Preset_Pencilのゲームバランス一致**
    - `backend/tests/test_presets_locale.py` に追加する
    - **Validates: Requirements 7.4**

- [x] 4. AI生成をLocale対応にする
  - [x] 4.1 `backend/app/ai.py` をLocale対応にする
    - `SYSTEM_PROMPT_BY_LOCALE` と `REVISE_PROMPT_BY_LOCALE` を用意する（`ja` は現行プロンプトと同一）
    - `generate_pencil` と `revise_pencil` に `locale` 引数（既定 `ja`）を追加する
    - 生成失敗時は `presets.default_pencil_for(locale)` を返す
    - テーマと改造指示は変更せずAIに渡し、出力言語の指示のみ追加する
    - `normalize_pencil` の検証はLocaleによらず同一にする
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

  - [x] 4.2 `main.py` の生成・改造エンドポイントから `locale` を `ai.py` に渡す
    - _Requirements: 8.1, 8.2, 9.3_

  - [ ]* 4.3 Write property test for locale-specific AI prompt selection
    - **Property 14: AI生成時のLocale別プロンプト選択**
    - `backend/tests/test_ai_locale.py` に実装する
    - **Validates: Requirements 8.1, 8.2, 8.3**

  - [ ]* 4.4 Write property test for locale-specific fallback
    - **Property 15: 生成失敗時のLocale別フォールバック**
    - `backend/tests/test_ai_locale.py` に追加する
    - `en` では、2回とも日本語を含む応答を返すケースも含める
    - **Validates: Requirements 8.7, 8.8**

  - [ ]* 4.5 Write property test for user input preservation
    - **Property 16: ユーザー入力文字列の非改変**
    - `backend/tests/test_ai_locale.py` に追加する
    - **Validates: Requirements 8.11**

  - [x] 4.6 英語出力の検証と `normalize_pencil` のLocale対応を実装する
    - `backend/app/pencil.py` に `contains_japanese_script`（U+3040〜U+309F、U+30A0〜U+30FF、U+4E00〜U+9FFF、U+FF66〜U+FF9F）、`display_text_fields`（鉛筆名、キャラクター名、キャラクター説明、各面の技名と効果説明の15個）、`validate_english_output` を追加する
    - `validate_english_output` は検出したフィールド名を例外メッセージに含め、応答の本文は含めない。`type` と `power` は対象にしない
    - `normalize_pencil(raw, locale="ja")` に `locale` を追加し、欠けた値の代替値を `en` では `Move {N}`、`Nameless`、`{character}'s Pencil` にする。`ja` は従来の `技N`、`名無し`、`{キャラクター名}ペンシル` のままにする
    - `backend/app/i18n.py` の CATALOG に `pencil.default.face_name`、`pencil.default.character_name`、`pencil.default.pencil_name` を ja/en で追加し、`normalize_pencil` は `t` で取得する
    - 文字数制限、面1〜6の検査、`type` の補正、`power` の上限はLocaleによらず同一にする
    - _Requirements: 8.4, 8.9, 8.10, 8.12, 8.13_

  - [x] 4.7 `ai.py` に英語出力の検証、再試行、フォールバックを実装する
    - `_ask_with_retry` に `locale` と `fallback` を追加し、1回の試行を「`invoke` → JSON抽出 → `normalize_pencil(raw, locale)` → `locale == "en"` のときのみ `validate_english_output`」の順にする。いずれかの失敗を試行の失敗とし、呼び出しは最大2回にする
    - 2回とも失敗したとき、生成は `presets.default_pencil_for(locale)`、改造は改造前の鉛筆を返す
    - `generate_pencil` と `revise_pencil` は正規化済みのLocaleを `_ask_with_retry` に渡す。既存のシグネチャ（`invoke` が `locale` より前）は変えない
    - `SYSTEM_PROMPT_EN` と `REVISE_PROMPT_EN` を、鉛筆名、キャラクター名・説明、技名、効果の説明のすべてを英語で書く指示が明確になるよう調整する。`type` の英語キーワードは変えない
    - `ja` では英語検証を適用せず、従来どおり日本語のプロンプトで1回目が有効なら呼び出し1回で返す
    - 検証失敗のログは試行回数とフィールド名のみとし、応答本文と入力は記録しない
    - _Requirements: 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.10, 8.11, 8.12_

  - [ ]* 4.8 Write property test for Japanese script detection
    - **Property 20: Japanese_Script検出の網羅性**
    - `backend/tests/test_english_output_validator.py` にhypothesisで実装する。英語の文字列はASCII印字可能文字から生成し、日本語の文字は4つの範囲から生成する
    - **Validates: Requirements 8.4, 8.5**

  - [ ]* 4.9 Write property test for validation across all display text fields
    - **Property 21: 英語出力の検証は5種類すべてのフィールドを対象にする**
    - `backend/tests/test_english_output_validator.py` に追加する
    - **Validates: Requirements 8.4, 8.5**

  - [ ]* 4.10 Write property test for type and power exclusion
    - **Property 22: `type` と `power` は英語検証の対象外**
    - `backend/tests/test_english_output_validator.py` に追加する
    - **Validates: Requirements 8.13**

  - [ ]* 4.11 Write property test for retry limit on English validation failure
    - **Property 23: 英語検証失敗は再試行され、呼び出しは最大2回**
    - `backend/tests/test_ai_locale.py` に追加する。スタブ `invoke` は「英語として有効なJSON」「日本語を含むJSON」「解析不能な文字列」から選んだ2件を順に返す
    - **Validates: Requirements 8.5, 8.6**

  - [ ]* 4.12 Write property test for English default values
    - **Property 24: `en` の代替値は英語である**
    - `backend/tests/test_pencil_locale.py` にhypothesisで実装する
    - **Validates: Requirements 8.9**

  - [ ]* 4.13 Write property test for unchanged Japanese behavior
    - **Property 25: `ja` の挙動は変わらない**
    - `backend/tests/test_pencil_locale.py` に追加する。`locale="ja"` の `_ask_with_retry` が日本語の応答を拒否せず呼び出し1回で返すことも確認する
    - **Validates: Requirements 8.10, 11.1**

  - [ ]* 4.14 Write property test for locale-independent schema validation
    - **Property 26: スキーマ検証はLocaleによらず同一**
    - `backend/tests/test_pencil_locale.py` に追加する
    - **Validates: Requirements 8.12**

  - [ ]* 4.15 Write unit tests for English output handling
    - `backend/tests/test_english_output.py` に実装する
    - `en` のプロンプトに、鉛筆名、キャラクター名・説明、技名、効果の説明を英語で書く指示が含まれることを、スタブ `invoke` の引数で確認する
    - 5種類のフィールドのそれぞれに、ひらがな、カタカナ、漢字、半角カタカナを入れた応答が拒否されることと、英数字と記号だけの応答が受理されることを確認する
    - 1回目が日本語で2回目が英語のとき、英語の鉛筆が返り呼び出しが2回であること、2回とも日本語のとき生成は `default_pencil_for("en")`、改造は改造前の鉛筆と一致することを確認する
    - `en` で `name` や `faces[].name` が欠けた応答の代替値が `Move N` / `Nameless` / `Nameless's Pencil` になることと、`ja` では従来の値になることを確認する
    - _Requirements: 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.9, 8.10, 8.13_

- [x] 5. `use_item` 応答にCPU技種別を追加する
  - [x] 5.1 `main.py` の `/command` の `use_item` 応答に `cpu_face_type` を追加する
    - 値は `attack` / `heal` / `boost` / `miss` とし、CPUが出した面の `type` から設定する
    - `surrender` と `swap_pencil` の応答には含めない
    - _Requirements: 6.1_

  - [ ]* 5.2 Write property test for cpu_face_type accuracy
    - **Property 10: use_item応答のCPU技種別フィールドの正確性**
    - `backend/tests/test_command_cpu_face_type.py` に実装する
    - **Validates: Requirements 6.1**

- [x] 6. Checkpoint - バックエンドの確認
  - Ensure all tests pass, ask the user if questions arise.

- [x] 7. フロントエンドの `i18n.js` を作成する
  - [x] 7.1 `frontend/i18n.js` の純粋関数を実装する
    - `battle-plan.js` と同じIIFEパターンで `window.I18n` と `module.exports` を公開する
    - `LOCALES`、`normalizeLocale`、`resolveInitialLocale`、`validateCatalog`、`t`、`format` を実装する
    - `t` はキー欠損時に `ja` へフォールバックし、`console.warn` でキー名を記録する
    - プレースホルダーは `{name}` 形式で名前解決する
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.5, 4.5, 10.5, 11.3, 11.5_

  - [x] 7.2 Message_Catalog（ja/en）を定義する
    - 静的文言（5画面、ローディング、トースト、`<title>`、プレースホルダー、`aria-label`）を登録する
    - 動的文言（技種別、残り改造回数、イラスト状況、改造差分、スキルポップアップ、ターンバナー、ブースト、結果、通信エラー）を登録する
    - `ja` は現行文言と同一にし、`en` は同じキー集合とプレースホルダー名にする
    - _Requirements: 3.1, 3.2, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5, 5.5, 11.1, 11.3_

  - [ ]* 7.3 Write property test for initial locale resolution
    - **Property 2: 初期Locale決定ロジックの網羅性**
    - `frontend/tests/i18n-initial-locale.test.js` にfast-checkで実装する
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4**

  - [ ]* 7.4 Write property test for placeholder substitution
    - **Property 7: テンプレートのプレースホルダー差し込み**
    - `frontend/tests/i18n-dynamic-messages.test.js` に実装する
    - **Validates: Requirements 4.5**

  - [ ]* 7.5 Write property test for catalog placeholder parity
    - **Property 17: Message_Catalogのプレースホルダー名の一致**
    - `frontend/tests/i18n-catalog-validate.test.js` に実装する
    - **Validates: Requirements 11.3**

  - [ ]* 7.6 Write property test for missing-key fallback
    - **Property 18: キー欠損時のjaフォールバック**
    - `frontend/tests/i18n-catalog-validate.test.js` に追加する
    - **Validates: Requirements 10.5**

- [x] 8. Language_SwitcherとLocalizerを実装する
  - [x] 8.1 `frontend/index.html` を更新する
    - 固定文言に `data-i18n` と `data-i18n-attr` を付ける
    - `i18n.js` を読み込む
    - `<main class="app">` の外側に全Screenで操作できるLanguage_Switcherを追加する
    - _Requirements: 1.2, 1.5, 3.1, 3.2, 3.6_

  - [x] 8.2 `frontend/app.js` にLocalizerを実装する
    - `init`、`setLocale`、`apply` を実装する
    - `localStorage` は `try/catch` で囲み、失敗時はメモリ上のLocaleで続行する
    - `apply` で `data-i18n` 要素、属性、`<html lang>`、`<title>` を更新する
    - 選択中Localeを `aria-pressed` と `.active` で示す
    - 生成済み鉛筆と対戦状態のオブジェクトは変更しない
    - _Requirements: 1.1, 1.3, 1.4, 1.5, 2.5, 2.6, 3.3, 3.4, 3.6, 9.1, 9.2_

  - [ ]* 8.3 Write property test for locale persistence round trip
    - **Property 3: Locale保存のラウンドトリップ**
    - `frontend/tests/i18n-initial-locale.test.js` に追加する
    - **Validates: Requirements 2.5**

  - [ ]* 8.4 Write property test for html lang reflection
    - **Property 4: html lang属性の反映**
    - `frontend/tests/i18n-localizer-dom.test.js` にjsdomで実装する
    - **Validates: Requirements 3.3**

  - [ ]* 8.5 Write property test for title reflection
    - **Property 5: titleの反映**
    - `frontend/tests/i18n-localizer-dom.test.js` に追加する
    - **Validates: Requirements 3.4**

- [x] 9. 動的文言とAPI呼び出しをLocale対応にする
  - [x] 9.1 `app.js` の埋め込み日本語文言を `I18n.t` に置き換える
    - 技種別ラベル、残り改造回数、イラスト状況、改造差分、トースト、エラー文、ターンバナー、ブーストラベル、結果文言と詳細が対象
    - 文言は描画時に `I18n.t` で取得し、生成済みDOMの `textContent` は書き換えない
    - _Requirements: 4.1, 4.2, 4.4, 4.5, 10.2, 11.1_

  - [x] 9.2 `app.js` の `api()` に現在のLocaleを `locale` クエリとして付ける
    - `detail` を含まないエラー応答では、選択中Localeの通信失敗文言とステータスコードをトースト表示する
    - テーマ生成と改造は、その時点のLocaleで要求する
    - _Requirements: 5.1, 5.5, 9.3_

  - [x] 9.3 `Localizer.refreshDynamic()` を実装する
    - 技種別バッジ、残り改造回数、ターンバナー、結果文言、結果詳細を再描画する
    - 進行中のSkill_Popupとフロート要素には触れない
    - 演出の進行、HP、アニメーション時間には影響させない
    - 注: 仕様変更により `refreshDynamic` は不要になった。削除はタスク15.5で行う
    - _Requirements: 4.6, 10.1, 10.2_

  - [ ]* 9.4 Write property test for dynamic message catalog conformance
    - **Property 6: 動的文言はLocaleのCatalogに従う**
    - `frontend/tests/i18n-dynamic-messages.test.js` に追加する。入力は技種別・数値・結果種別と、描画時点のPlay_SessionのLocaleとする（切り替え後の再描画は対象外）
    - **Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.6**

  - [ ]* 9.5 Write property test for locale in all API requests
    - **Property 28: Play_Sessionの間、すべてのAPIリクエストに同じLocaleが含まれる**
    - `frontend/tests/i18n-api-locale.test.js` に実装する。`fetch` をスタブして `api()` のURLの `locale` クエリを検査する
    - 旧Property 1（Locale切り替えはゲーム状態を変更しない）は、Localeの切り替えがタイトル画面に限定されたため廃止した。後継はProperty 27（タスク15.7）
    - **Validates: Requirements 5.1, 9.3, 9.4**

- [x] 10. `battle-plan.js` を言語非依存にする
  - [x] 10.1 `frontend/battle-plan.js` を更新する
    - `planCommand` のCPU行動判定を、ログの部分一致から `cpu_face_type` に変える
    - `ACTOR_LABEL`、`UNKNOWN_TEXT`、`BOOST_LABEL`、`effectText` の文言を `I18n` 経由でLocale依存にする
    - 関数名と戻り値の構造は維持し、既存テストとの互換性を保つ
    - _Requirements: 4.3, 4.4, 6.2, 6.3_

  - [ ]* 10.2 Write property test for log-independent action planning
    - **Property 11: 演出判定はログ文字列に依存しない**
    - `frontend/tests/battle-plan-cpu-face-type.test.js` にfast-checkで実装する
    - **Validates: Requirements 6.2, 6.3**

- [x] 11. 英語表示のレイアウトを調整する
  - [x] 11.1 `frontend/style.css` を更新する
    - Language_Switcherのスタイルを追加する
    - 幅360px以上で、ボタン、HPエリア、コマンド領域、Skill_Popupの英語文言がコンテナからはみ出さないようにする
    - Skill_Popupの配置規則（机の中央、余白8px）は変えない
    - _Requirements: 1.2, 1.5, 10.3, 10.4_

- [x] 12. Checkpoint - フロントエンドの確認
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 13. 既存動作の回帰確認
  - [ ]* 13.1 Write regression and unit tests
    - `locale` 未指定時のバックエンド応答が導入前と同一であることを既存テストで確認する
    - `localStorage` 例外時の動作、演出中のLocale切り替えでDOMが維持されることを確認する
    - 既存の `pencil-mount-preservation.test.js` などが変更なしで通ることを確認する
    - `locale="ja"` の生成と改造が、既存の `test_ai.py`、`test_bug_condition.py`、`test_preservation.py` の結果を変えないことを確認する
    - _Requirements: 2.6, 8.10, 10.2, 11.1, 11.2_

- [x] 14. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 15. Language_Switcherをタイトル画面のみに限定する（仕様変更への対応）
  - 実装済みの全画面切替（タスク8.1、8.2、9.3、11.1）を、要件1.2〜1.4、1.7、1.8、9.1、9.5に合わせて修正する
  - [x] 15.1 `frontend/i18n.js` に `isSwitcherVisible` を追加する
    - `I18n.isSwitcherVisible({ activeScreen, loading })` を実装し、`activeScreen === "screen-title"` かつ `loading === false` のときだけ真を返す
    - DOMに依存させず、`module.exports` と `window.I18n` で公開する
    - _Requirements: 1.2, 1.3, 1.4, 11.5_

  - [x] 15.2 `frontend/session.js` を新規作成する
    - `Session.initialPlayState()` と `Session.resetPlayState(state)` を、DOM非依存のIIFEで実装し、`window.Session` と `module.exports` で公開する
    - 対象は、生成済みの鉛筆、改造回数、改造前後の差分、イラスト、対戦状態、結果とする。`resetPlayState` はLocaleとStored_Localeを変更しない
    - `app.js` の実際の状態変数名を確認し、対象に漏れがないようにする
    - _Requirements: 9.1, 9.2, 1.8_

  - [x] 15.3 `frontend/styles.css` のLanguage_Switcherをタイトル画面内の配置に変更する
    - `.lang-switcher` の全画面前提の固定配置（1097行付近）を、`#screen-title` 内に収まる配置へ書き換える
    - 幅360px以上で `#screen-title` の幅からはみ出さないようにする。`hidden` 属性のとき確実に非表示になるようにする
    - _Requirements: 1.2, 1.6, 10.1_

  - [x] 15.4 `frontend/index.html` と Message_Catalog を更新する
    - `#lang-switcher` を `<body>` 直下から `#screen-title` の内側へ移し、「全画面で操作可能」のコメントを更新する
    - 結果画面に `data-go="screen-title"` を持つ「タイトルへ」ボタンを追加し、`data-i18n` のキーを `frontend/i18n.js` の `ja` / `en` に同じプレースホルダー名で登録する（`ja` は「タイトルへ」）
    - `session.js` を `app.js` より前に読み込む
    - 「もう一度」（`#again-btn`）は `screen-theme` への遷移のまま変えない
    - _Requirements: 1.2, 1.7, 3.5, 9.5, 11.3_

  - [x] 15.5 `frontend/app.js` の画面制御と状態の破棄を更新する
    - `show(id)` とLoading_Overlayの表示・非表示のたびに `I18n.isSwitcherVisible` を評価し、`#lang-switcher` の `hidden` を更新する
    - `show("screen-title")` のとき `Session.resetPlayState` の結果で状態を置き換え、確認・対戦・結果画面のDOMも空に戻す。破棄処理は `show()` に一本化し、ボタン個別のハンドラには持たせない
    - `Localizer.refreshDynamic()` と、`setLocale` / `apply` からの呼び出し、`BattlePlan.setLocale` の切り替え中再描画に関わる処理を削除する。`apply()` はタイトル画面の文言、`html lang`、`title` の更新に使う
    - `api()` は常に `Localizer.current` を `locale` クエリに付ける（既存）。Play_Sessionの間Localeは固定される
    - _Requirements: 1.2, 1.3, 1.4, 1.8, 4.6, 9.1, 9.2, 9.4, 9.5_

  - [ ]* 15.6 Write property test for Language_Switcher visibility
    - **Property 1: Language_Switcherの表示はTitle_Screenかつ非ローディングのときだけ**
    - `frontend/tests/i18n-switcher-visibility.test.js` にfast-checkで実装する
    - **Validates: Requirements 1.2, 1.3, 1.4**

  - [ ]* 15.7 Write property test for Play_Session state discard
    - **Property 27: Title_Screen表示でPlay_Sessionの状態が破棄される**
    - `frontend/tests/session-reset.test.js` にfast-checkで実装する
    - **Validates: Requirements 9.1, 9.2, 1.8**

  - [ ]* 15.8 Write jsdom unit tests for title-only switcher
    - `frontend/tests/i18n-title-only-switcher.test.js` に実装する
    - `#lang-switcher` が `#screen-title` の内側にあり、他のScreenとLoading_Overlay表示中に `hidden` になることを確認する
    - 結果画面の「タイトルへ」でTitle_Screenが表示され、鉛筆、改造回数、差分、イラスト、対戦・結果の表示が初期状態になることを確認する
    - 「もう一度」でLocaleと `<html lang>` が変わらず、Language_Switcherが非表示のままであることを確認する
    - Title_Screenで切り替えた後、テーマ入力画面の静的文言が選択したLocaleになることを確認する
    - _Requirements: 1.2, 1.3, 1.4, 1.5, 1.7, 1.8, 9.1, 9.5_

- [x] 16. Final checkpoint - タイトル限定の切替を含めて確認する
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- `*` 付きのサブタスクは任意で、MVPではスキップできる
- 各タスクは要件番号を参照し、追跡できるようにしている
- チェックポイントで段階的に検証する
- プロパティテストは設計書の正当性プロパティを検証する
- ユニットテストは具体例とエッジケースを検証する

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1", "3.1"] },
    { "id": 2, "tasks": ["2.2", "3.3"] },
    { "id": 3, "tasks": ["2.3", "3.2", "3.4", "4.1"] },
    { "id": 4, "tasks": ["2.4", "4.2", "4.3", "4.6"] },
    { "id": 5, "tasks": ["4.4", "4.7", "4.8", "4.12", "5.1"] },
    { "id": 6, "tasks": ["4.5", "4.9", "4.13", "4.15", "5.2"] },
    { "id": 7, "tasks": ["4.10", "4.11", "4.14"] },
    { "id": 8, "tasks": ["6"] },
    { "id": 9, "tasks": ["7.1"] },
    { "id": 10, "tasks": ["7.2"] },
    { "id": 11, "tasks": ["7.3", "7.4", "7.5", "8.1", "10.1"] },
    { "id": 12, "tasks": ["7.6", "8.2", "10.2", "11.1"] },
    { "id": 13, "tasks": ["8.3", "8.4", "9.1"] },
    { "id": 14, "tasks": ["8.5", "9.2"] },
    { "id": 15, "tasks": ["9.3", "9.4"] },
    { "id": 16, "tasks": ["9.5"] },
    { "id": 17, "tasks": ["12"] },
    { "id": 18, "tasks": ["13.1"] },
    { "id": 19, "tasks": ["14"] },
    { "id": 20, "tasks": ["15.1", "15.2", "15.3"] },
    { "id": 21, "tasks": ["15.4"] },
    { "id": 22, "tasks": ["15.5"] },
    { "id": 23, "tasks": ["15.6", "15.7", "15.8"] },
    { "id": 24, "tasks": ["16"] }
  ]
}
```
