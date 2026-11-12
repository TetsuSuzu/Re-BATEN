# Implementation Plan

## Overview

鉛筆の改造回数制限バグの修正計画。探索テスト、保存テスト、バックエンド/フロントエンド修正、検証の順に進める。

## Tasks

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - 改造回数の反映と失敗時の非消費
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: Scope to concrete failing cases: AI 失敗（`bedrock_invoke` が常に例外）時の `/revise`、および AI 失敗を繰り返した後の改造
  - Backend (`backend/tests/test_api.py` など、`TestClient` と `monkeypatch`): `isBugCondition` の `revise_ai_failed` に対し、AI 失敗後も `revise_count` が加算されず 200 で現在の鉛筆が返ることを検査する
  - AI 失敗を3回繰り返した後に、AI 成功の改造が 409 にならず成功することを検査する
  - Frontend (DOM スタブまたは手動確認手順): 改造成功レスポンス後に `pencil-length-count` が「残り2回」になり、残り 0 で `revise-btn` / `revise-input` が `disabled` かつ `fetch` が呼ばれないことを検査する
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "AI 失敗後に revise_count = 1 が返る", "3回目成功後も『残り3回』でボタン有効")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - 既存の改造 API 契約と表示
  - **IMPORTANT**: Follow observation-first methodology
  - Observe on UNFIXED code: AI 成功の改造で `revise_count` が +1 され鉛筆内容が保存・返却される
  - Observe on UNFIXED code: 成功改造3回の後の4回目が 409 で鉛筆が変更されない
  - Observe on UNFIXED code: 存在しない ID は 404、指示が空または 200 文字超は 422、新規生成は `revise_count` = 0 / `max_revise_count` = 3
  - Write property-based tests (hypothesis など): ランダムな指示文字列（長さ 0〜250）で 200/422 の境界が不変、AI 成功のみの列で最終 `revise_count` = 成功回数（上限 3 でクランプ、超過は 409）
  - 上限到達後も対戦開始・画像生成・鉛筆表示ができることを検査する
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [x] 3. Fix for 改造回数制限の未反映と AI 失敗時の回数消費

  - [x] 3.1 Implement the backend fix (`backend/app/ai.py`, `backend/app/main.py`)
    - `ai.py`: `_ask_with_retry` の内部ロジックを失敗時に `None` を返す `_try_ask(system, prompt, invoke)` に切り出し、`_ask_with_retry` は `_try_ask(...) or fallback` として既存挙動を維持する
    - `ai.py`: `try_revise_pencil(pencil, instruction, invoke=None) -> Pencil | None` を追加し、`revise_pencil` は `try_revise_pencil(...) or pencil` の薄いラッパーとして残す
    - `main.py`: `/revise` で上限チェック（409）を AI 呼び出し前に維持し、`ai.try_revise_pencil` が `None` なら保存せず `revise_count` を変えずに 200 で現在の鉛筆と `revise_count` を返す。成功時のみ `revise_count += 1` して保存する
    - _Bug_Condition: isBugCondition(input) where input.kind = "revise_ai_failed" and revise_count_after > revise_count_before_
    - _Expected_Behavior: AI 失敗時は revise_count を加算も保存もせず 200 を返す (expectedBehavior from design)_
    - _Preservation: 成功時 +1、409/404/422、生成時の AI フォールバック (Preservation Requirements from design)_
    - _Requirements: 1.6, 2.6, 3.1, 3.2, 3.3, 3.4, 3.5_

  - [x] 3.2 Implement the frontend fix (`frontend/app.js`, 必要なら `frontend/styles.css`)
    - `let reviseCount = 0; let maxReviseCount = 3;` を追加する
    - `renderReviseState()` を追加し、remaining = max - count から `pencil-length-count`（「残りN回」）、`pencil-length-fill` の幅、`pencil-length-segments`（区切り数 max）、`revise-btn` / `revise-input` の `disabled`、無効時の placeholder を更新する
    - 生成ハンドラと改造ハンドラで `data.revise_count` / `data.max_revise_count` を状態に保存して `renderReviseState()` を呼ぶ（生成時は満タン・有効に初期化）
    - `revise-btn` ハンドラ冒頭で remaining <= 0 なら `toast` で通知して送信せず return する
    - `styles.css`: `.revise` 内の disabled ボタン/入力欄の見た目を確認し、不足していれば追加する
    - _Bug_Condition: isBugCondition(input) where input.kind IN ["generate", "revise_success", "revise_at_limit"]_
    - _Expected_Behavior: expectedBehavior(result) from design (表示・インジケーター・disabled が remaining と一致、上限では非送信)_
    - _Preservation: 鉛筆の面・名前・キャラクター表示、対戦開始、画像生成 (Preservation Requirements from design)_
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 3.6, 3.7_

  - [x] 3.3 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - 改造回数の反映と失敗時の非消費
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [x] 3.4 Verify preservation tests still pass
    - **Property 2: Preservation** - 既存の改造 API 契約と表示
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix (既存の `test_revise_keeps_pencil_when_ai_fails` を含む)

- [x] 4. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- タスク 1 は未修正コードで失敗することが期待結果。修正前にテストを変更しない。
- タスク 2 は未修正コードで成功することが期待結果。
- タスク 3.3 / 3.4 は新しいテストを書かず、タスク 1 / 2 のテストを再実行する。
