# Implementation Plan

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - プロンプトが 9706b24~1 の内容と異なる
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: プロンプトは決定的な文字列なので、3種類のプロンプト（`SYSTEM_PROMPT`、`REVISE_PROMPT`、`build_prompt`）に絞る。`build_prompt` は任意の name と description（hypothesis）で検証する
  - 新規ファイル `backend/tests/test_prompt_revert.py` に作成する（9706b24~1 の期待値はテスト内に文字列で記述する）
  - `build_prompt(pencil)` が `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background` と完全一致する（Bug Condition: kind = GenerateImage）
  - `ai.SYSTEM_PROMPT` が `キャラクター名` と `短い説明` を含み、`モンスター名` と多様性・description 具体化のルールを含まない（Bug Condition: kind = GenerateCharacter）
  - `ai.REVISE_PROMPT` が「人型に寄せない」行を含まない（Bug Condition: kind = ReviseCharacter）
  - 補助確認として `git show 9706b24~1:backend/app/ai.py` と `git show 9706b24~1:backend/app/image.py` の内容と、現在の3つのプロンプトの差分を記録する
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "build_prompt は 'creature or monster' を含む", "SYSTEM_PROMPT は 'モンスター名' を含む")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - プロンプト文字列以外の挙動
  - **IMPORTANT**: Follow observation-first methodology
  - Observe on UNFIXED code: 既存の `test_preservation.py`、`test_ai.py`、`test_image.py`、`test_engine.py`、`test_api.py`、`test_commands.py`、`frontend/tests/pencil-mount-preservation.test.js` の結果を記録する（`pytest` と `npm test`）
  - Observe: `SYSTEM_PROMPT` と `REVISE_PROMPT` に faces・type（attack / heal / miss / boost）・power のルールと「変更した面の技名を付け直す」が残っている
  - Observe: `generate_image` の body が 1:1、JPEG、`NEGATIVE_PROMPT` を含み、失敗時は `ImageGenerationError` になる
  - Observe: 解析失敗時に1回再試行し、生成時は `DEFAULT_PENCIL`、改造時は元のバトエンを返す
  - Write property-based tests（`backend/tests/test_prompt_revert.py` に追加、または既存の保持テストに追記）:
    - 任意の name と description で、`build_prompt` の出力に name と description がそのまま含まれる
    - 任意の name と description で、`generate_image` の body の `aspect_ratio`、`output_format`、`negative_prompt` が変わらない
    - `SYSTEM_PROMPT` と `REVISE_PROMPT` が faces・type・power・技名の付け直しのルールを保つ
  - Verify tests PASS on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_

- [x] 3. Fix for monster-oriented prompts (revert to 9706b24~1)

  - [x] 3.1 Implement the fix
    - `backend/app/ai.py` の `SYSTEM_PROMPT`: JSON 例の `character` を `{ "name": "キャラクター名", "description": "短い説明" }` に戻す
    - `backend/app/ai.py` の `SYSTEM_PROMPT`: 「キャラクターは人型に限らず…」と「description には、種類・体型・色…」の2つのルールを削除する
    - `backend/app/ai.py` の `REVISE_PROMPT`: 「キャラクターは人型に限らないモンスターとして扱い…」の行を削除する
    - `backend/app/image.py` の `build_prompt`: 返す文字列を `"Illustration of a character for a 1990s Japanese battle pencil toy: "`、`"{pencil.character.name}. {pencil.character.description}. "`、`"colorful, cute, anime style, centered, plain background"` の連結に戻す（コメント行は変更しない）
    - `backend/tests/test_bug_condition.py`: `test_build_prompt_is_neutral_and_asks_full_body_with_margin`、`test_system_prompt_requires_diverse_monsters`、`test_revise_prompt_requires_diverse_monsters` を削除し、他のテストで使われなくなった定数（`DIVERSITY_KINDS` など）と import を整理する。CSS 検証3テストと `test_set_pencil_does_not_mount_pencil_view_on_confirm_stage` は残す
    - `git diff 9706b24~1 -- backend/app/ai.py backend/app/image.py` が空になることを確認する
    - _Bug_Condition: isBugCondition(X) where X.kind IN {GenerateCharacter, GenerateImage, ReviseCharacter}_
    - _Expected_Behavior: promptUsed'(X) = promptAt(9706b24~1, X.kind)_
    - _Preservation: CSS・確認画面と対戦画面の表示、JSON 形式とルール、再試行とフォールバック、画像リクエストのパラメーターとエラー処理を変更しない_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_

  - [x] 3.2 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - プロンプトが 9706b24~1 の内容に戻る
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - _Requirements: 2.1, 2.2, 2.3_

  - [x] 3.3 Verify preservation tests still pass
    - **Property 2: Preservation** - プロンプト文字列以外の挙動
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix (no regressions)

- [x] 4. Checkpoint - Ensure all tests pass
  - バックエンドの全テスト（`pytest`）とフロントエンドのテスト（`npm test`）が通ることを確認する
  - Ensure all tests pass, ask the user if questions arise.
