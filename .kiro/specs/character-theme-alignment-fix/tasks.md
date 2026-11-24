# Implementation Plan

## 前提条件

- [x] 0. 前提: `revert-monster-image-prompt` の完了を確認する
  - `.kiro/specs/revert-monster-image-prompt/tasks.md` の全タスクが `[x]` であることを確認する
  - `git diff 9706b24~1 -- backend/app/ai.py backend/app/image.py` が空であることを確認する（`SYSTEM_PROMPT`、`REVISE_PROMPT`、`build_prompt` が 9706b24 の直前と同一）。未コミットの場合は、作業ツリーで確認する
  - `backend/tests/test_prompt_revert.py` を含むバックエンドの全テスト（`pytest`）が現状で通ることを確認し、ベースラインとして記録する
  - 満たされていない場合は、本 spec の作業を始めず、`revert-monster-image-prompt` を先に完了する
  - _Requirements: 2.5_

## 修正前のテスト

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - テーマがキャラクターの名前・説明・画像・改造に反映されない
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: AI は非決定的なので、`invoke` を差し替えて AI と画像モデルに渡るプロンプトを記録し、決定的な経路（保存・受け渡し・プロンプト文字列）に絞って検証する。テーマは hypothesis で 1〜40文字の任意の文字列を使う
  - 新規ファイル `backend/tests/test_theme_alignment.py` に作成する
  - 生成の保存（Bug Condition: kind = GenerateCharacter）: テーマ付きで `POST /api/battle-pencils` を呼んだ後、保存アイテムに `theme` があり入力と一致する
  - 生成ルール（Bug Condition: kind = GenerateCharacter）: `ai.SYSTEM_PROMPT` に、テーマの要素を `character.name` と `character.description` に含めるルールがある
  - 画像プロンプト（Bug Condition: kind = GenerateImage）: テーマ付きで保存したバトエンの `POST /api/battle-pencils/{id}/image` で、画像モデルへのプロンプトにテーマ（英訳、失敗時は原文）が入る。`image.build_prompt(pencil, theme=...)` がテーマを含み、冒頭の文と `colorful, cute, anime style, centered, plain background` を保つ
  - 改造メッセージ（Bug Condition: kind = ReviseCharacter）: テーマ付きで保存したバトエンの改造で、AI へのユーザーメッセージにテーマが入り、`ai.REVISE_PROMPT` に「`character` はテーマに沿ったまま保つ」ルールがある
  - 復活させない文言（Expected Behavior）: `モンスター名`、`creature or monster`、`Follow the type and body shape`、`generous margin`、モンスター多様性のルールが、どのプロンプトにも含まれない
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "保存アイテムに `theme` がない", "`build_prompt` にテーマ引数がない", "`revise_pencil` のメッセージにテーマが入らない")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - テーマ反映以外の振る舞い
  - **IMPORTANT**: Follow observation-first methodology
  - Observe on UNFIXED code: `backend/tests/` の既存テスト（`test_preservation.py`、`test_ai.py`、`test_image.py`、`test_engine.py`、`test_api.py`、`test_commands.py`、`test_prompt_preservation.py`、`test_prompt_revert.py`）の結果を記録する
  - Observe: `build_prompt(pencil)` の出力が `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background` と完全一致する
  - Observe: テーマのない（`theme` キーなしで保存した）バトエンで、画像生成と改造がエラーなしに動く。改造の AI メッセージに `テーマ：` の行がない
  - Observe: `POST /api/battle-pencils` のレスポンスのキーが `id`、`pencil`、`revise_count`、`max_revise_count` で、`pencil` に `theme` が入らない
  - Observe: 空または40文字超のテーマで 422、AI の失敗で `DEFAULT_PENCIL`（生成）または元のバトエン（改造）、画像生成の失敗で 502
  - Write property-based tests（`backend/tests/test_theme_alignment.py` に追加）:
    - 任意の `Pencil`（name と description は任意）で、`build_prompt(pencil)` と `build_prompt(pencil, theme=None)` が従来の文字列と一致する
    - 任意の `Pencil` で、`generate_image` の body の `aspect_ratio`、`output_format`、`negative_prompt` が変わらない
    - 任意の改造の指示で、テーマのない保存アイテムの改造が成功し、AI メッセージが従来と同じである
    - 任意のテーマ（1〜40文字）で、生成のレスポンスのキーが従来と同じで、`pencil` に `theme` を含まない
    - `SYSTEM_PROMPT` と `REVISE_PROMPT` が faces・type（attack / heal / miss / boost）・power・技名の付け直しの既存ルールを保つ
  - Verify tests PASS on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8_

## 修正

- [x] 3. Fix for theme not reflected in character name, description, image, and revision

  - [x] 3.1 Implement the fix in `backend/app/ai.py`
    - `SYSTEM_PROMPT`: ルールに「`character` の name と description に、テーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる」の1行を足す。他の文言は変えない
    - `REVISE_PROMPT`: ルールに「ユーザーの指示でキャラクターの見た目や設定を変える場合を除き、`character` はテーマに沿ったまま保つ」の1行を足す。他の文言は変えない
    - `revise_pencil(..., theme: str | None = None)`: テーマがあるときだけ、ユーザーメッセージの先頭に `テーマ：{theme}` の行を加える。テーマがなければメッセージは従来と同じにする
    - `translate_theme(theme, invoke=None) -> str | None` を新設する。専用の短いシステムプロンプトで既存の `bedrock_invoke` を呼び、結果の前後の空白と改行を除いて120文字に切る。例外または空の結果では `None` を返し、再試行はしない
    - 9706b24 で追加した文言（モンスター多様性、`モンスター名`）は復活させない
    - _Bug_Condition: isBugCondition(input) where input.kind IN {GenerateCharacter, ReviseCharacter} and input.theme IS NOT EMPTY_
    - _Expected_Behavior: instructsThemeAlignment(systemPrompt) AND containsTheme(revisePrompt, theme) from design_
    - _Preservation: JSON 形式、既存ルール、再試行とフォールバック（design の Preservation Requirements）_
    - _Requirements: 2.1, 2.4, 2.5, 3.1, 3.2, 3.5_

  - [x] 3.2 Implement the fix in `backend/app/image.py`
    - `build_prompt(pencil, theme=None)`: `theme` があるときだけ、名前・説明の後に `Theme: {theme}.` を差し込む
    - 冒頭の文（`Illustration of a character for a 1990s Japanese battle pencil toy`）と、末尾のスタイル指定（`colorful, cute, anime style, centered, plain background`）は変えない。`theme` がなければ出力は従来と完全に同じにする
    - `generate_image(pencil, invoke=None, theme=None)`: `theme` を `build_prompt` に渡す。`aspect_ratio`、`output_format`、`negative_prompt`、エラー処理は変えない
    - `creature or monster`、`Follow the type and body shape`、`generous margin` は復活させない
    - _Bug_Condition: isBugCondition(input) where input.kind = GenerateImage and input.theme IS NOT EMPTY_
    - _Expected_Behavior: containsTheme(imagePrompt, theme) from design_
    - _Preservation: 画像の形式（1:1 JPEG）、ネガティブプロンプト、`ImageGenerationError`_
    - _Requirements: 2.2, 2.5, 2.6, 3.3, 3.4, 3.5_

  - [x] 3.3 Implement the fix in `backend/app/main.py`
    - `_save_pencil(pencil_id, pencil, revise_count=0, theme=None, theme_en=None)`: `theme` と `theme_en` が `None` でないときだけ、保存アイテムのキーとして加える。`Pencil` スキーマ（`schemas.py`）は変えない
    - `_load_pencil_meta` を、テーマ（`item.get("theme")`、`item.get("theme_en")`）も返せるようにする。既存の呼び出し側が壊れる場合は、新しい関数（例：`_load_item`）を足す
    - `create_pencil`: `_save_pencil(..., theme=body.theme)` でテーマを保存する。レスポンスの形は変えない
    - `revise_pencil`: 保存されたテーマを `ai.revise_pencil(pencil, instruction, theme=theme)` に渡し、保存時に `theme` と `theme_en` を引き継ぐ
    - `create_pencil_image`: テーマがあり `theme_en` が未保存なら `ai.translate_theme(theme)` を呼び、結果を `theme_en` として保存する。`image.generate_image(pencil, theme=theme_en or theme)` を呼ぶ。テーマがなければ従来どおり `theme=None` で呼ぶ
    - `theme_en` は画像モデルへのプロンプトにだけ使い、コマンドの実行や保存キーには使わない
    - _Bug_Condition: isBugCondition(input) where input.theme IS NOT EMPTY and the theme is lost after generation_
    - _Expected_Behavior: storedTheme(input.pencilId) = input.theme from design_
    - _Preservation: API のレスポンスの形、テーマなしの旧データの動作、422 の検証_
    - _Requirements: 2.2, 2.3, 2.4, 3.2, 3.4, 3.5, 3.6, 3.7_

  - [x] 3.4 Update `backend/tests/test_prompt_revert.py`
    - **理由**: 現在の `test_build_prompt_matches_pre_9706b24` などは 9706b24~1 との同一性を前提にしている。本 spec の追加分（`SYSTEM_PROMPT` の1行、`REVISE_PROMPT` の1行、`build_prompt` の `Theme:` 句）を除いて同一であることの検証に置き換える
    - `test_build_prompt_matches_pre_9706b24`: `theme=None` のときの完全一致は残す。`theme` を渡したときは、`Theme: {theme}.` の句を取り除くと 9706b24~1 の文字列と一致することを検証するケースを追加する
    - `SYSTEM_PROMPT` と `REVISE_PROMPT`: 9706b24~1 の文字列から本 spec の追加行だけを加えたものと一致する（または追加行を取り除くと 9706b24~1 と一致する）ことを検証する。追加行は、テーマ反映のルールとして1行だけであることを確かめる
    - 復活させてはならない文言（`モンスター名`、`人型に限らず`、`人型に偏らせない`、`見た目が絵にできる`、`人型に寄せない`、`creature or monster`、`Follow the type and body shape`、`generous margin`）が含まれない検証は、そのまま残す
    - ファイルの docstring を、本 spec による追加分を除いて 9706b24~1 と同一であることの検証に改め、`**Validates: Requirements ...**` に本 spec の 2.5 を加える
    - `backend/tests/test_prompt_preservation.py` など、プロンプトの完全一致やシグネチャを前提とする既存テストがあれば、同様に追加分を除く形に改める（`ai.revise_pencil` と `image.generate_image` のモックのシグネチャ変更を含む）
    - `pytest backend/tests/test_prompt_revert.py` が通ることを確認する
    - _Requirements: 2.1, 2.4, 2.5, 2.6_

  - [x] 3.5 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - テーマがキャラクターの名前・説明・画像・改造に反映される
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [x] 3.6 Verify preservation tests still pass
    - **Property 2: Preservation** - テーマ反映以外の振る舞い
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix (no regressions)

## 追加テストと確認

- [x] 4. Add unit and integration tests
  - `backend/tests/test_theme_alignment.py` に、design の Unit Tests と Integration Tests を追加する
  - `translate_theme` の整形（改行除去、120文字で切る）と、失敗・空の結果で `None` を返すこと
  - `create_pencil_image` で、英訳の失敗時に日本語のテーマが使われ、画像が返ること
  - `theme_en` が1度保存されると、2回目の画像生成で英訳が呼ばれないこと
  - 生成、画像、改造、画像の順に API を呼び、各段階でテーマが AI と画像モデルに渡ること（`invoke` を差し替えて確認）
  - 改造後も、保存された `theme` と `theme_en` が変わらないこと
  - `theme` のない旧データを保存してから画像生成と改造を行い、エラーなしに完了すること
  - _Requirements: 2.2, 2.3, 2.4, 3.4, 3.5_

- [~] 5. 実機の確認（自動化しない）
  - 「炎を操る猫」「AWSアーキテクト」などのテーマで、名前・説明・画像がテーマに沿っていることを目視する
  - 改造を数回重ねても、`character` がテーマに沿っていることを確認する
  - キャラクターが `revert-monster-image-prompt` の目的である魅力（`colorful, cute, anime style`）を保っていることを確認する
  - 画像の表示と対戦画面が変わっていないことを確認する
  - _Requirements: 2.1, 2.2, 2.4, 2.6, 3.8_

- [~] 6. Checkpoint - Ensure all tests pass
  - バックエンドの全テスト（`pytest`）とフロントエンドのテスト（`npm test`）が通ることを確認する
  - Ensure all tests pass, ask the user if questions arise.
