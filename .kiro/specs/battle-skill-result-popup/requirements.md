# Requirements Document

## Introduction

対戦画面（S-04）では現在、行動のたびに「あなたのターン！」「CPUのターン」と表示するポップアップ（Turn_Cutin、`frontend/app.js` の `showCutin`、`frontend/battle-plan.js` の `CUTIN_TEXT`）が出る。また、鉛筆を転がした結果を画面下部の技発動結果エリア（`index.html` の `.roll-result-area`、`app.js` の `showRollRow`）に表示している。

本機能では、Turn_Cutin を廃止し、技発動結果を Skill_Result_Popup としてポップアップ表示する。技発動結果エリアは廃止する。

前提（要確認）: 「ポップアップするメッセージ」は Turn_Cutin を指す。画面中央の常設ターン状態バナー（`#turn-banner`）は、ポップアップではないため本機能の対象外とし、現状のまま残す。

## Glossary

- **Battle_Screen**: 対戦画面（`index.html` の `#screen-battle`）
- **Turn_Cutin**: 手番の開始時に「あなたのターン！」または「CPUのターン」を表示する、既存のポップアップ
- **Skill_Result_Popup**: 技の発動結果（面番号、技名、効果内容）を表示するポップアップ
- **Skill_Result_Area**: Battle_Screen 下部にある、技発動結果の常設表示エリア（`.roll-result-area` と、その中の `#roll-result-player`、`#roll-result-cpu`）
- **Battle_Log**: 対戦画面のバトルログ。技発動結果などを1行ずつ追記して表示する
- **Skill_Log_Entry**: Roll_Phase の技発動結果に対応する Battle_Log のエントリ
- **Effect_Layer**: 演出専用レイヤー（`#effect-layer`）。操作を妨げない
- **Actor**: 技を発動した側（プレイヤーまたは CPU）
- **Battle_Stages**: 対戦ステージの領域（`.battle-stages`）。プレイヤー側の `#stage-battle-player` と CPU 側の `#stage-battle-cpu`、および Desk_Background を含む
- **Desk_Background**: Battle_Stages 内の「机の上の背景」要素（`.desk-bg`）
- **Desk_Center**: Desk_Background の矩形の中心点（水平方向、垂直方向ともに矩形の中央）。Actor がプレイヤーでも CPU でも Skill_Result_Popup の表示位置の基準となる
- **HP_Area**: HP ゲージエリア全体（`.battle-hp-area`）。両者の HP ゲージを含む大きな領域
- **Battle_Plan**: 1ターンの演出順序を決める計画（`battle-plan.js`）。各 Phase は Actor ごとの手番を表す
- **Roll_Phase**: 鉛筆を転がす操作で生じる、Actor ごとの Phase
- **Item_Phase**: アイテム使用で生じる Phase。転がしによる技発動を伴わない

## Requirements

### Requirement 1: 手番ポップアップの廃止

**User Story:** As a プレイヤー, I want 手番開始のポップアップが出ないこと, so that 演出が簡潔になり、技の結果に集中できる

#### Acceptance Criteria

1. WHEN プレイヤーまたは相手が鉛筆を転がす操作を実行する, THE Battle_Screen SHALL 操作の実行から対応する Phase の完了までの間、Turn_Cutin の要素を DOM に追加せず、画面上に表示しない
2. WHEN プレイヤーまたは相手がアイテムを使用する, THE Battle_Screen SHALL 操作の実行から対応する Phase の完了までの間、Turn_Cutin の要素を DOM に追加せず、画面上に表示しない
3. THE Battle_Plan SHALL 各 Phase の演出内容の一覧に Turn_Cutin の表示を含めない
4. THE Battle_Plan SHALL 各 Phase の所要時間の見積もり (ミリ秒単位) に Turn_Cutin の表示時間を加算しない
5. WHEN 手番が切り替わる, THE Battle_Screen SHALL 切り替え前の Phase の最後の演出の完了から 100 ミリ秒以内に、次の Phase の最初の演出を開始する

### Requirement 2: 技発動結果のポップアップ表示

**User Story:** As a プレイヤー, I want 技の発動結果がポップアップで表示されること, so that 何の技が発動し、どんな効果だったかを一目で把握できる

#### Acceptance Criteria

1. WHEN Roll_Phase で鉛筆の回転が完了する, THE Battle_Screen SHALL 回転完了から 100 ms 以内に Effect_Layer 上に、Skill_Result_Popup の中心を Desk_Center に一致させて（水平・垂直とも）Skill_Result_Popup を 1 つ表示する。Actor がプレイヤーである場合も CPU である場合も同じ Desk_Center に表示し、HP_Area 内には表示しない。鉛筆の表示領域との重なりは許容する
2. THE Skill_Result_Popup SHALL Actor の表示名（「あなた」または「CPU」）、面番号、技名、効果内容をすべて含む。表示位置では Actor を判別できないため、Actor の表示名を省略しない
3. WHEN 技の種類が攻撃である, THE Skill_Result_Popup SHALL 効果内容として「{ダメージ値}ダメージ」を表示する。ここで {ダメージ値} は 0 以上の整数で、半角数字の十進表記とする
4. WHEN 技の種類が回復である, THE Skill_Result_Popup SHALL 効果内容として「HP{回復値}回復」を表示する。ここで {回復値} は 0 以上の整数で、半角数字の十進表記とする
5. WHEN 技の種類が強化である, THE Skill_Result_Popup SHALL 効果内容として「次の攻撃を強化」を表示する
6. WHEN 技の種類がミスまたは効果なしである, THE Skill_Result_Popup SHALL 効果内容として「何も起こらない」を表示する
7. WHEN Actor がプレイヤーである, THE Skill_Result_Popup SHALL プレイヤー用の配色で表示する
8. WHEN Actor が CPU である, THE Skill_Result_Popup SHALL CPU 用の配色で表示する
9. WHEN Skill_Result_Popup が表示されてから 2200 ms が経過する, THE Battle_Screen SHALL その Skill_Result_Popup を取り除く
10. WHEN Skill_Result_Popup が取り除かれる, THE Battle_Screen SHALL 100 ms 以内に当該 Phase の技エフェクト（攻撃、回復、強化、ミス）を開始する
11. IF 技名または面番号を取得できない, THEN THE Battle_Screen SHALL 取得できない項目を空欄にせず「不明」と表示し、残りの項目と効果内容は通常どおり表示してポップアップ表示後の流れ（2200 ms 後の除去と技エフェクトの開始）を継続する

### Requirement 3: CPU の技発動結果の表示

**User Story:** As a プレイヤー, I want CPU の技発動結果も同じ形式で表示されること, so that 相手の行動を見逃さない

#### Acceptance Criteria

1. WHEN CPU の Roll_Phase の回転が完了する, THE Battle_Screen SHALL 回転完了から 500 ミリ秒以内に CPU 用の Skill_Result_Popup を表示する
2. WHEN CPU 用の Skill_Result_Popup を表示する, THE Battle_Screen SHALL プレイヤー用の Skill_Result_Popup と同じ項目構成と同じレイアウトで、CPU が発動した技の結果を、プレイヤー用と同じ Desk_Center（中心一致）に表示し、HP_Area 内には表示しない
3. WHILE プレイヤー用の Skill_Result_Popup が表示されている, THE Battle_Screen SHALL CPU 用の Skill_Result_Popup の表示を開始せず、プレイヤー用の Skill_Result_Popup が閉じられた後に表示を開始する
4. WHILE Skill_Result_Popup が表示されている, THE Battle_Screen SHALL 同時に表示する Skill_Result_Popup を 1 つに限る
5. IF プレイヤーの攻撃で CPU の HP が 0 になり CPU の Roll_Phase が存在しない, THEN THE Battle_Screen SHALL CPU 用の Skill_Result_Popup を表示しない

### Requirement 4: 技発動結果エリアの廃止

**User Story:** As a プレイヤー, I want 技発動結果エリアが画面から無くなること, so that 対戦画面が整理され、結果の二重表示が起きない

#### Acceptance Criteria

1. THE Battle_Screen SHALL Skill_Result_Area を DOM 上にも表示上にも含めない（Skill_Result_Area に該当する要素が 0 個である）
2. WHEN 技が発動される, THE Battle_Screen SHALL 技発動結果を Battle_Log の1エントリとしてのみ常設表示し、Battle_Log 以外の常設要素には表示しない（Skill_Log_Entry の追記タイミングは Requirement 7 に従う）
3. WHEN 対戦が開始される, THE Battle_Screen SHALL Skill_Result_Area の初期化処理を呼び出さずに、エラーを発生させることなく表示を完了する
4. THE Battle_Screen SHALL Skill_Result_Area の削除後も、バトルログ、コマンドボタン群、HP ゲージの各要素を、削除前と同一の内容・同一の件数で表示する
5. IF Skill_Result_Area への参照が残存している状態で対戦が開始される, THEN THE Battle_Screen SHALL 対戦画面の表示を継続し、バトルログ、コマンドボタン群、HP ゲージを操作可能な状態に保つ

### Requirement 5: ポップアップの操作性と安全性

**User Story:** As a プレイヤー, I want ポップアップが操作や演出を妨げないこと, so that 対戦のテンポと操作性が保たれる

#### Acceptance Criteria

1. THE Skill_Result_Popup SHALL ポインター操作(クリック、タップ、ホバー)を受け付けず、Skill_Result_Popup の表示領域と重なる下層の要素へすべてのポインター操作を到達させる(Effect_Layer の方針に従う)
2. WHILE Skill_Result_Popup が表示されている, THE Battle_Screen SHALL Skill_Result_Popup の中心を Desk_Center に一致させて配置し、Skill_Result_Popup の表示矩形が Desk_Background および Battle_Stages の領域内に収まり、かつ HP_Area（HP ゲージエリア全体）と重ならない（重なり面積 0px、間隔 0px 以上）ようにする。鉛筆の表示領域との重なりは許容する
3. WHERE ユーザーが動きの軽減を設定している(`prefers-reduced-motion: reduce`), THE Skill_Result_Popup SHALL フェードやスライドなどのアニメーションを再生せず、表示開始時に最終状態で即時表示し、通常設定時と同じ表示時間の経過後に取り除く
4. IF 演出の再生中にエラーが発生する、または Skill_Result_Popup の表示開始から 5 秒以内に演出が完了しない(タイムアウト), THEN THE Battle_Screen SHALL 100ms 以内に Skill_Result_Popup を DOM から取り除き、既存のエラー処理を実行し、対戦の状態(HP、ターン、鉛筆の状態)を変更しない。Skill_Log_Entry の扱いは Requirement 7 AC4 に従う
5. WHEN 対戦が決着し結果画面へ遷移する, THE Battle_Screen SHALL 結果画面の表示が開始されるまでに、残存するすべての Skill_Result_Popup(再生途中のものを含む)を DOM から取り除き、結果画面に Skill_Result_Popup を残さない。再生途中のポップアップに対応する Skill_Log_Entry の扱いは Requirement 7 AC5 に従う

### Requirement 6: 転がし以外の行動での扱い

**User Story:** As a 開発者, I want 転がし以外の行動での表示方針が明確であること, so that アイテム使用などで不要なポップアップが出ない

#### Acceptance Criteria

1. WHEN Item_Phase が再生される, THE Battle_Screen SHALL Item_Phase の開始から終了までの間、Skill_Result_Popup を一度も表示しない
2. WHEN 鉛筆交換が実行される, THE Battle_Screen SHALL 実行の開始から結果の反映完了までの間、Skill_Result_Popup を一度も表示しない
3. WHEN 降参が実行される, THE Battle_Screen SHALL 実行の開始から結果の反映完了までの間、Skill_Result_Popup を一度も表示しない
4. WHEN Item_Phase が再生される, THE Battle_Screen SHALL 対象の HP 表示を、サーバー応答に含まれる変化後の HP 値に更新する
5. WHEN Item_Phase が再生される, THE Battle_Screen SHALL Item_Phase 1 回につきバトルログへ 1 件以上のエントリを追記し、既存のエントリを削除または変更しない（追記タイミングは従来どおりで、Requirement 7 の対象外）
6. IF Item_Phase の再生中に Skill_Result_Popup がすでに表示されている, THEN THE Battle_Screen SHALL その Skill_Result_Popup を 500 ミリ秒以内に非表示にする

### Requirement 7: 技発動結果のバトルログ追記タイミング

**User Story:** As a プレイヤー, I want 技の発動結果がポップアップで見えた後にバトルログへ記録されること, so that ポップアップ表示前に結果が先出しされず、演出の順序が自然になる

#### Acceptance Criteria

1. THE Battle_Screen SHALL Roll_Phase の Skill_Log_Entry を、鉛筆の回転開始前および Skill_Result_Popup の表示中には Battle_Log に追記しない
2. WHEN Roll_Phase の Skill_Result_Popup が取り除かれる, THE Battle_Screen SHALL 当該 Phase の Skill_Log_Entry を Battle_Log に 1 件追記する。追記は、当該 Phase の技エフェクトの開始と同時か、それより前に行い、Skill_Result_Popup の除去から 100 ms 以内に完了する
3. THE Battle_Screen SHALL Roll_Phase の Skill_Log_Entry の追記順序を、Skill_Result_Popup の表示順序（Requirement 3 AC3 のプレイヤー、CPU の順）と一致させる
4. IF Skill_Result_Popup の演出中にエラーが発生する、または Requirement 5 AC4 のタイムアウトが発生する, THEN THE Battle_Screen SHALL Skill_Result_Popup の除去と同じ 100 ms 以内に、当該 Phase の Skill_Log_Entry を Battle_Log に 1 件追記する。サーバー応答で確定済みの技発動結果の記録を Battle_Log に残すためである
5. WHEN 対戦が決着し結果画面へ遷移する際に、再生途中の Skill_Result_Popup が残存している, THE Battle_Screen SHALL 結果画面の表示が開始されるまでに、そのポップアップに対応する Skill_Log_Entry を Battle_Log に 1 件追記する
6. THE Battle_Screen SHALL Roll_Phase 1 回につき Skill_Log_Entry を 1 件のみ Battle_Log に追記し、同一 Phase の Skill_Log_Entry を重複して追記しない
7. THE Battle_Screen SHALL Item_Phase、鉛筆交換、降参の Battle_Log への追記タイミングを従来どおりとし、Skill_Result_Popup の表示や除去を待たない
