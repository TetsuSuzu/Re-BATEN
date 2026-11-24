# キャラクターのテーマ反映 Bugfix Design

## Overview

ユーザーが入力したテーマ（例：「炎を操る猫」）が、キャラクターの名前・説明・画像に反映されないことがある。原因は、テーマが `ai.generate_pencil` の1回しか使われず、保存もされないことにある。画像生成と改造の時点では、テーマが失われている。

修正方針は次の4点である。

1. **テーマの保存**: テーマを、保存アイテムの `pencil` と同じ階層のキー `theme` として保存する。`Pencil` スキーマは変えない。
2. **生成プロンプト**: `SYSTEM_PROMPT` に、テーマの要素を `character.name` と `character.description` に含めるルールを1つだけ追加する。
3. **画像プロンプト**: テーマを英訳し、名前・説明の補足として `build_prompt` に加える。英訳は画像生成の時点で1回だけ行い、結果を保存して再利用する。
4. **改造プロンプト**: 保存したテーマを改造の AI 呼び出しに渡し、`REVISE_PROMPT` に「`character` はテーマに沿ったまま保つ」ルールを1つ追加する。

プロンプトは、`revert-monster-image-prompt` で戻した状態（9706b24 の直前）を土台にする。9706b24 で追加したモンスター多様性のルール、`モンスター名` の JSON 例、`creature or monster`、`Follow the type and body shape…`、`generous margin` は復活させない。

### 設計判断

#### 判断1: テーマの保存方法

| 案 | 内容 | 評価 |
|----|------|------|
| A | `Pencil` に `theme` フィールドを足す | `Pencil` は `BattleState`、CPU のプリセット、API レスポンスで共有されている。3.6（`pencil` の内容を変えない）に反する。CPU のプリセットにも値が必要になる。不採用 |
| B | 保存アイテムに `theme` を並べて保存する（採用） | `_save_pencil` が書く `{"pencil", "revise_count"}` に `theme` を足すだけでよい。DynamoDB は `body` を JSON 文字列で持つので、スキーマ変更や移行が要らない。旧アイテムは `item.get("theme")` が `None` になり、3.5 を満たす |
| C | 新しい保存キー（`theme#{id}`）を作る | 読み書きが2回になり、整合性の管理が増える。不採用 |

採用: **案B**。保存アイテムは次の形になる。

```
{"pencil": {...}, "revise_count": 0, "theme": "炎を操る猫", "theme_en": "a cat who controls fire"}
```

- `theme`: 入力された原文。生成時に保存する。改造では変更しない。
- `theme_en`: 画像生成時に作る英訳のキャッシュ。生成時は存在しない。

改造時に `_save_pencil` が `theme` と `theme_en` を消さないよう、保存関数は既存アイテムの値を引き継ぐ。

#### 判断2: 画像プロンプトの日本語テーマ

| 案 | 内容 | 評価 |
|----|------|------|
| 1 | 日本語テーマをそのまま入れる | 実装は最小である。ただし、現在の不具合の原因（日本語が弱く解釈される）が残る。1.2 の解決にならない可能性が高い |
| 2 | 生成時に Claude の JSON へ英語のフィールドを足す | JSON 形式が変わり、3.1 と `normalize_pencil` に影響する。生成時のプロンプトにも手を入れるため、9706b24 前の土台から離れる。不採用 |
| 3 | 画像生成の時点で、テーマだけを Claude で英訳する（採用） | 英訳の対象はテーマ（40文字以内）だけなので、呼び出しは短く速い。生成・改造のプロンプトと JSON 形式に影響しない。失敗しても日本語に戻せる |

採用: **案3**。方針は次のとおりである。

- 英訳は `POST /api/battle-pencils/{id}/image` で、`theme_en` が未保存の場合にだけ行う。結果は保存し、同じバトエンの2回目以降の画像生成では再利用する。
- 英訳の呼び出しが失敗した場合、または結果が空の場合は、日本語のテーマをそのまま使う。画像生成は止めない（3.4）。
- 名前と説明は、現在どおり日本語のまま渡す。`SYSTEM_PROMPT` の追加ルール（2.1）で、説明にテーマの要素が入るため、翻訳を増やさなくても、英語のテーマが画像の主題を支える。
- 英訳は1行・最大120文字に整える（改行と前後の空白を除き、超過分は切る）。
- `theme_en` はユーザーの入力から作られるので、画像モデルへのプロンプトにのみ使い、他の用途（コマンドの実行、保存キー）には使わない。

## Glossary

- **Bug_Condition (C)**: テーマが入力されているのに、キャラクターの生成・画像・改造のプロンプトにテーマが反映されない状態
- **Property (P)**: テーマがキャラクター名・説明・画像・改造に反映される振る舞い
- **Preservation**: `Pencil` の形、JSON 形式、ゲームバランスのルール、再試行とフォールバック、画像の形式と表示など、変えてはならない既存の振る舞い
- **テーマ**: ユーザーが `generate-btn` で入力する、1〜40文字の文字列（`ThemeIn.theme`）
- **theme_en**: テーマの英訳。画像プロンプトのために作る
- **`generate_pencil`**: `backend/app/ai.py`。テーマからバトエンを生成する
- **`revise_pencil`**: `backend/app/ai.py`。指示でバトエンを改造する
- **`build_prompt`**: `backend/app/image.py`。画像モデルに渡す英語のプロンプトを組み立てる
- **`_save_pencil` / `_load_pencil_meta`**: `backend/app/main.py`。バトエンの保存と読み出し
- **`revert-monster-image-prompt`**: 9706b24 の直前にプロンプトを戻す先行 spec。本 spec は、その作業が完了したことを前提とする

## Bug Details

### Bug Condition

テーマが入力された場合に、次のいずれかが起きるとバグである。

- 生成: `SYSTEM_PROMPT` に、テーマの要素を名前・説明に含めるルールがない。
- 画像: `build_prompt` がテーマを含まず、日本語の説明をそのまま使う。
- 改造: `revise_pencil` にテーマが渡らず、`character` がテーマから離れる。

**Formal Specification:**
```
FUNCTION isBugCondition(X)
  INPUT: X of type ThemedRequest (kind, theme, pencil, instruction)
  OUTPUT: boolean

  RETURN X.theme IS NOT EMPTY
     AND ( (X.kind = GenerateCharacter AND NOT instructsThemeAlignment(systemPromptUsed(X)))
        OR (X.kind = GenerateImage     AND NOT containsTheme(imagePromptUsed(X), X.theme))
        OR (X.kind = ReviseCharacter   AND NOT containsTheme(revisePromptUsed(X), X.theme)) )
END FUNCTION
```

### Examples

- テーマ「炎を操る猫」で生成する。現状は、名前が「ミケ丸」、説明が「元気な猫」のように炎の要素が抜けることがある。期待は、名前か説明に「炎」と「猫」の両方の要素が入る。
- 同じバトエンの画像を生成する。現状は、画像プロンプトに「炎」が入らず、ただの猫の絵になることがある。期待は、画像プロンプトに `a cat who controls fire` のような英訳が入る。
- 「AWSアーキテクト」を「もっと強く」と指示して改造する。現状は、`character` が汎用的な戦士に書き換わることがある。期待は、`character` がアーキテクトのまま保たれる。
- 修正前に保存されたバトエン（`theme` がない）で画像を生成する。期待は、テーマなしの従来のプロンプトで、エラーにならず画像が出る（3.5）。
- 英訳の呼び出しが失敗する。期待は、日本語のテーマをそのままプロンプトに入れて画像を生成する（エッジケース）。

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- `POST /api/battle-pencils` のレスポンスは `id`、`pencil`、`revise_count`、`max_revise_count` のままである。`Pencil` の内容は変えない（3.6）。
- `SYSTEM_PROMPT` と `REVISE_PROMPT` の既存ルール（faces は1〜6、type と power の範囲、変更しなかった面は残す、技名の付け直し）を保つ（3.1）。
- JSON の解析失敗・呼び出し失敗では1回再試行し、失敗時は初期バトエン（生成）または元のバトエン（改造）を返す（3.2）。
- 画像は 1:1 の JPEG で、ネガティブプロンプトを変えず、保存せずに data URL で返す（3.3）。
- 画像生成の失敗・フィルタ除外では `ImageGenerationError`（API は 502）を返す（3.4）。
- テーマが空または40文字超なら 422 を返す（3.7）。
- フロントエンドの画像表示と対戦画面は変えない（3.8）。

**Scope:**
次の入力は、この修正の影響を受けない。

- テーマがない（修正前に保存された）バトエンの画像生成と改造（プロンプトは従来と同じ）
- 対戦、コマンド、CPU のプリセット
- `Pencil` を使うすべての API のレスポンス

## Hypothesized Root Cause

調査で、次の原因が確認できている。

1. **テーマの喪失**: `create_pencil` は `ai.generate_pencil(body.theme)` を呼んだ後、テーマを捨てる。`_save_pencil` は `Pencil` と `revise_count` だけを保存する。画像生成と改造は、保存済みの `Pencil` しか読めない。
2. **生成ルールの欠落**: `SYSTEM_PROMPT` は「テーマから…作り」とだけ述べ、名前・説明にテーマの要素を含めるルールがない。モデルが汎用的な名前・説明を返す余地がある。
3. **画像プロンプトの言語**: `build_prompt` は英語の枠組みの中に日本語の名前・説明をそのまま入れる。Stable Image Core は英語を得意とするため、日本語部分が弱く解釈される可能性がある。ただし、これは仮説であり、探索テストと実画像の確認で確かめる。
4. **改造の文脈の欠落**: `revise_pencil` は現在の JSON と指示だけを渡す。`character` を維持するルールもないため、指示と無関係に `character` が書き換わることがある。

## Correctness Properties

Property 1: Bug Condition - テーマがキャラクターの名前・説明・画像・改造に反映される

_For any_ テーマが入力された要求で、バグ条件が成り立つ（isBugCondition が true を返す）場合、修正後のシステムは、(a) `SYSTEM_PROMPT` にテーマの要素を `character.name` と `character.description` に含めるルールを持ち、(b) 画像プロンプトにテーマ（英訳。英訳に失敗した場合は原文）を含め、(c) 改造の AI 呼び出しに保存したテーマと `character` を保つルールを渡し、(d) 生成時にテーマを保存する。かつ、9706b24 で追加したモンスター多様性の文言をプロンプトに含めない。

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**

Property 2: Preservation - テーマ反映以外の振る舞いは変わらない

_For any_ バグ条件が成り立たない入力（テーマがない旧データの画像生成・改造、対戦、コマンド、検証エラー、AI・画像生成の失敗など）で、修正後のシステムは修正前と同じ結果を返し、`Pencil` の形、JSON 形式、ゲームバランスのルール、再試行とフォールバック、画像の形式を保つ。

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**

## Fix Implementation

### Changes Required

前提: `revert-monster-image-prompt` の作業（`backend/app/ai.py`、`backend/app/image.py` の巻き戻し）を完了してから実施する。

**File**: `backend/app/main.py`

1. **保存関数**: `_save_pencil(pencil_id, pencil, revise_count=0, theme=None, theme_en=None)` とし、`theme` と `theme_en` が `None` でないときだけ、保存アイテムにキーとして加える。
2. **読み出し**: `_load_pencil_meta` は、鉛筆と改造回数に加えてテーマ（`item.get("theme")`、`item.get("theme_en")`）を返せるようにする。既存の呼び出し側が壊れないよう、新しい関数（例：`_load_item`）を足してもよい。
3. **`create_pencil`**: `_save_pencil(..., theme=body.theme)` で、テーマを保存する。
4. **`revise_pencil`**: 保存されたテーマを読み、`ai.revise_pencil(pencil, instruction, theme=theme)` に渡す。保存時は `theme` と `theme_en` を引き継ぐ。
5. **`create_pencil_image`**: テーマがあり `theme_en` が未保存なら、`ai.translate_theme(theme)` を呼び、結果を `theme_en` として保存する。`image.generate_image(pencil, theme=theme_en or theme)` を呼ぶ。テーマがなければ、従来どおり `theme=None` で呼ぶ。

**File**: `backend/app/ai.py`

1. **`SYSTEM_PROMPT`**: ルールに次の趣旨の1行を足す。「`character` の name と description に、テーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる。」9706b24 前の他の文言は変えない。
2. **`REVISE_PROMPT`**: 改造のルールに次の趣旨の1行を足す。「ユーザーの指示でキャラクターの見た目や設定を変える場合を除き、`character` はテーマに沿ったまま保つ。」
3. **`revise_pencil`**: 引数に `theme: str | None = None` を足す。テーマがあるときだけ、ユーザーメッセージの先頭に `テーマ：{theme}` の行を加える。テーマがなければ、メッセージは従来と同じにする。
4. **`translate_theme(theme, invoke=None) -> str | None`**: 新しい関数。専用の短いシステムプロンプト（「次の日本語のテーマを、画像生成用の短い英語の名詞句に訳す。訳だけを1行で出力する」の趣旨）で、既存の `bedrock_invoke` を呼ぶ。結果の前後の空白と改行を除き、120文字に切る。例外が起きた場合、または結果が空の場合は `None` を返す。再試行はしない。

**File**: `backend/app/image.py`

1. **`build_prompt(pencil, theme=None)`**: `theme` があるときだけ、名前・説明の後に `Theme: {theme}.` を差し込む。冒頭の文（`Illustration of a character for a 1990s Japanese battle pencil toy`）と、末尾のスタイル指定（`colorful, cute, anime style, centered, plain background`）は変えない（2.6）。`theme` がなければ、出力は従来と完全に同じにする。
2. **`generate_image(pencil, invoke=None, theme=None)`**: `theme` を `build_prompt` に渡す。それ以外（`aspect_ratio`、`output_format`、`negative_prompt`、エラー処理）は変えない。

**File**: `backend/tests/test_prompt_revert.py`

1. `revert-monster-image-prompt` の完全一致の検証を、本 spec の追加分（`SYSTEM_PROMPT` の1行、`REVISE_PROMPT` の1行、`build_prompt` の `Theme:` 句）を除いて同一であることの検証に置き換える。具体的には、9706b24~1 の文字列から追加行を取り除いた結果と一致することを確かめる。
2. 復活させてはならない文言（モンスター多様性のルール、`モンスター名`、`creature or monster`、`Follow the type and body shape`、`generous margin`）が含まれないことの検証は、そのまま残す。

## Testing Strategy

### Validation Approach

まず、修正前のコードで、テーマが反映されないことを示す反例を集める。次に、修正後のコードで、テーマが反映され、他の振る舞いが変わらないことを確かめる。AI の出力は非決定的なので、自動テストでは、AI に渡すプロンプトと、保存・受け渡しの経路を検証する。名前・説明の質は、実機で目視して確かめる。

### Exploratory Bug Condition Checking

**Goal**: 修正前のコードで、テーマが失われる箇所を確かめ、根本原因の仮説を確定する。

**Test Plan**: `invoke` を差し替えて、AI と画像モデルに渡されるプロンプトを記録するテストを書く。修正前のコードで実行し、失敗を観察する。

**Test Cases**:
1. **保存テスト**: テーマ付きで `POST /api/battle-pencils` を呼び、保存アイテムに `theme` があることを確かめる（修正前は失敗する）
2. **生成ルールテスト**: `SYSTEM_PROMPT` にテーマの要素を名前・説明に含めるルールがあることを確かめる（修正前は失敗する）
3. **画像プロンプトテスト**: 保存したテーマを使った画像生成で、画像モデルへのプロンプトにテーマが入ることを確かめる（修正前は失敗する）
4. **改造テスト**: 改造時の AI へのメッセージにテーマが入ることを確かめる（修正前は失敗する）
5. **旧データテスト**: `theme` のない保存アイテムで、画像生成と改造がエラーにならないことを確かめる（修正前も修正後も通る可能性がある）

**Expected Counterexamples**:
- 保存アイテムに `theme` がなく、画像と改造の経路にテーマが渡らない。
- 原因の候補: テーマの保存漏れ、プロンプトのルール欠落、画像プロンプトの言語。

### Fix Checking

**Goal**: バグ条件が成り立つ入力で、修正後の関数が期待どおりに動くことを確かめる。

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := fixedFunction(input)
  ASSERT instructsThemeAlignment(result.systemPrompt)
     AND containsTheme(result.imagePrompt, input.theme)
     AND containsTheme(result.revisePrompt, input.theme)
     AND NOT containsMonsterDiversityRules(result)
     AND storedTheme(input.pencilId) = input.theme
END FOR
```

### Preservation Checking

**Goal**: バグ条件が成り立たない入力で、修正後の関数が修正前と同じ結果を返すことを確かめる。

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT originalFunction(input) = fixedFunction(input)
END FOR
```

**Testing Approach**: 入力の領域を自動で広く試せる、プロパティベーステスト（Hypothesis。既に `backend/.hypothesis` がある）を使う。

**Test Plan**: 修正前のコードで、テーマなしの `build_prompt`、旧データの画像生成・改造、対戦、検証エラーの結果を観察する。その後、同じ結果が修正後も得られるテストを書く。

**Test Cases**:
1. **テーマなしのプロンプト保存**: `theme=None` の `build_prompt` の出力が、修正前と完全に同じであることを確かめる
2. **旧データの画像生成・改造**: `theme` がない保存アイテムで、エラーなしに動き、メッセージが従来と同じであることを確かめる
3. **レスポンスの形**: `POST /api/battle-pencils` とその改造のレスポンスのキーが変わらず、`pencil` に `theme` が入らないことを確かめる
4. **検証と失敗系**: 空・40文字超のテーマで 422、AI の失敗でのフォールバック、画像生成失敗での 502 が変わらないことを確かめる

### Unit Tests

- `SYSTEM_PROMPT` と `REVISE_PROMPT` に追加ルールがあり、モンスター多様性の文言がないこと
- `build_prompt` の `theme` あり・なしの出力（冒頭とスタイル指定が変わらないこと）
- `revise_pencil` のメッセージに、テーマがあるときだけ `テーマ：` の行が入ること
- `translate_theme` の整形（改行除去、120文字で切る）と、失敗・空の結果で `None` を返すこと
- `create_pencil_image` で、英訳の失敗時に日本語のテーマが使われること
- `theme_en` が1度保存されると、2回目の画像生成で英訳が呼ばれないこと

### Property-Based Tests

- 任意のテーマ（1〜40文字）で、生成後に保存されたテーマが入力と一致し、`pencil` のレスポンスに `theme` が含まれない
- 任意のテーマと任意の `Pencil` で、`build_prompt(pencil, theme)` がテーマを含み、スタイル指定を維持する
- 任意の `Pencil` で、`build_prompt(pencil, None)` が修正前の出力と一致する
- 任意の改造の指示で、改造後も保存された `theme` と `theme_en` が変わらない

### Integration Tests

- 生成、画像、改造、画像の順に API を呼び、各段階でテーマが AI と画像モデルに渡る（`invoke` を差し替えて確認）
- `theme` のない旧データを保存してから画像生成と改造を行い、エラーなしに完了する
- 英訳の呼び出しを失敗させて画像を生成し、日本語のテーマで画像が返る
- 実機の確認（自動化しない）: 「炎を操る猫」「AWSアーキテクト」などで、名前・説明・画像がテーマに沿い、キャラクターが魅力を保っていることを目視する
