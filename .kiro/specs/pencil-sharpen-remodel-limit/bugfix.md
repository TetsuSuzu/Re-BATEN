# Bugfix Requirements Document

## Introduction

エンピツを削る（改造する）たびに残り改造回数が減り、上限に達したら改造できなくなるべきである。バックエンドは `revise_count` を保持し、上限（`MAX_REVISE_COUNT` = 3）超過時に 409 を返す。しかしフロントエンドは `revise_count` / `max_revise_count` を使っておらず、確認画面の「残り3回」表示は固定のままで、上限に達しても「改造する」ボタンは有効なままである。ユーザーは残り回数を把握できず、上限到達後も操作でき、サーバーエラー（toast）で初めて制限に気づく。また、AI が失敗して鉛筆が変化しなかった場合も回数が消費される。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN 改造が成功しレスポンスに `revise_count` が含まれる THEN the system は確認画面の残り回数表示（`pencil-length-count`）を「残り3回」のまま更新しない

1.2 WHEN 改造が成功する THEN the system は鉛筆の長さインジケーター（`pencil-length-fill` / `pencil-length-segments`）を短くせず、削った感覚を表示しない

1.3 WHEN 改造回数が上限（3回）に達している THEN the system は「改造する」ボタンと改造入力欄を有効のままにする

1.4 WHEN 上限に達した状態で「改造する」を押す THEN the system はサーバーに送信して 409 エラーを受け取り、toast で初めて上限を通知する

1.5 WHEN 新しい鉛筆を生成する、または別の鉛筆の確認画面に入る THEN the system は前回の残り回数の状態をリセットせず、残り回数を `revise_count` から再計算しない

1.6 WHEN AI の呼び出しが失敗して元の鉛筆がそのまま返る THEN the system は鉛筆が変化していないのに改造回数を 1 消費する

### Expected Behavior (Correct)

2.1 WHEN 改造が成功しレスポンスに `revise_count` と `max_revise_count` が含まれる THEN the system SHALL 残り回数（`max_revise_count - revise_count`）を計算し、「残りN回」として確認画面に表示する

2.2 WHEN 改造が成功する THEN the system SHALL 鉛筆の長さインジケーターを残り回数に応じて短くする

2.3 WHEN 残り改造回数が 0 になる THEN the system SHALL 「改造する」ボタンと改造入力欄を無効化し、これ以上改造できないことを表示する

2.4 WHEN 残り改造回数が 0 である THEN the system SHALL 改造リクエストを送信せず、バックエンドも引き続き 409 で拒否する

2.5 WHEN 鉛筆を新規生成する THEN the system SHALL 残り回数を `max_revise_count` に初期化し、ボタンを有効化し、インジケーターを満タンにする

2.6 WHEN AI の呼び出しが失敗して鉛筆が変化しなかった THEN the system SHALL 改造回数を消費しない

### Unchanged Behavior (Regression Prevention)

3.1 WHEN 残り改造回数が 1 以上で、改造指示が有効（1〜200文字）である THEN the system SHALL CONTINUE TO AI で鉛筆を改造し、保存して更新後の鉛筆を返す

3.2 WHEN `revise_count` が上限に達した鉛筆に対して API が直接呼ばれる THEN the system SHALL CONTINUE TO 409 を返し、鉛筆を変更しない

3.3 WHEN 存在しない ID に改造リクエストを送る THEN the system SHALL CONTINUE TO 404 を返す

3.4 WHEN 改造指示が空または200文字超である THEN the system SHALL CONTINUE TO 422 を返す

3.5 WHEN 鉛筆を新規生成する THEN the system SHALL CONTINUE TO `revise_count` = 0、`max_revise_count` = 3 を返す

3.6 WHEN 改造回数が上限でも THEN the system SHALL CONTINUE TO 対戦開始、画像生成、鉛筆表示を行える

3.7 WHEN 改造後に鉛筆の面・名前・キャラクターを表示する THEN the system SHALL CONTINUE TO 更新後の内容を表示する
