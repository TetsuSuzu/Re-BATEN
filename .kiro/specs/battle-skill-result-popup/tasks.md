# Implementation Plan: battle-skill-result-popup

## Overview

Turn_Cutin を廃止し、技発動結果を Skill_Result_Popup として Effect_Layer に表示する。Skill_Result_Area は廃止する。変更は `frontend/` の `battle-plan.js`、`app.js`、`index.html`、`styles.css` に閉じる。ポップアップは Actor_Pencil の上方に置き、`.battle-stages` の上側に Popup_Slot（余白）を設ける。実装言語は JavaScript で、テストは vitest、fast-check、jsdom を使う。計画層（純粋関数）から先に作り、描画層、HTML/CSS の順に進める。

## Tasks

- [x] 1. 計画層（battle-plan.js）に表示モデルを追加する
  - [x] 1.1 定数と純粋関数を追加する（`popupPlacementOf` を Desk_Center 中央配置の設計に合わせて修正する）
    - `SKILL_POPUP_MS`（2200）、`POPUP_TIMEOUT_MS`（5000）、`UNKNOWN_TEXT`、`ACTOR_LABEL` を追加する。既に 1200 で入っている場合は 2200 に直す
    - `effectText`、`skillPopupOf`、`popupPlacementOf` を実装し、公開 API に加える。旧 `popupTopOf` は削除する
    - `popupPlacementOf({ deskRect, hpAreaRect, stagesRect, popupWidth, popupHeight, margin })` は、矩形を `{ left, top, right, bottom }`（同一のビューポート座標）で受け取る。`deskRect` は `.desk-bg` の矩形。Actor と鉛筆の矩形は入力に含めない
    - `width = max(0, min(popupWidth, deskW - 2 * margin, stagesRect の幅))`、`height = max(0, min(popupHeight, deskH - 2 * margin, stagesRect の高さ))`（`deskW`・`deskH` は `deskRect` の幅・高さ）を求める
    - 中心を Desk_Center（`deskRect` の水平・垂直の中央）に一致させ、`leftV = centerX - width / 2`、`topV = centerY - height / 2` とし、Battle_Stages 座標 `{ left: leftV - stagesRect.left, top: topV - stagesRect.top, width, height }` を返す
    - `hpAreaRect` は各側の `.battle-fighter` パネルではなく、HP_Area（`.battle-hp-area`）全体の矩形とする。`deskRect` が `stagesRect` の内側にあり `hpAreaRect` と重ならないことを前提とし、前提が崩れた入力は補正しない。鉛筆との重なりは許容する
    - 面番号は 1 以上の整数のときだけ `面{n}`、技名は空でない文字列のときだけ採用し、それ以外は「不明」にする
    - damage と heal は `Math.max(0, Math.trunc(n))` に丸め、数値以外は 0 とする
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.9, 2.11, 3.2, 5.2_

  - [ ]* 1.2 Write property test for effectText
    - **Property 3: 効果文言の対応**
    - **Validates: Requirements 2.3, 2.4, 2.5, 2.6**

  - [ ]* 1.3 Write property test for skillPopupOf completeness
    - **Property 4: 表示モデルの完全性**
    - **Validates: Requirements 2.2, 3.2**

  - [ ]* 1.4 Write property test for missing-value fallback
    - **Property 5: 欠損は「不明」で補う**
    - **Validates: Requirements 2.11**

  - [ ]* 1.5 Write property test for popupPlacementOf
    - **Property 9: 配置は Desk_Center に中心を置き、`.desk-bg` と Battle_Stages 内に収まり、HP_Area と重ならない**
    - `deskRect`、`hpAreaRect`（HP_Area 全体）、`stagesRect`、ポップアップ寸法、margin を生成する（前提：`deskRect` が `stagesRect` の内側にあり、`hpAreaRect` と重ならない。ポップアップ寸法が `deskRect` より小さい、等しい、大きい場合をすべて含む）
    - (a) 中心が `deskRect` の中心に水平・垂直とも一致する、(b) 幅が `min(popupWidth, deskW - 2×margin, stagesRect の幅)`、高さが `min(popupHeight, deskH - 2×margin, stagesRect の高さ)`（いずれも 0 以上）である、(c) 矩形が `deskRect` と `stagesRect` の上下左右の境界内に収まる、(d) `hpAreaRect` と間隔 0px 以上で重ならない、を確かめる。入力に Actor も鉛筆も含まないので、player と cpu で位置と寸法が同一になる
    - **Validates: Requirements 2.1, 3.2, 5.2**

- [x] 2. Phase の形と所要時間見積もりを更新する
  - [x] 2.1 planRoll と planCommand から cutin と rollRow を削除する
    - Roll_Phase に `skillPopup: skillPopupOf(actor, r)` を持たせる
    - `planCommand` の Phase は `skillPopup: null` とする
    - `CUTIN_MS` と `CUTIN_TEXT` を削除する
    - CPU の HP が 0 になる場合、CPU の Phase を作らない既存の挙動を保つ
    - _Requirements: 1.3, 2.1, 3.1, 3.5, 6.1, 6.2, 6.3_

  - [x] 2.2 estimateDuration を更新し、GAP_MS を 50 にする（ポップアップ時間は 2200ms）
    - 各 Phase の時間を `rollFace ? ROLL_MS : 0`、`skillPopup ? SKILL_POPUP_MS : 0`（2200）、`EFFECT_MAX_MS`、間（最後で決着なら `ENDING_DELAY_MS`、それ以外は `GAP_MS`）の合計にする
    - `ENDING_DELAY_MS`（700）は変えない
    - _Requirements: 1.4, 1.5_

  - [ ]* 2.3 Write property test for no cutin in plans
    - **Property 1: 計画に Turn_Cutin が含まれない**
    - **Validates: Requirements 1.3**

  - [ ]* 2.4 Write property test for estimateDuration
    - **Property 2: 所要時間の見積もりに Turn_Cutin が含まれない**
    - **Validates: Requirements 1.4**

  - [ ]* 2.5 Write property test for roll plan popups
    - **Property 6: Roll 計画のポップアップ整合**
    - **Validates: Requirements 2.1, 3.1, 3.5**

  - [ ]* 2.6 Write property test for non-roll actions
    - **Property 7: 転がし以外の行動ではポップアップを持たない**
    - **Validates: Requirements 6.1, 6.2, 6.3**

  - [ ]* 2.7 Write unit test for GAP_MS
    - `GAP_MS <= 100` を確かめる
    - _Requirements: 1.5_

- [x] 3. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. 描画層（app.js）を更新する
  - [x] 4.1 showSkillPopup と clearSkillPopups を実装し、旧関数を削除する（位置を Desk_Center・HP_Area 全体・Battle_Stages 基準に直す）
    - `showCutin`、`showRollRow`、旧 `effectText` を削除する
    - `BANNER_TEXT` 定数を追加し、`setBanner` が `phase.cutin` を読まないようにする
    - `showSkillPopup` は先頭で `clearSkillPopups()` を呼び、子要素 4 つを `textContent` で設定する
    - `.desk-bg` の矩形（`deskRect`）、`.battle-hp-area` 全体の矩形（`hpAreaRect`）、`.battle-stages` の矩形（`stagesRect`）を `getBoundingClientRect()` で取り、ポップアップ要素を一度 DOM に置いて `popupWidth`・`popupHeight` を実測したうえで、`popupPlacementOf` で Battle_Stages 座標の `{ left, top, width, height }` を求める。Actor も鉛筆の矩形も位置の計算に使わない（player も cpu も同じ位置）。`panelOf(actor)`（`.battle-fighter` パネル）は使わない
    - 求めた位置に `stagesRect.left - layerRect.left`、`stagesRect.top - layerRect.top` を足して Effect_Layer 座標に直し、`left` と `top` に設定し、`max-width` に `width`、`max-height` に `height` を設定する。2200ms（`SKILL_POPUP_MS`）後に `finally` で取り除く
    - Actor に応じて `.player` / `.cpu` のクラス（配色）を付ける
    - _Requirements: 1.1, 1.2, 2.1, 2.2, 2.7, 2.8, 2.9, 3.2, 3.3, 3.4, 5.2_

  - [x] 4.2 runPlan の Phase 再生順を変更し、Roll_Phase のログ追記を除去後に遅らせる
    - 順序は `setActive`、`setBanner`、（Roll_Phase）回転、ポップアップ（`withTimeout`）、`finally` で `clearSkillPopups()` の直後に `flushLog()`、`playEffect` とする。回転中とポップアップ表示中はログを追記しない
    - Phase ごとに `logged` フラグを持つ `flushLog` を定義し、`logged` が真なら何もせず、そうでなければ `logged = true`、`pendingLogFlush = null` にして `appendLog(phase.logLines)` を呼ぶ（Phase につき 1 回だけ追記する）
    - モジュール変数 `pendingLogFlush` を追加し、Roll_Phase の開始時に `flushLog` を登録する
    - `skillPopup` が `null` の Phase（Item_Phase、交換、降参）は従来どおり Phase 先頭で `appendLog` し、`clearSkillPopups()` を呼ぶ
    - エラーとタイムアウトは `finally` の除去と追記の後、既存の `takeAction` の `catch` に流し、HP、ターン、鉛筆の状態を変えない
    - _Requirements: 2.10, 5.4, 6.1, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.6, 7.7_

  - [x] 4.3 showResult の先頭で pendingLogFlush と clearSkillPopups を呼び、対戦開始処理の旧参照を削除する
    - `showResult` の先頭を `pendingLogFlush?.(); clearSkillPopups();` の順にし、再生途中の Phase の Skill_Log_Entry を結果画面の表示前に追記する（`logged` フラグにより通常経路と二重にならない）
    - `roll-result-player` と `roll-result-cpu` の `hidden = true`（403〜404 行付近）を削除する
    - _Requirements: 4.3, 4.5, 5.5, 7.5, 7.6_

  - [ ]* 4.4 Write property test for single popup
    - **Property 8: ポップアップは同時に1つ**
    - jsdom と fake timers を使う
    - **Validates: Requirements 3.3, 3.4**

  - [ ]* 4.5 Write unit tests for runPlan behavior
    - `.turn-cutin` が追加されないこと（roll と use_item、`MutationObserver`）を確かめる
    - 回転完了直後に表示され、2199ms で残り、2200ms で除去され、同じ tick でエフェクトが始まること（player と cpu）を確かめる
    - `getBoundingClientRect` をスタブし、player と cpu の結果の `left`・`top`・`width`・`height` が同一で、中心が `.desk-bg` の中心（Desk_Center）に一致すること、鉛筆の矩形をどこにスタブしても配置が変わらないことを確かめる
    - `.desk-bg` がポップアップの想定寸法より小さいスタブで、`max-width`・`max-height` が `.desk-bg` 以内に設定され、`.skill-popup-name` だけが省略表示になることを確かめる
    - 例外とタイムアウト（5 秒）でポップアップが消え、HP が変わらないことを確かめる
    - 決着時に結果画面表示までに `.skill-popup` が 0 個になることを確かめる
    - Item_Phase で表示中のポップアップが消え、HP がサーバー値になり、ログが追記されることを確かめる
    - _Requirements: 1.1, 1.2, 2.1, 2.7, 2.8, 2.9, 2.10, 3.1, 5.4, 5.5, 6.4, 6.5, 6.6_

  - [ ]* 4.6 Write property test for Skill_Log_Entry timing
    - **Property 10: Skill_Log_Entry は Phase につき 1 件、除去後・エフェクト前に、表示順どおり追記される**
    - jsdom と fake timers を使い、`appendLog`、`showSkillPopup`、`playEffect` をスタブに差し替えて `runPlan` を実行し、イベント列（log / popup-show / popup-remove / effect-start）を記録する
    - roll の計画（player のみ、または player と cpu の 2 Phase）と、失敗の注入点（なし、回転中、ポップアップ表示中、5 秒タイムアウト）を生成する
    - (a) 回転開始後かつ表示中ではない時点で追記される、(b) 除去と同じ tick で技エフェクト開始より前か同時、(c) 失敗・タイムアウト時も除去から 100ms 以内、(d) Phase ごとにちょうど 1 件、(e) 追記順が Phase 順、(f) 再生途中に `showResult` を呼ぶと結果画面の表示前に未追記分が 1 件追記され重複しない、を確かめる
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**

  - [ ]* 4.7 Write unit tests for Skill_Log_Entry timing
    - player の Roll_Phase で、回転開始前と表示中（2199ms 時点）にバトルログが増えず、2200ms の除去と同じ tick で 1 件増え、その後に技エフェクト要素が作られることを確かめる
    - `showSkillPopup` が例外を投げる場合と 5 秒タイムアウトの場合も、除去と同じ tick で 1 件だけ増えることを確かめる
    - 表示中に `showResult` を呼ぶと、結果画面の表示前にログが 1 件増え、`.skill-popup` が 0 個であることを確かめる
    - Item_Phase、交換、降参では、ポップアップの有無に関係なく Phase 先頭でログが追記されることを確かめる
    - _Requirements: 7.1, 7.2, 7.4, 7.5, 7.7_

- [x] 5. HTML と CSS を更新する
  - [x] 5.1 index.html から Skill_Result_Area を削除し、Popup_Slot を廃止する
    - `<!-- 技発動結果 -->` から `.roll-result-area` の閉じタグまでを削除する
    - `effect-layer` のコメントの「Turn_Cutin」を「Skill_Result_Popup」に直す
    - Popup_Slot は設けない。以前の実装で `.battle-stages` に足した Popup_Slot 用の余白（`padding-top`、`--popup-slot`）が `index.html` や `styles.css` に残っていれば削除し、`.battle-stages` の余白を元に戻す
    - _Requirements: 4.1, 4.2, 4.4, 5.2_

  - [x] 5.2 styles.css を更新する
    - `.roll-result-*`、`#roll-result-cpu ...`、`.turn-cutin*`、`@keyframes cutin-pop` を削除する
    - Popup_Slot 用の `--popup-slot` と `.battle-stages` の `padding-top` が残っていれば削除する
    - `.skill-popup`（`position: absolute`、`left`・`top` は JS が設定、`max-width`・`max-height` は JS が設定、`white-space: nowrap`、`overflow: hidden`、`pointer-events: none`）、`.skill-popup-name` の省略表示（`overflow: hidden; text-overflow: ellipsis`。技名のみ省略し、Actor 名・面番号・効果内容は省略しない）、`.skill-popup.player`（紫系）、`.skill-popup.cpu`（赤系）、`@keyframes skill-popup-in` を追加する
    - `@media (prefers-reduced-motion: reduce)` に `.skill-popup` を加え、`animation: none !important; opacity: 1;` とする
    - _Requirements: 2.7, 2.8, 4.1, 5.1, 5.3_

  - [ ]* 5.3 Write smoke tests for HTML and CSS
    - `index.html` に `.roll-result-area` と `#roll-result-*` が 0 個であることを確かめる
    - `app.js` に `roll-result` の文字列が無く、対戦開始処理が例外を出さず、ログ、コマンド、HP ゲージの要素が変わらないことを確かめる
    - CSS に `.skill-popup` の `pointer-events: none` と Reduced_Motion の規則があることを文字列で確かめる
    - `index.html` と CSS に Popup_Slot（`--popup-slot`）の指定が無いことを確かめる
    - CSS の `.skill-popup` に `overflow: hidden` があり、`.skill-popup-name` に `text-overflow: ellipsis` があることを確かめる
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 5.1, 5.3_

- [x] 6. Final checkpoint - Ensure all tests pass
  - `pencil-mount-preservation.test.js` など既存テストも含め、`vitest --run` で通ることを確かめる。
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- `*` を付けたサブタスクは任意で、MVP ではスキップできる
- 各タスクは要件番号で追跡できる
- プロパティテストは `fast-check`（`numRuns: 100`）で書き、`Feature: battle-skill-result-popup, Property {番号}: ...` のコメントを付ける
- Requirement 7 のログ追記に関するタスク 4.2、4.3、4.6、4.7 は今回の更新で変更していない（4.2 と 4.3 は完了のまま、4.6 と 4.7 は任意タスク）
- 配置と見た目（Actor に関わらず Desk_Center に中心が一致して出ること、`.desk-bg` と Battle_Stages の内側に収まること、HP_Area 全体と重ならないこと、鉛筆との重なりは許容、画面幅を変えたときの技名のみの省略表示、Reduced_Motion）は手動で確認する
- 設計変更（Desk_Center 中央配置、`popupPlacementOf` の入力が `{ deskRect, hpAreaRect, stagesRect, popupWidth, popupHeight, margin }` で戻り値が `{ left, top, width, height }`、`max-width`・`max-height` と `overflow: hidden`、技名のみ省略、Popup_Slot 廃止）に合わせ、実装済みだったタスク 1.1、4.1、5.1、5.2 を未完了に戻している。親タスク 1、4、5 とチェックポイント 3、6 も未完了に戻している。Property 9 のテスト（1.5）、配置の例示テスト（4.5）、スモークテスト（5.3）の内容も設計に合わせて更新した

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "5.1"] },
    { "id": 1, "tasks": ["1.2", "1.3", "1.4", "1.5", "2.1", "5.2"] },
    { "id": 2, "tasks": ["2.2"] },
    { "id": 3, "tasks": ["2.3", "2.4", "2.5", "2.6", "2.7", "4.1"] },
    { "id": 4, "tasks": ["4.2"] },
    { "id": 5, "tasks": ["4.3"] },
    { "id": 6, "tasks": ["4.4", "4.5", "4.6", "4.7", "5.3"] }
  ]
}
```
