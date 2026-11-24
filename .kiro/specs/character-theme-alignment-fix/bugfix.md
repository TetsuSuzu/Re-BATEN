# Bugfix Requirements Document

## Introduction

ユーザーが入力したテーマ（例：「炎を操る猫」「AWSアーキテクト」）に沿わないキャラクターの名前・説明・画像が生成されることがある。このバグ修正では、テーマがキャラクターの名前・説明・画像に反映されるようにする。

調査で判明した事実（設計の詳細は design.md で扱う）:

- テーマは `frontend/app.js` の `generate-btn` で入力され、`POST /api/battle-pencils`（`backend/app/main.py` の `ThemeIn`、1〜40文字）で受け取られる。
- テーマが使われるのは `ai.generate_pencil(theme)` の1回だけである。`テーマ：{theme}` というユーザーメッセージとして Claude に渡される。
- `create_pencil` は `Pencil`（`name`、`character`、`hp`、`faces`）だけを保存する。`Pencil` スキーマ（`backend/app/schemas.py`）に `theme` はなく、`_save_pencil` も保存しない。基本設計書 9 章の `BattlePencil` には `theme` があるが、実装されていない。
- 画像生成（`backend/app/image.py` の `build_prompt`）は `character.name` と `character.description` だけを使い、テーマは使わない。`POST /api/battle-pencils/{id}/image` は保存済みの `Pencil` しか読めないため、テーマを渡せない。
- 改造（`ai.revise_pencil`）は現在の JSON と指示だけを渡す。テーマは渡さないため、改造を重ねるとテーマから離れる。
- `SYSTEM_PROMPT` は「テーマから、キャラクターと…6面の技を作り」とだけ述べる。キャラクター名・説明にテーマの要素（種類・特徴・職業・属性）を含めるルールはない。`description` に見た目を具体的に書くルールもない。
- 画像プロンプトの冒頭は `a character for a 1990s Japanese battle pencil toy` で、説明は日本語のまま渡される。Stable Image Core は英語を得意とするため、日本語の説明が弱く解釈され、画像が汎用的なキャラクターになりやすい。
- 前提となる `revert-monster-image-prompt` は、`SYSTEM_PROMPT`・`REVISE_PROMPT`・`build_prompt` を 9706b24 の直前と同一に戻す。同 spec の 2.1〜2.3 は「同一」を要求している。作業ツリーでは、この戻しが `backend/app/ai.py`、`backend/app/image.py` に反映済みである（未コミット）。
- `monster-generation-and-image-fit-fix` が追加した「テーマに合ったモンスターにする」という旨のルール（9706b24）は、`revert-monster-image-prompt` で削除される。テーマに沿わせる指示も同時に失われる。

### 魅力的なキャラクターという目的との両立と矛盾

`revert-monster-image-prompt` の目的は、9706b24 より前の、魅力的なキャラクターが出るプロンプトに戻すことである。テーマ反映はこの目的と両立させる。

- 両立の方針: 戻した後のプロンプトを土台にし、テーマを反映する指示を最小限だけ追加する。9706b24 で追加した、モンスター多様性のルール、`モンスター名`・`種類・体型…`という JSON 例、`creature or monster`、`Follow the type and body shape…`、`generous margin` は復活させない。
- 矛盾する点: `revert-monster-image-prompt` の 2.1〜2.3 は、プロンプト文字列が 9706b24~1 と完全に同一であることを要求し、`backend/tests/test_prompt_revert.py` はそれを検証している。テーマ反映の追加は、この完全一致と矛盾する。この spec では、完全一致の要求を、本 spec で定める追加分を除いて同一であるという要求に置き換える。`revert-monster-image-prompt` の 2.1〜2.3 のうち、この追加分に関わる部分は本 spec が上書きする。
- 実装順序: `revert-monster-image-prompt` の作業（未コミット）を先に完了してから、本 spec を実施する。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system は、`SYSTEM_PROMPT` にテーマの要素をキャラクター名・説明に含めるルールがないため、テーマに沿わない（テーマの要素が欠けた、または汎用的な）キャラクター名と説明を返すことがある

1.2 WHEN キャラクター画像を生成する THEN the system は、`build_prompt` にテーマを含めず、日本語の説明をそのまま使うため、テーマの要素が反映されない画像を生成することがある

1.3 WHEN バトエンを生成した後に画像を生成する、または改造する THEN the system は、テーマを保存しておらず、`POST /api/battle-pencils/{id}/image` と `ai.revise_pencil` にテーマを渡せないため、テーマに照らした画像・改造ができない

1.4 WHEN ユーザーが改造の指示でキャラクターの見た目を変えない THEN the system は、改造後も `character` を維持するルールが明示されていないため、モデルが `character` をテーマから離れた内容に書き換えることがある

### Expected Behavior (Correct)

2.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system SHALL、`SYSTEM_PROMPT` に「`character.name` と `character.description` にテーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる」というルールを加え、テーマに沿ったキャラクター名と説明を生成する

2.2 WHEN キャラクター画像を生成する THEN the system SHALL、`build_prompt` にテーマを含め、画像がテーマの要素を反映するようにする

2.3 WHEN バトエンを生成する THEN the system SHALL、入力されたテーマをバトエンと一緒に保存し、画像生成と改造でそのテーマを使えるようにする

2.4 WHEN ユーザーがバトエンを改造する THEN the system SHALL、保存したテーマを AI に渡し、指示でキャラクターの見た目や設定を変える場合を除き、`character` がテーマに沿ったまま保たれるようにする

2.5 WHEN プロンプトにテーマ反映を追加する THEN the system SHALL、9706b24 の直前のプロンプトを土台にし、テーマ反映に必要な追加だけを行い、モンスター多様性のルール（人型に寄せない指示を含む）、`モンスター名` の JSON 例、`creature or monster`、`Follow the type and body shape…`、`generous margin` の文言を復活させない

2.6 WHEN 画像プロンプトにテーマを含める THEN the system SHALL、既存の `colorful, cute, anime style` の魅力を損なわないよう、スタイル指定を維持し、テーマは名前・説明の補足として加える

### Unchanged Behavior (Regression Prevention)

3.1 WHEN バトエンを生成または改造する THEN the system SHALL CONTINUE TO `name`・`character`・`hp`・`faces`（1〜6の6面、type と power の範囲を守る）を同じ JSON 形式で返し、`SYSTEM_PROMPT` と `REVISE_PROMPT` の既存ルール（faces は1〜6をすべて含める、type は attack / heal / miss / boost、変更しなかった面はそのまま残す、変更した面の技名を付け直す）を保つ

3.2 WHEN AI の応答が JSON として解析できない、または呼び出しに失敗する THEN the system SHALL CONTINUE TO 1回再試行し、失敗時は組み込みの初期バトエン（生成時）または元のバトエン（改造時）を返す

3.3 WHEN 画像を生成する THEN the system SHALL CONTINUE TO 1:1 の JPEG 画像を要求し、ネガティブプロンプトを変えず、画像を保存せずに data URL で返す

3.4 WHEN 画像生成が失敗する、またはフィルタで除外される THEN the system SHALL CONTINUE TO `ImageGenerationError` を返し、画像なしで操作を続けられる

3.5 WHEN 保存済みのバトエンにテーマがない（この修正より前に保存された）THEN the system SHALL CONTINUE TO 画像生成と改造をテーマなしで実行でき、エラーにならない

3.6 WHEN クライアントが `POST /api/battle-pencils` のレスポンスを使う THEN the system SHALL CONTINUE TO `id`、`pencil`、`revise_count`、`max_revise_count` を同じ形で受け取る。`pencil` の内容（`Pencil` スキーマ）は変えない

3.7 WHEN テーマが空または40文字を超える THEN the system SHALL CONTINUE TO 422 を返す

3.8 WHEN フロントエンドが画像を表示する、または対戦する THEN the system SHALL CONTINUE TO `revert-monster-image-prompt` の 3.1〜3.3 と 3.8 に記載した表示（縦横比を保った表示、確認画面で3D鉛筆を出さない、対戦画面の3D鉛筆）を保つ

## Bug Condition

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type ThemedRequest (kind, theme, pencil, instruction)
  OUTPUT: boolean

  // テーマが入力されているのに、キャラクター名・説明・画像のプロンプトのいずれかにテーマが反映されない
  RETURN X.theme IS NOT EMPTY
     AND ( (X.kind = GenerateCharacter AND NOT instructsThemeAlignment(systemPromptUsed(X)))
        OR (X.kind = GenerateImage     AND NOT containsTheme(imagePromptUsed(X), X.theme))
        OR (X.kind = ReviseCharacter   AND NOT containsTheme(revisePromptUsed(X), X.theme)) )
END FUNCTION
```

```pascal
// Property: Fix Checking
FOR ALL X WHERE isBugCondition(X) DO
  result ← promptsUsed'(X)
  ASSERT instructsThemeAlignment(result.systemPrompt)
     AND containsTheme(result.imagePrompt, X.theme)
     AND containsTheme(result.revisePrompt, X.theme)
     AND NOT containsMonsterDiversityRules(result)   // 9706b24 で追加した文言を復活させない
     AND storedTheme(X.pencilId) = X.theme
END FOR
```

```pascal
// Property: Preservation Checking
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT F(X) = F'(X)
END FOR
```
