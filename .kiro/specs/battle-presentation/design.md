# Design Document

## Overview

対戦画面の演出は、「応答から計画を作る」「計画を再生する」の 2 段で動く。ゲームの進行（乱数、ダメージ、CPU の行動、勝敗）はサーバー（`engine.py`、`main.py`）が決め、フロントエンドは結果を表示するだけである。

| 層 | ファイル | 責務 |
|---|---|---|
| 計画 | `frontend/battle-plan.js` | API 応答から Battle_Plan を作る純粋ロジック。DOM に触れない。ブラウザでは `window.BattlePlan`、Node では `module.exports` |
| 再生 | `frontend/app.js`（「対戦演出」節） | Battle_Plan を順に再生し、DOM とアニメーションを操作する |
| 見た目 | `frontend/styles.css`、`frontend/index.html` | Effect_Layer、`.skill-popup`、`.fx-*`、Active_Highlight、Reduced_Motion |

## Data flow

```text
takeAction(request, kind, {opts, prepare})
  busy = true, コマンドを無効化
  res  = await request()                      // /roll または /command
  plan = BattlePlan.planTurn(前HP, res, kind, opts)
  prepare?.(res, plan)                        // 計画の作成に成功してから画面状態を書き換える
  await runPlan(plan, res)
  結果があれば showResult、なければバナーをプレイヤーに戻す
  失敗時は toast + renderBattle()（保持している値へ戻す）
  busy = false, コマンドを再描画
```

## Battle_Plan（`battle-plan.js`）

```js
Plan  = { phases: Phase[], skippedCpuPhase, finalHp:{player,cpu}, result, nextTurn }
Phase = { actor, rollFace|null, fx:{type,target,magnitude}, hp:Step[], logLines:string[],
          skillPopup:Model|null, label?:string }
Step  = { side, from, to, float }
```

- `planTurn(before, res, kind, opts)`: `roll` は `planRoll`、`use_item` / `swap_pencil` / `surrender` は `planCommand` に振り分ける。未対応の `kind` は `Error`。
- `planRoll`: プレイヤーの Phase を作り、`res.result === "win" && finalHp.cpu === 0` でなければ CPU の Phase も作る。HP の中間値は `deriveHpSteps` で、プレイヤー側は回復を先、CPU 側は被弾を先に適用して求める（CPU が生き残る場合は最低 1 を残す）。最終値はサーバーの応答値。`fxTypeOf` が `attack` / `heal` / `miss` / `boost` / `none` を決める。攻撃の Target は相手、それ以外は Actor 自身。
- `planCommand`: 降参は `phases: []`、`result: "lose"`。交換は `phases: []`。アイテムはプレイヤーの Phase（回復薬は回復の Effect、パワーストーンは `none`）と CPU の Phase を作る。CPU の Phase の種類は HP の差から逆算し、`cpu_face_type` は強化の判定だけに使う。
- `skillPopupOf`: `{actor, actorLabel, face, name, effect}` を作る。欠損は `popup.unknown`（「不明」）で補う。文言は `I18n.t` から取り、`setLocale` で設定された現在の Locale を使う。`I18n` が無い環境（Node の一部テスト）では `FALLBACK_JA` を使う。
- `popupPlacementOf`: `.desk-bg` の中心にポップアップの中心を置く。Actor は引数に取らない。幅と高さは Desk の幅・高さから両側の余白を引いた値、Battle_Stages の大きさ、ポップアップ自身の大きさの最小値で抑える。HP_Area は引数に受け取るが補正には使わない（配置前提として、Desk が HP_Area と重ならない）。
- `estimateDuration`: Phase ごとに `ROLL_MS` + `SKILL_POPUP_MS` + `EFFECT_MAX_MS` + 間を足す。
- `intensityOf(damage)`: 0 以下は `{0, 0}`、20 以上は `{1.6, 12}`、それ以外は `{1.0, 6}`。

定数: `ROLL_MS` 1100、`EFFECT_MAX_MS` 1500、`GAP_MS` 50、`ENDING_DELAY_MS` 700、`SKILL_POPUP_MS` 2200、`POPUP_TIMEOUT_MS` 5000。

## 再生（`app.js`）

`runPlan` は Phase ごとに次の順で進める。

1. `setActive(actor)` と `setBanner`。
2. Roll_Phase（`skillPopup` あり）: `pendingLogFlush` に `flushLog` を登録 → 鉛筆を転がす（`PencilView.roll`）→ `showSkillPopup`（`withTimeout` で 5000ms）→ `finally` で `clearSkillPopups()` と `flushLog()`。Item_Phase など（`skillPopup` なし）: ログを先に追記してから、あれば鉛筆を転がす。
3. `playEffect`（`withTimeout` で 10000ms）。`attackEffect` / `healEffect` / `boostEffect` / `missEffect` は、作った要素を `created` に集め、`finally` で取り除く。Effect が失敗したとき、`plan.result` があれば `break` して結果へ進み、なければ例外を投げる。
4. `setActive(null)`、`sleep(最後で決着ありなら ENDING_DELAY_MS、そうでなければ GAP_MS)`。

全 Phase の後に `applyState(res)` でサーバーの最終値へ合わせる。`finally` で `effectLayer().replaceChildren()` と `setActive(null)`。

`showResult` は先頭で `pendingLogFlush?.()` と `clearSkillPopups()` を呼び、再生途中のログ追記漏れとポップアップの残りを防ぐ。

`showSkillPopup` は `.desk-bg`、`.battle-hp-area`、`.battle-stages`、Effect_Layer の矩形を取り、`popupPlacementOf` の結果（Battle_Stages 座標）を Effect_Layer 座標へ換算して `left` / `top` / `max-width` / `max-height` に設定する。

## 画面とスタイル

- `#effect-layer`: `inset: 0`、`pointer-events: none`、`z-index: 8`。
- `.skill-popup`: `position: absolute`、`white-space: nowrap`、`overflow: hidden`、`pointer-events: none`。`.player` / `.cpu` で配色を変える。入場は `skill-popup-in`（200ms）。
- Reduced_Motion: `@media (prefers-reduced-motion: reduce)` で `.shake`、`.miss-wobble`、`.fx-bolt`、`.fx-sparkle`、`.fx-float`、`.skill-popup`、`.fx-miss` のアニメーションを止め、`.fx-bolt` は最終位置へ置き、`.fx-sparkle` などは `opacity: 1`。
- `.battle-hp-area`: 3 列グリッド（`1fr auto 1fr`、`align-items: stretch`）。`.battle-fighter` は `height: 100%`。
- `.fighter-char-mini`: `flex: 1`。説明文は `-webkit-line-clamp: 3`。
- `.log`: `height: 160px`、`overflow-y: scroll`、`scrollbar-gutter: stable`。

## Correctness properties

| # | 性質 | 検証の観点 |
|---|---|---|
| P1 | `planTurn` の `phases[*].hp` を最後まで適用した HP は、常にサーバーの応答値と一致する | `deriveHpSteps` と `planRoll` の性質テスト |
| P2 | Roll_Phase の `logLines` は、ポップアップの除去より前に追記されない。Phase につき 1 回だけ追記される | `runPlan` の `logged` フラグ |
| P3 | Active_Highlight の付く側は常に 1 つ以下 | `setActive` |
| P4 | 同時に表示される `.skill-popup` は 1 つ以下 | `showSkillPopup` が表示前に `clearSkillPopups` を呼ぶ |
| P5 | 結果画面に Skill_Result_Popup と Effect の要素が残らない | `showResult`、`runPlan` の `finally` |
| P6 | CPU の Phase の種類はログの文字列に依存しない | `planCommand` が HP 差と `cpu_face_type` から決める |

## Known issues and differences

- 画面の「TURN n / 20」の `/ 20` は HTML の固定値で、`schemas.MAX_TURNS` と連動しない。`main.py` の `turn_limit_reached` も 20 を直接書いている。
- `main.py` の `execute_command` は、回復薬の回復量（30）、パワーストーンの強化量（20）と上限（30）を直接書いている（`pencil.BOOST_STACK_CAP` を使っていない）。
- `popupPlacementOf` は `hpAreaRect` を受け取るが使わない。
- `app.js` のコメントは Floating_Number を 1000ms としているが、実際の `FLOAT_MS` は 700ms。
- `frontend/tests/` には `pencil-mount-preservation.test.js` しかない。`battle-plan.js` の計画ロジックには自動テストがない。
