# Design Document

## Overview

対戦画面（S-04）の演出を次のように変える。

- Turn_Cutin（「あなたのターン！」「CPUのターン」のポップアップ）を廃止する。
- 技の発動結果を、Skill_Result_Popup として Effect_Layer 上に1つずつ表示する。
- 画面下部の Skill_Result_Area（`.roll-result-area`）を廃止する。
- 画面中央の常設ターン状態バナー（`#turn-banner`）は現状のまま残す。

変更は `frontend/` の4ファイルに閉じる。バックエンドと API は変更しない。

| ファイル | 変更内容 |
|---|---|
| `battle-plan.js` | Phase から `cutin` を削除する。Phase に `skillPopup`（表示モデル）を持たせる。表示モデルを作る純粋関数 `skillPopupOf`・`effectText` と、配置を決める純粋関数 `popupPlacementOf` を追加する。`estimateDuration` から Turn_Cutin の時間を除き、ポップアップの時間を加える。`GAP_MS` を 100ms 以内に縮める |
| `app.js` | `showCutin`・`showRollRow`・`effectText`（旧）を削除し、`showSkillPopup`・`clearSkillPopups` を追加する。`runPlan` の Phase 再生順を変える。`showResult` の前にポップアップを取り除く |
| `index.html` | `.roll-result-area` 以下を削除する。ポップアップ用の空き（Popup_Slot）は設けない（`.battle-stages` の余白は変えない） |
| `styles.css` | `.roll-result-*` と `.turn-cutin*` を削除する。`.skill-popup*` を追加し、Reduced_Motion の規則を差し替える。Popup_Slot 用の余白は追加しない |

### 調査で分かったこと（既存コード）

- `runPlan` は Phase を直列に再生する。順序は `setActive` → `setBanner` → `showCutin`（1200ms）→ `appendLog` → 鉛筆の回転 → `showRollRow` → `playEffect` → 間（`GAP_MS`）である。直列なので、プレイヤーと CPU のポップアップは自然に重ならない。
- `setBanner` は `phase.cutin.text` と `phase.cutin.who` を読んでいる。Phase から `cutin` を消すと、バナーの文言の出どころが無くなる。バナー文言は `app.js` 側の定数 `BANNER_TEXT` に移す。
- `#effect-layer` は `pointer-events: none` で、`runPlan` の `finally` が `replaceChildren()` で中身を空にする。ポップアップをこの層に置けば、操作を妨げず、決着時の除去（要件 5.5）も `runPlan` 終了時に得られる。
- `GAP_MS` は現在 500ms で、要件 1.5（切り替えから 100ms 以内）を満たさない。縮める必要がある。
- `rollRow` は API の `Face` 形式（`face`・`name`・`type`、および `damage`/`heal`）をそのまま持つ。ポップアップはここから作る。
- アイテム使用・交換・降参の Phase は `rollRow: null` で、技の発動を伴わない。

## Architecture

DOM に触れない計画層（`battle-plan.js`）が表示内容を決め、描画層（`app.js`）がそれを DOM に置く。既存の分担を保つ。

```mermaid
flowchart LR
  API[API 応答] --> Plan[planTurn]
  Plan -->|phases: actor, fx, hp, logLines, skillPopup| Run[runPlan]
  Run --> Banner[setBanner BANNER_TEXT]
  Run --> Roll[pencil.roll]
  Run --> Pop[showSkillPopup]
  Pop --> Layer[#effect-layer]
  Run --> Clear[clearSkillPopups]
  Clear --> Log[flushLog: Roll_Phase の Skill_Log_Entry を1件追記]
  Log --> Fx[playEffect]
  Run -.->|Item_Phase など: 従来どおり先頭で追記| Log
```

### 1 Phase の再生順

```mermaid
sequenceDiagram
  participant R as runPlan
  participant P as showSkillPopup
  participant E as playEffect
  R->>R: setActive / setBanner
  alt phase.skillPopup あり（Roll_Phase）
    R->>R: pencil.roll（この間ログは追記しない）
    R->>P: 表示（回転完了と同じ tick。表示中もログは追記しない）
    P-->>R: 2200ms 後に除去して resolve（失敗・タイムアウトでも finally へ）
    R->>R: flushLog()（Skill_Log_Entry を 1 件追記。除去と同じ tick）
  else Item_Phase・交換・降参
    R->>R: appendLog（従来どおり先頭で追記）/ clearSkillPopups()
  end
  R->>E: playEffect（ログ追記と同じ tick。待ちを挟まない）
  E-->>R: 完了
  R->>R: setActive(null) / sleep(GAP_MS)
```

### 設計判断

| 判断 | 採用案 | 理由 |
|---|---|---|
| ポップアップ表示中は Phase を待たせる | `await showSkillPopup` で 2200ms 止め、その後にエフェクトを始める | 要件 2.10（除去から 100ms 以内にエフェクト開始）を直列処理だけで満たせる |
| 排他の担保 | `showSkillPopup` が先頭で `clearSkillPopups()` を呼ぶ | 直列再生に加え、呼び出し側の誤りにも備え、同時に1つ（要件 3.4）を関数単体で保証する |
| 表示モデルの生成場所 | 計画層で `skillPopupOf` が作り、Phase の `skillPopup` に持たせる | DOM なしで fast-check により検証できる。描画層は `textContent` に流すだけにする |
| バナー文言 | `app.js` の `BANNER_TEXT` 定数 | Phase から Turn_Cutin 情報を消す（要件 1.3）ため |
| 位置 | 純粋関数 `popupPlacementOf` が、`.desk-bg` の矩形（`deskRect`）、`.battle-hp-area` 全体の矩形（`hpAreaRect`）、`.battle-stages` の矩形（`stagesRect`）、ポップアップの寸法、`margin` から、ポップアップの中心を Desk_Center（`deskRect` の水平・垂直の中央）に一致させる位置と寸法を返す。Actor には依存しない。座標は Battle_Stages の左上を原点とする | 要件 2.1・3.2・5.2 は、ポップアップの中心を Actor によらず Desk_Center に一致させ、`.desk-bg` と `.battle-stages` の内側に収め、HP_Area 全体と重ねないことを求める。鉛筆との重なりは許容されるので、鉛筆の矩形は入力に含めない。旧実装は HP 側に `panelOf(actor)`（各側の `.battle-fighter` パネル）を使っており、HP_Area 全体を避けられていなかった。jsdom ではレイアウトが計算できないため、矩形を引数にして検証する |
| 寸法が `.desk-bg` を超える場合 | 幅は `min(popupWidth, deskRect の幅 − 2×margin, stagesRect の幅)`、高さは `min(popupHeight, deskRect の高さ − 2×margin, stagesRect の高さ)`（いずれも 0 未満にはしない）に制限する。描画層は制限後の幅を `max-width`、高さを `max-height`（`overflow: hidden`）として設定し、`.skill-popup-name`（技名）だけを `text-overflow: ellipsis` で省略表示にする。Actor 名・面番号・効果内容は縮めず、省略しない | 中心を固定したまま寸法を `deskRect` 以内にすれば、ポップアップは常に `.desk-bg` と Battle_Stages の内側に収まる。技名は長さが可変で、他の項目は短い固定文言なので、技名だけを縮める。高さの制限は、各項目が 1 行（`white-space: nowrap`）で `popupHeight` が `.desk-bg` の高さに収まる通常の画面では働かない最後の手段である |
| HP_Area との重なり | `deskRect` が `stagesRect` の内側にあり、`hpAreaRect` と重ならないことを、配置の前提（レイアウト上の不変条件）とする。この前提の下では、`deskRect` 内に収めたポップアップは HP_Area とも重ならない。`popupPlacementOf` は前提が崩れた入力に対して補正しない | HP_Area は Battle_Stages の上に別領域として並ぶ。ポップアップを `.desk-bg` 内に収めれば HP_Area との分離は追加の計算なしに得られ、配置規則が 1 つで済む |
| Popup_Slot | 設けない。`.battle-stages` の `padding-top`（`--popup-slot`）は追加しない | 配置先が `.desk-bg` の中央になり、鉛筆の上方に空きを確保する必要がなくなったため。鉛筆との重なりは許容される |
| Roll_Phase のログ追記タイミング | Roll_Phase の `logLines` は、回転とポップアップの `try` の `finally` 内で、`clearSkillPopups()` の直後に `flushLog()` で追記する。`flushLog` は Phase ごとの `logged` フラグで 1 回だけ実行する。Item_Phase・交換・降参は従来どおり Phase 先頭で追記する | 要件 7.1、7.2 は回転・表示中の先出しを禁じ、除去から 100ms 以内（技エフェクト開始と同時か前）の追記を求める。`finally` に置けば、エラー・タイムアウト時（7.4）も同じ経路で追記される。フラグで重複（7.6）を防ぐ。追記順は直列再生なので Phase の表示順と一致する（7.3） |
| 決着時の追記漏れ防止 | 再生中の Phase の `flushLog` を、モジュール変数 `pendingLogFlush` に登録する。`showResult` の先頭で `clearSkillPopups()` の前に `pendingLogFlush?.()` を呼ぶ。登録は Roll_Phase の開始時、解除は `flushLog` の実行時 | 要件 7.5。`runPlan` の外から結果画面へ遷移する経路があっても、再生途中の Phase の Skill_Log_Entry が失われない。`logged` フラグにより、通常経路と二重に追記しない |
| 間隔 `GAP_MS` | 500 → 50 | 実測のずれを見込み、要件 1.5 の 100ms に収める。最後の Phase が決着する場合の `ENDING_DELAY_MS`（700）は変えない |
| ポップアップの安全装置 | `withTimeout(showSkillPopup, 5000)` | 要件 5.4。既存の `withTimeout` を使う。表示時間 2200ms より長く、通常は発火しない |

## Components and Interfaces

### battle-plan.js（計画層・純粋）

```js
// 追加定数
const SKILL_POPUP_MS = 2200;     // 表示時間（要件 2.9）
const POPUP_TIMEOUT_MS = 5000;   // 要件 5.4
const UNKNOWN_TEXT = "不明";
const ACTOR_LABEL = { player: "あなた", cpu: "CPU" };

/** 効果内容の文言。攻撃/回復は 0 以上の整数に丸める。それ以外の type は「何も起こらない」 */
function effectText(r): string

/** 表示モデル。名前・面番号が取れない場合は「不明」にする */
function skillPopupOf(actor: "player"|"cpu", r: object|null): {
  actor, actorLabel, face: string, name: string, effect: string
}

/**
 * ポップアップの位置と寸法（Battle_Stages 座標。stagesRect の左上が原点）。
 * Actor には依存しない。ポップアップの中心を Desk_Center（deskRect の水平・垂直の中央）に一致させる。
 * 結果は deskRect（.desk-bg）と stagesRect（.battle-stages）の矩形内に収まり、
 * HP_Area 全体の矩形（hpAreaRect）とも重ならない（間隔 0px 以上）。鉛筆との重なりは許容する。
 * 入力の矩形は { left, top, right, bottom } で、すべて同じ座標系（ビューポート）で渡す。
 * 前提: deskRect は stagesRect の内側にあり、hpAreaRect と重ならない。
 */
function popupPlacementOf({ deskRect, hpAreaRect, stagesRect, popupWidth, popupHeight, margin }): { left: number, top: number, width: number, height: number }
```

Phase の形は次のとおり。

```js
{
  actor, fx, hp, logLines,
  rollFace,                  // 回転の面。Roll_Phase 以外は null
  skillPopup,                // skillPopupOf の結果。Roll_Phase 以外は null
  label?                     // boost のときのみ
}
```

- `cutin` と `rollRow` は削除する。`planRoll` は各 Roll_Phase に `skillPopup: skillPopupOf(actor, r)` を持たせる。
- `planCommand` の Phase は `skillPopup: null` とする。
- `popupPlacementOf` は、ビューポート座標で次のとおり求める。
  - `deskW = deskRect.right - deskRect.left`、`deskH = deskRect.bottom - deskRect.top`
  - `width = max(0, min(popupWidth, deskW - 2 * margin, stagesRect.right - stagesRect.left))`
  - `height = max(0, min(popupHeight, deskH - 2 * margin, stagesRect.bottom - stagesRect.top))`
  - `centerX = (deskRect.left + deskRect.right) / 2`、`centerY = (deskRect.top + deskRect.bottom) / 2`
  - `leftV = centerX - width / 2`、`topV = centerY - height / 2`
  - 返す値は `{ left: leftV - stagesRect.left, top: topV - stagesRect.top, width, height }`（Battle_Stages 座標）。
- 中心は `deskRect` の中心に一致し、`width ≤ deskW`、`height ≤ deskH` なので、ポップアップは `deskRect` の内側に収まる。前提により `deskRect` は `stagesRect` の内側にあり `hpAreaRect` と重ならないので、ポップアップも Battle_Stages 内に収まり、HP_Area とも重ならない。鉛筆の矩形は計算に使わない。
- 寸法の制限（`width < popupWidth` または `height < popupHeight`）が働くのは、`.desk-bg` がポップアップの想定寸法より小さい画面に限る。このとき描画層は `max-width` を `width`、`max-height` を `height` に設定し、`.skill-popup-name`（技名）だけを省略表示（`text-overflow: ellipsis`）で縮める。Actor 名、面番号、効果内容は縮めず、省略しない。
- `estimateDuration` は Phase ごとに `rollFace ? ROLL_MS : 0` と `skillPopup ? SKILL_POPUP_MS : 0` と `EFFECT_MAX_MS` と間（最後で決着なら `ENDING_DELAY_MS`、それ以外は `GAP_MS`）を足す。
- 公開 API に `SKILL_POPUP_MS`・`POPUP_TIMEOUT_MS`・`effectText`・`skillPopupOf`・`popupPlacementOf` を加え、`CUTIN_MS` を外す。

### app.js（描画層）

```js
const BANNER_TEXT = { player: "あなたのターン！", cpu: "CPUのターン" };

function clearSkillPopups()                 // effect-layer 内の .skill-popup をすべて remove
async function showSkillPopup(model)        // 1つ表示し、SKILL_POPUP_MS（2200ms）後に remove（finally で必ず remove）
```

`showSkillPopup` の動作は次のとおり。

1. `clearSkillPopups()` を呼ぶ。
2. `addFx("skill-popup", model.actor)` に近い手順で要素を作る。子は `.skill-popup-actor`・`.skill-popup-face`・`.skill-popup-name`・`.skill-popup-effect` の4つで、値はすべて `textContent` で設定する（`innerHTML` は使わない）。
3. `.desk-bg`、`.battle-hp-area` 全体、`.battle-stages` の矩形を `getBoundingClientRect()` で取り、`popupPlacementOf` で Battle_Stages 座標の位置と寸法を求める。ポップアップの想定寸法 `popupWidth`・`popupHeight` は、要素を一度 DOM に置いて実測する。`model.actor` は位置の計算に使わない。鉛筆要素も `panelOf(actor)`（`.battle-fighter` パネル）も使わない。求めた位置に、Effect_Layer の左上から見た Battle_Stages の左上の位置（`stagesRect.left - layerRect.left`、`stagesRect.top - layerRect.top`）を足して `left` と `top` に設定し、`max-width` に `width`、`max-height` に `height` を設定する。プレイヤーの結果も CPU の結果も、同じ Desk_Center に中心を合わせて出る。Actor の区別は Actor 名と配色（`.skill-popup.player` / `.skill-popup.cpu`）で行う。
4. `await sleep(SKILL_POPUP_MS)` し、`finally` で要素を取り除く。

`runPlan` の Phase 再生を次のように変える。

```js
setActive(phase.actor);
setBanner(BANNER_TEXT[phase.actor], phase.actor);
let logged = false;
const flushLog = () => {              // Phase につき 1 回だけ追記（要件 7.6）
  if (logged) return;
  logged = true;
  pendingLogFlush = null;
  appendLog(phase.logLines);
};
if (phase.skillPopup) {               // Roll_Phase
  pendingLogFlush = flushLog;         // 決着時の取りこぼし防止（要件 7.5）
  try {
    if (phase.rollFace) await roll(phase.rollFace);   // 回転中・表示中は追記しない（7.1）
    await withTimeout(showSkillPopup(phase.skillPopup), POPUP_TIMEOUT_MS);
  } finally {
    clearSkillPopups();               // 失敗・タイムアウトでも 100ms 以内に除去される
    flushLog();                       // 除去と同じ tick で追記（7.2、7.4）
  }
} else {                              // Item_Phase・交換・降参
  appendLog(phase.logLines);          // 従来どおり（要件 6.5、7.7）
  clearSkillPopups();                 // 要件 6.6
}
await withTimeout(playEffect(phase), EFFECT_TIMEOUT_MS) // 既存のエラー処理のまま
```

- `flushLog` はポップアップの除去と同じ tick で同期的に呼ぶので、追記は技エフェクトの開始より前で、除去から 100ms 以内に完了する。
- `showResult` の先頭は `pendingLogFlush?.(); clearSkillPopups();` の順にする。
- ポップアップの失敗は既存の `takeAction` の `catch`（`toast` と `renderBattle`）に流れる。`renderBattle` は保持している HP・ターン・鉛筆の値で描き直すので、対戦の状態は変わらない。
- タイムアウトの 5000ms は表示時間 2200ms より長いため、通常は発火しない。
- `showResult` の先頭で `clearSkillPopups()` を呼び、結果画面にポップアップを残さない（要件 5.5）。`runPlan` の `finally` の `replaceChildren()` と合わせて二重に担保する。
- 対戦開始処理（`app.js` 403〜404 行付近）にある `roll-result-player` / `roll-result-cpu` の `hidden = true` を削除する。

### index.html / styles.css

- `index.html`：`<!-- 技発動結果 -->` から `.roll-result-area` の閉じタグまでを削除する。`.battle-stages` に Popup_Slot（`padding-top` や CSS 変数 `--popup-slot`）は足さない。`effect-layer` のコメントから「Turn_Cutin」を外し「Skill_Result_Popup」に直す。
- `styles.css`：`.roll-result-area`・`.roll-result-row`・`.roll-result-side`・`.roll-result-face`・`.roll-result-effect`・`#roll-result-cpu ...`、`.turn-cutin*`、`@keyframes cutin-pop` を削除する。
- 追加する `.skill-popup` は `position: absolute`（`left`・`top` は JS が設定する）、`white-space: nowrap`、`overflow: hidden`、`pointer-events: none` で、`#effect-layer *` の既存規則とも一致する。`.skill-popup.player` は紫系、`.skill-popup.cpu` は赤系で、旧 Turn_Cutin の配色を引き継ぐ。入場は短いフェードとする（`@keyframes skill-popup-in`）。
- Reduced_Motion：`@media (prefers-reduced-motion: reduce)` の対象に `.skill-popup` を加え、`animation: none !important; opacity: 1;` とする。表示時間は JS 側で共通のため、2200ms 後の除去は通常時と同じになる。

### 配置の方針（要件 2.1、3.2、5.2）

ポップアップは、Actor がプレイヤーでも CPU でも、中心を Desk_Center（`.desk-bg` の矩形の水平・垂直の中央）に一致させて置く。旧設計の Actor ごとの鉛筆基準、バナー帯基準、Stage_Center と Popup_Slot を使う配置は廃止する。鉛筆（Stage_Pencils）との重なりは許容するので、鉛筆の位置は配置に使わない。

画面は上から、HP_Area（`.battle-hp-area`、両者の HP ゲージを含む領域全体）、対戦ステージ（`.battle-stages`、中に `.desk-bg` と2つの鉛筆）の順に並ぶ。`.desk-bg` は Battle_Stages の内側にあり、HP_Area とは重ならない。ポップアップを `.desk-bg` の内側に収めれば、Battle_Stages の内側に収まり、HP_Area（各側の `.battle-fighter` パネルではなく HP_Area 全体）とも重ならない。

Popup_Slot（`.battle-stages` の上側の余白）は設けない。鉛筆の上方に空きを確保する必要がなくなり、既存のレイアウトを変えずに済む。

ポップアップの幅または高さが `.desk-bg` を超える画面では、`margin` を除いた `.desk-bg` の寸法まで幅と高さを制限し、技名だけを省略表示にする。中心は Desk_Center のまま動かさない。座標は Battle_Stages の左上を原点とし、描画時に Effect_Layer の座標へ換算する。

`#turn-banner` はポップアップの配置に関与しない。

## Data Models

### SkillPopupModel

```ts
type SkillPopupModel = {
  actor: "player" | "cpu";
  actorLabel: "あなた" | "CPU";
  face: string;    // "面3"。取得できなければ "不明"
  name: string;    // 技名。取得できなければ "不明"
  effect: string;  // effectText の結果
};
```

### 効果文言の対応表

| 技の type | effect |
|---|---|
| `attack` | `{damage}ダメージ`（damage は 0 以上の整数） |
| `heal` | `HP{heal}回復`（heal は 0 以上の整数） |
| `boost` | `次の攻撃を強化` |
| `miss` またはその他 | `何も起こらない` |

- 面番号は 1 以上の整数のときだけ `面{n}` とし、それ以外（`undefined`、`null`、数値以外）は `不明` にする。
- 技名は空でない文字列のときだけ使い、それ以外は `不明` にする。
- damage・heal が負、小数、数値以外のときは `Math.max(0, Math.trunc(n))` に丸め、数値以外は 0 とする。表示は半角数字の十進表記になる。

### 旧モデルとの差

| 項目 | 旧 | 新 |
|---|---|---|
| `phase.cutin` | `{text, who}` | 削除 |
| `phase.rollRow` | 技データそのもの | 削除。`phase.skillPopup`（`SkillPopupModel`）に置き換える |
| `CUTIN_MS`・`CUTIN_TEXT` | あり | 削除 |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: 計画に Turn_Cutin が含まれない

*For any* 前 HP、API 応答、行動種別（roll / use_item / swap_pencil / surrender）について、`planTurn` が返す全 Phase は `cutin` を持たない。

**Validates: Requirements 1.3**

### Property 2: 所要時間の見積もりに Turn_Cutin が含まれない

*For any* `planTurn` が返す計画について、`estimateDuration` は各 Phase の（回転時間 + ポップアップ時間 + Effect 最大時間 + 間）の合計と一致し、1200ms の Turn_Cutin 時間を含まない。

**Validates: Requirements 1.4**

### Property 3: 効果文言の対応

*For any* 技データについて、`effectText` の結果は次のとおりである。type が `attack` なら `{ダメージ値}ダメージ`、`heal` なら `HP{回復値}回復`、`boost` なら `次の攻撃を強化`、それ以外（`miss` と未知の type を含む）なら `何も起こらない`。数値は 0 以上の整数の半角十進表記である。

**Validates: Requirements 2.3, 2.4, 2.5, 2.6**

### Property 4: 表示モデルの完全性

*For any* Actor と技データについて、`skillPopupOf` の結果は Actor の表示名（player なら「あなた」、cpu なら「CPU」）、面番号、技名、効果内容の4項目をすべて含む。Actor 以外の入力が同じなら、player と cpu で `actorLabel` 以外の項目は同一である。

**Validates: Requirements 2.2, 3.2**

### Property 5: 欠損は「不明」で補う

*For any* 面番号または技名を欠く技データ（`undefined`、`null`、空文字、数値以外を含む）について、`skillPopupOf` は欠けた項目を「不明」とし、欠けていない項目と効果内容はそのまま保つ。結果の各項目は空文字にならない。

**Validates: Requirements 2.11**

### Property 6: Roll 計画のポップアップ整合

*For any* roll の API 応答について、`planTurn` の各 Phase は自分の Actor に対応する `skillPopup` を持つ。応答が勝利で CPU の HP が 0 の場合、CPU の Phase は計画に存在しない。

**Validates: Requirements 2.1, 3.1, 3.5**

### Property 7: 転がし以外の行動ではポップアップを持たない

*For any* use_item・swap_pencil・surrender の API 応答について、`planTurn` が返す全 Phase の `skillPopup` は `null` である。

**Validates: Requirements 6.1, 6.2, 6.3**

### Property 8: ポップアップは同時に1つ

*For any* `showSkillPopup` の呼び出し列（各呼び出しは任意の表示モデルと任意の待ち時間を持つ）について、どの時点でも Effect_Layer 内の `.skill-popup` は 1 個以下である。`clearSkillPopups` の後は 0 個である。

**Validates: Requirements 3.3, 3.4**

### Property 9: 配置は Desk_Center に中心を置き、`.desk-bg` と Battle_Stages 内に収まり、HP_Area と重ならない

*For any* `.desk-bg` の矩形（`deskRect`）、`.battle-hp-area` 全体の矩形（`hpAreaRect`）、`.battle-stages` の矩形（`stagesRect`）、ポップアップの寸法（`popupWidth`・`popupHeight`。`.desk-bg` より小さい、等しい、大きいのいずれも含む）、`margin` の組（`deskRect` が `stagesRect` の内側にあり、`hpAreaRect` と重ならないもの）について、`popupPlacementOf` が返す位置と寸法（Battle_Stages 座標）に置いたポップアップは次をすべて満たす。(a) ポップアップの中心が `deskRect` の中心（Desk_Center）に、水平・垂直とも一致する。(b) 幅は `min(popupWidth, deskRect の幅 − 2×margin, stagesRect の幅)`、高さは `min(popupHeight, deskRect の高さ − 2×margin, stagesRect の高さ)`（いずれも 0 以上）である。(c) ポップアップの矩形が `deskRect` と `stagesRect` の上下左右の境界内に収まる。(d) ポップアップの矩形が `hpAreaRect` と、間隔 0px 以上を空けて重ならない。また、結果は Actor にも鉛筆の位置にも依存しない（入力に含まない）ので、プレイヤーの結果と CPU の結果は同一の位置・寸法になる。

`hpAreaRect` には、各側の `.battle-fighter` パネルの矩形ではなく HP_Area 全体の矩形を使う。鉛筆との重なりは検証の対象外である。

**Validates: Requirements 2.1, 3.2, 5.2**

### Property 10: Skill_Log_Entry は Phase につき 1 件、除去後・エフェクト前に、表示順どおり追記される

*For any* roll の計画（player のみ、または player と cpu の 2 Phase）と、*for any* 失敗の注入点（なし、回転中、ポップアップ表示中、5 秒タイムアウト）について、`runPlan` を実行した記録で次をすべて満たす。(a) 各 Roll_Phase の Skill_Log_Entry は、回転開始より後、かつポップアップ表示中ではない時点で追記され、ポップアップの表示中には追記されない（正常時）。(b) 追記はポップアップの除去と同じ tick（100ms 以内）で、当該 Phase の技エフェクト開始より前か同時である。(c) 失敗・タイムアウト時も、除去から 100ms 以内に追記される。(d) 各 Phase の Skill_Log_Entry はちょうど 1 件で、重複しない。(e) 追記順は Phase の表示順（player、cpu）と一致する。(f) 再生途中のポップアップが残る状態で `showResult` を呼ぶと、結果画面の表示開始前に未追記の Skill_Log_Entry が 1 件追記され、通常経路と合わせても重複しない。

**Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**

## Error Handling

| 状況 | 対応 |
|---|---|
| ポップアップ表示中の例外、または 5 秒以内に完了しない | `finally` の `clearSkillPopups()` で取り除き、例外を既存の `takeAction` の `catch` に渡す（`toast` と `renderBattle`）。HP・ターン・鉛筆の状態は変更しない |
| 回転・ポップアップ表示中の例外、またはタイムアウト | 上の行の除去と同じ `finally` 内で `flushLog()` を呼び、サーバー応答で確定済みの Skill_Log_Entry を 1 件追記する（要件 7.4）。`logged` フラグで重複しない |
| 再生途中のポップアップが残ったまま結果画面へ進む | `showResult` 先頭の `pendingLogFlush?.()` で、結果画面の表示開始前に未追記の Skill_Log_Entry を 1 件追記する（要件 7.5）。追記済みなら何もしない |
| 技名・面番号が取れない | 「不明」を表示し、残りの項目と流れ（2200ms 後の除去、エフェクト開始）は通常どおりとする |
| damage・heal が不正（負・小数・数値以外） | 0 以上の整数に丸める。ポップアップは出す |
| `skillPopup` が `null` の Phase で、前のポップアップが残っている | `clearSkillPopups()` で即座に取り除く（要件 6.6） |
| 決着して結果画面へ進む | `runPlan` の `finally`（`replaceChildren()`）と `showResult` 先頭の `clearSkillPopups()` で、残存分をすべて取り除く |
| Effect の例外 | 既存どおり。決着がある場合は打ち切って結果へ進み、無ければ失敗として扱う |

## Testing Strategy

### 方針

計画層（`battle-plan.js`）は DOM に触れない純粋関数なので、プロパティベーステストが向く。描画層（`app.js`・CSS・HTML）は DOM とタイマーに依存し、入力による変化も小さいため、jsdom と fake timers による例示テストとスモークテストで確かめる。

- プロパティベーステストのライブラリ：`fast-check`（`frontend/package.json` に導入済み）。
- 実行環境：`vitest --run`。DOM は `jsdom`。
- 各プロパティは、1つのプロパティベーステストで実装する。
- 各テストは最低 100 回（`numRuns: 100`）実行する。
- 各テストに次の形式のコメントを付ける。`Feature: battle-skill-result-popup, Property {番号}: {プロパティ文}`

### プロパティテスト（`frontend/tests/battle-plan.property.test.js` ほか）

| Property | 生成するもの | 主な確認 |
|---|---|---|
| 1 | 前 HP、roll / command の応答、kind | 全 Phase に `cutin` キーが無い |
| 2 | 上と同じ | `estimateDuration` が期待式と一致する |
| 3 | type（既知・未知）と非負整数・負・小数の数値 | 文言が対応表どおり |
| 4 | Actor と技データ | 4項目が含まれ、player と cpu で `actorLabel` 以外が同一 |
| 5 | 欠損を含む技データ | 「不明」が入り、空文字が無い |
| 6 | roll 応答（勝利で CPU HP 0 を含む） | 各 Phase の `skillPopup.actor` が `phase.actor` と一致し、CPU Phase の有無が条件どおり |
| 7 | command 応答 | 全 Phase の `skillPopup` が `null` |
| 8 | 表示呼び出し列（jsdom + fake timers） | `.skill-popup` の数が常に 1 以下 |
| 9 | `.desk-bg`・HP_Area 全体・Battle_Stages の矩形（`.desk-bg` は Battle_Stages の内側にあり HP_Area と重ならない組）、ポップアップの寸法、margin の組。ポップアップの寸法が `.desk-bg` より小さい・等しい・大きい場合をすべて含む | 中心が Desk_Center に一致し、矩形が `.desk-bg` と Battle_Stages の境界内に収まり、HP_Area と重ならない。寸法が `.desk-bg` を超える入力では、幅と高さが制限され、それでも中心が一致する |
| 10 | roll の計画（1〜2 Phase）、失敗の注入点（なし・回転中・表示中・タイムアウト）。`appendLog`・`showSkillPopup`・`playEffect` をスタブに差し替え、jsdom + fake timers で `runPlan` を実行し、イベント列（log / popup-show / popup-remove / effect-start）を記録する。決着ケースでは表示中に `showResult` を呼ぶ | 各 Phase の log が 1 件で、popup-remove と同じ tick、effect-start より前か同時、表示中には無く、順序が Phase 順。`showResult` 経路でも重複せず結果画面表示前に追記される |

### 例示テスト・スモークテスト

- Turn_Cutin 廃止（1.1、1.2）：`runPlan` を回し、`.turn-cutin` が一度も追加されないことを `MutationObserver` で確かめる。roll と use_item の両方で行う。
- 手番切り替え（1.5）：`GAP_MS <= 100` を確かめる。
- 表示と除去のタイミング（2.1、2.9、2.10、3.1）：fake timers で、回転完了直後に1つ表示され、2199ms では残り、2200ms で除去され、同じ tick でエフェクト要素が作られることを確かめる。player と cpu の両方で行う。
- 中央配置（2.1、3.2）：`getBoundingClientRect` をスタブした jsdom で、player の結果と cpu の結果の `left`・`top`・`width`・`height` が同一であり、中心が `.desk-bg` の中心に一致することを確かめる。鉛筆の矩形をどの位置にスタブしても配置が変わらないこと（鉛筆に依存しないこと）も確かめる。`.desk-bg` がポップアップの想定寸法より小さいスタブでは、`max-width`・`max-height` が `.desk-bg` 以内に設定され、`.skill-popup-name` だけが省略表示になることを確かめる。
- 配色（2.7、2.8）：`.skill-popup.player` / `.skill-popup.cpu` のクラスを確かめる。
- Skill_Result_Area 廃止（4.1〜4.5）：`index.html` に `.roll-result-area` と `#roll-result-*` が 0 個であること、`app.js` に `roll-result` の文字列が無いこと、対戦開始処理が例外を出さないこと、ログ・コマンド・HP ゲージの要素が変わらないことを確かめる。
- ポインター・Reduced_Motion（5.1、5.3）：CSS ファイルに `.skill-popup` が `#effect-layer` 配下で `pointer-events: none` を受けること、Reduced_Motion の規則に `.skill-popup` があることを文字列として確かめる。配色や見た目は自動テストの対象外とし、手動で確かめる。
- エラー・タイムアウト（5.4）：表示中に例外を起こし、またタイマーを 5 秒進め、いずれも DOM からポップアップが消え、HP が変わらないことを確かめる。
- 決着時（5.5）：ポップアップ表示中に決着させ、結果画面の表示時に `.skill-popup` が 0 個であることを確かめる。
- ログ追記の例示（7.1、7.2、7.4、7.5、7.7）：fake timers で、player の Roll_Phase について、回転開始前と表示中（2199ms 時点）にバトルログが増えないこと、2200ms の除去と同じ tick で 1 件増え、その後に技エフェクト要素が作られることを確かめる。`showSkillPopup` が例外を投げる場合と 5 秒タイムアウトの場合も、除去と同じ tick で 1 件だけ増えることを確かめる。表示中に `showResult` を呼ぶ場合は、結果画面が表示される前に 1 件増え、`.skill-popup` が 0 個であることを確かめる。Item_Phase・交換・降参では、ポップアップの有無に関係なく Phase 先頭でログが追記されることを確かめる。
- Item_Phase（6.4〜6.6）：HP 表示がサーバー値になること、ログが1件以上増え既存のものが残ること、表示中のポップアップが Phase 開始と同じ tick で消えることを確かめる。

### 既存テストへの影響

- `frontend/tests/pencil-mount-preservation.test.js` は鉛筆の取り付けを見るもので、本変更の対象外である。実行して通ることを確かめる。
- `battle-plan.js` に `cutin`・`rollRow`・`CUTIN_MS`・`GAP_MS` を参照する別のテストがあれば、新しい形に合わせて直す。現状のテストディレクトリには該当するものは見当たらない。

### 手動確認

配置と見た目は、ブラウザで player / cpu 両方の転がしを確かめる。確認する点は次のとおり。ポップアップの中心が、Actor に関わらず `.desk-bg` の中心に一致すること。`.desk-bg` と Battle_Stages の内側に収まること。HP_Area と重ならないこと。鉛筆との重なりは許容されるので、重なっても技名・Actor 名・効果内容が読めること。Actor 名と配色が Actor に合っていること。画面幅を変えて、`.desk-bg` がポップアップの想定寸法より小さくなる幅でも、ポップアップが `.desk-bg` からはみ出さず、技名だけが省略表示になり、Actor 名・面番号・効果内容が省略されないことも確かめる。Popup_Slot の余白が無くても対戦ステージのレイアウトが崩れないことも確かめる。`prefers-reduced-motion: reduce` でも確かめる。
