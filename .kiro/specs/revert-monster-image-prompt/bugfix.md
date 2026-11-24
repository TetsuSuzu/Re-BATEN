# Bugfix Requirements Document

## Introduction

spec `monster-generation-and-image-fit-fix`（コミット 9706b24「生成するキャラクター画像で多様なモンスターも表示される様に変更」）で、キャラクター生成と画像生成のプロンプトを「多様なモンスター向け」に変更した。その結果、変更前のプロンプトで生成していたキャラクターの方が魅力的だったという評価になった。このバグ修正では、プロンプトだけを 9706b24 の直前（9706b24~1）の内容に戻す。

変更前のプロンプト（git 履歴 `git show 9706b24` の差分で特定）:

- 画像プロンプト（`backend/app/image.py` の `build_prompt`）
  - 変更前: `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background`
  - 現在: 「creature or monster」への変更、「Follow the type and body shape described above.」と「The whole body is fully visible, centered, with a generous margin around it.」の追加
- キャラクター生成プロンプト（`backend/app/ai.py` の `SYSTEM_PROMPT`）
  - 変更前: JSON 例の `character` が `{ "name": "キャラクター名", "description": "短い説明" }`。種類・体型の多様性や description の具体性を求めるルールなし
  - 現在: `モンスター名`、`種類・体型・見た目の特徴が分かる短い説明`、およびモンスター多様性と description 具体化の2つのルールが追加されている
- 改造プロンプト（`backend/app/ai.py` の `REVISE_PROMPT`）
  - 変更前: 「キャラクターは人型に限らないモンスターとして扱い…人型に寄せない。」の行なし
  - 現在: 上記の行が追加されている

プロンプト以外の改善は維持する。具体的には次のとおり。
- `frontend/styles.css` の画像はみ出し修正（縦横比を保って枠内に収める表示）
- 確認画面で六角形の鉛筆の3D表示を出さない変更（`frontend/app.js`、`frontend/index.html`）
- 対戦画面の鉛筆表示、`battle-plan.js` の変更、`presets.py` など、9706b24 の他の変更

`backend/app/presets.py` は 9706b24 で変更されておらず、プロンプトも含まないため、修正対象外である。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system は、`SYSTEM_PROMPT` のモンスター多様性ルールと「モンスター名」「種類・体型・見た目の特徴が分かる短い説明」の指定に従い、変更前より魅力に欠けるキャラクター（名前と説明）を生成する

1.2 WHEN キャラクター画像を生成する THEN the system は、「creature or monster」「Follow the type and body shape described above.」「The whole body is fully visible, centered, with a generous margin around it.」を含む画像プロンプトを使い、変更前より魅力に欠ける画像を生成する

1.3 WHEN ユーザーがバトエンを改造する THEN the system は、`REVISE_PROMPT` の「人型に寄せない」指示に従い、変更前より魅力に欠けるキャラクター説明に更新する

### Expected Behavior (Correct)

2.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system SHALL、9706b24 の直前と同じ `SYSTEM_PROMPT`（`character` の JSON 例は `キャラクター名` と `短い説明`。モンスター多様性と description 具体化のルールなし）でキャラクターを生成する

2.2 WHEN キャラクター画像を生成する THEN the system SHALL、9706b24 の直前と同じ画像プロンプト `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background` を使う

2.3 WHEN ユーザーがバトエンを改造する THEN the system SHALL、9706b24 の直前と同じ `REVISE_PROMPT`（モンスター・人型に関する行なし）を使う

2.4 WHEN プロンプトを元に戻す THEN the system SHALL、モンスター多様性を検証する `backend/tests/test_bug_condition.py` のプロンプト関連テスト（`test_build_prompt_is_neutral_and_asks_full_body_with_margin`、`test_system_prompt_requires_diverse_monsters`、`test_revise_prompt_requires_diverse_monsters`）を、元のプロンプトに合わせて削除または更新する。CSS の見切れ検証など、プロンプトに関係しないテストは残す

### Unchanged Behavior (Regression Prevention)

3.1 WHEN 画像を表示する THEN the system SHALL CONTINUE TO 縦横比を保って画像全体を枠内に収めて表示する（`frontend/styles.css` の修正を維持する）

3.2 WHEN 確認画面にバトエンを表示する THEN the system SHALL CONTINUE TO 六角形の鉛筆の3D表示を出さず、キャラクター画像（未生成時は既定の背景）のみを表示する

3.3 WHEN 対戦画面でプレイヤーと相手の六角形の鉛筆を表示する THEN the system SHALL CONTINUE TO 鉛筆の3D表示、面の表示、転がし演出を同じように行う

3.4 WHEN バトエンを生成または改造する THEN the system SHALL CONTINUE TO `name`・`character`・`hp`・`faces`（1〜6の6面、type と power の範囲を守る）を同じ JSON 形式で返し、`SYSTEM_PROMPT` と `REVISE_PROMPT` のルール（faces は1〜6をすべて含める、type は attack / heal / miss / boost、変更しなかった面はそのまま残す、変更した面の技名を付け直す）を保つ

3.5 WHEN AI の応答が JSON として解析できない、または呼び出しに失敗する THEN the system SHALL CONTINUE TO 1回再試行し、失敗時は組み込みの初期バトエン（生成時）または元のバトエン（改造時）を返す

3.6 WHEN 画像を生成する THEN the system SHALL CONTINUE TO `build_prompt` に `character.name` と `character.description` を含め、1:1 の JPEG 画像を要求し、ネガティブプロンプトを変えない

3.7 WHEN 画像生成が失敗する、またはフィルタで除外される THEN the system SHALL CONTINUE TO `ImageGenerationError` を返し、画像なしで操作を続けられる

3.8 WHEN 画像が未生成である THEN the system SHALL CONTINUE TO 確認画面の既定の背景と、アバターのキャラクター名の頭文字表示を使う

## Bug Condition

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type PromptRequest (kind, theme, character, instruction)
  OUTPUT: boolean

  // キャラクター生成・画像生成・改造のいずれかで、9706b24 以降のプロンプトが使われる
  RETURN X.kind IN {GenerateCharacter, GenerateImage, ReviseCharacter}
END FUNCTION
```

```pascal
// Property: Fix Checking
FOR ALL X WHERE isBugCondition(X) DO
  result ← promptUsed'(X)
  ASSERT result = promptAt(9706b24~1, X.kind)
END FOR
```

```pascal
// Property: Preservation Checking
// プロンプト文字列以外（フロントエンドの表示、JSON 形式、再試行、フォールバック、画像リクエストのパラメーター）
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT F(X) = F'(X)
END FOR
```
