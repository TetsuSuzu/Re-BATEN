# 鉛筆を削る改造回数制限 Bugfix Design

## Overview

バックエンドは `revise_count` / `max_revise_count` を返し、上限超過時に 409 を返す。しかしフロントエンド (`frontend/app.js`) はこれらを一切使わず、確認画面の「残り3回」は固定、鉛筆の長さインジケーターも変化せず、上限到達後も「改造する」ボタンが有効なままになっている。さらにバックエンドでは、AI 呼び出しが失敗して元の鉛筆がフォールバックとして返っても `revise_count` が加算される。

修正方針は次の2点。

- フロントエンド: 生成・改造レスポンスの `revise_count` / `max_revise_count` を状態として保持し、残り回数表示、長さインジケーター、ボタン/入力欄の有効・無効を1つの描画関数で更新する。残り 0 のときは送信しない。
- バックエンド: AI 失敗（フォールバック）を呼び出し側が判別できるようにし、失敗時は `revise_count` を加算も保存もしない。HTTP ステータスは 200 のままとする（既存テスト `test_revise_keeps_pencil_when_ai_fails` を維持）。

## Glossary

- **Bug_Condition (C)**: 改造回数に関する状態が正しく反映されない、または消費すべきでない回数が消費される条件
- **Property (P)**: 残り回数が表示・インジケーター・ボタン状態に反映され、AI 失敗時は回数が消費されない挙動
- **Preservation**: 既存の改造 API 契約（200/404/409/422）、鉛筆内容の表示、対戦開始、画像生成の挙動
- **revise_count**: これまでに成功した改造回数（`backend/app/main.py` が保存・返却）
- **max_revise_count / MAX_REVISE_COUNT**: 改造の上限（3）。`backend/app/schemas.py` で定義
- **remaining**: 残り改造回数 = `max_revise_count - revise_count`
- **revise_pencil**: `backend/app/ai.py` の関数。AI で鉛筆を改造し、失敗時は元の鉛筆を返す
- **_ask_with_retry**: `backend/app/ai.py` の関数。最大2回試行し、失敗時は fallback を返す
- **setPencil / revise-btn handler**: `frontend/app.js` の確認画面描画・改造ボタン処理

## Bug Details

### Bug Condition

バグは次の場合に発生する。(a) フロントが生成/改造レスポンスを受け取っても残り回数状態を更新・描画しない。(b) 残り 0 でもボタンが有効で、リクエストが送信される。(c) 新規生成や別鉛筆の表示時に状態が初期化・再計算されない。(d) `revise_pencil` が失敗してフォールバックを返したのに `main.revise_pencil` が無条件に `revise_count += 1` する。

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type ReviseEvent
         { kind: "generate" | "revise_success" | "revise_at_limit" | "revise_ai_failed",
           response: { revise_count, max_revise_count } | null,
           uiState: { remainingText, lengthIndicator, reviseBtnDisabled, reviseInputDisabled },
           serverState: { revise_count } }

  IF input.kind IN ["generate", "revise_success"] THEN
    expectedRemaining := input.response.max_revise_count - input.response.revise_count
    RETURN input.uiState.remainingText != "残り" + expectedRemaining + "回"
           OR input.uiState.lengthIndicator != indicatorFor(expectedRemaining)
           OR input.uiState.reviseBtnDisabled != (expectedRemaining == 0)
           OR input.uiState.reviseInputDisabled != (expectedRemaining == 0)
  END IF

  IF input.kind == "revise_at_limit" THEN
    RETURN requestWasSentToServer(input)        // 409 を待たずに止めるべき
  END IF

  IF input.kind == "revise_ai_failed" THEN
    RETURN input.serverState.revise_count_after > input.serverState.revise_count_before
  END IF

  RETURN false
END FUNCTION
```

### Examples

- 1回目の改造成功: 期待は「残り2回」とインジケーター短縮。現状は「残り3回」のまま、インジケーター不変。
- 3回目の改造成功: 期待は「残り0回」、ボタンと入力欄が無効化。現状は有効のまま。
- 上限到達後に「改造する」をクリック: 期待はリクエスト非送信。現状は 409 を受けて toast で初めて通知される。
- 改造後に新しい鉛筆を生成: 期待は「残り3回」・満タン・ボタン有効。現状は前回状態が残りうる。
- AI 失敗（Bedrock 例外/不正 JSON が2回連続）: 期待は `revise_count` 不変（0 のまま）。現状は 1 に増える。
- エッジ: 上限直前（残り1）で AI が失敗 → 回数は消費されず、残り1回のまま再試行できる。

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- 残り 1 以上かつ指示が 1〜200 文字なら、AI で改造・保存し、更新後の鉛筆を返す（3.1）
- `revise_count` が上限の鉛筆への直接 API 呼び出しは 409 を返し、鉛筆を変更しない（3.2）
- 存在しない ID は 404、指示が空または 200 文字超は 422（3.3, 3.4）
- 新規生成は `revise_count` = 0、`max_revise_count` = 3 を返す（3.5）
- 上限到達後も対戦開始、画像生成、鉛筆表示ができる（3.6）
- 改造後に更新された面・名前・キャラクターが表示される（3.7）

**Scope:**
次の入力は本修正の影響を受けない。
- AI が成功した改造の鉛筆内容の保存・返却処理
- 画像生成 (`/image`)、対戦 (`/api/battles`) の API とフロント処理
- 生成時の AI フォールバック（`generate_pencil`）の挙動

## Hypothesized Root Cause

1. **フロントが応答メタデータを破棄している**: 生成ハンドラと改造ハンドラは `data.pencil` のみ `setPencil` に渡し、`data.revise_count` / `data.max_revise_count` を読まない。`index.html` の「残り3回」は静的テキストで、`pencil-length-fill` / `pencil-length-segments` を更新するコードが存在しない。（1.1, 1.2, 1.5）
2. **有効・無効制御と事前チェックがない**: `revise-btn` のクリックハンドラは入力が空かだけを検査し、残り回数を見ずに送信する。`disabled` を操作する処理もない。（1.3, 1.4）
3. **フォールバックと成功が区別できない**: `ai.revise_pencil` は失敗時に元の `Pencil` をそのまま返すため、`main.revise_pencil` は成功/失敗を判別できず無条件に `revise_count += 1` して保存する。（1.6）
4. **状態の初期化経路がない**: 生成ハンドラで残り回数を初期化する処理がなく、`setPencil` は鉛筆内容の描画だけを担当している。（1.5）

## Correctness Properties

Property 1: Bug Condition - 改造回数の反映と失敗時の非消費

_For any_ 入力で bug condition が真（生成/改造成功レスポンス後の UI 状態が `remaining = max_revise_count - revise_count` と不一致、上限での送信、または AI 失敗時の回数加算）の場合、修正後のシステムは次を満たす。残り回数表示を「残りN回」に更新し、長さインジケーターを残り回数に比例させ、remaining = 0 のとき改造ボタンと入力欄を無効化して送信しない。新規生成時は remaining = `max_revise_count` に初期化する。AI 呼び出しが失敗して鉛筆が変化しなかった場合は `revise_count` を加算も保存もしない。

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**

Property 2: Preservation - 既存の改造 API 契約と表示

_For any_ 入力で bug condition が偽の場合（残り 1 以上の AI 成功改造、上限での直接 API 呼び出し、不正 ID、不正な指示、新規生成、対戦・画像生成・鉛筆表示）、修正後のコードは元のコードと同じ結果を返し、ステータスコード、レスポンス形式、保存される鉛筆内容、`revise_count` の加算（成功時のみ +1）を保持する。

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `backend/app/ai.py`

**Function**: `_ask_with_retry`, `revise_pencil`

**Specific Changes**:
1. **失敗の可視化**: `_ask_with_retry` の内部ロジックを、失敗時に `None` を返す `_try_ask(system, prompt, invoke) -> Pencil | None` に切り出す。`_ask_with_retry` は `_try_ask(...) or fallback` として既存の挙動を維持する（`generate_pencil` は影響なし）。
2. **判別可能な改造関数**: `try_revise_pencil(pencil, instruction, invoke=None) -> Pencil | None` を追加し、失敗時は `None` を返す。既存の `revise_pencil` は `try_revise_pencil(...) or pencil` の薄いラッパーとして残し、既存の呼び出しとの互換性を保つ。

**File**: `backend/app/main.py`

**Function**: `revise_pencil`（エンドポイント）

**Specific Changes**:
3. **失敗時の非消費**: `ai.try_revise_pencil` を呼び、`None` なら保存せず `revise_count` を変更せずに、現在の鉛筆と現在の `revise_count` を 200 で返す。成功時のみ `revise_count += 1` して保存する。上限チェック（409）はAI呼び出しの前に維持する。

**File**: `frontend/app.js`

**Function**: 状態定義、生成ハンドラ、`revise-btn` ハンドラ、新規 `renderReviseState`

**Specific Changes**:
4. **状態の保持**: `let reviseCount = 0; let maxReviseCount = 3;` を追加する。
5. **描画関数**: `renderReviseState()` を追加し、`remaining = max - count` から次を更新する。`pencil-length-count` を `残りN回`、`pencil-length-fill` の幅を `remaining / max` の割合、`pencil-length-segments` を区切り数 `max` で描画、`revise-btn` と `revise-input` の `disabled` を `remaining <= 0`、無効時は入力欄の placeholder で上限到達を示す。
6. **レスポンス反映**: 生成ハンドラと改造ハンドラで `data.revise_count` / `data.max_revise_count` を状態に保存して `renderReviseState()` を呼ぶ。生成時は必ず初期化される（`revise_count` = 0 で満タン・有効）。
7. **事前チェック**: `revise-btn` ハンドラの冒頭で `maxReviseCount - reviseCount <= 0` なら `toast` で通知して送信せず return する。バックエンドの 409 は直接呼び出し対策として残す。

**File**: `frontend/styles.css`（必要な場合のみ）

8. **無効状態のスタイル**: `.revise` 内の `disabled` ボタン/入力欄が判別できる見た目を確認し、不足していれば追加する。

## Testing Strategy

### Validation Approach

まず未修正コードでバグを再現する反例を得て根本原因を確認し、その後、修正が正しく動作し既存挙動が維持されることを検証する。

### Exploratory Bug Condition Checking

**Goal**: 修正前に反例を得て、根本原因分析を確認または反証する。反証された場合は再仮説を立てる。

**Test Plan**: バックエンドは `TestClient` と `monkeypatch` で AI 呼び出しを差し替えて回数を検査する。フロントは DOM をスタブして `app.js` のハンドラを実行するか、手動確認手順で状態を検査する。未修正コードで実行して失敗を観察する。

**Test Cases**:
1. **AI 失敗時の非消費**: `bedrock_invoke` が常に例外を送出する状態で `/revise` を呼び、`revise_count` が 0 のままであることを検査する（未修正コードで失敗）
2. **AI 失敗の繰り返し**: AI 失敗を3回繰り返した後に成功する改造ができることを検査する（未修正コードでは409になり失敗）
3. **残り回数表示**: 改造成功のレスポンス後に `pencil-length-count` が「残り2回」になることを検査する（未修正コードで失敗）
4. **上限時のボタン無効化**: 残り 0 のとき `revise-btn` が `disabled` で、クリックしても `fetch` が呼ばれないことを検査する（未修正コードで失敗）

**Expected Counterexamples**:
- AI 失敗後に `revise_count` = 1 が返る
- 3回目の改造成功後も表示が「残り3回」でボタンが有効
- 考えられる原因: フロントがメタデータを使っていない、フォールバックと成功が区別できない、事前チェックがない

### Fix Checking

**Goal**: bug condition が真のすべての入力で、修正後の関数が期待どおりに動作することを検証する。

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := fixedBehavior(input)
  ASSERT expectedBehavior(result)
END FOR
```

ここで `expectedBehavior` は、UI が `remaining = max - count` と一致し、remaining = 0 なら送信されず、AI 失敗時は `revise_count` が変わらないことを表す。

### Preservation Checking

**Goal**: bug condition が偽のすべての入力で、修正後の結果が元の結果と同じであることを検証する。

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT originalFunction(input) = fixedFunction(input)
END FOR
```

**Testing Approach**: 回数の遷移はステートフルな入力空間を持つため、プロパティベーステストを推奨する。
- 多数の改造列（成功/失敗の組み合わせ、長さ）を自動生成できる
- 手動テストが見落とす境界（上限直前の失敗など）を捕捉できる
- 非バグ入力で挙動が変わらないことを強く保証できる

**Test Plan**: まず未修正コードで、成功改造・409・404・422・新規生成の挙動を観察し、その後それらを固定するプロパティテストを書く。

**Test Cases**:
1. **成功改造の加算維持**: AI 成功時に `revise_count` が +1 され、鉛筆内容が保存されることを観察し、修正後も同じことを検証する
2. **上限 409 の維持**: 成功改造3回の後の4回目が 409 で、鉛筆が変更されないことを観察し、維持を検証する
3. **404/422/生成初期値の維持**: 不正 ID、不正な指示、新規生成の `revise_count` = 0 / `max_revise_count` = 3 が変わらないことを検証する

### Unit Tests

- `ai.try_revise_pencil`: 成功時は新しい `Pencil`、例外/不正 JSON が2回続けば `None`
- `ai.revise_pencil`: 失敗時に元の鉛筆を返す（互換性）
- `POST /revise`: AI 失敗時は 200・`revise_count` 不変・保存されない
- `renderReviseState`: remaining = 3/2/1/0 で表示文言、インジケーター、`disabled` が正しい
- `revise-btn` ハンドラ: remaining = 0 で送信しない

### Property-Based Tests

- ランダムな成功/失敗列に対し、最終 `revise_count` = 成功回数（上限 3 でクランプ）であり、失敗は消費しない
- ランダムな `revise_count` ∈ [0, max] に対し、`renderReviseState` の remaining、幅、`disabled` が一貫する
- ランダムな指示文字列（長さ 0〜250）で 200/422 の境界が変わらない

### Integration Tests

- 生成 → 改造3回成功 → ボタン無効化 → 直接 API 呼び出しが 409 → 対戦開始が可能
- 改造途中で AI 失敗を挟み、回数が消費されず、残り回数表示が変わらない
- 改造後に新しい鉛筆を生成し、残り3回・満タン・ボタン有効に戻る
