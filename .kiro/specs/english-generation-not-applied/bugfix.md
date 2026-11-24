# Bugfix Requirements Document

## Introduction

表示言語を英語（`en`）にして新しくバトエンを生成しても、キャラクター名、技名、効果の説明などが日本語のまま表示される。`game-ui-english-localization` の要件8（`en` のときは鉛筆名、`character.name`、`character.description`、`faces[].name`、`faces[].text` を英語で生成する）が満たされていない。

### 調査結果（根本原因）

ローカル環境で実際に動かして調べた。

- 画面は `/tmp/local_server.py` が起動する uvicorn（`uvicorn local_server:app --port 8000`）から配信される。これは `backend/app/main.py` の `app` に `frontend/` を `StaticFiles` でマウントしたもので、API と画面が同じオリジンで動く。`frontend/app.js` の `api()` は `window.location.origin` を基準にして `locale` クエリを付けるため、API の向き先は正しい。
- ポート8000で動いているプロセス（PID 87511）の起動時刻は 13:23 である。`backend/app/ai.py`（22:31）、`backend/app/pencil.py`（22:30）、`backend/app/i18n.py`（22:30）、`backend/app/main.py`（21:53）はすべてその後に更新されている。プロセスは `--reload` なしで起動しており、Python は起動時に読み込んだ古いコードを使い続ける。
- 稼働中のサーバーに `POST /api/battle-pencils?locale=en`（テーマ「炎の猫」）を送ると、鉛筆名、キャラクター名、説明、技名、効果の説明がすべて日本語で返った。`locale=ja` と区別がなく、`locale` クエリが無視されている。
- 同じ作業ツリーのコードを別ポート（8001）に新しく起動して同じ要求を送ると、すべて英語で返った（例: 鉛筆名 `Blaze Whisker`、技名 `Ember Claw`）。`normalize_locale`、`SYSTEM_PROMPT_EN`、`normalize_pencil`、`validate_english_output` のコードは正しく動く。
- フロントエンドは `frontend/` を直接配信しているので、ブラウザには最新の `app.js` と `i18n.js` が届く。そのため画面の固定文言は英語になるが、API は古いコードのままで日本語を返す。この組み合わせが今回の症状と一致する。
- 「再起動済み」という報告にもかかわらず古いプロセスが残っている。新しいプロセスがポート8000の使用中エラーで起動に失敗し、古いプロセスが応答を続けた可能性が高い。ただし、この点は確認できていない。
- 表示側（`renderFaces`、キャラクター表示）と保存データには、日本語を作り出す処理はない。日本語は API 応答の時点で入っている。

副次的な所見: 英語の応答では、`character.description` と `faces[].text` が文字数上限（120文字、60文字）で途中で切れる例があった。要件5.5の範囲外であり、このバグの対象ではない。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN 表示言語が `en` で、プレイヤーが新しいバトエンを生成する THEN the system は、ローカルで稼働中の古いバックエンドプロセスが `locale` クエリを無視するため、鉛筆名、キャラクター名、キャラクター説明、技名、効果の説明を日本語で返し、画面にも日本語が表示される

1.2 WHEN 表示言語が `en` で、プレイヤーが既存のバトエンを改造する THEN the system は、同じ古いプロセスが `locale` クエリを無視するため、改造後の内容を日本語で返す

1.3 WHEN バックエンドのソースが更新された後に再起動が失敗する（例: ポートが使用中）THEN the system は、失敗に気づけるエラーを示さないまま古いプロセスで応答を続け、更新前のコードで動いていることが分からない

### Expected Behavior (Correct)

2.1 WHEN 表示言語が `en` で、プレイヤーが新しいバトエンを生成する THEN the system SHALL 稼働中のバックエンドが現在のソースを読み込んだ状態で `locale=en` を処理し、鉛筆名、キャラクター名、キャラクター説明、技名、効果の説明を英語で返して画面に表示する

2.2 WHEN 表示言語が `en` で、プレイヤーが既存のバトエンを改造する THEN the system SHALL 稼働中のバックエンドが現在のソースを読み込んだ状態で `locale=en` を処理し、改造後の内容を英語で返す

2.3 WHEN ローカルのバックエンドを起動または再起動する THEN the system SHALL 古いプロセスが残っていれば、それを終了してから起動するか、ポート使用中を明示的なエラーとして示し、常に現在のソースで動くようにする。ソースの更新に追従して自動で再読み込みする（`--reload`）起動方法を、ローカル用の起動手順として整える

### Unchanged Behavior (Regression Prevention)

3.1 WHEN 表示言語が `ja` で、プレイヤーがバトエンを生成または改造する THEN the system SHALL CONTINUE TO 日本語のプロンプトで生成し、English_Output_Validator を適用せず、従来どおり日本語の内容を返す

3.2 WHEN `locale` が `ja` と `en` のどちらでもない、または指定されていない THEN the system SHALL CONTINUE TO `ja` として処理する

3.3 WHEN 表示言語が `en` で、Bedrock の応答に日本語の文字が含まれる THEN the system SHALL CONTINUE TO 1回だけ再試行し、再試行後も失敗した場合は生成では英語のプリセット、改造では改造前の鉛筆を返す

3.4 WHEN 表示言語が `en` で、バトエンの生成・改造以外の API（対戦開始、ロール、コマンド、画像生成）を呼ぶ THEN the system SHALL CONTINUE TO `locale` に従った応答を返し、ゲームの数値と判定結果を `ja` と同一にする

3.5 WHEN プレイヤーが表示言語を切り替える THEN the system SHALL CONTINUE TO 生成済みの鉛筆の内容を翻訳せず元の言語のまま表示する

## Bug Condition（参考）

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type GenerateOrReviseRequest
  OUTPUT: boolean

  RETURN X.locale = "en"
         AND X.servedBy = StaleBackendProcess   // 起動時刻 < 関連ソースの最終更新時刻
END FUNCTION

// Property: Fix Checking
FOR ALL X WHERE isBugCondition(X) DO
  result ← F'(X)
  ASSERT NOT containsJapaneseScript(result.pencil.name, result.pencil.character.name,
           result.pencil.character.description, result.pencil.faces[].name, result.pencil.faces[].text)
END FOR

// Property: Preservation Checking
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT F(X) = F'(X)
END FOR
```

## 修正方針（要約）

1. ポート8000の古いプロセス（PID 87511）を終了し、現在のソースで再起動する。これだけで、現在のコードは英語で生成することを別ポートで確認済み。ソースコードの修正は不要。
2. 再発防止として、ローカル起動を `uvicorn ... --reload --reload-dir backend/app`、またはポート使用中で失敗したことが分かる手順にする。`/tmp/local_server.py` はリポジトリ外にあるため、起動手順をリポジトリ内（README または起動スクリプト）に置くかどうかは、設計フェーズで決める。
3. 修正後、実際の Bedrock に対して `locale=en` の生成と改造を呼び、5種類の表示文字列に日本語が含まれないことを確認する。
