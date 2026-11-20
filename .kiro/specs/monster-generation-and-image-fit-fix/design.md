# モンスター生成の多様化と画像見切れ修正 Bugfix Design

## Overview

バトエンのキャラクターが人型の二足歩行ばかりになり、確認画面などで画像の端が見切れる。原因は4点ある。

1. 画像プロンプト（`build_prompt`）が「character」「cute, anime style」で固定されており、生き物の種類や体型を指定しない。
2. キャラクター生成指示（`SYSTEM_PROMPT`）がモンスターの多様性を求めておらず、`description` が人型前提になりやすい。
3. CSS が `cover` で画像を拡大し、枠からはみ出す部分を切り落とす。
4. 確認画面で、六角形の鉛筆の3D表示（canvas）がキャラクター画像の上に重なり、画像が隠れる。

修正方針は最小限にする。AI のプロンプト2箇所（`ai.py`、`image.py`）に多様性と中央配置の指示を足し、CSS 3箇所を `contain` 系に変更し、確認画面では鉛筆の3D表示をマウントしないようにする（`frontend/app.js`）。対戦画面の鉛筆表示は変更しない。JSON スキーマ、再試行・フォールバック、画像生成のエラー処理は変更しない。

## Glossary

- **Bug_Condition (C)**: テーマが人型を示さないのに人型二足歩行の画像が生成される、または画像が表示枠に収まらず見切れる条件
- **Property (P)**: 生き物の種類と体型が `description` と画像プロンプトに反映され、画像全体が枠内に表示されること
- **Preservation**: JSON 形式、再試行とフォールバック、画像失敗時の動作、画像未生成時の既定表示など、修正で変えない挙動
- **build_prompt**: `backend/app/image.py` の関数。`Pencil` から画像生成用の英語プロンプトを組み立てる
- **SYSTEM_PROMPT**: `backend/app/ai.py` の定数。バトエン生成時の AI への指示文
- **REVISE_PROMPT**: `backend/app/ai.py` の定数。改造時の AI への指示文
- **.confirm-stage.has-art**: `frontend/styles.css` の確認画面の背景枠。`--art` に画像を指定する
- **.char-image**: 確認画面などで使う `<img>` 要素のスタイル
- **.avatar**: 対戦画面の一覧で使う円形の小さな画像枠（`.fighter-char-mini .avatar`）
- **PencilView**: `frontend/app.js` のクラス。六角形の鉛筆を three.js で描画し、`mount(container)` で canvas を指定の枠に追加する
- **pencilView / cpuView**: `PencilView` のインスタンス。`pencilView` は確認画面と対戦画面（プレイヤー側）で同じ canvas を共有し、`cpuView` は対戦画面の相手側に使う
- **stage-confirm**: 確認画面の画像枠（`#stage-confirm`、`.stage.confirm-stage`）

## Bug Details

### Bug Condition

次のいずれかで発生する。(a) テーマが人型を示さないのに、`description` と画像プロンプトが生き物の種類や体型を指定しないため、画像モデルが人型を描く。(b) 画像の縦横比と表示枠の縦横比が異なるのに、`cover` で拡大表示するため、はみ出した部分が切り落とされる。(c) 確認画面で `setPencil` が `pencilView.mount(stage-confirm)` を呼ぶため、鉛筆の3D canvas が背景のキャラクター画像に重なり、画像が隠れる。

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type GenerationRequest (theme, character, image, displayFrame)
  OUTPUT: boolean

  RETURN (NOT impliesHumanoid(input.theme) AND isHumanoidBiped(input.generatedImage))
      OR (input.image EXISTS AND cropped(input.image, input.displayFrame))
      OR (input.screen = Confirm AND pencil3DShown(input.displayFrame))
END FUNCTION
```

### Examples

- テーマ「炎」: 期待は炎をまとった獣や鳥などの多様なモンスター。実際は炎を持つ人型キャラクター。
- テーマ「深海」: 期待は魚型やクラゲ型。実際は人型の少年少女。
- 確認画面の枠が 1:1 でない場合: 期待は画像全体が見える。実際は上下または左右が切れる。
- 対戦画面の円形アバター(44px): 期待はキャラクター全体が見える。実際は中央だけが拡大されて切り抜かれる。
- 確認画面: 期待は鉛筆を表示せずキャラクター画像（未生成時は既定背景）のみ。実際は鉛筆の3D表示が画像の上に重なり、画像が隠れる。
- 画像生成モデルがキャラクターを端に寄せて描いた場合: 期待は余白つきで中央。実際は端が見切れる。
- 境界例（保持）: テーマ「勇者」では人型のキャラクターが生成される。

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- 人型を想起させるテーマでは、人型のキャラクターを生成できる
- `name`・`character`・`hp`・`faces`（6面、type と power の範囲）の JSON 形式
- AI 応答が解析できない、または呼び出しが失敗したときの1回再試行と、初期バトエン（生成時）または元のバトエン（改造時）へのフォールバック
- 改造時に、変更しない面をそのまま残すこと
- 画像生成の失敗やフィルタ除外で `ImageGenerationError` を返し、画像なしで続行できること
- 画像未生成時の確認画面の既定背景と、アバターの頭文字表示
- 1:1 の JPEG を要求し、保存せず表示すること
- 対戦画面（`stage-battle-player`、`stage-battle-cpu`）での六角形の鉛筆の3D表示、面の表示、転がし演出
- 確認画面の面の一覧、改造回数インジケーター（鉛筆の長さ）、改造入力の表示

**Scope:**
次の入力は修正の影響を受けない。
- 画像が存在しない表示（既定背景、頭文字アバター）
- 面（faces）の生成・改造ロジックと対戦ロジック
- 画像生成 API の呼び出しパラメータ（`aspect_ratio`、`output_format`、`negative_prompt`）
- 対戦画面の鉛筆マウント（`pencilView.mount(stage-battle-player)`、`cpuView.mount(stage-battle-cpu)`）と転がし演出

## Hypothesized Root Cause

1. **画像プロンプトが人型に寄る**: `build_prompt` の「a character」「cute, anime style」により、モデルが人型の萌えキャラクターを描きやすい。
   - 生き物の種類や体型の指定がない
   - 余白や全身表示の指定が「centered」だけで弱い
2. **AI 指示に多様性がない**: `SYSTEM_PROMPT` は「キャラクター」を作るとだけ指示し、`description` に種類・体型を書かせない。画像プロンプトは `description` を引用するため、人型前提の文が画像に直結する。
3. **CSS の `cover`**: `.confirm-stage.has-art` の `background-size: cover`、`.char-image` の `object-fit: cover`、`.avatar` の `center / cover` が、縦横比の差を切り落としで吸収する。
4. **画像モデルの端寄せ**: モデルがキャラクターを端に寄せて描く場合、CSS を直しても画像自体が見切れている。プロンプトで余白を指示する必要がある。
5. **確認画面での鉛筆のマウント**: `setPencil`（`frontend/app.js`）が `pencilView.mount(document.getElementById("stage-confirm"))` を呼ぶ。canvas は `alpha: true` で透過描画され、`.stage canvas` が枠全体（100%）を覆うため、`stage-confirm` の背景画像の上に鉛筆が重なる。
   - `pencilView` は対戦画面（`stage-battle-player`）と canvas を共有する。`mount` は一度マウントした枠を覚えているため、対戦後に確認画面へ戻る場合、canvas が対戦画面側に残る点にも注意が必要

## Correctness Properties

Property 1: Bug Condition - 多様なモンスター生成と画像の全体表示

_For any_ input where the bug condition holds (isBugCondition returns true), the fixed system SHALL 生成指示にモンスターの種類・体型の多様性を求める文言を含め、画像プロンプトに人型を強制する語を含めず `description` を反映し、キャラクター全体が余白つきで中央に描かれるよう指示し、画像を縦横比を保って枠内に全体表示する。確認画面では鉛筆の3D表示を表示せず、キャラクター画像（未生成時は既定背景）のみを表示する。

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7**

Property 2: Preservation - 既存の生成・表示挙動

_For any_ input where the bug condition does NOT hold (isBugCondition returns false), the fixed system SHALL produce the same result as the original system, preserving the JSON 形式、再試行とフォールバック、画像失敗時の `ImageGenerationError`、画像未生成時の既定表示、1:1 JPEG の要求、対戦画面の鉛筆の3D表示・面の表示・転がし演出、確認画面の面の一覧・改造回数インジケーター・改造入力の表示。

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `backend/app/ai.py`

**Constants**: `SYSTEM_PROMPT`, `REVISE_PROMPT`

**Specific Changes**:
1. **多様性の指示を追加**: `ルール:` に、キャラクターは人型に限らず、獣・鳥・爬虫類・昆虫・植物・無機物・幻獣など、テーマに合う多様なモンスターにする旨を書く。人型を想起させるテーマでは人型でよいと明記する。
2. **description の具体化**: `description` に生き物の種類、体型、特徴的な見た目（色、部位、模様）を具体的に書かせる。JSON のひな形の「短い説明」は「生き物の種類・体型・見た目の特徴」に変更する。
3. **改造時の整合**: `REVISE_PROMPT` のキャラクター更新ルールにも同じ方針を一文で足す。

**File**: `backend/app/image.py`

**Function**: `build_prompt`

**Specific Changes**:
4. **人型を強制しない語へ変更**: 「a character」を「a creature or monster」に近い中立語にし、`description` の生き物の種類と体型に従うよう指示する。「cute」「anime style」は残してもよいが、人型を連想させる語は足さない。
5. **中央配置と余白**: 「the whole body fully visible, centered with generous margin around, plain background」を加える。
6. **変更しないもの**: `generate_image` の body、`NEGATIVE_PROMPT`、エラー処理は変更しない。

**File**: `frontend/styles.css`

**Selectors**: `.confirm-stage.has-art`, `.char-image`, `.fighter-char-mini .avatar`

**Specific Changes**:
7. **確認画面の背景**: `background-size: cover` を `contain` に変更し、`background-repeat: no-repeat` を指定する。余白部分は既存のグラデーションとステージの背景色で埋める。
8. **`<img>`**: `.char-image` の `object-fit: cover` を `contain` に変更する。
9. **アバター**: `.avatar` の `center / cover` を `center / contain` に変更し、`no-repeat` を指定する。グラデーションは下地として残す必要があるため、画像を `background-image`、グラデーションを `background-color` 側に置く形で実装時に確認する。

**File**: `frontend/app.js`

**Functions**: `setPencil`、`PencilView`（`mount` の隣に `unmount` を追加）、対戦開始処理（`pencilView.mount(stage-battle-player)` を呼ぶ箇所）

**Specific Changes**:
10. **確認画面でマウントしない**: `setPencil` から `pencilView.mount(document.getElementById("stage-confirm"))` を削除する。`stage-confirm` には canvas が追加されず、背景のキャラクター画像（未生成時は既定背景）だけが見える。
11. **共有 canvas の取り外し**: `PencilView` に `unmount()` を追加する（canvas を親から外し、`this.mounted = null` にする）。確認画面を表示するとき（`setPencil` 内、または `show("screen-confirm")` の経路）に呼び、対戦後に確認画面へ戻っても canvas が残らないようにする。`mounted` が null の間は `idle` の `view.mounted` 判定で描画が止まり、`resize` も何もしない。
12. **鉛筆の状態更新の整理**: `setPencil` 内の `pencilView.setShave(reviseCount)` と `pencilView.showFace(1)` は、確認画面では見えない描画になるため削除してよい。対戦開始処理が `mount` の直後に `setShave(reviseCount)` と `showFace(1)` を呼んでいるので、対戦画面の見た目は変わらない。
13. **対戦画面は変更しない**: `pencilView.mount(stage-battle-player)`、`cpuView.mount(stage-battle-cpu)`、`roll`、`refreshViews`、`idle` は変更しない。確認画面の面の一覧（`renderFaces`）、改造回数インジケーター（`renderLength`）、改造入力、`setArt` も変更しない。
14. **HTML のコメント**: `frontend/index.html` の `#stage-confirm` 直前のコメント「3D鉛筆。背景に、生成したキャラクターのイラストを表示する」を、キャラクター画像のみを表示する旨に直す（任意）。

## Testing Strategy

### Validation Approach

修正前のコードで原因仮説を裏づける反例を集め、修正後に Bug Condition の改善と Preservation の維持を確認する。画像モデルの出力そのもの（人型かどうか）は自動テストできないため、プロンプト内容と CSS 値を検証対象とする。

### Exploratory Bug Condition Checking

**Goal**: 修正前のコードで、プロンプトと CSS が仮説どおりの欠陥を持つことを確認する。反証された場合は原因を再検討する。

**Test Plan**: `build_prompt` と `SYSTEM_PROMPT` の文字列、`styles.css` の該当ルールを検査するテストを書き、修正前コードで実行する。

**Test Cases**:
1. **画像プロンプトの中立性**: `build_prompt` の出力に人型を強制する語（例: humanoid, human, person, boy, girl）が含まれず、中立語と余白指示が含まれる（修正前は余白指示がなく失敗）
2. **生成指示の多様性**: `SYSTEM_PROMPT` に多様なモンスターの種類を求める文言がある（修正前は失敗）
3. **CSS の cover**: 対象3セレクタに `cover` が残っていない（修正前は失敗）
4. **境界例**: `description` が人型の説明でも `build_prompt` が `description` をそのまま含む（修正前も通る可能性がある）
5. **確認画面の鉛筆マウント**: `setPencil` を呼んだ後、`#stage-confirm` に canvas が含まれない（修正前は `mount` により canvas が追加されるため失敗）

**Expected Counterexamples**:
- `build_prompt` が「character」固定で、生き物の種類や余白の指示を含まない
- `SYSTEM_PROMPT` に多様性の指示がない
- 対象の CSS が `cover` を使っている
- `setPencil` が `stage-confirm` に鉛筆の canvas を追加し、画像に重なる
- 原因候補: プロンプト固定表現、AI 指示の不足、`cover` による切り抜き

### Fix Checking

**Goal**: Bug Condition を満たす入力で、修正後のシステムが期待どおり動くことを確認する。

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := fixedSystem(input)
  ASSERT NOT forcesHumanoid(result.imagePrompt)
     AND result.imagePrompt CONTAINS description AND marginInstruction
     AND SYSTEM_PROMPT requires diverse creature types
     AND fullyVisible(result.image, input.displayFrame)
     AND (input.screen = Confirm IMPLIES NOT pencil3DShown(input.displayFrame))
END FOR
```

### Preservation Checking

**Goal**: Bug Condition を満たさない入力で、修正後も元と同じ結果になることを確認する。

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT originalSystem(input) = fixedSystem(input)
END FOR
```

**Testing Approach**: 既存の pytest（`test_ai.py`、`test_image.py`）とプロパティテストを回帰テストとして使う。ランダムな `Pencil` を生成し、プロンプト変更後も JSON の検証、再試行、フォールバック、画像生成のリクエスト body とエラー処理が変わらないことを確認する。

**Test Plan**: 修正前コードで既存テストの通過を確認し、修正後も同じテストが通ることを確認する。

**Test Cases**:
1. **JSON 形式の維持**: 6面と type・power の範囲の検証が変わらない（`test_ai.py`）
2. **再試行とフォールバックの維持**: 解析失敗時に1回再試行し、初期バトエンまたは元のバトエンを返す
3. **画像リクエストの維持**: `aspect_ratio` が `1:1`、`output_format` が `jpeg`、失敗時に `ImageGenerationError`（`test_image.py`）
4. **未生成時の表示の維持**: 画像がないときの既定背景と頭文字アバターのルールが変わらない
5. **対戦画面の鉛筆表示の維持**: 対戦開始後、`stage-battle-player` に `pencilView` の canvas、`stage-battle-cpu` に `cpuView` の canvas が従来どおりマウントされ、`roll` で転がし演出が動く
6. **確認画面の他要素の維持**: 面の一覧、改造回数インジケーター、改造入力の表示が変わらない

### Unit Tests

- `build_prompt` が `name` と `description` を含み、人型を強制する語を含まず、余白と全身表示の指示を含む
- `SYSTEM_PROMPT` と `REVISE_PROMPT` に多様性の指示があり、JSON ひな形が維持されている
- `styles.css` の対象3セレクタが `contain` を使い、`cover` を使わない
- 確認画面で `setPencil` を呼んでも `#stage-confirm` に canvas がマウントされない（`PencilView.mount` の呼び出し先を検査する。three.js はスタブ化する）
- 対戦開始処理が `stage-battle-player` と `stage-battle-cpu` に従来どおりマウントする
- 対戦後に確認画面へ戻ったとき、`unmount` により `stage-confirm` に canvas が残らない

### Property-Based Tests

- 任意の `name` と `description` について、`build_prompt` の出力が両方を含み、人型を強制する語と余白指示の有無が一定である
- 任意の `Pencil` について、`generate_image` のリクエスト body の `aspect_ratio`・`output_format`・`negative_prompt` が不変である
- 任意の AI 応答（正常、不正 JSON、例外）について、再試行とフォールバックの結果が修正前と同じである

### Integration Tests

- ブラウザで確認画面を開き、鉛筆が表示されずキャラクター画像（未生成時は既定背景）だけが見えることを目視確認する。改造後の再表示でも同様に確認する
- ブラウザで「確認 → 対戦 → 確認」と遷移し、対戦画面では両側の鉛筆が表示され転がし演出が動き、確認画面に戻っても鉛筆が表示されないことを目視確認する
- API 経由のバトエン生成で、レスポンスの JSON 形式が変わらず、画像生成の失敗時も画像なしで続行できる
- ブラウザで確認画面を開き、縦長・横長・正方形の画像が枠内に全体表示されることを目視確認する
- 対戦画面の一覧で、円形アバターにキャラクター全体が表示され、画像なしのときは頭文字が表示される
