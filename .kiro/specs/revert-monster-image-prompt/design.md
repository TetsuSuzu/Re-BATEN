# revert-monster-image-prompt Bugfix Design

## Overview

コミット 9706b24 で、キャラクター生成プロンプト（`SYSTEM_PROMPT`）、改造プロンプト（`REVISE_PROMPT`）、画像プロンプト（`build_prompt`）を「多様なモンスター向け」に変更した。変更前のプロンプトで生成したキャラクターの方が魅力的だったため、この3つのプロンプト文字列だけを 9706b24~1 の内容に戻す。

修正は `backend/app/ai.py` と `backend/app/image.py` の文字列リテラルの差し戻しに限る。あわせて、モンスター多様性を検証する `backend/tests/test_bug_condition.py` の3つのテストを削除する。CSS、フロントエンド、`presets.py` など、9706b24 の他の変更は維持する。

## Glossary

- **Bug_Condition (C)**: キャラクター生成、画像生成、改造のいずれかで、9706b24 以降のプロンプトが使われること
- **Property (P)**: 使われるプロンプトが 9706b24~1 時点のプロンプトと一致すること
- **Preservation**: プロンプト文字列以外の挙動（JSON 形式、再試行、フォールバック、画像リクエストのパラメーター、フロントエンド表示）が変わらないこと
- **SYSTEM_PROMPT**: `backend/app/ai.py` にある、バトエン生成用のシステムプロンプト
- **REVISE_PROMPT**: `backend/app/ai.py` にある、バトエン改造用のシステムプロンプト
- **build_prompt**: `backend/app/image.py` にある、画像生成用プロンプトを組み立てる関数
- **9706b24~1**: 9706b24 の直前のコミット。差し戻し先の基準

## Bug Details

### Bug Condition

プロンプトの変更が原因で、生成・改造・画像生成のすべてで、変更前より魅力に欠けるキャラクターが得られる。`SYSTEM_PROMPT` と `REVISE_PROMPT` はモンスター多様性と「人型に寄せない」ことを要求し、`build_prompt` は「creature or monster」と体型・全身表示の指示を加えている。

**Formal Specification:**
```
FUNCTION isBugCondition(X)
  INPUT: X of type PromptRequest (kind, theme, character, instruction)
  OUTPUT: boolean

  RETURN X.kind IN {GenerateCharacter, GenerateImage, ReviseCharacter}
         AND promptUsed(X) != promptAt(9706b24~1, X.kind)
END FUNCTION
```

現在のコードでは3種類のリクエストすべてがこの条件を満たす。

### Examples

- キャラクター生成: 現在の `SYSTEM_PROMPT` は `"name": "モンスター名"` と、多様性・description 具体化の2ルールを含む。期待は `"name": "キャラクター名"`、`"description": "短い説明"` で、2ルールなし。
- 画像生成: 現在は `Illustration of a creature or monster ...` で始まり、`Follow the type and body shape described above.` と `The whole body is fully visible, centered, with a generous margin around it.` を含む。期待は `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background`。
- 改造: 現在の `REVISE_PROMPT` は末尾に「人型に寄せない」行を含む。期待はこの行がないこと。
- 境界: `name` や `description` に任意の文字列が入っても、`{name}. {description}. ` の埋め込み形式は変わらない。

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- 画像を縦横比を保って枠内に収める CSS（`frontend/styles.css`）
- 確認画面で六角形の鉛筆の3D表示を出さない動作（`frontend/app.js`、`frontend/index.html`）
- 対戦画面の鉛筆の3D表示、面の表示、転がし演出
- `name`・`character`・`hp`・`faces` の JSON 形式と、faces・type・power に関するプロンプトのルール
- JSON 解析失敗時の1回再試行と、フォールバック（生成時は初期バトエン、改造時は元のバトエン）
- 画像リクエストのパラメーター（1:1、JPEG、`NEGATIVE_PROMPT`）と `ImageGenerationError` の扱い
- 画像未生成時の既定の背景と、アバターの頭文字表示

**Scope:**
次のプロンプト文字列以外は一切変更しない。
- `SYSTEM_PROMPT` の JSON 例の `character` 行と、末尾の2ルール
- `REVISE_PROMPT` 末尾の「人型に寄せない」行
- `build_prompt` の返す文字列

## Hypothesized Root Cause

原因は 9706b24 によるプロンプト文字列の変更であり、`git show 9706b24 -- backend/app/ai.py backend/app/image.py` の差分で確認済み。

1. **SYSTEM_PROMPT の変更**: `character` の JSON 例が `モンスター名` と「種類・体型・見た目の特徴が分かる短い説明」になり、多様性ルールと description 具体化ルールが追加された。
2. **REVISE_PROMPT の変更**: 「人型に限らないモンスターとして扱い…人型に寄せない。」の行が追加された。
3. **build_prompt の変更**: 「character」が「creature or monster」になり、2文が追加され、`centered` の位置が移動した。
4. **テストの固定化**: 3つのテストが新しいプロンプトを前提にしており、差し戻し後は失敗する。

## Correctness Properties

Property 1: Bug Condition - プロンプトが 9706b24~1 の内容に戻る

_For any_ プロンプトリクエスト（キャラクター生成、画像生成、改造）where the bug condition holds (isBugCondition returns true), the fixed code SHALL 9706b24~1 と同一のプロンプトを使う。具体的には、`SYSTEM_PROMPT` が `キャラクター名` と `短い説明` の JSON 例を持ち多様性・具体化ルールを含まないこと、`REVISE_PROMPT` が「人型に寄せない」行を含まないこと、`build_prompt(pencil)` が `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background` を返すこと。

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 2: Preservation - プロンプト文字列以外の挙動が変わらない

_For any_ input where the bug condition does NOT hold (isBugCondition returns false), the fixed code SHALL produce the same result as the original code, preserving the CSS の画像表示、確認画面と対戦画面の鉛筆表示、JSON 形式とルール、再試行とフォールバック、画像リクエストのパラメーターとエラー処理、画像未生成時の表示。

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `backend/app/ai.py`

**Specific Changes**:
1. **SYSTEM_PROMPT の JSON 例**: `"character": { "name": "モンスター名", "description": "種類・体型・見た目の特徴が分かる短い説明" }` を `"character": { "name": "キャラクター名", "description": "短い説明" }` に戻す。
2. **SYSTEM_PROMPT のルール**: 「キャラクターは人型に限らず…」と「description には、種類・体型・色…」の2行を削除する。
3. **REVISE_PROMPT**: 「キャラクターは人型に限らないモンスターとして扱い…」の行を削除する。

**File**: `backend/app/image.py`

**Function**: `build_prompt`

**Specific Changes**:
4. **画像プロンプト**: 返す文字列を次の3つの f 文字列連結に戻す。コメント行は変更しない。
   - `"Illustration of a character for a 1990s Japanese battle pencil toy: "`
   - `"{pencil.character.name}. {pencil.character.description}. "`
   - `"colorful, cute, anime style, centered, plain background"`

**File**: `backend/tests/test_bug_condition.py`

**Specific Changes**:
5. **テスト削除**: `test_build_prompt_is_neutral_and_asks_full_body_with_margin`、`test_system_prompt_requires_diverse_monsters`、`test_revise_prompt_requires_diverse_monsters` を削除する。削除で未使用になる定数（`DIVERSITY_KINDS` など）や import（`ai`、`image`、`hypothesis` など）は、他のテストで使われていなければ整理する。CSS 検証（`test_confirm_stage_has_art_uses_contain`、`test_char_image_uses_contain`、`test_fighter_avatar_uses_contain`）と `test_set_pencil_does_not_mount_pencil_view_on_confirm_stage` は残す。

実装時は、差分を `git show 9706b24 -- backend/app/ai.py backend/app/image.py` と突き合わせ、`git diff 9706b24~1 -- backend/app/ai.py backend/app/image.py` が空になることを確認する。

## Testing Strategy

### Validation Approach

差し戻しなので、新しいプロンプトの内容を確認するテストを書くのではなく、(1) 現在のコードで3つのプロンプトが 9706b24~1 と異なることを確認し、(2) 修正後に一致することと、プロンプト以外が変わらないことを確認する。

### Exploratory Bug Condition Checking

**Goal**: 修正前に、3つのプロンプトが 9706b24~1 と異なることを示す。異なっていなければ、原因の仮説を見直す。

**Test Plan**: `git show 9706b24~1:backend/app/ai.py` と `git show 9706b24~1:backend/app/image.py` の内容と、現在の `ai.SYSTEM_PROMPT`、`ai.REVISE_PROMPT`、`image.build_prompt` の出力を比較する。修正前のコードで実行して差分を確認する。

**Test Cases**:
1. **SYSTEM_PROMPT 比較**: 現在の値が 9706b24~1 の値と異なる（修正前は失敗）
2. **REVISE_PROMPT 比較**: 現在の値が 9706b24~1 の値と異なる（修正前は失敗）
3. **build_prompt 比較**: 代表的な name と description で、現在の出力が 9706b24~1 の出力と異なる（修正前は失敗）
4. **ルール行の有無**: 現在の `SYSTEM_PROMPT` に多様性ルールが含まれる（修正前は含まれる）

**Expected Counterexamples**:
- 3つのプロンプトが 9706b24~1 の文字列と一致しない
- 原因は上記の文字列変更で、それ以外にない

### Fix Checking

**Goal**: プロンプトが 9706b24~1 と一致することを確認する。

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := promptUsed_fixed(input)
  ASSERT result = promptAt(9706b24~1, input.kind)
END FOR
```

### Preservation Checking

**Goal**: プロンプト文字列以外が変わらないことを確認する。

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT originalFunction(input) = fixedFunction(input)
END FOR
```

**Testing Approach**: 既存のテスト（`test_preservation.py`、`test_ai.py`、`test_image.py`、`test_engine.py`、`test_api.py`、`test_commands.py`、`frontend/tests/pencil-mount-preservation.test.js`）を修正前に実行して通ることを確認し、修正後も同じ結果になることを確認する。ランダムな name と description を使う性質テストで、`build_prompt` に name と description がそのまま含まれることも確認する。

**Test Plan**: 修正前のコードで既存テストの結果を記録し、修正後に同じ結果であることを確認する。

**Test Cases**:
1. **JSON 形式とルールの保持**: `SYSTEM_PROMPT` と `REVISE_PROMPT` に faces・type・power のルールと「変更した面の技名を付け直す」が残っている
2. **再試行とフォールバック**: 解析失敗時に1回再試行し、生成時は `DEFAULT_PENCIL`、改造時は元のバトエンを返す
3. **画像リクエスト**: body が 1:1、JPEG、`NEGATIVE_PROMPT` を含み、失敗時は `ImageGenerationError`
4. **CSS とフロントエンド**: `contain` の指定が残り、確認画面に鉛筆の3D表示をマウントしない

### Unit Tests

- `build_prompt` が、既知の name と description に対して 9706b24~1 と同じ文字列を返す
- `SYSTEM_PROMPT` が `キャラクター名`、`短い説明` を含み、`モンスター名` と多様性ルールを含まない
- `REVISE_PROMPT` が「人型に寄せない」を含まない
- 削除した3テスト以外の `test_bug_condition.py` のテストが通る

### Property-Based Tests

- 任意の name と description で、`build_prompt` が `Illustration of a character for a 1990s Japanese battle pencil toy: {name}. {description}. colorful, cute, anime style, centered, plain background` と完全に一致する
- 任意の name と description で、`generate_image` の body の `aspect_ratio`、`output_format`、`negative_prompt` が変わらない

### Integration Tests

- `/api` の生成・改造フローで、スタブの invoke に渡される system プロンプトが 9706b24~1 の `SYSTEM_PROMPT`、`REVISE_PROMPT` と一致する
- 画像生成フローで、スタブの invoke に渡される `prompt` が 9706b24~1 の形式である
- バックエンドの全テスト（`pytest`）とフロントエンドのテスト（`npm test`）が通る
