# Requirements Document

## Introduction

UI と生成コンテンツの日本語・英語対応に関する要件。日英切り替え、動的文言、API の Locale、プリセットの英語版、AI 生成の英語化、ローカル実行の運用を扱う。

### 実装の構成

- フロントエンド: `frontend/i18n.js`（文言カタログ `CATALOG` と純粋関数）、`frontend/session.js`（Play_Session の初期化）、`frontend/app.js` の `Localizer`、`api()`、`discardPlaySession()`、`updateSwitcherVisibility()`。
- バックエンド: `backend/app/i18n.py`（`CATALOG`、`normalize_locale`、`t`）、`presets.py`（`cpu_pencils_for`、`default_pencil_for`）、`ai.py`（`SYSTEM_PROMPT_EN`、`REVISE_PROMPT_EN`、`_ask_with_retry`）、`pencil.py`（`validate_english_output`、`normalize_pencil` の `locale` 引数）、`engine.py`、`main.py`。

## Glossary

- **Locale**: 表示言語。`ja` または `en`
- **Language_Switcher**: Locale を選ぶ UI（`#lang-switcher`、`.lang-btn[data-lang]`）。タイトル画面だけで表示する
- **Title_Screen**: `#screen-title`
- **Play_Session**: Title_Screen の表示から結果画面までの 1 回のプレイ。Title_Screen が表示されるたびに新しい Play_Session になる
- **Loading_Overlay**: 生成、改造、対戦開始中に出す `#loading`
- **Message_Catalog**: Locale ごとの文言。フロントは `I18n.CATALOG`、バックエンドは `app.i18n.CATALOG`
- **Stored_Locale**: `localStorage` のキー `re-baten:locale` に保存した Locale
- **Generated_Content**: AI が生成する鉛筆名、キャラクター名・説明、技名・技説明
- **Display_Text_Fields**: Generated_Content の文字列全体。`name`、`character.name`、`character.description`、`faces[N].name`、`faces[N].text`
- **Japanese_Script**: ひらがな（U+3040〜309F）、カタカナ（U+30A0〜30FF）、CJK 統合漢字（U+4E00〜9FFF）、半角カタカナ（U+FF66〜FF9F）
- **English_Output_Validator**: `pencil.validate_english_output`。Display_Text_Fields に Japanese_Script があれば `ValueError`
- **Preset_Pencil**: `presets.py` の組み込みバトエン（CPU 用の 3 本と、生成失敗時の既定の 1 本）

## Requirements

### Requirement 1: タイトル画面での言語選択

**User Story:** プレイヤーとして、タイトル画面で日本語と英語を選びたい。

#### Acceptance Criteria

1. THE Game_UI SHALL `ja` と `en` をサポートする
2. WHILE Title_Screen が表示され、Loading_Overlay が表示されていない, THE Game_UI SHALL Language_Switcher を表示し、操作できる状態にする（`I18n.isSwitcherVisible`）
3. WHILE 他の画面が表示されている、または Loading_Overlay が表示されている, THE Game_UI SHALL Language_Switcher を非表示（`hidden`）にする。画面の切り替えとローディングの開始・終了のたびに `updateSwitcherVisibility()` を呼ぶ
4. WHEN プレイヤーが Language_Switcher で Locale を選ぶ, THE Localizer SHALL ページを再読み込みせずに、静的な文言（`data-i18n`）、属性（`data-i18n-attr`）、`<html lang>`、`<title>`、ボタンの選択状態（`aria-pressed` と `active`）を更新し、`BattlePlan.setLocale` を呼ぶ
5. THE Game_UI SHALL 結果画面にタイトル画面へ戻る操作（`#to-title-btn`）を持つ
6. THE Game_UI SHALL 選んだ Locale を、以降の画面と Play_Session の間で使い続ける

### Requirement 2: 初期 Locale の決定と保持

**User Story:** プレイヤーとして、前回選んだ言語やブラウザの言語で始まってほしい。

#### Acceptance Criteria

1. WHEN 起動時に Stored_Locale が `ja` または `en` である, THE Localizer SHALL それを初期 Locale にする
2. WHEN Stored_Locale が無い、または `ja` と `en` のどちらでもなく、ブラウザの優先言語の先頭が `en` で始まる, THE Localizer SHALL 初期 Locale を `en` にする。それ以外は `ja` にする（`I18n.resolveInitialLocale`）
3. WHEN プレイヤーが Locale を選ぶ, THE Localizer SHALL Stored_Locale として保存する
4. IF `localStorage` の読み書きが失敗する, THEN THE Localizer SHALL エラーを表示せず、メモリ上の Locale で動作を続ける

### Requirement 3: フロントエンドの文言

**User Story:** 英語話者のプレイヤーとして、すべての画面の文言が英語で表示されてほしい。

#### Acceptance Criteria

1. WHILE Locale が `en` である, THE Game_UI SHALL 各画面の見出し、ボタン、ラベル、ヒント、プレースホルダー、`aria-label`、トースト、ローディングの文言を英語で表示する
2. THE Message_Catalog SHALL `ja` と `en` で同じキーの集合と、キーごとに同じプレースホルダー名の集合を持つ（`I18n.validateCatalog`）
3. WHILE Locale が `en` である, THE Game_UI SHALL 動的な文言を英語で表示する: 技種別ラベル、残り改造回数、イラスト生成の状況、改造差分（改、増減、説明を変更）、ターンバナー、強化ラベル、MISS、結果の文言と詳細、Skill_Result_Popup の文言（`BattlePlan` が `I18n.t` から取る）
4. WHEN Game_UI が動的な文言を描画する, THE Game_UI SHALL 描画時点の Locale を使う（`tr()`）
5. IF 現在の Locale に文言のキーが無い, THEN THE I18n SHALL `ja` の文言を返し、キー名を `console.warn` に記録する。`ja` にも無ければキー名を返す
6. WHILE Locale が `ja` である, THE Game_UI SHALL 英語化の導入前と同じ文言を表示する

### Requirement 4: API の Locale とメッセージ

**User Story:** 英語話者のプレイヤーとして、対戦ログやエラー通知も英語で見たい。

#### Acceptance Criteria

1. WHEN Game_UI が API を呼ぶ, THE Game_UI SHALL 現在の Locale をクエリ `locale` に付ける（`api()`。既存のクエリとフラグメントを保つ）
2. THE Battle_API SHALL `locale` が `en` のときは英語、それ以外（`ja`、未指定、不正値）は `ja` として処理する（`normalize_locale`）
3. WHEN Battle_API が対戦ログ、コマンド応答の `message`、`HTTPException` の `detail` を返す, THE Battle_API SHALL リクエストの Locale で文言を返す（`app.i18n.t`）。キーが無ければ `ja`、それも無ければキー名
4. IF API が `detail` を含まないエラーを返す、または通信に失敗する, THEN THE Game_UI SHALL 現在の Locale で通信失敗の文言とステータスコード（通信失敗は 0）を表示する
5. THE Battle_API SHALL ダメージ、回復、HP、ターン、勝敗を、Locale によらず同じ入力と同じ乱数に対して同じ値にする
6. THE Battle_API SHALL `ja` の対戦ログ、`message`、`detail` を、英語化の導入前と同じ文言で返す

### Requirement 5: 言語に依存しない行動判定

**User Story:** 開発者として、判定が表示文言に依存しないようにしたい。

#### Acceptance Criteria

1. WHEN `use_item` コマンドが成功する, THE Battle_API SHALL CPU が出した技の種類を `cpu_face_type`（`attack` / `heal` / `boost` / `miss`）として応答に含める
2. WHEN Game_UI がアイテム使用後の CPU の演出を決める, THE Game_UI SHALL HP の変化と `cpu_face_type` を使い、ログの文字列を参照しない
3. WHEN Locale が `en` で CPU が強化の技を出す, THE Game_UI SHALL `ja` と同じ強化の演出を再生する

### Requirement 6: 組み込みバトエンの英語版

**User Story:** 英語話者のプレイヤーとして、CPU の鉛筆も英語で読みたい。

#### Acceptance Criteria

1. THE Preset_Pencil SHALL `ja` と `en` の両方で、名前、キャラクター名・説明、技名・技説明を持つ
2. THE Preset_Pencil SHALL Locale によらず、鉛筆の本数、各面の種類と威力、HP を同じにする。読み込み時に `_check_parity()` で検証する
3. WHEN 対戦を開始する, THE Battle_API SHALL リクエストの Locale の CPU 用 Preset_Pencil からランダムに 1 本を選ぶ
4. WHEN 鉛筆交換を処理する, THE Battle_API SHALL リクエストの Locale の CPU 用 Preset_Pencil から、現在の鉛筆と名前が違うものを選び、`message` と `player` を同じ Locale で返す
5. THE Preset_Pencil SHALL スキーマの文字数制限（鉛筆名 30、キャラクター名 20、説明 120、技名 20、技説明 60）に収まる

### Requirement 7: AI 生成コンテンツの言語

**User Story:** 英語話者のプレイヤーとして、AI が作るキャラクターと技を英語で読みたい。

#### Acceptance Criteria

1. WHEN 鉛筆を生成または改造する, THE Battle_API SHALL リクエストの Locale に対応するシステムプロンプト（`SYSTEM_PROMPT` / `SYSTEM_PROMPT_EN`、`REVISE_PROMPT` / `REVISE_PROMPT_EN`）と、その Locale のユーザーメッセージ（`テーマ：` / `Theme:`、`現在のバトエン：` / `Current Batoen:`）を使う
2. WHILE Locale が `en` である, THE Battle_API SHALL Display_Text_Fields のすべてを英語で書く指示（日本語の文字を使わない、テーマが日本語でも英訳する、`type` のキーワードはそのまま）を、生成と改造の両方のプロンプトに含める
3. WHILE Locale が `en` である, THE Battle_API SHALL AI の応答を `normalize_pencil` で検証した後、English_Output_Validator を適用する。Japanese_Script が 1 文字でもあれば、その応答を採用せず、JSON の解析失敗と同じ再試行の対象にする
4. THE Battle_API SHALL 再試行を JSON の解析失敗、スキーマの検証失敗、英語の検証失敗を合わせて 1 回までにする（合計 2 回の呼び出し）
5. IF 再試行後も検証に失敗する, THEN THE Battle_API SHALL 生成では Locale に対応する既定の Preset_Pencil を、改造では改造前の鉛筆をそのまま返す
6. THE Battle_API SHALL AI の応答で欠けた値の代替値（技名、キャラクター名、鉛筆名）を、Locale に対応する文言にする（`pencil.default.*`）。`ja` では従来どおり日本語
7. WHILE Locale が `ja` である, THE Battle_API SHALL English_Output_Validator を適用しない
8. THE Battle_API SHALL Locale によらず同じスキーマ検証（面は 1〜6、種類は範囲外なら `miss`、威力は種類ごとの上限でクリップ、文字数の上限で切る）を適用する。`type` と `power` は English_Output_Validator の対象にしない
9. THE Battle_API SHALL プレイヤーが入力したテーマと改造指示を、Locale と違う言語で書かれていても変更せずに AI へ渡す

### Requirement 8: Play_Session をまたぐ状態

**User Story:** プレイヤーとして、タイトルへ戻って言語を変えたとき、前回の鉛筆が混ざらないようにしたい。

#### Acceptance Criteria

1. WHEN Title_Screen が表示される, THE Game_UI SHALL 前の Play_Session の鉛筆、改造回数、改造差分、イラスト、対戦の状態、結果、入力欄、ログ、3D 鉛筆、演出を破棄する（`discardPlaySession()` と `Session.resetPlayState`）。Locale と Stored_Locale は変えない
2. THE Game_UI SHALL 生成済みの Generated_Content を翻訳しない。Locale を切り替えても、元の言語のまま表示する
3. WHEN 結果画面で「もう一度」を押す, THE Game_UI SHALL 同じ Locale でテーマ入力画面を表示する（状態は破棄しない）
4. WHEN 破棄で空にした固定文言（対戦者名、ターンバナー）がある, THE Game_UI SHALL 現在の Locale の文言へ戻す

### Requirement 9: ローカル実行での最新ソースの使用

**User Story:** 開発者として、ローカルのバックエンドが古いコードで動き続けないようにしたい。

#### Acceptance Criteria

1. WHEN ローカルでバックエンドを起動する, THE ドキュメント SHALL `uvicorn app.main:app --reload` を手順として示す（README、`tech.md`）。ソースの更新に追従して再読み込みされるようにするためである
2. IF ポートが使用中で新しいプロセスの起動に失敗する, THEN THE 開発者 SHALL 古いプロセスを終了してから起動し直す。古いプロセスが応答を続けても、エラーは出ない
3. WHEN 英語の生成で日本語が返る, THE 開発者 SHALL 先に、稼働中のプロセスが現在のソースを読み込んでいるか（起動時刻とソースの更新時刻）を確認する
