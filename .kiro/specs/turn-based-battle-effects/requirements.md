# Requirements Document

## Introduction

バトエン復活の対戦画面（S-04 `screen-battle`）では、現状、ターンバナー（`turn-banner`）の文字が切り替わり、結果行とログに文字列が出るだけである。そのため、自分のターンとCPUのターンの区切りが分かりにくく、ターンがすぐに切り替わったように感じられる。また、攻撃・回復・ミスの違いが文字でしか伝わらない。

本機能では、次の2点をフロントエンド（`frontend/app.js`、`frontend/styles.css`、`frontend/index.html`）に追加する。

1. 「自分のターン → 相手のターン → 自分のターン …」の区切りが見えるターン制バトルの演出
2. 攻撃・回復・ミスそれぞれのエフェクト

範囲外：バックエンド API とダメージ計算の変更（乱数と勝敗判定はサーバー側のまま）、パワーストーン（アイテム使用）の専用エフェクト、効果音、スマホ向けレイアウトの最適化。

## Glossary

- **Battle_Screen**: 対戦画面（S-04 `screen-battle`）。
- **Player**: 画面を操作するプレイヤー。画面上の表示名は「あなた」。
- **CPU**: 対戦相手。
- **Turn_Banner**: 現在の手番を示す既存の表示（`turn-banner`）。
- **Turn_Cutin**: 手番の切り替わり時に Battle_Screen 中央へ大きく重ねて表示する演出。「あなたのターン！」または「CPUのターン」と表示する。
- **Active_Highlight**: 手番側の Fighter_Panel とステージ（`player-stage-wrap` / `cpu-stage-wrap`）に付ける強調表示。
- **Fighter_Panel**: 各側の名前・キャラクター・HPゲージを含む表示領域（`battle-fighter`）。
- **Turn_Sequence**: 1ターンの表示の流れ。Player の手番、CPU の手番の順に進む。
- **Action_Phase**: Turn_Sequence のうち、片方の側が技を出す区間。Turn_Cutin、鉛筆の転がし、Effect、HPゲージの更新を含む。
- **Effect_Layer**: Battle_Screen 上に重ねる演出専用の表示層。操作を妨げない。
- **Attack_Effect**: 攻撃技の演出。
- **Heal_Effect**: 回復技の演出。
- **Miss_Effect**: ミス技の演出。
- **Floating_Number**: 効果量を示す数値（例：`-18`、`+12`）。対象側の Fighter_Panel 付近に表示し、上方向へ移動しながら消える。
- **HP_Gauge**: 各側の HP ゲージ（`hp-gauge-fill`）。
- **Battle_Log**: 対戦ログ（`battle-log`）。
- **Command_Area**: コマンドボタン群（`command-area`）。
- **Reduced_Motion**: ブラウザの `prefers-reduced-motion: reduce` 設定が有効な状態。
- **Target_Side**: 技の効果を受ける側。攻撃は相手側、回復は技を出した側。
- **Boost_Effect**: 強化（boost）技の演出。Heal_Effect と同じ上昇する粒の表示で、色をオレンジ（#fb923c）にしたもの。
- **Boost_Label**: Boost_Effect で技を出した側の Fighter_Panel 付近に表示する、オレンジ色の浮かぶ文字「強化！」。

## Requirements

### Requirement 1: 手番の切り替わりの表示

**User Story:** プレイヤーとして、自分のターンとCPUのターンの切り替わりをはっきり見たい。ターンがいつ替わったかを見失わないようにするためである。

#### Acceptance Criteria

1. WHEN Player の Action_Phase が始まる, THE Battle_Screen SHALL Turn_Cutin に「あなたのターン！」を 1200 ミリ秒間表示する
2. WHEN CPU の Action_Phase が始まる, THE Battle_Screen SHALL Turn_Cutin に「CPUのターン」を 1200 ミリ秒間表示する
3. WHILE Turn_Cutin が表示されている, THE Battle_Screen SHALL 鉛筆の転がしの開始と Effect の開始を行わず、Turn_Cutin の表示終了（1200 ミリ秒経過）から 100 ミリ秒以内に Action_Phase の処理を開始する
4. WHILE Player の Action_Phase が進行している, THE Battle_Screen SHALL Player 側の Fighter_Panel とステージの両方に Active_Highlight を表示し、CPU 側の Fighter_Panel とステージには Active_Highlight を表示しない
5. WHILE CPU の Action_Phase が進行している, THE Battle_Screen SHALL CPU 側の Fighter_Panel とステージの両方に Active_Highlight を表示し、Player 側の Fighter_Panel とステージには Active_Highlight を表示しない
6. WHEN 手番が切り替わる, THE Battle_Screen SHALL 前の手番側の Active_Highlight を消してから次の手番側の Active_Highlight を表示し、どの時点でも Active_Highlight が表示される側を 1 つ以下にする
7. WHEN Turn_Cutin が表示される, THE Turn_Banner SHALL Turn_Cutin の表示開始から 100 ミリ秒以内に、Turn_Cutin と同じ手番の文言と色（Player は `player`、CPU は `cpu`）に更新される
8. IF Turn_Cutin の表示中にバトルが終了する（勝敗が確定する）, THEN THE Battle_Screen SHALL Turn_Cutin を直ちに消去し、鉛筆の転がしと Effect を開始せず、Active_Highlight を両側とも表示しない

### Requirement 2: ターン進行の順序と間

**User Story:** プレイヤーとして、自分の行動の結果を見終えてから相手の行動が始まってほしい。1ターンの流れを目で追えるようにするためである。

#### Acceptance Criteria

1. WHEN Player が「鉛筆を転がす」を押す, THE Battle_Screen SHALL 次の順に、前の項目の表示が終わってから次の項目の表示を開始する：Player の Turn_Cutin、Player の鉛筆の転がし、Player の Effect、CPU の Turn_Cutin、CPU の鉛筆の転がし、CPU の Effect、次ターンの Player の Turn_Cutin
2. WHEN 回復薬を使うコマンドを Player が選ぶ, THE Battle_Screen SHALL 次の順に、前の項目の表示が終わってから次の項目の表示を開始する：Player の Turn_Cutin、Player の Heal_Effect、CPU の Turn_Cutin、CPU の結果表示
3. WHEN Player の Effect の表示が終わる, THE Battle_Screen SHALL 500 ミリ秒以上 1500 ミリ秒以下の間を置いてから CPU の Turn_Cutin を表示する
4. WHEN CPU の Effect の表示が終わる, THE Battle_Screen SHALL 500 ミリ秒以上 1500 ミリ秒以下の間を置いてから次の Player の Turn_Cutin を表示する
5. WHILE Turn_Sequence が進行している, THE Command_Area SHALL すべてのコマンドボタンを無効にし、押下を受け付けない
6. WHEN Turn_Sequence が完了し、対戦が続行する, THE Command_Area SHALL 100 ミリ秒以内にコマンドボタンを有効に戻す（残数が 0 のアイテムと鉛筆交換を除く）
7. THE Battle_Screen SHALL 「鉛筆を転がす」コマンドの 1 ターン分の Turn_Sequence を、Player が「鉛筆を転がす」を押してから次ターンの Player の Turn_Cutin の表示開始まで 9000 ミリ秒以内に完了する
8. WHEN 鉛筆の交換または降参のコマンドを Player が選ぶ, THE Battle_Screen SHALL CPU の Action_Phase を表示しない
9. IF Turn_Sequence の進行中に表示の失敗または 10000 ミリ秒以上の停止が発生する, THEN THE Battle_Screen SHALL Turn_Sequence を中断し、現在の対戦状態を保持したまま、エラーを示す表示を行い、コマンドボタンを有効に戻す

### Requirement 3: 攻撃エフェクト

**User Story:** プレイヤーとして、攻撃が当たったことを見た目で分かるようにしたい。ダメージの大きさと向きを直感的に感じるためである。

#### Acceptance Criteria

1. WHEN 攻撃技の Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージから Target_Side のステージへ向かって移動する Attack_Effect を、開始から 1500 ミリ秒以内に Target_Side のステージ中心へ到達するまで表示する
2. WHEN Attack_Effect が Target_Side に到達する, THE Battle_Screen SHALL Target_Side のステージと Fighter_Panel を 400 ミリ秒間揺らし、Target_Side のステージ全体を覆う赤色の閃光を 400 ミリ秒間表示する
3. WHEN Attack_Effect が Target_Side に到達する, THE Effect_Layer SHALL ダメージ量を示す Floating_Number（例：`-18`）を Target_Side の Fighter_Panel の境界から 100 ピクセル以内に赤色で表示し、表示開始から 1000 ミリ秒後に消去する
4. WHEN Attack_Effect が Target_Side に到達する, THE HP_Gauge SHALL Target_Side の HP をダメージ量だけ減らして表示する。ただし減算後の HP が 0 未満になる場合は 0 を表示する
5. WHERE 攻撃のダメージが 20 以上である, THE Attack_Effect SHALL 閃光の面積を 20 未満の攻撃の 1.5 倍以上にし、揺れの振幅を 20 未満の攻撃の 1.5 倍以上にして表示する
6. THE Attack_Effect SHALL 開始から 1500 ミリ秒以内に終了する
7. IF 攻撃のダメージ量が 0 である, THEN THE Effect_Layer SHALL 閃光と揺れを表示せず、Floating_Number に `-0` を表示し、HP_Gauge の値を変更しない

### Requirement 4: 回復エフェクト

**User Story:** プレイヤーとして、回復したことを見た目で分かるようにしたい。攻撃との違いをひと目で区別するためである。

#### Acceptance Criteria

1. WHEN 回復技の Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージと Fighter_Panel に、緑色の光の粒が下から上へ移動する Heal_Effect を表示する
2. WHEN Heal_Effect が表示される, THE Effect_Layer SHALL 実際に増えた HP の量を示す Floating_Number（例：`+12`）を、技を出した側の Fighter_Panel の領域内に緑色で表示する
3. WHEN Heal_Effect が表示される, THE HP_Gauge SHALL 技を出した側の HP を、実際に増えた HP の量だけ増やして表示する
4. WHEN 回復薬の使用が Player に適用される, THE Battle_Screen SHALL 回復技と同じ Heal_Effect、Floating_Number、HP_Gauge の更新を Player 側に表示する
5. IF 回復後の HP が上限（100）を超える場合, THEN THE Floating_Number SHALL 技の回復量ではなく、上限（100）までに実際に増えた HP の量を表示し、THE HP_Gauge SHALL HP を 100 までしか表示しない
6. IF 回復前の HP がすでに上限（100）である, THEN THE Floating_Number SHALL `+0` を表示し、THE HP_Gauge SHALL HP を 100 のまま表示する
7. THE Heal_Effect SHALL 開始から 1500 ミリ秒以内に終了し、終了後に Heal_Effect の要素が画面上に残らない

### Requirement 5: ミスエフェクト

**User Story:** プレイヤーとして、ミスしたことを見た目で分かるようにしたい。何も起きなかった理由が分かるようにするためである。

#### Acceptance Criteria

1. WHEN ミス技の Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージに「MISS」の文字を灰色（R=G=B、輝度 128 以下の無彩色）で表示し、開始から 1000 ミリ秒間表示を維持した後に消す
2. WHEN Miss_Effect が表示される, THE Battle_Screen SHALL 技を出した側の鉛筆を水平方向に左右へ振幅 8 ピクセル、周期 100 ミリ秒で 300 ミリ秒間ぶらし、終了時に元の位置へ戻す
3. WHEN Miss_Effect が表示される, THE HP_Gauge SHALL 双方の HP の数値表示とゲージの長さを Miss_Effect の開始前と終了後で同一に保つ
4. THE Miss_Effect SHALL 開始から 1500 ミリ秒以内に、MISS の文字と鉛筆のぶれを含むすべての表示を終了する
5. WHEN Miss_Effect が終了する, THE Battle_Screen SHALL 入力を受け付ける状態または次の Effect の開始へ 100 ミリ秒以内に遷移する

### Requirement 6: HPゲージとログの表示タイミング

**User Story:** プレイヤーとして、エフェクトと数値の変化を同じタイミングで見たい。何が原因で HP が変わったかを理解するためである。

#### Acceptance Criteria

1. WHEN Player または CPU の Effect の表示が始まる, THE Battle_Screen SHALL その側に関わる HP_Gauge と HP の数値を、Effect の表示開始から 500 ミリ秒以内に更新する
2. WHEN Turn_Sequence が完了する, THE HP_Gauge SHALL 双方の HP をサーバーの応答値（`player_hp` と `cpu_hp`）と一致させて表示する
3. WHEN Player の Effect が始まる, THE Battle_Log SHALL Player の行動を示すログを 1 行追加し、既存のログ行を削除せずに保持する
4. WHEN CPU の Effect が始まる, THE Battle_Log SHALL CPU の行動を示すログを 1 行追加し、既存のログ行を削除せずに保持する
5. WHEN Turn_Cutin が表示される, THE Battle_Screen SHALL 前の手番の結果行（`roll-result-player` / `roll-result-cpu`）の表示内容を変更せずに残し、その手番側の結果行のみを更新する
6. WHEN Turn_Sequence が完了する, THE Battle_Screen SHALL ターン番号（`turn-no`）を次のターンの番号に更新する
7. IF サーバーの応答が失敗する、または `player_hp` もしくは `cpu_hp` を含まない, THEN THE Battle_Screen SHALL HP_Gauge、HP の数値、および `turn-no` を直前の表示値のまま保持し、エラーが発生したことを示す表示をプレイヤーに行う

### Requirement 7: 対戦終了時の演出

**User Story:** プレイヤーとして、決着の瞬間まで演出を見たい。勝敗の理由を納得するためである。

#### Acceptance Criteria

1. WHEN Player の Effect の完了時点で CPU の HP が 0 になる, THE Battle_Screen SHALL その Effect を最後まで表示し、CPU の Action_Phase を表示せずに、最後の Effect の表示完了から 800 ミリ秒以上 1500 ミリ秒以下の間を置いて結果画面（S-05）へ遷移する
2. WHEN CPU の Effect の完了時点で Player の HP が 0 になる, THE Battle_Screen SHALL その Effect を最後まで表示し、最後の Effect の表示完了から 800 ミリ秒以上 1500 ミリ秒以下の間を置いて結果画面（S-05）へ遷移する
3. WHILE 最後の Effect の表示完了から結果画面への遷移までの間, THE Battle_Screen SHALL Player の入力（コマンド選択、ボタン操作）を受け付けず、HP が 0 になった側の HP ゲージを 0 の状態で表示し続ける
4. IF サーバーの応答が両者の HP を同時に 0 にした, THEN THE Battle_Screen SHALL Player の Effect、CPU の Effect の順に両方を最後まで表示し、最後の Effect の表示完了から 800 ミリ秒以上 1500 ミリ秒以下の間を置いて結果画面（S-05）へ遷移する
5. IF Effect の表示が 10 秒以内に完了しない, THEN THE Battle_Screen SHALL その Effect の表示を打ち切り、HP ゲージを最終値に更新したうえで結果画面（S-05）へ遷移する

### Requirement 8: 動きを抑える設定と表示の安全性

**User Story:** プレイヤーとして、動きの少ない表示も選びたい。画面の動きで不快にならないようにするためである。

#### Acceptance Criteria

1. WHILE Reduced_Motion が有効である, THE Battle_Screen SHALL 揺れ、ぶれ、粒の移動のアニメーションを 0 件表示する（要素の位置と大きさは Effect の表示中に変化しない）
2. WHILE Reduced_Motion が有効である, THE Battle_Screen SHALL Turn_Cutin、閃光の色、Floating_Number、MISS の文字を、Reduced_Motion が無効の場合と同じ内容で表示する
3. THE Effect_Layer SHALL すべてのポインタ操作（クリック、タップ、ホバー）を受け付けず、下の画面要素（Command_Area を含む）が Effect の表示中も通常どおり操作できる状態を保つ
4. WHEN Effect の表示が終わる, THE Effect_Layer SHALL 終了から 500 ミリ秒以内に、その Effect の表示要素をすべて画面から取り除く
5. IF 結果の取得（API 呼び出し）が失敗する, THEN THE Battle_Screen SHALL Turn_Cutin と Effect を表示せず、失敗を示すエラー通知を表示し、1 秒以内に Command_Area を有効に戻す
6. WHEN エラー通知を表示した後に Command_Area が有効に戻る, THE Battle_Screen SHALL 戦闘の状態（HP、ターン数、ログ）を API 呼び出し前の値のまま保持する
7. THE Battle_Screen SHALL Floating_Number とログの文字列を `textContent` で設定し、HTML として解釈させない

### Requirement 9: 強化エフェクト

**User Story:** プレイヤーとして、強化技を出したことを見た目で分かるようにしたい。回復との違いを色と文字で区別するためである。

#### Acceptance Criteria

1. WHEN 強化（boost）技の Effect が始まる, THE Effect_Layer SHALL 技を出した側のステージと Fighter_Panel に、オレンジ色（#fb923c）の光の粒が下から上へ移動する Boost_Effect を表示する
2. WHEN Boost_Effect が表示される, THE Effect_Layer SHALL 技を出した側の Fighter_Panel の境界から 100 ピクセル以内に、オレンジ色の Boost_Label「強化！」を表示し、表示開始から 1000 ミリ秒後に消去する
3. WHEN Boost_Effect が表示される, THE HP_Gauge SHALL 双方の HP の数値表示とゲージの長さを Boost_Effect の開始前と終了後で同一に保つ
4. THE Boost_Effect SHALL 開始から 1500 ミリ秒以内に、光の粒と Boost_Label を含むすべての表示を終了する
5. WHILE Reduced_Motion が有効である, THE Boost_Effect SHALL 光の粒を移動させず、粒の色（#fb923c）と Boost_Label の文言・色を Reduced_Motion が無効の場合と同じ内容で表示する
6. WHEN Boost_Effect の表示が終わる, THE Effect_Layer SHALL 終了から 500 ミリ秒以内に、光の粒と Boost_Label をすべて画面から取り除く
7. THE Battle_Screen SHALL Boost_Label の文字列を `textContent` で設定し、HTML として解釈させない
8. WHEN Player が回復薬またはパワーストーンを使う, THE Battle_Screen SHALL Player の手番に Boost_Effect と Boost_Label を表示しない

### Requirement 10: 対戦画面の左右の高さの統一

**User Story:** プレイヤーとして、キャラクターの説明文が長くても、自分側と CPU 側が同じ高さで並んでほしい。対戦画面のレイアウトが崩れず、HP と鉛筆を見比べやすくするためである。

#### Acceptance Criteria

1. THE Battle_Screen SHALL Player 側と CPU 側の Fighter_Panel を、キャラクターの説明文の長さにかかわらず同じ高さで表示する
2. WHEN キャラクターの説明文（`.char-desc` / `.fighter-char-mini .char-text`）が Fighter_Panel の幅に収まらない長さである, THE Fighter_Panel SHALL 説明文を折り返す、または行数を制限して末尾を省略記号（…）で表示し、HP_Gauge とステージに重ならないようにする
3. WHEN 片方の側の説明文が長く、もう片方の説明文が短い, THE Battle_Screen SHALL 短い側の Fighter_Panel を長い側の高さに合わせて表示する
4. THE Battle_Screen SHALL Player 側と CPU 側の HP_Gauge の上端位置と、ステージの上端位置をそれぞれ同じ高さにそろえて表示する
5. WHEN 説明文の長さが変わる, THE Fighter_Panel SHALL 横幅を変えず、左右の Fighter_Panel の幅を同じに保つ

### Requirement 11: ターン履歴エリアの高さ

**User Story:** プレイヤーとして、ターン履歴のエリアが最初からスクロールできる大きさで表示されてほしい。ログが増えてもレイアウトが動かず、履歴が流れていくことが分かるようにするためである。

#### Acceptance Criteria

1. THE Battle_Log SHALL ログが 0 件のときも 1 件以上のときも、同じ固定の高さで表示する
2. THE Battle_Log SHALL 縦方向のスクロールバーを、ログが 0 件の状態から表示する
3. WHEN ログ行が追加される, THE Battle_Log SHALL 既存の `appendLog` の動作（行の追加と保持）を変更せず、エリアの高さを変えない
4. THE Battle_Log SHALL 固定の高さをログ数行分の表示に相当する値にし、HP_Gauge、ステージ、Command_Area に重ならないようにする
