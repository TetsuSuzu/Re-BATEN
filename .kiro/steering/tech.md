# 技術スタックと開発ルール

## 構成

| 領域 | 技術 |
|---|---|
| フロントエンド | 素の HTML / CSS / JavaScript（ビルド工程なし）、Three.js（import map で読み込み）。Amplify Hosting（`battoen-web`）で配信 |
| バックエンド | FastAPI（Python 3.14）+ Mangum。AWS Lambda `battoen-api`（512MB、タイムアウト 60 秒、ハンドラ `app.main.handler`）、API Gateway（HTTP API） |
| テキスト生成 | Amazon Bedrock、Claude Haiku 5.5（推論プロファイル `jp.anthropic.claude-haiku-5-5`、ap-northeast-1） |
| 画像生成 | Amazon Bedrock、Stable Image Core 1.0（`stability.stable-image-core-v1:1`、us-west-2） |
| 状態保存 | DynamoDB `battoen-state`（`BATTOEN_TABLE` 未設定時はメモリ） |
| CI/CD | GitHub Actions（test → Lambda デプロイ → Amplify デプロイ、OIDC で AWS 接続） |

本番では Amplify のリライトで `/api/*` を API Gateway に転送する。フロントエンドは同一オリジンの `/api/*` を前提とする。

## 環境変数

| 変数 | 既定値 | 説明 |
|---|---|---|
| `BATTOEN_TABLE` | 未設定 | 設定時は DynamoDB に保存。未設定時はメモリ保持で AWS に接続しない |
| `BEDROCK_MODEL_ID` | `jp.anthropic.claude-haiku-5-5` | テキスト生成モデル |
| `IMAGE_MODEL_ID` | `stability.stable-image-core-v1:1` | 画像生成モデル |
| `IMAGE_BEDROCK_REGION` | `us-west-2` | 画像生成のリージョン。`AWS_REGION` は Lambda の予約変数で東京に固定されるため別名にしている |
| `AWS_REGION` | `ap-northeast-1` | テキスト生成と DynamoDB のリージョン |

## よく使うコマンド

```bash
# セットアップ
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt pytest httpx hypothesis

# バックエンドのテスト（AWS に接続しない）
cd backend && python -m pytest -q

# フロントエンドのテスト（vitest + jsdom + fast-check）
cd frontend && npm install && npm test

# API をローカル起動（http://localhost:8000/docs で確認）
cd backend && pip install uvicorn && uvicorn app.main:app --reload
```

ローカルの API サーバーはフロントエンドを配信しない。認証情報がない場合、生成・修正は組み込みバトエンにフォールバックし、画像生成は 502 を返す。

## Bedrock 呼び出しの決まりごと

- テキストは `bedrock-runtime` の `converse` を使う。`inferenceConfig` は `maxTokens: 3000` のみ。`temperature` はこのモデルでは非推奨なので指定しない。
- 応答は `output.message.content` の `text` ブロックだけを連結する（推論ブロックを除外）。
- 応答から最初の `{` から最後の `}` までを JSON として取り出し、`normalize_pencil` で検証・補正する。失敗時のリトライは 1 回だけ。
- 画像は us-west-2 の別クライアントで `invoke_model` を呼ぶ。`aspect_ratio: 1:1`、`output_format: jpeg`、`negative_prompt` 付き。リトライはしない（課金とエラー表示を明確にするため）。
- `finish_reasons` に値がある、または `images` が空のときは `ImageGenerationError` とし、API 層で 502 に変換する。
- 画像は保存しない（DynamoDB の 400KB 制限を避ける）。`data:image/jpeg;base64,...` で返す（約 0.5MB）。
- Bedrock クライアントはプロセス内で再利用する。

## コーディング規約

- 外部 I/O（Bedrock、DynamoDB）は関数引数で差し替えられるようにし、テストは AWS に接続せずに動くこと（例: `generate_image(pencil, invoke=None)`）。
- `engine.py` は外部依存のない純粋なロジックに保つ。
- 状態の読み書きは `store.py` の `Store` インターフェース（`get` / `put`）に閉じ込める。処理は「読む → 計算する → 書く」の順。
- ゲームバランスの定数は `pencil.py`（`MAX_HP`、`POWER_CAP`、`BOOST_STACK_CAP`）と `schemas.py`（`MAX_REVISE_COUNT`、`MAX_TURNS`）に集約し、ハードコードしない。
- エラーは FastAPI 形式（`{"detail": "..."}`）で返す。404（ID なし）、409（終了済み・回数超過）、400（在庫なし）、422（入力形式）、502（画像生成失敗）を使い分ける。
- フロントエンドは `api()` で `detail` を読み `Error` を投げ、`withLoading()` で `toast` に変換する。この流れに合わせる。
- 既存のソースコードのコメントとエラーメッセージは日本語。周囲の書き方に合わせる。

## セキュリティ

- API キーや AWS 認証情報は環境変数か `.env` に置く（gitignore 済み）。コードやログに書かない、コミットしない。
- Lambda 実行ロール `battoen-api-role` の画像生成権限は、us-west-2 の対象モデルに対する `bedrock:InvokeModel` だけに絞っている。権限を広げない。
- 画像生成のプロンプト（キャラクター名と説明）は米国リージョンで処理される点に注意する。

## デプロイ

- `.github/workflows/deploy.yml`: `main` への push（`backend/**` `frontend/**` の変更）と手動実行がトリガー。`concurrency` で同時実行は 1 つ。
- Lambda 用の依存は `pip install --platform manylinux2014_x86_64 --only-binary=:all:` でビルドし、`backend/app` と一緒に zip にする。
- Amplify は `frontend/` を zip にして手動デプロイする（ビルド工程なし）。
- リポジトリ変数: `AWS_ROLE_ARN`、`LAMBDA_FUNCTION_NAME`（`battoen-api`）、`AMPLIFY_APP_ID`、任意で `AWS_REGION`。
- デプロイや AWS リソースの変更はユーザーの確認を取ってから行う。
