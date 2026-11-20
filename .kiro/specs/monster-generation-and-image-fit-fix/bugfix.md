# Bugfix Requirements Document

## Introduction

バトエン確認画面に表示されるキャラクターは、ポケモンのように多様なモンスターではなく、人型の二足歩行キャラクターばかりが生成される。また、生成されたキャラクター画像が確認画面の枠に収まらず、画像の端が見切れる。

調査で判明した原因（設計の詳細は design.md で扱う）:
- 画像プロンプト（`backend/app/image.py` の `build_prompt`）が「cute, anime style」「character」という汎用表現で固定されており、生き物の種類や体型の指定がない。画像モデルは「character」を人型として描きやすい。
- キャラクターの生成指示（`backend/app/ai.py` の `SYSTEM_PROMPT`）はテーマから「キャラクター」を作るとだけ指示し、モンスターの種類や体型の多様性を求めていない。そのため `description` が人型を前提とした文になりやすい。
- 確認画面（`frontend/app.js` の `setPencil` が `pencilView.mount(stage-confirm)` を呼ぶ）では、六角形の鉛筆の3D表示がキャラクター画像の上に重なって表示され、画像が隠れる。ユーザー決定により、確認画面では鉛筆を表示せずキャラクター画像のみを表示する。なお鉛筆の3D表示は対戦画面（`stage-battle-player`、`stage-battle-cpu`）でも使われており、こちらは変更しない。
- フロントエンド（`frontend/styles.css` の `.confirm-stage.has-art` の `background-size: cover`、`.char-image` の `object-fit: cover`、`.avatar` の `center / cover`）が画像を枠いっぱいに拡大し、はみ出した部分を切り落とす。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system は、テーマに関わらず人型の二足歩行キャラクターの画像を生成する
1.2 WHEN キャラクターの `description` から画像プロンプトを作る THEN the system は、生き物の種類・体型・特徴を指定せず「character」「cute, anime style」だけで画像を生成するため、モンスターの多様性が出ない
1.3 WHEN AI がバトエンのキャラクターを生成する THEN the system は、モンスターの種類や体型を多様にする指示を持たず、人型を前提とした説明文を返しやすい
1.4 WHEN 確認画面にキャラクター画像を表示する THEN the system は、画像を `background-size: cover` で拡大表示するため、枠と画像の縦横比が違うと画像の一部が見切れる
1.5 WHEN 対戦画面の一覧などでキャラクター画像を小さく表示する THEN the system は、`cover` で切り抜くため、キャラクター全体が表示されない

1.6 WHEN 確認画面にバトエンを表示する THEN the system は、六角形の鉛筆の3D表示をキャラクター画像の上に重ねて表示するため、画像が鉛筆に隠れる

### Expected Behavior (Correct)

2.1 WHEN ユーザーがテーマを入力してバトエンを生成する THEN the system SHALL、テーマに応じて、獣型・鳥型・爬虫類型・昆虫型・植物型・無機物型・幻獣型・人型など多様なモンスターのキャラクター画像を生成する
2.2 WHEN キャラクターの `description` から画像プロンプトを作る THEN the system SHALL、`description` に含まれる生き物の種類と体型を尊重し、人型二足歩行を前提としない（人型を強制しない）画像プロンプトを生成する
2.3 WHEN AI がバトエンのキャラクターを生成する THEN the system SHALL、テーマに合った多様なモンスターの種類・体型・特徴を `character.description` に具体的に記述する
2.4 WHEN 確認画面にキャラクター画像を表示する THEN the system SHALL、画像全体が枠内に収まるよう、縦横比を保ったまま縮小して表示する（見切れない）
2.5 WHEN 対戦画面の一覧などでキャラクター画像を小さく表示する THEN the system SHALL、キャラクター画像全体が枠内に収まるよう表示する
2.6 WHEN 画像生成モデルがキャラクターを画像の端に寄せて描く可能性がある THEN the system SHALL、キャラクター全体が余白を持って中央に描かれるようプロンプトで指示する
2.7 WHEN 確認画面にバトエンを表示する THEN the system SHALL、六角形の鉛筆の3D表示を表示せず、キャラクター画像（未生成時は既定の背景）のみを表示する

### Unchanged Behavior (Regression Prevention)

3.1 WHEN ユーザーが人型のキャラクターを想起させるテーマを入力する THEN the system SHALL CONTINUE TO 人型のキャラクターを生成できる
3.2 WHEN バトエンを生成する THEN the system SHALL CONTINUE TO `name`・`character`・`hp`・`faces`（1〜6の6面、type と power の範囲を守る）を同じ JSON 形式で返す
3.3 WHEN AI の応答が JSON として解析できない、または呼び出しに失敗する THEN the system SHALL CONTINUE TO 1回再試行し、失敗時は組み込みの初期バトエン（生成時）または元のバトエン（改造時）を返す
3.4 WHEN バトエンを改造する THEN the system SHALL CONTINUE TO 指示に沿って面と `character` を更新し、変更しない面をそのまま残す
3.5 WHEN 画像生成が失敗する、またはフィルタで除外される THEN the system SHALL CONTINUE TO `ImageGenerationError` を返し、画像なしで操作を続けられる
3.6 WHEN 画像が未生成である THEN the system SHALL CONTINUE TO 確認画面の既定の背景と、アバターのキャラクター名の頭文字表示を使う
3.7 WHEN 画像を生成する THEN the system SHALL CONTINUE TO 1:1 の JPEG 画像を要求し、保存せずに表示する
3.8 WHEN 対戦画面でプレイヤーと相手の六角形の鉛筆を表示する THEN the system SHALL CONTINUE TO 鉛筆の3D表示、面の表示、転がし演出を同じように行う
3.9 WHEN 確認画面で面の一覧、改造回数インジケーター（鉛筆の長さ）、改造入力を表示する THEN the system SHALL CONTINUE TO 同じ内容を表示する

## Bug Condition

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type GenerationRequest (theme, character, image, displayFrame)
  OUTPUT: boolean

  // 人型固定で生成される、または画像が枠に収まらず見切れる
  RETURN (X.theme does not imply a humanoid AND isHumanoidBiped(X.generatedImage))
      OR (cropped(X.generatedImage, X.displayFrame))
      OR (X.screen = Confirm AND pencil3DShown(X.displayFrame))
END FUNCTION
```

```pascal
// Property: Fix Checking
FOR ALL X WHERE isBugCondition(X) DO
  result ← generateAndDisplay'(X)
  ASSERT NOT forcesHumanoid(result.imagePrompt)
     AND result.characterDescription specifies creature type and body shape
     AND fullyVisible(result.image, X.displayFrame)
     AND (X.screen = Confirm IMPLIES NOT pencil3DShown(X.displayFrame))
END FOR
```

```pascal
// Property: Preservation Checking
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT F(X) = F'(X)
END FOR
```
