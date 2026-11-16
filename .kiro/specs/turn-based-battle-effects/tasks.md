# Implementation Plan: ターン制バトル演出とエフェクト

## Overview

対戦画面（S-04）に、手番の区切りが見える演出と、攻撃・回復・ミスのエフェクトを追加する。変更範囲はフロントエンド（`frontend/`）のみで、バックエンドは変更しない。実装言語は JavaScript（既存のビルド工程なしのクラシックスクリプト）。

進め方は次のとおり。まず DOM に依存しない純粋ロジック（`frontend/battle-plan.js`）を作ってプロパティテストで固め、次に HTML/CSS/エフェクト関数を用意し、最後に `takeAction` を `planTurn` と `runPlan` に置き換えて配線する。

## Tasks

- [x] 1. テスト基盤と純粋ロジック（ロール応答）の実装
  - [x] 1.1 `frontend/` にテスト環境を追加する
    - `frontend/package.json` を新規作成し、devDependencies に `vitest`、`fast-check`、`jsdom` を追加する
    - テスト実行スクリプトは `vitest --run` とする（ウォッチモードは使わない）
    - テスト用ディレクトリ `frontend/tests/` を作り、サーバー式（`engine.resolve_turn` と同じ HP 計算）を写したオラクル関数とジェネレータを `frontend/tests/helpers.js` に用意する
    - アプリの実行には影響しないこと（`index.html` から参照しない）
    - _Requirements: 6.2_

  - [x] 1.2 `frontend/battle-plan.js` に `roll` 用の純粋ロジックを実装する
    - ブラウザでは `window.BattlePlan` に公開し、Node では `module.exports` で読み込めるようにする
    - `deriveHpSteps`：前HP・技・最終 HP から 2 段階の HP 遷移を導出する（プレイヤーは回復先行、CPU は被弾先行、`lo = (F > 0) ? 1 : 0`）
    - `planTurn(before, res, "roll")`：Player → CPU の `Phase` 列、Cutin 文言（「あなたのターン！」/「CPUのターン」）、`fx`、Floating_Number 文字列（`-D`、`+N`、`-0`、`+0`）、`finalHp`、`result`、`nextTurn` を返す
    - KO 時の CPU 手番の省略（`result` が `win` かつ最終 CPU HP が 0）と、両者 HP 0 の `draw` で両手番を見せる処理を入れる
    - `intensityOf(damage)`（20 以上は閃光面積係数 1.6・揺れ 12px、未満は 1.0・6px、0 は効果なし）と `estimateDuration(plan)` を実装する
    - HP は表示前に 0〜100 へ丸める。応答に `player.hp` / `cpu.hp` が無い場合は例外を投げる
    - _Requirements: 1.1, 1.2, 1.7, 2.1, 2.3, 2.4, 2.7, 3.3, 3.4, 3.5, 3.7, 4.2, 4.3, 4.5, 4.6, 5.3, 6.1, 6.2, 6.7, 7.1, 7.2, 7.4_

  - [ ]* 1.3 Property 1 のプロパティテストを書く
    - `frontend/tests/property1.test.js`
    - **Property 1: 最終HPはサーバー応答値と一致する**
    - **Validates: Requirements 6.1, 6.2**

  - [ ]* 1.4 Property 2 のプロパティテストを書く
    - `frontend/tests/property2.test.js`
    - **Property 2: HP遷移は範囲内で、各段の向きが導出ルールに従う**
    - 境界（前HP 95 に回復 20、前HP 10 に被弾 20 かつ回復 15、前HP 100）を生成範囲に含める
    - **Validates: Requirements 3.4, 4.3, 4.5, 4.6, 5.3**

  - [ ]* 1.5 Property 3 のプロパティテストを書く
    - `frontend/tests/property3.test.js`
    - **Property 3: Floating_Number はゲージの実際の動きと技の内容に一致する**
    - **Validates: Requirements 3.3, 3.7, 4.2, 4.5, 4.6, 5.3**

  - [ ]* 1.6 Property 4 のプロパティテストを書く
    - `frontend/tests/property4.test.js`
    - **Property 4: 手番の順序と、KO 時の CPU 手番の省略**
    - **Validates: Requirements 2.1, 7.1, 7.2, 7.4**

  - [ ]* 1.7 Property 5 のプロパティテストを書く
    - `frontend/tests/property5.test.js`
    - **Property 5: 手番ごとに Active_Highlight は 1 側以下、Cutin とバナーは同じ内容**
    - **Validates: Requirements 1.1, 1.2, 1.4, 1.5, 1.6, 1.7**

  - [ ]* 1.8 Property 6 のプロパティテストを書く
    - `frontend/tests/property6.test.js`
    - **Property 6: 計画の所要時間は上限内**
    - **Validates: Requirements 2.3, 2.4, 2.7**

  - [ ]* 1.9 Property 7 のプロパティテストを書く
    - `frontend/tests/property7.test.js`
    - **Property 7: 大ダメージほど強度が高い**
    - **Validates: Requirements 3.5, 3.7**

- [x] 2. コマンド応答（アイテム・交換・降参）からの導出
  - [x] 2.1 `planTurn` に `use_item` / `swap_pencil` / `surrender` を追加する
    - `frontend/battle-plan.js` を拡張する
    - 回復薬：`P1 = min(100, B.player + 30)`、Floating_Number は `+(P1 − B.player)`
    - パワーストーン：`fx.type = "none"`（Cutin とログのみ）
    - CPU 手番は前HPと最終 HP から逆算する（`dmgEff = P1 − F.player`、`healEff = F.cpu − B.cpu`）。どちらも 0 なら、ログ最終行に「強化」を含めば `none`、それ以外は `miss`。CPU の転がしは行わない（`rollFace = null`）
    - 降参は Effect なしで `result = "lose"`、鉛筆交換は CPU 手番なし
    - 応答に `player_hp` / `cpu_hp` が無い場合は例外を投げる
    - _Requirements: 2.2, 2.8, 4.4, 6.2, 6.7_

  - [ ]* 2.2 Property 8 のプロパティテストを書く
    - `frontend/tests/property8.test.js`
    - **Property 8: コマンド応答からの導出もサーバー最終 HP に着地する**
    - **Validates: Requirements 2.2, 4.4, 6.2**

- [x] 3. Checkpoint - 純粋ロジックの確認
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. 画面とエフェクトの実装
  - [x] 4.1 `frontend/index.html` を更新する
    - `#screen-battle` 内に `#effect-layer` を 1 つ追加する
    - `battle-plan.js` を `app.js` より前に `<script>` で読み込む
    - _Requirements: 8.3_

  - [x] 4.2 `frontend/styles.css` にエフェクトのスタイルを追加する
    - `#effect-layer`（`position:absolute; inset:0; pointer-events:none`、子要素も同様）
    - `.turn-cutin`（`.player` / `.cpu` の色分け）、Active_Highlight（`.active`）
    - Attack：`.fx-bolt`（`--dx` / `--dy`）、`.fx-flash`（赤、400 ms）、`.shake`（400 ms、振幅は強度で切り替え）
    - Heal：`.fx-sparkle`（緑、下から上）、Miss：灰色（`#808080`）の「MISS」と `.miss-wobble`（±8px、周期 100 ms、300 ms）
    - `.fx-float`（赤/緑、上へ移動、1000 ms）
    - `@media (prefers-reduced-motion: reduce)` で移動系アニメーションと transition を無効にする（色・文言は変えない）
    - _Requirements: 1.4, 1.5, 3.1, 3.2, 3.3, 3.5, 4.1, 5.1, 5.2, 8.1, 8.2, 8.3_

  - [x] 4.3 `frontend/app.js` にエフェクトの描画関数を追加する
    - `showCutin`（1200 ms 表示後に除去）、`setActive(side|null)`（両側の `.active` を外してから 1 側だけに付ける）
    - `playEffect(phase)`：攻撃・回復・ミス・`none` を再生し、当たったタイミング（開始から 500 ms 以内）で `hp` の各ステップを `setHp` に反映する
    - Floating_Number は `#effect-layer` と Fighter_Panel の `getBoundingClientRect()` から位置を計算し、1000 ms 後に除去する
    - Floating_Number、ログ、MISS、Cutin はすべて `textContent` で設定する（`innerHTML` を使わない）
    - Effect 終了後 500 ms 以内に子要素を `remove()` する。`sleep` と `withTimeout`（10 秒、`Promise.race`）を用意する
    - HP は `Math.max(0, Math.min(100, n))` で丸めてからゲージ幅に使う
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 3.1, 3.2, 3.3, 3.4, 3.6, 3.7, 4.1, 4.2, 4.3, 4.7, 5.1, 5.2, 5.3, 5.4, 6.1, 8.4, 8.7_

  - [ ]* 4.4 Property 9 のプロパティテストを書く
    - `frontend/tests/property9.test.js`（`jsdom` を使用）
    - **Property 9: 表示文字列は HTML として解釈されない**
    - **Validates: Requirements 8.7**

  - [x] 4.5 `runPlan` を実装し、`takeAction` に配線する
    - `takeAction` を、応答を受けて `planTurn` で計画を作り `runPlan` で再生する形に置き換える（鉛筆を転がす、回復薬などのコマンド、降参、交換のすべて）
    - `runPlan`：`setActive` → バナーと Cutin（同じ `phase.cutin`）→ ログ追加 → 鉛筆の転がし → 結果行 → `playEffect` → 間（GAP 500 ms、決着時は 800 ms）の順に進める。Cutin 中は転がしと Effect を開始しない
    - 再生中は `busy` を保ち、コマンドを無効にする。完了後 100 ms 以内に有効へ戻し、`turn-no` を更新し、`syncFinalHp` でサーバーの最終 HP に合わせる
    - 決着時は最後の Effect の 800 ms 後に `showResult`。待機中は入力を受け付けない。10 秒で Effect を打ち切り、最終 HP を反映して結果画面へ進む
    - Cutin 中に勝敗が確定した場合は、Cutin を消し、転がしと Effect を開始せず、ハイライトを消す
    - 失敗時（API 失敗、`planTurn` の例外、10 秒停止）は `toast` でエラー表示し、`battle` を書き換えず、`busy=false` にして 1 秒以内にコマンドを有効に戻す
    - `finally` で `#effect-layer` の子要素を全除去し、`setActive(null)` を呼ぶ
    - _Requirements: 1.3, 1.6, 1.8, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 7.1, 7.2, 7.3, 7.4, 7.5, 8.4, 8.5, 8.6_

  - [ ]* 4.6 例示テスト（ユニット）を書く
    - `frontend/tests/runplan.test.js`（`jsdom` とフェイクタイマー、`fetch` のモック）
    - Cutin の文言と 1200 ms、Cutin 中は転がしを開始しないこと
    - Player Effect → CPU Effect の順序と間（500 ms）、再生中のコマンド無効と完了後 100 ms 以内の有効化
    - 攻撃・回復・ミスで要素が生成され、時間経過後にすべて除去されること。ミス時に HP が変わらないこと
    - 降参と鉛筆交換で CPU 手番が出ないこと
    - `fetch` 失敗時に Cutin/Effect が出ず、HP・ターン・ログが前の値のままで、1 秒以内にコマンドが有効に戻ること
    - 決着時に 800〜1500 ms 後に S-05 へ遷移し、その間は入力を受け付けないこと。10 秒のタイムアウト
    - `styles.css` に `prefers-reduced-motion` の無効化宣言と、`#effect-layer` の `pointer-events: none` があること
    - _Requirements: 1.3, 2.1, 2.5, 2.6, 2.8, 2.9, 3.1, 4.7, 5.3, 7.3, 7.5, 8.1, 8.3, 8.4, 8.5, 8.6_

- [x] 5. Final checkpoint - すべてのテストを確認
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. CPU手番の「面X」の文字色を単色にする
  - ユーザーからの追加依頼。CPU手番の「面X」の文字色を、CPUのHPゲージの色（単色 #fb7185）にする。
  - [x] 6.1 `frontend/styles.css` の `#roll-result-cpu .roll-result-face` からグラデーション文字の指定（background、background-clip、-webkit-text-fill-color）を削除し、単色 `color: #fb7185` のみにする（プレイヤー側は変更しない）
    - プレイヤー側（`#roll-result-player` など）のスタイルは変更しない

- [x] 7. 強化エフェクトの追加（回復の色違い）
  - ユーザーからの追加依頼。強化（boost）技を Heal_Effect の色違い（オレンジ #fb923c）と「強化！」ラベルで表示する。パワーストーンなどアイテム使用では表示しない。
  - [x] 7.1 `frontend/battle-plan.js` に boost を追加する
    - `FxType` に `"boost"` を追加し、`fxTypeOf(moveType)` で技の type `boost` を `boost` へ写す
    - boost の Phase は `fx.magnitude = 0`、`hp = []`、`label = "強化！"`、Floating_Number なしにする（HP は動かさない）
    - `use_item` の CPU 手番の逆算で、`dmgEff = 0`、`healEff = 0` かつログ最終行に「強化」を含む場合を `none` から `boost` に変更する（それ以外は `miss` のまま）
    - `use_item` の Player 手番（回復薬は `heal`、パワーストーンは `none`）は `boost` にしない
    - `estimateDuration` が boost の Effect を 1500 ms 以内として扱うようにする
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.8_

  - [x] 7.2 `frontend/styles.css` に boost のスタイルを追加する
    - `.fx-sparkle.boost`（粒の色 `#fb923c`）と `.fx-float.boost`（文字色 `#fb923c`）を追加する。移動アニメーションは `.fx-sparkle` / `.fx-float` と共有する
    - `@media (prefers-reduced-motion: reduce)` の無効化対象に `.fx-sparkle.boost` と `.fx-float.boost` が含まれることを確認する（色と文言は変えない）
    - _Requirements: 9.1, 9.2, 9.5_

  - [x] 7.3 `frontend/app.js` の `playEffect` に `boost` 分岐を追加する
    - Heal_Effect と同じ粒（`div.fx-sparkle` × 8）を生成して `boost` クラスを付ける
    - `phase.label`（「強化！」）を `div.fx-float.boost` に `textContent` で設定し、actor の Fighter_Panel 付近に表示して 1000 ms 後に除去する
    - HP は変更しない。Effect は 1500 ms 以内に終え、終了後 500 ms 以内に粒とラベルを `remove()` する
    - Reduced_Motion でも同じ色と文言で表示する（粒は動かさない）
    - 依存：7.1（`boost` の Phase）と 7.2（CSS クラス）
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7_

  - [ ]* 7.4 Property 10 のプロパティテストを書く
    - `frontend/tests/property10.test.js`
    - **Property 10: 強化の Phase は HP を動かさず、アイテム使用では Player の強化は生成されない**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.8**

- [x] 8. 対戦画面の左右の高さを揃える
  - ユーザーからの追加依頼。説明文（`.char-desc` / `.fighter-char-mini .char-text`）が長いときにレイアウトが崩れ、自分側と CPU 側の高さが揃わない問題を直す。
  - [x] 8.1 `frontend/styles.css` を修正する（`frontend/index.html` はクラス構造が合わない場合に限り最小限の変更）
    - `.battle-hp-area` に `align-items: stretch` を指定し、列は `minmax(0, 1fr)` にする
    - `.battle-fighter` に `height: 100%` を指定し、縦方向の flex にして HP ゲージとステージの開始位置を左右で揃える
    - 説明文に行数制限（`-webkit-line-clamp`）、`overflow: hidden`、`text-overflow: ellipsis`、`overflow-wrap: anywhere` を指定し、HP ゲージとステージに重ならないようにする
    - 説明文を含む子要素に `min-width: 0` を指定し、左右の幅を同じに保つ
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5_

- [x] 9. ターン履歴エリアを最初からスクロールバーが出る高さにする
  - ユーザーからの追加依頼。バトルのターン履歴を表示するエリア（`#battle-log`、クラス `.log`）を、最初からスクロールバーが出るくらいの高さに調整する。現状は `max-height: 160px; overflow-y: auto;` のため、ログが溜まるまでスクロールバーが出ない。
  - [x] 9.1 `frontend/styles.css` の `.log` を修正する
    - `max-height` をやめ、固定の `height`（ログ数行分に相当する高さで、ログが空のときも内容が少ないときもスクロールバーが出る値）にする
    - `overflow-y: auto` を指定し、必要なら `scrollbar-gutter: stable` を加えて、最初からスクロールバーが見える状態にする
    - ログが空でも高さが変わらないこと
    - `appendLog` の挙動（`frontend/app.js`）は変更しない
    - 見た目のみの変更で、自動テストの対象外。実機で目視確認する
    - 依存：8.1（同じ `frontend/styles.css` を変更するため、後の wave に置く）
    - _Requirements: 11.1, 11.2, 11.3, 11.4_

## Notes

- `*` が付いたタスクはオプションで、MVP を急ぐ場合は省略できる
- 各タスクは要件の項番を参照しており、追跡できる
- チェックポイントで段階的に検証する
- プロパティテストは `fast-check` で 100 回以上実行し、各テストに `Feature: turn-based-battle-effects, Property N: …` のタグコメントを付ける
- Effect の見た目、CSS アニメーション、実機での通常設定と「視差効果を減らす」設定での確認は、自動テストの対象外で目視で行う
- 実行は `vitest --run` を使い、ウォッチモードは使わない

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3", "1.4", "1.5", "1.6", "1.7", "1.8", "1.9", "2.1", "4.1", "4.2", "6.1"] },
    { "id": 3, "tasks": ["2.2", "4.3"] },
    { "id": 4, "tasks": ["4.4", "4.5"] },
    { "id": 5, "tasks": ["4.6"] },
    { "id": 6, "tasks": ["7.1", "8.1"] },
    { "id": 7, "tasks": ["7.2"] },
    { "id": 8, "tasks": ["7.3", "7.4"] },
    { "id": 9, "tasks": ["9.1"] }
  ]
}
```
