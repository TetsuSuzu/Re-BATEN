# Implementation Plan

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - 多様なモンスター生成と画像の全体表示
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: 画像モデルの出力は自動検証できないため、プロンプト文字列と CSS 値に対するプロパティとして記述する
  - `backend/tests/test_image.py` に追加: 任意の `name` と `description` について `build_prompt` の出力が `description` を含み、人型を強制する語（humanoid, human, person, boy, girl）を含まず、全身表示・中央・余白の指示を含む
  - `backend/tests/test_ai.py` に追加: `SYSTEM_PROMPT` と `REVISE_PROMPT` が多様なモンスターの種類（獣・鳥・爬虫類・昆虫・植物・無機物・幻獣など）と、`description` に種類・体型・見た目を書く指示を含む
  - CSS 検査テストを追加: `frontend/styles.css` の `.confirm-stage.has-art`、`.char-image`、`.fighter-char-mini .avatar` のルールに `cover` が残らず `contain` を使う
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests FAIL (this is correct - it proves the bug exists)
  - Document counterexamples found (例: `build_prompt` が「character」固定で余白指示を持たない、`SYSTEM_PROMPT` に多様性の指示がない、対象3セレクタが `cover` を使う)
  - Mark task complete when tests are written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - 既存の生成・表示挙動
  - **IMPORTANT**: Follow observation-first methodology
  - Observe: 既存の `test_ai.py`、`test_image.py`、`test_api.py` が修正前コードで通ることを確認する
  - Observe: `generate_image` のリクエスト body が `aspect_ratio=1:1`、`output_format=jpeg`、`NEGATIVE_PROMPT` を持ち、失敗時に `ImageGenerationError` を返す
  - Observe: AI 応答が正常・不正 JSON・例外の各場合に、1回再試行して初期バトエン（生成時）または元のバトエン（改造時）を返す
  - Write property-based tests (Hypothesis): 任意の `Pencil` について、`generate_image` の body の `aspect_ratio`・`output_format`・`negative_prompt` が観測値と一致する
  - Write property-based tests: 任意の AI 応答（正常、不正 JSON、例外）について、JSON 検証（6面、type と power の範囲）、再試行、フォールバック、改造時に変更しない面が残ることが観測値と一致する
  - `frontend/styles.css` の画像なし時の既定背景と頭文字アバターのルール、六角形の鉛筆の3D表示と背景の重ね表示のルールが変わらないことを検査する
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_

- [x] 3. Fix for モンスター生成の人型固定と画像の見切れ

  - [x] 3.1 Implement the fix
    - `backend/app/ai.py`: `SYSTEM_PROMPT` の `ルール:` に、人型に限らず獣・鳥・爬虫類・昆虫・植物・無機物・幻獣などテーマに合う多様なモンスターにする旨を追加する。人型を想起させるテーマでは人型でよいと明記する
    - `backend/app/ai.py`: `description` に生き物の種類・体型・見た目の特徴（色、部位、模様）を具体的に書かせ、JSON ひな形の「短い説明」を「生き物の種類・体型・見た目の特徴」に変更する
    - `backend/app/ai.py`: `REVISE_PROMPT` のキャラクター更新ルールに同じ方針を一文で追加する
    - `backend/app/image.py`: `build_prompt` の「a character」を「a creature or monster」に近い中立語に変更し、`description` の種類と体型に従う指示を入れる。人型を連想させる語は足さない
    - `backend/app/image.py`: 「the whole body fully visible, centered with generous margin around, plain background」を追加する。`generate_image` の body、`NEGATIVE_PROMPT`、エラー処理は変更しない
    - `frontend/styles.css`: `.confirm-stage.has-art` の `background-size: cover` を `contain` にし、`background-repeat: no-repeat` を指定する
    - `frontend/styles.css`: `.char-image` の `object-fit: cover` を `contain` に変更する
    - `frontend/styles.css`: `.fighter-char-mini .avatar` の `center / cover` を `center / contain` にし、`no-repeat` を指定する。グラデーションは下地として `background-color` 側などに残る形で実装時に確認する
    - _Bug_Condition: isBugCondition(input) where (NOT impliesHumanoid(input.theme) AND isHumanoidBiped(input.generatedImage)) OR (input.image EXISTS AND cropped(input.image, input.displayFrame))_
    - _Expected_Behavior: NOT forcesHumanoid(result.imagePrompt) AND result.characterDescription specifies creature type and body shape AND fullyVisible(result.image, input.displayFrame)_
    - _Preservation: JSON 形式、再試行とフォールバック、ImageGenerationError、画像未生成時の既定表示、1:1 JPEG の要求、3D 鉛筆と背景の重ね表示_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_

  - [x] 3.2 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - 多様なモンスター生成と画像の全体表示
    - **IMPORTANT**: Re-run the SAME tests from task 1 - do NOT write new tests
    - The tests from task 1 encode the expected behavior
    - When these tests pass, it confirms the expected behavior is satisfied
    - Run bug condition exploration tests from task 1
    - **EXPECTED OUTCOME**: Tests PASS (confirms bug is fixed)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [x] 3.3 Verify preservation tests still pass
    - **Property 2: Preservation** - 既存の生成・表示挙動
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from task 2 と既存の pytest 全体
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix (no regressions)
    - ブラウザで確認画面（縦長・横長・正方形の画像）と対戦画面の円形アバターを目視確認する

- [x] 4. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Write bug condition exploration test for confirm-screen pencil (確認画面の鉛筆表示)
  - **Property 1: Bug Condition** - 確認画面で鉛筆の3D表示を出さない
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: 確認画面で鉛筆の canvas がキャラクター画像に重なることを示す反例を得る
  - **Scoped PBT Approach**: 決定的なバグなので、`setPencil` を呼ぶ確認画面表示（任意の `reviseCount`・面構成）に範囲を絞る
  - Bug Condition: `input.screen = Confirm AND pencil3DShown(input.displayFrame)`（design.md の isBugCondition）
  - 検査方法: three.js をスタブ化し `frontend/app.js` の `setPencil` を実行する（Node 等の既存手段が無い場合は `app.js` のソースを検査する pytest で、`setPencil` 内に `pencilView.mount(...stage-confirm...)` が無いことを確認する）。どちらを採るかは実装時に既存のテスト構成を見て決める
  - 期待: `setPencil` 呼び出し後に `#stage-confirm` に canvas が含まれない（確認画面にはキャラクター画像または既定背景のみ）
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found (例: `setPencil` が `pencilView.mount(stage-confirm)` を呼び、`#stage-confirm` に canvas が追加される)
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.6, 2.7_

- [x] 6. Write preservation property tests for pencil mounting (BEFORE implementing fix)
  - **Property 2: Preservation** - 対戦画面の鉛筆表示と確認画面の他要素
  - **IMPORTANT**: Follow observation-first methodology
  - Observe: 対戦開始処理が `pencilView.mount(stage-battle-player)` と `cpuView.mount(stage-battle-cpu)` を呼び、`mount` の直後に `setShave(reviseCount)` と `showFace(1)` を呼ぶことを修正前コードで確認する
  - Observe: `roll`、`refreshViews`、`idle` の挙動と、確認画面の `renderFaces`、`renderLength`、改造入力、`setArt` の呼び出しが修正前コードで存在することを確認する
  - Write tests: 対戦開始後に `stage-battle-player` へ `pencilView` の canvas、`stage-battle-cpu` へ `cpuView` の canvas がマウントされ、`roll` で転がし演出が動く
  - Write tests: 任意の面構成・`reviseCount` で、確認画面の面の一覧、改造回数インジケーター、改造入力の表示が変わらない
  - Write test: 「確認 → 対戦 → 確認」の遷移後、確認画面に戻った時点で `#stage-confirm` に canvas が残らない（`unmount` 後の状態。この項目は修正前に失敗してよく、タスク 7.3 で通ることを確認する。修正前に通る項目と区別して記録する）
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: 対戦画面と確認画面の他要素に関するテストは PASS（baseline の確認）。遷移後に canvas が残らない項目は修正前に失敗してよい
  - Mark task complete when tests are written, run, and results are recorded
  - _Requirements: 3.8, 3.9_

- [x] 7. Fix for 確認画面での鉛筆3D表示の重なり

  - [x] 7.1 Implement the fix
    - `frontend/app.js`: `setPencil` から `pencilView.mount(document.getElementById("stage-confirm"))` を削除する
    - `frontend/app.js`: `setPencil` 内の `pencilView.setShave(reviseCount)` と `pencilView.showFace(1)` を削除する（対戦開始処理が `mount` の直後に同じ呼び出しを行うため、対戦画面の見た目は変わらない）
    - `frontend/app.js`: `PencilView` に `unmount()` を追加する（canvas を親から外し、`this.mounted = null` にする）
    - `frontend/app.js`: 確認画面を表示するとき（`setPencil` 内、または `show("screen-confirm")` の経路）に `pencilView.unmount()` を呼び、対戦後に確認画面へ戻っても canvas が残らないようにする。`mounted` が null の間は `idle` の描画と `resize` が何もしないことを確認する
    - `frontend/app.js`: `pencilView.mount(stage-battle-player)`、`cpuView.mount(stage-battle-cpu)`、`roll`、`refreshViews`、`idle`、`renderFaces`、`renderLength`、`setArt` は変更しない
    - `frontend/index.html`（任意）: `#stage-confirm` 直前のコメントを、キャラクター画像のみを表示する旨に直す
    - _Bug_Condition: isBugCondition(input) where input.screen = Confirm AND pencil3DShown(input.displayFrame)_
    - _Expected_Behavior: input.screen = Confirm IMPLIES NOT pencil3DShown(input.displayFrame)（確認画面にはキャラクター画像または既定背景のみ）_
    - _Preservation: 対戦画面の鉛筆の3D表示・面の表示・転がし演出、確認画面の面の一覧・改造回数インジケーター・改造入力_
    - _Requirements: 2.7, 3.8, 3.9_

  - [x] 7.2 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - 確認画面で鉛筆の3D表示を出さない
    - **IMPORTANT**: Re-run the SAME test from task 5 - do NOT write a new test
    - The test from task 5 encodes the expected behavior
    - Run bug condition exploration test from task 5
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - _Requirements: 2.7_

  - [x] 7.3 Verify preservation tests still pass
    - **Property 2: Preservation** - 対戦画面の鉛筆表示と確認画面の他要素
    - **IMPORTANT**: Re-run the SAME tests from task 6 - do NOT write new tests
    - Run preservation tests from task 6（遷移後に canvas が残らない項目も含む）と、既存の pytest 全体（`backend` ディレクトリ）
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - ブラウザで確認画面を開き、鉛筆が表示されずキャラクター画像（未生成時は既定背景）だけが見えることを目視確認する。改造後の再表示でも確認する
    - ブラウザで「確認 → 対戦 → 確認」と遷移し、対戦画面では両側の鉛筆が表示されて転がし演出が動き、確認画面に戻っても鉛筆が表示されないことを目視確認する
    - _Requirements: 2.7, 3.8, 3.9_

- [x] 8. Final checkpoint - Ensure all tests pass
  - タスク 5〜7 の追加分を含め、すべてのテストが通ることを確認する。疑問があればユーザーに確認する

## Notes

- 画像モデルの出力が人型かどうかは自動テストできないため、プロンプト文字列と CSS 値を検証対象とする
- 実行は `pytest`（`backend` ディレクトリ）を使い、ウォッチモードは使わない
- 確認画面と円形アバターの見え方は目視で確認する
- タスク 1〜4 は完了済みのため変更していない。鉛筆非表示（要件 1.6、2.7、3.8、3.9）の追加作業はタスク 5〜8 で扱う。最初の Checkpoint（タスク 4）は完了済みのまま残し、追加作業の最終確認としてタスク 8 を置いている

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1", "2"] },
    { "id": 1, "tasks": ["3.1"] },
    { "id": 2, "tasks": ["3.2", "3.3"] },
    { "id": 3, "tasks": ["4"] },
    { "id": 4, "tasks": ["5", "6"] },
    { "id": 5, "tasks": ["7.1"] },
    { "id": 6, "tasks": ["7.2", "7.3"] },
    { "id": 7, "tasks": ["8"] }
  ]
}
```
