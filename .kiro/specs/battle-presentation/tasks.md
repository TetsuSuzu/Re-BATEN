# Implementation Plan

実装済みの内容を、現在のソースコードに合わせて記録する。未着手のタスクは「残課題」にだけ置く。

## 実装済み

- [x] 1. 計画ロジック（`frontend/battle-plan.js`）
  - [x] 1.1 `planTurn` / `planRoll` / `planCommand`、`deriveHpSteps`、`intensityOf`、`estimateDuration`（要件 4.3、5.1、6、7）
  - [x] 1.2 `skillPopupOf`、`effectText`、`popupPlacementOf`（要件 3）
  - [x] 1.3 Locale を `setLocale` と `I18n.t` で解決する（`ui-localization` の要件 4.3）
- [x] 2. 再生（`frontend/app.js`）
  - [x] 2.1 `takeAction`、`runPlan`、`applyState`、`setActive`、`setBanner`（要件 1、2、7）
  - [x] 2.2 `showSkillPopup`、`clearSkillPopups`、`withTimeout`（要件 3）
  - [x] 2.3 `attackEffect` / `healEffect` / `boostEffect` / `missEffect` / `playEffect`、`showFloat`、`shakeFor`（要件 4）
  - [x] 2.4 ログの追記タイミング（`pendingLogFlush`、`appendLog`）（要件 5）
  - [x] 2.5 アイテム、鉛筆交換、降参のコマンド処理（要件 6）
  - [x] 2.6 `showResult` で残りのポップアップとログを片づける（要件 3.11、7）
- [x] 3. 画面とスタイル（`index.html`、`styles.css`）
  - [x] 3.1 Effect_Layer、`.skill-popup`、`.fx-*`、Active_Highlight（要件 3、4）
  - [x] 3.2 Reduced_Motion（要件 8）
  - [x] 3.3 Fighter_Panel の高さ揃えと説明文の 3 行制限、`.log` の固定高（要件 9）
  - [x] 3.4 手番のカットインと技発動結果エリア（`.roll-result-area`）を持たない構成（要件 1.1、3.12）

## 残課題

- [ ] 4. `battle-plan.js` の自動テストを `frontend/tests/` に追加する（P1、P6。fast-check を使う）
- [ ] 5. `main.py` のターン上限（20）とアイテムの数値（30、20、30）を、`schemas.MAX_TURNS` と `pencil.BOOST_STACK_CAP` などの定数に置き換える
- [ ] 6. 画面の「TURN n / 20」の `/ 20` を `MAX_TURNS` と連動させるか、設計書の「Known Issues」に残すかを決める
