# Requirements Document

## Introduction

Re-BATEN（バトエン復活）は、テーマからAIが六角形の鉛筆とキャラクターを生成し、CPUと対戦するブラウザゲームである。現在、ゲーム画面のすべての文言は日本語で固定されている。本機能は、ゲーム画面を英語でも表示できるようにし、プレイヤーが日本語と英語を切り替えられるようにする。

### 現状調査の要約

- `frontend/index.html`: タイトル、テーマ入力、確認・改造、対戦、結果の5画面とローディング表示の文言がHTMLに直接書かれている。`<html lang="ja">` と `<title>` も日本語固定である。
- `frontend/app.js`: 技種別ラベル（攻撃・回復・ミス・強化）、トースト、エラー文、残り改造回数、イラスト生成状況、差分表示（改、▲、▼、説明を変更）、ターンバナー、結果文言がコードに埋め込まれている。
- `frontend/battle-plan.js`: スキルポップアップの文言（面N、あなた、ダメージ、回復、強化、不明）と「強化！」ラベルが固定されている。また、アイテム使用時のCPU行動の判定にログ文字列「強化」の部分一致を使っているため、ログの言語を変えると判定が壊れる。
- `backend/app/engine.py` と `backend/app/main.py`: 対戦ログ、コマンド応答の `message`、`HTTPException` の `detail` が日本語で生成される。
- `backend/app/presets.py`: CPUの鉛筆（名前、キャラクター、技名、説明）が日本語の組み込みデータである。
- `backend/app/ai.py`: 鉛筆の生成と改造のプロンプトが日本語で、生成結果も日本語になる。英語用プロンプト（`SYSTEM_PROMPT_EN`、`REVISE_PROMPT_EN`）はすでに存在し、`generate_pencil` と `revise_pencil` が `locale` で切り替える。ただし、AIの応答が英語であることを確認する処理はなく、`_ask_with_retry` はJSONの解析と `normalize_pencil` の検証だけを行う。
- `backend/app/pencil.py`: `normalize_pencil` は、AIの応答で値が欠けたときの代替値として日本語の固定文字列（技名「技N」、キャラクター名「名無し」、鉛筆名「{キャラクター名}ペンシル」）を使う。英語のLocaleでも、この代替値が日本語のまま混入する。
- 「必殺技」に相当する専用フィールドは存在しない。AIが生成する技は `faces`（6面）の各要素で、技名は `faces[].name`（20文字以内）、効果の説明は `faces[].text`（60文字以内）である。フロントエンドは `renderFaces`（`frontend/app.js`）で `f.name` と `f.text` を表示し、改造差分（`faceDiff`）でも `name` を比較している。
- AIが生成する表示用の文字列フィールドは、`name`（鉛筆名、30文字以内）、`character.name`（キャラクター名、20文字以内）、`character.description`（120文字以内）、`faces[].name`、`faces[].text` の5種類である。フロントエンドは `pencil-name`、`char-name`、`char-desc` の各要素と、対戦画面のキャラクター表示（`p.character.name`、`p.character.description`、アバターの頭文字）に表示する。`type` と `power` は文言ではないため対象外である。
- 3D鉛筆、イラスト生成（`image.py`）は文言を持たない、またはテーマの英訳を使うため、言語切替の影響を受けない。

## Glossary

- **Game_UI**: `frontend/` 配下のHTML、CSS、JavaScriptで構成されるゲーム画面全体。
- **Locale**: 表示言語。`ja`（日本語）または `en`（英語）のいずれか。
- **Language_Switcher**: プレイヤーがLocaleを選ぶためのUI部品。
- **Message_Catalog**: Localeごとの表示文言を、識別キーに対応づけて保持するデータ。
- **Localizer**: Message_Catalogから現在のLocaleの文言を取り出し、Game_UIに反映するフロントエンドのモジュール。
- **Screen**: タイトル、テーマ入力、確認・改造、対戦、結果の各画面。
- **Battle_API**: `backend/app/main.py` が提供するREST API。
- **Battle_Engine**: `backend/app/engine.py` の対戦ロジック。
- **Battle_Log**: 対戦中に1行ずつ表示される行動の記録。
- **Preset_Pencil**: `backend/app/presets.py` に定義された組み込みの鉛筆（CPU用および生成失敗時の代替）。
- **Generated_Content**: AIが生成する鉛筆名、キャラクター名・説明、技名・説明。
- **Skill_Popup**: 技の結果（面番号、技名、効果）を表示するポップアップ。
- **Stored_Locale**: ブラウザのlocalStorageに保存されたLocaleの値。
- **Bedrock_Client**: `backend/app/ai.py` が呼び出すAmazon Bedrock（Claude）への問い合わせ処理。
- **Character_Name**: Generated_Contentのうち、キャラクター名（`character.name`）。
- **Special_Move**: Generated_Contentのうち、鉛筆の各面の技。技名（`faces[].name`）と効果の説明（`faces[].text`）の組を指す。
- **Display_Text_Fields**: AIが生成する表示用文字列の全体。`name`（鉛筆名）、`character.name`、`character.description`、`faces[].name`、`faces[].text` の5種類。
- **Japanese_Script**: ひらがな（U+3040〜U+309F）、カタカナ（U+30A0〜U+30FF）、CJK統合漢字（U+4E00〜U+9FFF）、半角カタカナ（U+FF66〜U+FF9F）の文字。
- **English_Output_Validator**: Display_Text_FieldsにJapanese_Scriptが含まれないことを確認するバックエンドの検証処理。

## Requirements

### Requirement 1: 表示言語の切り替え

**User Story:** As a プレイヤー, I want 日本語と英語を切り替えられる, so that 自分の言語でゲームを遊べる

#### Acceptance Criteria

1. THE Game_UI SHALL 日本語（`ja`）と英語（`en`）の2つのLocaleをサポートする
2. THE Language_Switcher SHALL タイトル画面を含むすべてのScreenで操作可能な位置に表示される
3. WHEN プレイヤーがLanguage_SwitcherでLocaleを選ぶ, THE Localizer SHALL 現在表示中のScreenのすべての文言を、ページを再読み込みせずに選択されたLocaleへ更新する
4. WHEN プレイヤーがLocaleを切り替える, THE Game_UI SHALL 入力済みのテーマ文字列、改造指示文字列、HP、ターン番号、Battle_Log、および現在のScreenを変更しない
5. THE Language_Switcher SHALL 現在選択されているLocaleを視覚的に判別できる状態で表示する

### Requirement 2: 初期Localeの決定と保持

**User Story:** As a プレイヤー, I want 前回選んだ言語やブラウザの言語で始まる, so that 毎回言語を選び直さなくてよい

#### Acceptance Criteria

1. WHEN Game_UIが起動し、Stored_Localeが `ja` または `en` である, THE Localizer SHALL Stored_Localeを初期Localeとして使用する
2. WHEN Game_UIが起動し、Stored_Localeが存在せず、ブラウザの優先言語が `en` で始まる, THE Localizer SHALL 初期Localeを `en` にする
3. WHEN Game_UIが起動し、Stored_Localeが存在せず、ブラウザの優先言語が `en` で始まらない, THE Localizer SHALL 初期Localeを `ja` にする
4. IF Stored_Localeが `ja` と `en` のどちらでもない, THEN THE Localizer SHALL Stored_Localeを無視して要件2.2および2.3の規則で初期Localeを決める
5. WHEN プレイヤーがLocaleを切り替える, THE Localizer SHALL 選択されたLocaleをStored_Localeとして保存する
6. IF localStorageへの読み書きが失敗する, THEN THE Localizer SHALL エラーを表示せずに、メモリ上のLocaleで動作を継続する

### Requirement 3: 静的UI文言の英語化

**User Story:** As a 英語話者のプレイヤー, I want すべての画面の見出し・ボタン・説明が英語で表示される, so that 操作内容を理解できる

#### Acceptance Criteria

1. WHILE Localeが `en` である, THE Game_UI SHALL タイトル、テーマ入力、確認・改造、対戦、結果の各Screenにある見出し、ボタン、ラベル、ヒント、プレースホルダーを英語で表示する
2. WHILE Localeが `en` である, THE Game_UI SHALL ローディング表示の文言とトーストの文言を英語で表示し、日本語の文字を含む固定文言を残さない
3. WHEN Localeが切り替わる, THE Localizer SHALL `<html>` 要素の `lang` 属性を選択されたLocaleの値に更新する
4. WHEN Localeが切り替わる, THE Localizer SHALL ブラウザのタイトル（`<title>`）を選択されたLocaleの文言に更新する
5. THE Message_Catalog SHALL `ja` と `en` の両方で同じ識別キーの集合を持つ
6. WHERE プレースホルダー、`aria-label`、`title` 属性に文言が設定されている, THE Localizer SHALL それらの属性も選択されたLocaleの文言に更新する

### Requirement 4: 動的文言の英語化

**User Story:** As a 英語話者のプレイヤー, I want 対戦中に表示される数値入りの文言も英語で表示される, so that 状況を正しく把握できる

#### Acceptance Criteria

1. WHILE Localeが `en` である, THE Game_UI SHALL 技種別ラベル（attack、heal、miss、boost）を英語で表示する
2. WHILE Localeが `en` である, THE Game_UI SHALL 残り改造回数、イラスト生成中・失敗の状況文、改造差分（変更マーク、増減表記、説明変更の文）を英語で表示する
3. WHILE Localeが `en` である, THE Skill_Popup SHALL 手番側ラベル、面番号、技名、効果文（ダメージ量、回復量、強化、何も起こらない）、および欠損時の代替文言を英語で表示する
4. WHILE Localeが `en` である, THE Game_UI SHALL ターンバナー、ブースト演出ラベル、結果文言（勝ち、負け、引き分け）、結果詳細（双方のHPと経過ターン数）を英語で表示する
5. THE Localizer SHALL 数値を含む文言を、Locale固有の語順で数値を差し込める形式で保持する
6. WHEN Localeが切り替わる, THE Game_UI SHALL 表示中の動的文言（技種別バッジ、残り改造回数、ターンバナー、結果文言、結果詳細）を再描画して選択されたLocaleへ更新する

### Requirement 5: 対戦ログとAPIメッセージの言語対応

**User Story:** As a 英語話者のプレイヤー, I want 対戦ログやエラー通知も英語で表示される, so that 日本語が混在せずに遊べる

#### Acceptance Criteria

1. WHEN Game_UIがBattle_APIを呼び出す, THE Game_UI SHALL 現在のLocaleをリクエストに含める
2. WHEN Battle_APIが対戦ログまたはコマンド応答の `message` を生成する, THE Battle_Engine SHALL リクエストのLocaleに合わせた言語で文言を生成する
3. WHEN Battle_APIが `HTTPException` の `detail` を返す, THE Battle_API SHALL リクエストのLocaleに合わせた言語で `detail` を返す
4. IF リクエストのLocaleが `ja` と `en` のどちらでもない、または指定されていない, THEN THE Battle_API SHALL `ja` として処理する
5. IF Battle_APIから `detail` を含まないエラー応答を受け取る, THEN THE Game_UI SHALL 選択中のLocaleで通信失敗の文言とステータスコードを表示する
6. THE Battle_API SHALL ダメージ量、回復量、HP、ターン番号などのゲームの数値と判定結果を、Localeによらず同一の入力に対して同一の値にする

### Requirement 6: 言語に依存しない行動判定

**User Story:** As a 開発者, I want ゲームの判定が表示文言に依存しない, so that 言語を増やしても対戦演出が壊れない

#### Acceptance Criteria

1. THE Battle_API SHALL アイテム使用コマンドの応答に、CPUが出した技の種別（attack、heal、boost、miss）を、表示文言とは別のフィールドとして含める
2. WHEN Game_UIがアイテム使用後のCPU行動の演出を決める, THE Game_UI SHALL 応答に含まれる技の種別を使い、Battle_Logの文字列内容を参照しない
3. WHEN Localeが `en` でアイテム使用コマンドが実行される, THE Game_UI SHALL CPUが強化の技を出した場合に、`ja` の場合と同じブースト演出を再生する

### Requirement 7: 組み込み鉛筆の英語版

**User Story:** As a 英語話者のプレイヤー, I want CPUの鉛筆名や技名も英語で表示される, so that 対戦相手の情報を読める

#### Acceptance Criteria

1. THE Preset_Pencil SHALL `ja` と `en` の両方の名前、キャラクター名、キャラクター説明、技名、技説明を持つ
2. WHEN Battle_APIが対戦を開始する, THE Battle_API SHALL リクエストのLocaleに対応するPreset_PencilをCPUの鉛筆として使用する
3. WHEN Battle_APIが鉛筆交換コマンドを処理する, THE Battle_API SHALL リクエストのLocaleに対応するPreset_Pencilを選び、応答の `message` と `player` を同じLocaleで返す
4. THE Preset_Pencil SHALL Localeによらず、各面の技種別と威力を同一にする
5. THE Battle_API SHALL 各Localeの技名を、スキーマの文字数制限（技名20文字以内、鉛筆名30文字以内、キャラクター名20文字以内、キャラクター説明120文字以内、技説明60文字以内）に収める

### Requirement 8: AI生成コンテンツの言語

**User Story:** As a 英語話者のプレイヤー, I want AIが作るキャラクターや技が英語で表示される, so that 生成結果を英語で楽しめる

#### Acceptance Criteria

1. WHEN Game_UIが鉛筆の生成を要求する, THE Battle_API SHALL リクエストのLocaleでGenerated_Contentを生成するようBedrock_Clientに指示する
2. WHEN Game_UIが鉛筆の改造を要求する, THE Battle_API SHALL リクエストのLocaleでGenerated_Contentを生成するようBedrock_Clientに指示する
3. WHILE Localeが `en` である, THE Battle_API SHALL 鉛筆の生成と改造の両方で、Character_NameとSpecial_Move（技名と効果の説明）を含むすべてのDisplay_Text_Fieldsを英語で生成するよう、Bedrock_Clientへのシステムプロンプトに明示する
4. WHILE Localeが `en` である, THE Battle_API SHALL 生成と改造の応答を受け取るたびに、English_Output_Validatorで5種類すべてのDisplay_Text_FieldsにJapanese_Scriptが含まれないことを確認する
5. IF Localeが `en` で、Bedrock_Clientの応答のDisplay_Text_FieldsのいずれかにJapanese_Scriptが含まれる, THEN THE Battle_API SHALL その応答を採用せず、JSONの解析失敗と同じ再試行の対象として扱う
6. WHILE Localeが `en` である, THE Battle_API SHALL 再試行の回数を、JSONの解析失敗と合わせて最大1回（合計2回の呼び出し）にする
7. IF Localeが `en` の鉛筆生成で、再試行後もBedrock_Clientの応答が検証に失敗する, THEN THE Battle_API SHALL 英語版のPreset_Pencilを代替として返す
8. IF Localeが `en` の鉛筆改造で、再試行後もBedrock_Clientの応答が検証に失敗する, THEN THE Battle_API SHALL 改造前の鉛筆を変更せずに返す
9. WHILE Localeが `en` である, THE Battle_API SHALL AIの応答で欠けたDisplay_Text_Fieldsの代替値（技名、キャラクター名、鉛筆名）を英語の文字列にする
10. WHILE Localeが `ja` である, THE Battle_API SHALL 従来どおり日本語のプロンプトで生成し、English_Output_Validatorを適用せず、欠けた値の代替値も従来の日本語のままにする
11. WHERE プレイヤーが入力したテーマや改造指示がLocaleと異なる言語で書かれている, THE Battle_API SHALL 入力文字列を変更せずにBedrock_Clientへ渡し、Generated_Contentは選択されたLocaleの言語で生成する
12. THE Battle_API SHALL Bedrock_Clientの応答に対して、Localeによらず同一のスキーマ検証（面の数、技種別、威力、文字数制限）を適用する
13. THE Battle_API SHALL `type` と `power` の値を、English_Output_Validatorの対象にしない

#### 英語出力の検証方法

| 観点 | 検証方法 | 対応する基準 |
|---|---|---|
| プロンプトの言語指示 | `en` のシステムプロンプトと改造プロンプトに、キャラクター名、技名、効果の説明を含むすべての文字列を英語で書く指示が含まれることを、単体テストで確認する。呼び出しの引数をスタブで記録して確認する | 8.3 |
| 出力が英語であること | English_Output_Validatorの単体テストで、5種類のDisplay_Text_Fieldsのそれぞれに日本語を入れた応答が拒否されること、英数字と記号だけの応答が受理されることを確認する。性質テストでは、ランダムな文字列にJapanese_Scriptを1文字挿入すると必ず拒否されることを確認する | 8.4、8.5 |
| 再試行 | スタブのinvokeが1回目に日本語、2回目に英語を返すとき、英語の鉛筆が返り、呼び出し回数が2回であることを確認する | 8.5、8.6 |
| 生成失敗時のフォールバック | スタブのinvokeが2回とも日本語を返すとき、生成は英語版のPreset_Pencilと一致し、改造は改造前の鉛筆と一致することを確認する | 8.7、8.8 |
| 代替値の英語化 | `en` で `name` や `faces[].name` が欠けた応答を `normalize_pencil` に渡し、代替値にJapanese_Scriptが含まれないことを確認する | 8.9 |
| 日本語の維持 | `ja` で日本語の応答が従来どおり受理され、既存のテストの結果が変わらないことを確認する | 8.10、11.1 |
| 実機の確認 | Bedrockを実際に呼び出す手動の確認で、`en` の生成と改造の結果を目視し、画面のキャラクター名、技名、効果の説明が英語であることを確認する。自動テストには含めない | 8.3 |

### Requirement 9: 生成済みコンテンツの言語切替時の扱い

**User Story:** As a プレイヤー, I want 言語を切り替えたときに生成済みの鉛筆が壊れない, so that 作った鉛筆をそのまま使い続けられる

#### Acceptance Criteria

1. WHEN プレイヤーが鉛筆生成後または対戦中にLocaleを切り替える, THE Game_UI SHALL 生成済みのGenerated_Contentを翻訳せず元の言語のまま表示し、UIの固定文言と動的文言のみを新しいLocaleへ切り替える
2. WHEN Localeが切り替わる, THE Game_UI SHALL 生成済みの鉛筆と進行中の対戦の状態をBattle_APIへ再送信せずに保持する
3. WHEN プレイヤーが新しい鉛筆を生成または改造する, THE Game_UI SHALL その時点のLocaleでGenerated_Contentを要求する

### Requirement 10: 演出中の言語切替と表示の崩れ防止

**User Story:** As a プレイヤー, I want 英語でもレイアウトが崩れず演出が正常に動く, so that 快適に遊べる

#### Acceptance Criteria

1. WHILE 対戦演出が再生中である, THE Language_Switcher SHALL 操作可能なまま、演出の進行、HP、アニメーションの時間を変更しない
2. WHEN 対戦演出の再生中にLocaleが切り替わる, THE Game_UI SHALL 進行中のSkill_Popupとフロート表示の既存の内容を再生終了まで維持し、以降に表示される文言から新しいLocaleを使う
3. WHILE Localeが `en` である, THE Game_UI SHALL 幅360px以上のビューポートで、ボタン、HPエリア、コマンド領域、Skill_Popupの文言が各コンテナからはみ出さずに表示される
4. WHILE Localeが `en` である, THE Skill_Popup SHALL 既存の配置規則（机の中央、余白8px）に従って表示される
5. IF Message_Catalogに現在のLocaleのキーが存在しない, THEN THE Localizer SHALL `ja` の文言を表示し、キー名をコンソールに警告として記録する

### Requirement 11: 品質保証と既存動作の維持

**User Story:** As a 開発者, I want 英語化の追加が既存の日本語版の動作を変えない, so that 回帰を起こさず機能を追加できる

#### Acceptance Criteria

1. WHILE Localeが `ja` である, THE Game_UI SHALL 英語化の導入前と同一の文言を表示する
2. WHILE Localeが `ja` である, THE Battle_API SHALL 英語化の導入前と同一の対戦ログ、`message`、`detail` を返す
3. THE Message_Catalog SHALL `ja` と `en` のすべての文言で、プレースホルダー（数値や名前の差し込み位置）の名前の集合を一致させる
4. THE Battle_Engine SHALL 同一の乱数シードと同一の操作列に対して、`ja` と `en` で同じHP推移、ターン番号、勝敗結果を返す
5. THE Localizer SHALL Locale決定ロジック（要件2.1〜2.4）とMessage_Catalogの検証（要件3.5、11.3）を、DOMに依存せず単体で実行できる関数として公開する
