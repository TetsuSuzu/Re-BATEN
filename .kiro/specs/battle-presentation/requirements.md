# Requirements Document

## Introduction

対戦画面（S-04 `screen-battle`）の演出に関する要件。対象は `frontend/app.js`、`frontend/battle-plan.js`、`frontend/styles.css`、`frontend/index.html`。ターンの進行、技発動結果のポップアップ、攻撃・回復・強化・ミスのエフェクト、HP とログの更新、画面レイアウトを扱う。手番はターンバナーと Active_Highlight で示し、技の結果は Skill_Result_Popup とバトルログに出す。

範囲外: バックエンド API とダメージ計算の変更（乱数と勝敗判定はサーバー側）、効果音、スマートフォン向けレイアウト、パワーストーンの専用エフェクト。

## Glossary

- **Battle_Screen**: 対戦画面（`#screen-battle`）
- **Turn_Banner**: 現在の手番を示す常設の表示（`#turn-banner`）
- **Active_Highlight**: 手番側の Fighter_Panel とステージ（`.battle-fighter.<side>-side`、`.<side>-stage-wrap`）に付ける `active` クラスによる強調表示
- **Fighter_Panel**: 各側の名前、キャラクター、HP ゲージを含む領域（`.battle-fighter`）
- **Battle_Plan**: 1 ターンの演出順序を決める計画（`BattlePlan.planTurn` の戻り値）。DOM に触れない純粋ロジック
- **Phase**: Battle_Plan の要素。Actor（`player` または `cpu`）1 回分の手番
- **Roll_Phase**: 鉛筆を転がす操作（`/roll`）で生じる Phase。`rollFace` と `skillPopup` を持つ
- **Item_Phase**: アイテム使用（`/command` の `use_item`）で生じる Phase。`rollFace` と `skillPopup` は持たない
- **Skill_Result_Popup**: 技の発動結果（Actor、面番号、技名、効果内容）を表示するポップアップ（`.skill-popup`）
- **Effect_Layer**: 演出専用レイヤー（`#effect-layer`）。ポインター操作を受け付けない
- **Effect**: Phase の技エフェクト。Attack / Heal / Boost / Miss の 4 種類と、HP 反映だけを行う `none`
- **Floating_Number**: 効果量を示す浮かぶ数値（`-18`、`+12`）。`.fx-float`
- **Boost_Label**: 強化 Effect で浮かぶ「強化！」の文字
- **Battle_Log**: 対戦ログ（`#battle-log`）
- **Skill_Log_Entry**: Roll_Phase の技発動結果に対応する Battle_Log のエントリ
- **Desk_Center**: `.desk-bg` の矩形の中心
- **HP_Area**: HP ゲージエリア全体（`.battle-hp-area`）
- **Target_Side**: 技の効果を受ける側。攻撃は相手側、回復と強化は技を出した側
- **Reduced_Motion**: `prefers-reduced-motion: reduce` が有効な状態

## Requirements

### Requirement 1: 手番の表示

**User Story:** プレイヤーとして、自分の手番と CPU の手番の区切りを見失いたくない。

#### Acceptance Criteria

1. THE Battle_Screen SHALL 手番の開始を示す専用のポップアップ（旧 Turn_Cutin）を表示しない。DOM にも追加しない
2. WHEN Phase の再生が始まる, THE Battle_Screen SHALL Turn_Banner をその Actor の文言と色（`player` / `cpu`）に更新し、その Actor の側にだけ Active_Highlight を付ける
3. THE Battle_Screen SHALL どの時点でも、Active_Highlight を付ける側を 1 つ以下にする
4. WHEN Phase の Effect が終わる, THE Battle_Screen SHALL Active_Highlight を外してから `GAP_MS`（50ms）待ち、次の Phase へ進む
5. WHEN 対戦が続行したまま Battle_Plan の再生が終わる, THE Battle_Screen SHALL Turn_Banner をプレイヤーの手番に戻す
6. THE Battle_Plan SHALL Phase の所要時間の見積もりに、ロール（`ROLL_MS`）、Skill_Result_Popup（`SKILL_POPUP_MS`）、Effect（`EFFECT_MAX_MS`）、間（`GAP_MS`、最後の Phase で決着があるときは `ENDING_DELAY_MS`）だけを加算する

### Requirement 2: ターンの進行と入力の制御

**User Story:** プレイヤーとして、自分の行動の結果を見終えてから相手の行動が始まってほしい。

#### Acceptance Criteria

1. WHEN プレイヤーが「えんぴつを転がす」を押す, THE Battle_Screen SHALL 次の順に、前の項目の完了を待ってから次を始める: プレイヤーの Roll_Phase（回転、Skill_Result_Popup、Effect）、CPU の Roll_Phase
2. WHILE Battle_Plan の再生中（`busy`）, THE Battle_Screen SHALL すべてのコマンドボタンを無効にする
3. WHEN Battle_Plan の再生が終わり対戦が続行する, THE Battle_Screen SHALL サーバーの応答値（`player_hp`、`cpu_hp`、`turn`、`player_items`）で画面を更新し、コマンドボタンを有効に戻す（残数が 0 のアイテムと鉛筆交換を除く）
4. WHEN 鉛筆の交換または降参を選ぶ, THE Battle_Screen SHALL CPU の Phase を再生しない（Phase 数は 0）
5. IF API 呼び出しが失敗する、または応答から計画を作れない, THEN THE Battle_Screen SHALL 演出を始めず、エラーを `toast` で表示し、HP、ターン、ログを呼び出し前の値のまま保ち、コマンドボタンを有効に戻す
6. IF 再生中に Effect が `EFFECT_TIMEOUT_MS`（10000ms）以内に完了しない、またはエラーが起きる, THEN THE Battle_Screen SHALL 決着がなければ再生を中断してエラーを表示し、決着があれば Effect を打ち切って結果画面へ進む
7. WHEN 再生が終わる, THE Battle_Screen SHALL Effect_Layer の子要素をすべて取り除き、Active_Highlight を外す

### Requirement 3: 技発動結果のポップアップ

**User Story:** プレイヤーとして、どの技が発動し、どんな効果だったかを一目で知りたい。

#### Acceptance Criteria

1. WHEN Roll_Phase の鉛筆の回転が完了する, THE Battle_Screen SHALL Effect_Layer 上に Skill_Result_Popup を 1 つ表示する。中心は Actor によらず Desk_Center に一致させる
2. THE Skill_Result_Popup SHALL Actor の表示名（「あなた」または「CPU」）、面番号、技名、効果内容を含む
3. THE Skill_Result_Popup SHALL 効果内容を技の種類に応じて表示する: 攻撃は「{n}ダメージ」、回復は「HP{n}回復」、強化は「次の攻撃を強化」、ミスとその他は「何も起こらない」。`{n}` は 0 以上の整数に丸める。文言は現在の Locale で出す
4. IF 技名または面番号が取得できない, THEN THE Skill_Result_Popup SHALL その項目を「不明」と表示し、残りの項目は通常どおり表示する
5. THE Skill_Result_Popup SHALL Actor がプレイヤーのときと CPU のときで配色を変える（`.skill-popup.player` / `.skill-popup.cpu`）
6. WHEN Skill_Result_Popup の表示から `SKILL_POPUP_MS`（2200ms）が経過する, THE Battle_Screen SHALL それを取り除き、続けて Phase の Effect を始める
7. WHILE Skill_Result_Popup が表示されている, THE Battle_Screen SHALL 同時に表示する Skill_Result_Popup を 1 つに限る（表示の前に既存のものを取り除く）
8. THE Skill_Result_Popup SHALL ポインター操作を受け付けない（`pointer-events: none`）
9. THE Battle_Screen SHALL Skill_Result_Popup の位置と大きさを `popupPlacementOf` で決める。幅と高さは「ポップアップ自身の大きさ」「`.desk-bg` の幅・高さから両側の余白 8px を引いた値」「`.battle-stages` の幅・高さ」の最小値以下に収める
10. IF 演出中にエラーが起きる、またはポップアップの表示開始から `POPUP_TIMEOUT_MS`（5000ms）以内に完了しない, THEN THE Battle_Screen SHALL Skill_Result_Popup を取り除き、同じ箇所で Skill_Log_Entry を追記する
11. WHEN 結果画面へ遷移する, THE Battle_Screen SHALL 残っている Skill_Result_Popup をすべて取り除き、再生途中の Roll_Phase の Skill_Log_Entry を、結果画面の表示前に追記する
12. THE Battle_Screen SHALL 技発動結果の常設表示エリア（旧 `.roll-result-area`）を持たない

### Requirement 4: 攻撃・回復・強化・ミスのエフェクト

**User Story:** プレイヤーとして、技の種類の違いを見た目で分かるようにしたい。

#### Acceptance Criteria

1. WHEN 攻撃の Effect が始まり、ダメージが 1 以上である, THE Effect_Layer SHALL 技を出した側のステージから Target_Side のステージへ移動する弾を `BOLT_MS`（450ms）で表示する
2. WHEN 弾が Target_Side に届く, THE Battle_Screen SHALL Target_Side のステージ全体を覆う赤い閃光を `FLASH_MS`（400ms）表示し、ステージと Fighter_Panel を `SHAKE_MS`（400ms）揺らし、HP を減らし、ダメージ量の Floating_Number（赤、`-n`）を `FLOAT_MS`（700ms）表示する
3. WHERE 攻撃のダメージが 20 以上である, THE Battle_Screen SHALL 閃光の倍率を 1.6、揺れの強さを 12px にする。20 未満では 1.0 と 6px にする（`intensityOf`）
4. IF 攻撃のダメージが 0 である, THEN THE Battle_Screen SHALL 弾、閃光、揺れを出さず、Floating_Number に `-0` を表示し、HP を変えない
5. WHEN 回復の Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージに緑の光の粒（`SPARKLE_COUNT` = 8 個）を下から上へ動かして表示し、`HEAL_HP_DELAY_MS`（300ms）後に HP を増やし、実際に増えた量の Floating_Number（緑、`+n`）を表示する。上限 100 を超える分は含めない。すでに 100 のときは `+0`
6. WHEN 強化の Effect が始まる, THE Effect_Layer SHALL 回復と同じ粒をオレンジ（`#fb923c`）で表示し、技を出した側の Fighter_Panel 付近に Boost_Label（「強化！」、現在の Locale）を `FLOAT_MS` 表示する。Effect は `BOOST_MS`（1300ms）で終わり、HP は変えない
7. WHEN ミスの Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージに「MISS」の文字を `MISS_MS`（700ms）表示し、その側の鉛筆を `WOBBLE_MS`（300ms）左右にぶらす。HP は変えない
8. THE Battle_Screen SHALL どの Effect も 1500ms 以内に終わらせ、終了時に Effect が作った要素をすべて取り除く
9. THE Battle_Screen SHALL Floating_Number、Boost_Label、MISS の文字、ログの文字列を `textContent` で設定する。HTML として解釈させない

### Requirement 5: HP とバトルログの更新タイミング

**User Story:** プレイヤーとして、エフェクトと数値の変化を同じタイミングで見たい。

#### Acceptance Criteria

1. THE Battle_Plan SHALL HP の変化を Phase ごとの `hp` ステップ（`side`、`from`、`to`、`float`）として持つ。ロールでは、プレイヤー側は回復を先に、CPU 側は被弾を先に適用する中間値を `deriveHpSteps` で求め、最終値は必ずサーバーの応答値と一致させる
2. THE Battle_Plan SHALL 1 Phase の HP 値を 0〜100 に丸める。`player.hp`、`cpu.hp` が数値でない応答には `TypeError` を投げる
3. WHEN Roll_Phase の回転が始まる, THE Battle_Screen SHALL その Phase の Skill_Log_Entry を追記しない
4. WHEN Roll_Phase の Skill_Result_Popup が取り除かれる, THE Battle_Screen SHALL Phase につき Skill_Log_Entry を 1 件だけ、Effect の開始より前に追記する。追記順はポップアップの表示順（プレイヤー、CPU）に一致する
5. WHEN Item_Phase、鉛筆交換、降参が再生される, THE Battle_Screen SHALL ログを Phase の先頭で追記する。Skill_Result_Popup の表示や除去を待たない
6. THE Battle_Log SHALL 新しい行を先頭に追加し、既存の行を削除しない（`appendLog`）
7. WHEN Battle_Plan の再生が終わる, THE Battle_Screen SHALL 双方の HP、`turn-no`、アイテムの残数をサーバーの応答値に合わせる

### Requirement 6: 転がし以外の行動

**User Story:** 開発者として、アイテムなどの行動での演出の扱いを明確にしたい。

#### Acceptance Criteria

1. THE Battle_Screen SHALL Item_Phase、鉛筆交換、降参の再生中に Skill_Result_Popup を表示しない
2. WHEN 回復薬を使う, THE Battle_Plan SHALL プレイヤーの Phase に回復の Effect（`+n`、実際に増えた量）を持たせる。パワーストーンの場合、プレイヤーの Phase の Effect は `none`（HP とログの反映のみ）にする
3. WHEN アイテムを使う, THE Battle_Plan SHALL CPU の Phase も作る。種類は HP の変化から求める: プレイヤーの HP が減っていれば攻撃、CPU の HP が増えていれば回復、どちらでもなければ応答の `cpu_face_type` が `boost` のとき強化、それ以外はミス。表示文言のログ文字列は参照しない
4. WHEN アイテムの使用で Phase が再生される, THE Battle_Screen SHALL Phase のログを `res.message` とサーバーのログの最後の 1 行から作る
5. WHEN 降参する, THE Battle_Plan SHALL Phase 0 件、`result` が `lose` の計画を返す
6. WHEN 鉛筆を交換する, THE Battle_Screen SHALL 交換後の鉛筆で `fillFighter` を呼び直し、3D 鉛筆を元の長さ（`setShave(0)`）と 1 面に戻し、ターンを進めない

### Requirement 7: 決着の演出

**User Story:** プレイヤーとして、決着の瞬間まで演出を見たい。

#### Acceptance Criteria

1. WHEN プレイヤーの Effect の完了時点で CPU の HP が 0 でサーバーの `result` が `win` である, THE Battle_Plan SHALL CPU の Phase を作らない
2. WHEN 双方の HP が 0 になる（`draw`）, THE Battle_Plan SHALL プレイヤーの Phase の後に CPU の Phase も作る
3. WHEN 最後の Phase の Effect が終わる, THE Battle_Screen SHALL `ENDING_DELAY_MS`（700ms）待ってから結果画面（S-05）へ遷移する。Phase のない決着（降参）も同じ時間待つ
4. WHILE 決着後の待ち時間にある, THE Battle_Screen SHALL コマンドボタンを無効のままにする
5. WHEN 結果画面を表示する, THE Battle_Screen SHALL 勝敗、双方の HP、経過ターン数（`battle.turn - 1`）を現在の Locale で表示する

### Requirement 8: 動きの軽減と安全性

**User Story:** プレイヤーとして、動きの少ない表示も選びたい。

#### Acceptance Criteria

1. WHILE Reduced_Motion が有効である, THE Battle_Screen SHALL 揺れ、ぶれ、弾、粒、Floating_Number、Skill_Result_Popup のアニメーションを再生しない。最終状態で表示し、表示時間は通常と同じにする
2. WHILE Reduced_Motion が有効である, THE Battle_Screen SHALL 弾を動かさずに Target_Side の位置へ置き、閃光の色、MISS の文字、Boost_Label、Skill_Result_Popup の内容を通常と同じにする
3. THE Effect_Layer SHALL ポインター操作（クリック、タップ、ホバー）を受け付けず、下の要素（コマンドボタンを含む）を操作できる状態に保つ

### Requirement 9: 対戦画面のレイアウト

**User Story:** プレイヤーとして、説明文が長くても、左右が同じ高さで並んでほしい。ログも安定した大きさで見たい。

#### Acceptance Criteria

1. THE Battle_Screen SHALL プレイヤー側と CPU 側の Fighter_Panel を、説明文の長さにかかわらず同じ高さで表示する（`.battle-hp-area` の `align-items: stretch`、`.battle-fighter` の `height: 100%`）
2. THE Battle_Screen SHALL キャラクターの説明文（`.char-desc`、`.fighter-char-mini .char-text span`）を 3 行で切り、末尾を省略記号にする。残りの高さは `.fighter-char-mini`（`flex: 1`）が吸収し、HP ゲージの位置を左右で揃える
3. THE Battle_Log SHALL ログが 0 件のときも 1 件以上のときも同じ固定の高さ（160px）で表示し、縦方向のスクロールバーを常に表示する（`overflow-y: scroll`、`scrollbar-gutter: stable`）
