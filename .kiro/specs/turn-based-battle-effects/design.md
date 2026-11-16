# Design Document

## Overview

対戦画面（S-04 `screen-battle`）に、(1) 手番の区切りが見えるターン制の演出と、(2) 攻撃・回復・ミスのエフェクトを追加する。変更はフロントエンド（`frontend/app.js`、`frontend/styles.css`、`frontend/index.html`）だけで、バックエンド API とダメージ計算は変えない。

### 設計上の最大の課題：サーバーは両者の行動を同時に適用する

`POST /api/battles/{id}/roll` は `engine.resolve_turn` で両者の面を決め、次の式で HP を一度に確定して返す。

```
player_hp = clamp(player_hp_before + player.heal - cpu.damage)
cpu_hp    = clamp(cpu_hp_before    + cpu.heal    - player.damage)    // clamp は 0..100
```

応答に入っているのは、各側の `face / type / damage / heal` と、ターン後の `player.hp` / `cpu.hp`（最終値）だけである。「プレイヤーの手番が終わった時点の HP」や「CPU の手番が終わった時点の HP」は返ってこない。

一方、画面は「プレイヤーの Effect → CPU の Effect」と順に見せ、HP ゲージも手番ごとに動かす必要がある（要件 6.1、7.1）。そこでフロントエンドで次の方針をとる。

1. 直前の画面の HP（`battle.player_hp` / `battle.cpu_hp`）を「前HP」として保持する。
2. 応答の `damage` / `heal` と最終 HP から、各側の HP 遷移を 2 段階（プレイヤー手番の終わり、CPU 手番の終わり）に分けて導出する（「HP遷移の導出」参照）。
3. 導出した最終段の値は、必ずサーバーの最終 HP と一致させる。サーバーが唯一の正であり、画面側の途中経過は演出用の補間にすぎない。
4. 導出ロジックは DOM に依存しない純粋関数 `planTurn` として切り出し、プロパティテストで検証する。

回復薬などのコマンド応答（`/command`）には CPU の技の内訳が含まれない。この場合も前HPと最終 HP から CPU の行動を逆算する（「コマンド応答からの導出」参照）。

### 調査結果

- `pencilView.roll(faceNo, duration = 1100)` は `requestAnimationFrame` で 1100 ms 回転し、Promise を返す。1 手番の見積もりでこの値を使う。
- 既存の `takeAction` は、`await sleep(...)` で手番を区切りつつ最後に `applyState(res)` で両者の HP を一括反映している。このため HP は手番の途中では動かない。本設計はここを置き換える。
- `setBanner` / `renderBattle` / `renderCommands` / `appendLog` / `showRollRow` / `showResult` はそのまま再利用する。
- `index.html` に `turn-banner`、`battle-fighter`（`player-side` / `cpu-side`）、`player-stage-wrap` / `cpu-stage-wrap`、`command-area` が既にある。

## Architecture

### 構成

```mermaid
flowchart LR
  subgraph Pure["純粋ロジック（新規 frontend/battle-plan.js）"]
    P[planTurn]
    D[deriveHpSteps]
    T[estimateDuration]
    I[intensityOf]
  end
  subgraph UI["app.js（副作用）"]
    R[runPlan: 手番ランナー]
    E[effects: Turn_Cutin / Attack / Heal / Miss / Floating]
    H[setActive: Active_Highlight]
    S[setHp / appendLog / showRollRow]
  end
  API[(Backend API)]
  API -->|roll / command 応答| P
  P --> D
  P --> R
  R --> E
  R --> H
  R --> S
  E --> CSS[styles.css: keyframes / reduced-motion]
```

- `frontend/battle-plan.js`（新規、クラシックスクリプト）：`planTurn` など DOM を触らない関数。ブラウザでは `window.BattlePlan` に公開し、Node のテストでは `module.exports` で読み込めるようにする。`index.html` では `app.js` より前に読み込む。
- `app.js`：`takeAction` を、応答を受けて `planTurn` で計画を作り、`runPlan` で順に再生する形に変える。
- `styles.css`：Effect_Layer、Turn_Cutin、各エフェクトのキーフレーム、`prefers-reduced-motion` の上書きを追加する。
- `index.html`：`#screen-battle` 内に `#effect-layer` を 1 つ追加する。

### 手番の流れ（鉛筆を転がす場合）

```mermaid
sequenceDiagram
  participant U as Player
  participant F as Frontend
  participant B as Backend
  U->>F: 鉛筆を転がす
  F->>F: busy=true, コマンド無効
  F->>B: POST /roll
  B-->>F: 両者の技 + 最終HP
  F->>F: planTurn(前HP, 応答)
  F->>F: Player 手番: Cutin 1200ms → 転がし → Effect（相手HP/自HP更新）
  F->>F: 間 500ms
  F->>F: CPU 手番: Cutin 1200ms → 転がし → Effect（自HP/相手HP更新）
  F->>F: 最終HPをサーバー値へ同期, turn-no 更新
  alt 決着
    F->>F: 800ms 待って S-05 へ
  else 続行
    F->>F: 間 500ms → コマンド有効 → 次の Player Cutin
  end
```

### 設計判断

| 判断 | 採用 | 理由 |
|---|---|---|
| 同時適用の見せ方 | サーバー最終値に必ず着地する 2 段階の HP 遷移を導出する | サーバー側を変えずに要件 7.1 の「手番ごとの KO」を実現し、6.2 の最終一致を保証できる |
| 導出の置き場 | DOM 非依存の純粋関数 | プロパティテストが書ける。UI の副作用と分離できる |
| 時間管理 | `setTimeout` ベースの `sleep` と 10 秒の打ち切り（`Promise.race`） | `animationend` はアニメーション無効時に発火しない。Reduced_Motion でも同じ時間で進められる |
| エフェクトの表示先 | `#effect-layer`（`position:absolute; inset:0; pointer-events:none`） | 要件 8.3。下のボタンを妨げない |
| アニメーション | CSS キーフレーム + クラス付け外し | 既存が素の JS/CSS でビルド工程が無い。外部ライブラリを増やさない |
| Reduced_Motion | `@media (prefers-reduced-motion: reduce)` で移動系アニメーションを無効化し、色・数値・文言は同じ | 要件 8.1、8.2 |

## Components and Interfaces

### 1. `planTurn`（純粋関数）

```js
/**
 * @param {{player:number, cpu:number}} before   直前に画面表示していた HP
 * @param {object} res                            API 応答
 * @param {"roll"|"use_item"|"swap_pencil"|"surrender"} kind
 * @param {{item?: string}} [opts]
 * @returns {Plan}
 */
planTurn(before, res, kind, opts)
```

```ts
type Side = "player" | "cpu";
type FxType = "attack" | "heal" | "miss" | "boost" | "none";   // boost: 強化（回復の色違い）。none: パワーストーン使用など（Cutin とログのみ）
// fxTypeOf(moveType): 技の type を FxType へ写す純粋関数。"attack"→attack、"heal"→heal、"miss"→miss、"boost"→boost、それ以外→none
// boost の Phase は fx.magnitude = 0、hp = []、float = null（Boost_Label は固定文言のため phase.label = "強化！" で渡す）

interface HpStep { side: Side; from: number; to: number; float: string | null; }
// float は Floating_Number の文字列（例 "-18", "+12", "+0", "-0"）。HP が動かない側は null

interface Phase {
  actor: Side;
  cutin: { text: string; who: Side };      // Turn_Cutin と Turn_Banner の両方に使う
  rollFace: number | null;                  // 転がす面。アイテム手番は null
  fx: { type: FxType; target: Side; magnitude: number };   // magnitude: 攻撃のダメージ量（強度計算用）。boost は 0
  label?: string;                           // boost のとき "強化！"（Boost_Label）。他は未設定
  hp: HpStep[];                             // この手番の Effect で動かす HP（0〜2 件）
  logLines: string[];                       // 手番の開始時に追加するログ
  rollRow: object | null;                   // showRollRow に渡す値
}

interface Plan {
  phases: Phase[];                          // 1〜2 件。Player → CPU の順
  skippedCpuPhase: boolean;                 // KO のため CPU 手番を見せない
  finalHp: { player: number; cpu: number }; // サーバーの最終値（同期用）
  result: "win" | "lose" | "draw" | null;
  nextTurn: number;
}
```

### 2. HP遷移の導出（`deriveHpSteps`）

これが本設計の中心である。記号は次のとおり。`B` = 前HP、`F` = サーバー最終 HP、`g` = その側の回復量（`heal`）、`l` = その側が受ける攻撃のダメージ量（相手の `damage`）。HP は 0〜100。

画面の手番順は Player → CPU なので、

- **プレイヤー側**は「自分の手番で回復（g）→ CPU の手番で被弾（l）」の順に動く（回復先行）。
- **CPU 側**は「Player の手番で被弾（l）→ 自分の手番で回復（g）」の順に動く（被弾先行）。

途中値 `mid` を次のように定める。

| 側 | 先に起きること | `mid`（1段目後の表示 HP） | 2段目 |
|---|---|---|---|
| プレイヤー | 回復 | `min(100, B + g)` | `mid → F` |
| CPU | 被弾 | `max(B − l, lo)` | `mid → F` |

ここで `lo = (F > 0) ? 1 : 0`。

**最終値の一致（サーバー式との整合）**

- プレイヤー側：`F = clamp(B + g − l) ≤ min(100, B + g) = mid`（`l ≥ 0`、`B + g ≥ 0`）。2 段目は常に「減る、または変わらない」。
- CPU 側：`B ≥ B − l`、かつ `F = clamp(B + g − l) ≥ clamp(B − l)`（`g ≥ 0`）。さらに `F > 0` なら `F ≥ 1 = lo`。したがって `mid ≤ F` で、2 段目は常に「増える、または変わらない」。また `mid ≤ B` なので 1 段目は「減る、または変わらない」。
- どちらも 2 段目の終点は `F` そのものなので、最終段の HP は常にサーバー応答値と一致する。

**`lo` の意味（偽の KO を見せない）**

サーバーは同時適用のため、`B=10, l=20, g=15` のとき CPU の最終 HP は `5` で生存する。単純に `B − l = 0` まで下げると、CPU が一度倒れたように見えてしまう（さらに要件 7.1 により CPU 手番が省略される）。`F > 0` なら `mid ≥ 1` とすることで、サーバーが生存と判断した側を途中で 0 にしない。

**Floating_Number の値**

| 場面 | 表示 | 根拠 |
|---|---|---|
| 攻撃 | `-{サーバーの damage}` | 要件 3.3 の「ダメージ量」。HP が 0 で頭打ちになる場合も技の威力を見せる |
| 回復 | `+{ゲージの実増加量}`（プレイヤー：`mid − B`、CPU：`F − mid`） | 要件 4.2、4.5、4.6（上限超過分は含めない） |
| ダメージ 0 | `-0` | 要件 3.7 |

回復先行のプレイヤー側で `B=95, g=20, l=30` の場合、ゲージは `95 → 100 → 85`、数値は `+5`、`-30` になる。ゲージの 2 段目の減少幅は 15 だが、サーバーの計算（`95+20−30=85`）と一致している。

**KO と CPU 手番の省略**

- `result === "win"` かつ `F.cpu === 0` のとき、CPU 手番を見せない（`skippedCpuPhase = true`）。要件 7.1。`F.cpu === 0` なら `lo = 0` で `mid.cpu = max(B − l, 0) = 0` になることは、`B + g − l ≤ 0` から導ける。したがって Player の Effect 完了時点で CPU の HP ゲージは 0 になる。
- `result === "draw"` かつ両 HP が 0 のときは、両手番とも見せる（要件 7.4）。
- `result === "lose"` は CPU 手番の終わりでプレイヤーの HP が 0 になる。
- ターン上限による `win` / `lose` / `draw`（HP が 0 でない）は省略しない。両手番を見せて通常どおり結果画面へ進む。
- 手番を省略した場合も、プレイヤー側 HP はサーバーの最終値へ手番の最後に無音で合わせる（要件 6.2）。省略した CPU の攻撃はログにも追加しない（サーバーのログには残る）。

### 3. コマンド応答からの導出

`/command` の応答は `player_hp`、`cpu_hp`、`message`、`log`（直近 2 行）、`player_items` で、CPU の技（面・`damage`・`heal`）を含まない。そこで前HP `B` と応答の最終 HP `F` から CPU の行動を逆算する。

| 項目 | 導出 |
|---|---|
| Player 手番（回復薬） | `P1 = min(100, B.player + 30)`。Heal_Effect の数値は `+(P1 − B.player)`。サーバーの `healed` と同じ式 |
| Player 手番（パワーストーン） | HP 変化なし。Turn_Cutin とログのみ（`fx.type = "none"`。アイテム使用では Boost_Effect を出さない。要件 9.8） |
| CPU の被ダメージ量 | `dmgEff = P1 − F.player`（`P1` はアイテム適用後のプレイヤー HP） |
| CPU の回復量 | `healEff = F.cpu − B.cpu` |
| CPU の `fx.type` | `dmgEff > 0` → `attack`（数値 `-dmgEff`）、`healEff > 0` → `heal`（数値 `+healEff`）。どちらも 0 なら、`log` の最終行に「強化」を含めば `boost`（`label = "強化！"`、`hp = []`、数値なし）、それ以外は `miss` |
| CPU の鉛筆の転がし | 面の情報が無いため行わない（現行実装と同じ。`rollFace = null`） |

`F.player = 0` のとき `dmgEff` は実際のダメージ以下になりうるが、ゲージの動きと数値が一致するので許容する。回復薬は 1 度に最大 30 しか回復せず、CPU の回復は `cpu_hp` にしか影響しないので、`dmgEff` と `healEff` は同時に正になることがない。CPU の被ダメージはアイテムの手番に発生しないため、`mid.cpu = B.cpu` として扱う。

降参と鉛筆の交換は CPU 手番を持たない（要件 2.8）。降参は `result = "lose"` を受けて、Effect なしで 800 ms 後に結果画面へ進む。交換は現行どおり即時に表示を差し替え、コマンドを有効に戻す。

### 4. `runPlan`（`app.js`、副作用）

```js
async function runPlan(plan) {
  for (const [i, phase] of plan.phases.entries()) {
    setActive(phase.actor);                       // 前の側の強調を消してから設定
    setBanner(phase.cutin.text, phase.cutin.who);
    await showCutin(phase.cutin);                 // 1200ms
    appendLog(phase.logLines);
    if (phase.rollFace) await viewOf(phase.actor).roll(phase.rollFace);
    if (phase.rollRow) showRollRow(phase.actor, phase.rollRow);
    await withTimeout(playEffect(phase), 10000);  // 10 秒で打ち切り
    setActive(null);
    const last = i === plan.phases.length - 1;
    await sleep(last && plan.result ? ENDING_DELAY : GAP);   // GAP=500, ENDING_DELAY=800
  }
  syncFinalHp(plan);                              // サーバー値へ合わせる
}
```

- `playEffect` は、種類に応じたエフェクトを再生し、**当たったタイミング**で `hp` の各ステップを `setHp` で反映する（要件 6.1：Effect 開始から 500 ms 以内）。
- `setActive(side)` は、両側の `.active` クラスを外してから `side` にだけ付ける。引数が `null` なら全部外す。この実装により「強調が 2 側以上に出ない」ことを構造的に守る（要件 1.4〜1.6）。
- Turn_Cutin の表示とバナーの更新は同じ `phase.cutin` を使うので、文言と色が必ず一致する（要件 1.7）。
- Turn_Cutin の表示中は転がしと Effect を開始しない。`await showCutin` が 1200 ms で解決した直後に次の処理へ進む（要件 1.3）。
- `plan.result` があり、かつ最終 Effect が終わった後は `sleep(800)`、その後 `showResult`。待機中は `busy` のままなので入力を受け付けない（要件 7.3）。
- 勝敗確定を Cutin 表示中に検知した場合（`abortRun`）は、Cutin を消去し、転がしと Effect を開始せず、ハイライトを両側とも消す（要件 1.8）。
- 失敗時（`planTurn` や表示で例外、または 10 秒停止）は、進行中の要素を除去し、`toast` でエラーを知らせ、`busy=false` にしてコマンドを有効に戻す。戦闘状態（`battle`）は書き換えない（要件 2.9）。

### 5. エフェクトの仕様

| 要素 | 実装 | 時間 |
|---|---|---|
| Turn_Cutin | `#effect-layer` 内の `div.turn-cutin`。`textContent` に「あなたのターン！」/「CPUのターン」。`.player` / `.cpu` で色分け | 1200 ms 表示後に除去 |
| Active_Highlight | `.battle-fighter` と `.battle-stage-wrap` に `.active`（枠の光と少し拡大） | 手番の間 |
| Attack_Effect | 弾（`div.fx-bolt`）が actor のステージ中心から target のステージ中心へ移動（CSS 変数 `--dx` / `--dy`）。到達時に target のステージと Fighter_Panel へ `.shake`（400 ms）、ステージ上に赤い `div.fx-flash`（400 ms）。Floating_Number を赤で表示 | 移動 ≤ 700 ms、全体 ≤ 1500 ms |
| 強度 | `intensityOf(damage)`：`damage ≥ 20` で閃光の面積係数 1.6 と揺れ振幅 12px、`< 20` で 1.0 と 6px（比は 1.5 を超える）。`damage = 0` は閃光・揺れなし | |
| Heal_Effect | actor のステージ/パネルに緑の粒（`div.fx-sparkle` × 8）が下から上へ。Floating_Number を緑で表示 | 全体 ≤ 1500 ms、終了後は粒を削除 |
| Boost_Effect | `playEffect` の `boost` 分岐が Heal_Effect と同じ粒（`div.fx-sparkle` × 8）を生成し、オレンジ版のクラス `.fx-sparkle.boost`（`#fb923c`）を付ける。actor の Fighter_Panel 付近に `div.fx-float.boost`（オレンジ）で「強化！」を表示（`textContent`、1000 ms 後に除去）。HP は動かさない（`hp = []`）。`fx-sparkle` のアニメーションは Heal と共有する | 全体 ≤ 1500 ms、終了後は粒とラベルを削除 |
| Miss_Effect | actor のステージに灰色（`#808080`、輝度 128 以下）の「MISS」。actor の鉛筆表示（`.stage`）を左右 ±8px、周期 100 ms で 300 ms 揺らして元の位置へ戻す。HP は動かさない | 「MISS」は 1000 ms、全体 ≤ 1500 ms |
| Floating_Number | `div.fx-float`。`textContent` に文字列を設定。target の Fighter_Panel の矩形から計算した位置（パネル境界から 100px 以内）に置き、上へ移動して 1000 ms 後に除去 | 1000 ms |

Floating_Number の座標は、`#effect-layer` と Fighter_Panel の `getBoundingClientRect()` の差から求める。

### 6. 時間配分

1 手番の最長を次のとおり見積もる。

| 区間 | 値 |
|---|---|
| Turn_Cutin | 1200 ms（終了から開始まで 100 ms 以内。実装は同一の `await` なので ≈0 ms） |
| 鉛筆の転がし | 1100 ms（`pencilView.roll`） |
| Effect | ≤ 1500 ms |
| 間（GAP） | 500 ms（要件の 500〜1500 ms の下限） |

両手番で `2 × (1200 + 1100 + 1500 + 500) = 8600 ms` となり、「押下から次ターンの Player Cutin 開始まで 9000 ms 以内」（要件 2.7）を満たす。ネットワーク待ち（API 応答）はこの見積もりに含めない。`estimateDuration(plan)` で同じ式を計算し、テストで確認する。

### 7. Reduced_Motion

```css
@media (prefers-reduced-motion: reduce) {
  .shake, .miss-wobble, .fx-bolt, .fx-sparkle, .fx-float { animation: none !important; transition: none !important; }
  /* 位置と大きさは変えず、色と文言は通常時と同じ */
}
```

- `.fx-sparkle.boost` と `.fx-float.boost` も同じ `animation: none` の対象に含める（`.fx-sparkle`、`.fx-float` の指定がそのまま効く）。色（`#fb923c`）と「強化！」の文言は変えない。
- Cutin、閃光の色、Floating_Number、MISS の文字は表示する（動かさない）。
- 弾は移動させず、target の位置にそのまま表示する。粒は静止したまま表示し、終了時に除去する。
- 時間は `sleep` で管理するので、アニメーションが無効でも同じ進行になる。

### 8. 表示の安全性

- Floating_Number、ログ、MISS、Cutin はすべて `textContent` で設定する。`innerHTML` は使わない（要件 8.7）。
- `#effect-layer` は `pointer-events: none`。子要素も同様で、ボタン操作を妨げない（要件 8.3）。
- Effect 終了後は 500 ms 以内に子要素をすべて `remove()` する（要件 8.4）。
- Boost_Label も `textContent` で設定する（要件 9.7）。

### 9. 対戦画面の左右の高さ（CSS 方針、要件 10）

説明文（`.char-desc` / `.fighter-char-mini .char-text`）が長いと、その側の `.battle-fighter` だけが縦に伸び、左右の高さが揃わず HP ゲージとステージの位置もずれる。JavaScript は変えず、`frontend/styles.css` だけで次のとおり直す。

- `.battle-hp-area`（左右の Fighter_Panel を並べるグリッド）に `align-items: stretch` を指定し、同じ行の高さを両側で共有させる。
- `.battle-fighter` に `height: 100%` を指定し、行の高さいっぱいに伸ばす。内部は縦方向の flex にして、説明文の下に HP ゲージとステージを置く。余った高さは説明文の領域が吸収し、HP ゲージとステージは左右同じ位置から始まる。
- 説明文は `display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; text-overflow: ellipsis;` で行数を制限し、`overflow-wrap: anywhere` で長い語も折り返す。行数制限の上限により、片側の説明文が極端に長くても全体の高さが増えすぎない。
- グリッド列は `minmax(0, 1fr)`、`.battle-fighter` と説明文を含む flex/grid の子には `min-width: 0` を指定し、長い文字列が列幅を押し広げて左右の幅が変わることを防ぐ。
- `index.html` の変更は原則不要。クラス名が構造に合わない場合に限り最小限の変更をする。

この修正は見た目だけの変更で、自動テストの対象外とし、実機（長い説明文と短い説明文の組合せ）で目視確認する。

## Data Models

### 画面状態（既存の `battle` を拡張しない）

`battle`（`player_hp`、`cpu_hp`、`turn`、`result`、`player_items` ほか）は既存のまま。`planTurn` は `before = { player: battle.player_hp, cpu: battle.cpu_hp }` を受け取り、`battle` は `syncFinalHp` / `applyState` の時点で初めて書き換える。これにより、失敗時に「API 呼び出し前の値のまま」を保てる（要件 6.7、8.6）。

### API 応答（変更なし）

`roll` 応答：

```json
{
  "player": {"face":3,"name":"…","type":"attack","damage":18,"heal":0,"boost":0,"hp":82},
  "cpu":    {"face":5,"name":"…","type":"heal","damage":0,"heal":12,"boost":0,"hp":100},
  "turn": 2, "result": null, "log": ["…","…"], "player_boost": 0, "cpu_boost": 0
}
```

`command` 応答：`message`、`player_hp`、`cpu_hp`、`turn`、`result`、`log`、`player_items`、`player`、`player_boost`、`cpu_boost`。

### Plan（クライアント内のみ）

「Components and Interfaces」の `Plan` / `Phase` / `HpStep`。保存や送信はしない。

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

対象は、DOM に依存しない `planTurn` と周辺の純粋関数である。テストの入力は、前HP（0〜100 の整数。ただし生存中の対戦なので両 HP とも 1〜100 を基本とする）、両者の技（`attack` / `heal` / `miss` / `boost`、威力 0〜40、ブースト込み）から、`engine.resolve_turn` と同じ式で応答を作って生成する。

### Property 1: 最終HPはサーバー応答値と一致する

*For any* 前HP、*for any* 両者の技の組合せ（`roll` 応答）と、同時適用の式で得た最終 HP について、`planTurn` が返す各側の最後の `HpStep.to`（手番を省略した場合は `finalHp`）は、応答の `player.hp` / `cpu.hp` と一致する。

**Validates: Requirements 6.1, 6.2**

### Property 2: HP遷移は範囲内で、各段の向きが導出ルールに従う

*For any* 前HPと `roll` 応答について、すべての `HpStep` の `from` / `to` は 0〜100 の範囲内にあり、各側の `from → to` は 1 つ前の段の `to` から始まる。プレイヤー側は 1 段目で減らず（回復）、2 段目で増えない。CPU 側は 1 段目で増えず（被弾）、2 段目で減らない。さらにサーバーの最終 HP が 0 より大きい側は、途中値が 0 にならない。

**Validates: Requirements 3.4, 4.3, 4.5, 4.6, 5.3**

### Property 3: Floating_Number はゲージの実際の動きと技の内容に一致する

*For any* 前HPと `roll` 応答について、回復の Floating_Number は `+N` で `N` はそのゲージ段の増加量（上限 100 での頭打ち後の量）に等しい。攻撃の Floating_Number は `-D` で `D` は応答の `damage` に等しい（`D = 0` なら `-0`）。ミスと `none` の手番は HP を動かさず、数値を持たない。

**Validates: Requirements 3.3, 3.7, 4.2, 4.5, 4.6, 5.3**

### Property 4: 手番の順序と、KO 時の CPU 手番の省略

*For any* `roll` 応答について、`plan.phases` は Player → CPU の順で並ぶ。`result` が `win` かつ最終 CPU HP が 0 のとき、CPU 手番は含まれず（`skippedCpuPhase = true`）、Player 手番の終わりで CPU の HP は 0 になる。`draw` かつ両 HP が 0 のときは両手番を含む。それ以外では両手番を含む。

**Validates: Requirements 2.1, 7.1, 7.2, 7.4**

### Property 5: 手番ごとに Active_Highlight は 1 側以下、Cutin とバナーは同じ内容

*For any* 計画と、再生中の任意の時点について、強調される側の数は 1 以下である。各 `phase` の Cutin 文言は actor が `player` なら「あなたのターン！」、`cpu` なら「CPUのターン」で、バナーの色（`who`）は actor と同じである。

**Validates: Requirements 1.1, 1.2, 1.4, 1.5, 1.6, 1.7**

### Property 6: 計画の所要時間は上限内

*For any* 計画について、`estimateDuration(plan)`（Cutin 1200 + 転がし + Effect 最長 + 間）の合計は、Player の押下から次の Player Cutin 開始まで 9000 ms 以内で、各手番の間は 500〜1500 ms の範囲にある。

**Validates: Requirements 2.3, 2.4, 2.7**

### Property 7: 大ダメージほど強度が高い

*For any* `damage ≥ 20` と *for any* `damage' < 20` について、`intensityOf(damage)` の閃光の面積係数と揺れの振幅は、`intensityOf(damage')` の 1.5 倍以上になる。`damage = 0` のとき閃光と揺れはない。

**Validates: Requirements 3.5, 3.7**

### Property 8: コマンド応答からの導出もサーバー最終 HP に着地する

*For any* 前HPと回復薬/パワーストーンの使用、*for any* CPU の技について、サーバーの `/command` と同じ式で得た応答から `planTurn(…, "use_item")` を作ると、最終段の HP は応答の `player_hp` / `cpu_hp` と一致する。回復薬の Floating_Number は `+(min(100, B + 30) − B)`、CPU の `fx.type` は、プレイヤー HP の減少があれば `attack`、CPU HP の増加があれば `heal` になる。

**Validates: Requirements 2.2, 4.4, 6.2**

### Property 9: 表示文字列は HTML として解釈されない

*For any* 文字列（`<`、`&`、引用符、タグを含む）について、ログ行と Floating_Number に設定した後、その要素の子要素は生成されず、`textContent` は入力と同一である。

**Validates: Requirements 8.7**

### Property 10: 強化の Phase は HP を動かさず、アイテム使用では Player の強化は生成されない

*For any* 前HPと、*for any* `boost` 技を含む `roll` 応答と、*for any* `/command` 応答について、`fx.type` が `boost` の `Phase` は `hp` が空配列、`fx.magnitude` が 0、`label` が「強化！」になる。また `use_item` の Player 手番は `fx.type` が `boost` にならない（回復薬は `heal`、パワーストーンは `none`）。CPU 手番は `dmgEff = 0`、`healEff = 0` かつログ最終行に「強化」を含む場合に限り `boost` になる。

**Validates: Requirements 9.1, 9.2, 9.3, 9.8**

## Error Handling

| 状況 | 対応 | 要件 |
|---|---|---|
| API 失敗（HTTP エラー、ネットワーク） | Cutin/Effect を出さずに `toast` でエラー表示。`busy=false` にしてコマンドを 1 秒以内に有効化。`battle`（HP、ターン、ログ）は変更しない | 6.7、8.5、8.6 |
| 応答に `player_hp`/`cpu_hp`（`roll` では `player.hp`/`cpu.hp`）が無い | 同上。`planTurn` が `TypeError` 相当の例外を投げ、`takeAction` の `catch` が処理 | 6.7 |
| Effect が 10 秒以内に終わらない | その Effect を打ち切り（要素を除去）。決着があれば最終 HP に更新して結果画面へ。決着が無ければ中断してエラー表示とコマンド有効化 | 2.9、7.5 |
| Cutin 表示中の決着（通信側の結果取得で `result` が確定） | Cutin を即消去し、転がしと Effect を開始せず、ハイライトを消す | 1.8 |
| 回復薬などの CPU 手番の逆算で `dmgEff`/`healEff` が両方 0 | `log` の最終行に「強化」が含まれれば `boost`、そうでなければ `miss` | 3.7、5.1、9.1 |
| `prefers-reduced-motion` が有効 | CSS で移動系アニメーションを無効にし、時間管理は `sleep` のまま | 8.1、8.2 |
| `HP` が範囲外の値で返る | 表示前に `Math.max(0, Math.min(100, n))` で丸める（ゲージ幅 %） | 3.4、4.5 |

「画面を表示しているのに Effect が残る」事態を避けるため、`runPlan` の `finally` で `#effect-layer` の子要素をすべて除去し、`setActive(null)` を呼ぶ。

## Testing Strategy

### 方針

- `planTurn` と周辺（`deriveHpSteps`、`estimateDuration`、`intensityOf`）は純粋関数で、入力の組合せが多く（前HP、技、威力、クランプ）境界条件が重要なので、プロパティテストを使う。
- Cutin・エフェクトの見た目、CSS キーフレーム、`prefers-reduced-motion`、Effect_Layer の `pointer-events`、ボタンの有効/無効といった UI の描画と時間は、プロパティテストの対象外とし、例示テストとスナップショット（目視確認を含む）で確認する。

### プロパティテスト

- ライブラリ：`fast-check`（JavaScript）。自前の乱数生成は書かない。実行は Node の `vitest`（`--run`）を想定する。`frontend/` には現在 `package.json` が無いため、テスト用の `package.json`（devDependencies：`vitest`、`fast-check`、必要なら `jsdom`）を `frontend/` に追加する。この追加はアプリの実行には影響しない。
- 各プロパティは**単一のプロパティテスト**で実装し、`numRuns` は 100 以上にする。
- 各テストに次の形式のタグコメントを付ける。
  - `Feature: turn-based-battle-effects, Property 1: 最終HPはサーバー応答値と一致する`
  - 以降 Property 2〜10 も同様。
- ジェネレータ：前HP（1〜100）、面（`attack`/`heal`/`miss`/`boost`）、威力（0〜40）、ブースト（0〜30）、結果（`engine._judge` と同じ判定）。応答は `engine.resolve_turn` / `/command` と同じ式を JS 側に写した「オラクル」関数で作る。これで Property 1 は「導出ロジックがサーバー式と整合する」ことを検証する。
- 境界は生成範囲に含める：前HP 95 に回復 20、前HP 10 に被弾 20 かつ回復 15、ダメージ 0、回復上限（前HP 100）、双方 KO（draw）。Property 2 の `lo` の扱いはこれらで検証する。

### 例示テスト（ユニット）

- Cutin の文言と表示時間（1200 ms）、Cutin 中は転がしを開始しないこと（フェイクタイマー）。
- Player Effect → CPU Effect の順序と間（500 ms）、再生中はコマンドボタンが無効で、完了後 100 ms 以内に有効になること。
- 攻撃・回復・ミス各エフェクトで要素が生成され、時間経過後にすべて除去されること。
- ミス時に HP の数値とゲージ幅が変わらないこと。
- 降参と鉛筆交換で CPU 手番が出ないこと。
- `fetch` を失敗させたとき、Cutin/Effect が出ず、HP・ターン・ログが前の値のままで、1 秒以内にコマンドが有効に戻ること。
- 決着時：最終 Effect の 800〜1500 ms 後に S-05 へ遷移し、その間は入力を受け付けないこと。10 秒のタイムアウトで打ち切られること。

### スナップショット/目視

- `styles.css` の `prefers-reduced-motion` 内に、移動系アニメーションを無効にする宣言があること。
- `#effect-layer` に `pointer-events: none` があること。
- 実機（ブラウザ）で、通常設定と「視差効果を減らす」設定の両方で、1 ターンの流れを確認する。

### プロパティテストを使わない箇所

Cutin やエフェクトの表示、CSS アニメーション、タイマーによる進行は、副作用と描画が中心で、入力を変えてもテストが見つける不具合が増えない。これらは例示テストとスナップショットで扱う。
