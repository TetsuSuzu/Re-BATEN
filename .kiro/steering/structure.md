# プロジェクト構成

```text
Re-BATEN/
├── .github/workflows/
│   ├── deploy.yml        テスト → Lambda デプロイ → Amplify デプロイ
│   └── aws-connect.yml   OIDC 接続確認（sts get-caller-identity）
├── .kiro/
│   ├── specs/            機能追加・バグ修正ごとの spec（requirements / design / tasks、bugfix）
│   └── steering/         このファイル群
├── backend/
│   ├── app/
│   │   ├── main.py       FastAPI のルーティングとバトル進行、コマンド処理（execute_command）、Lambda ハンドラ handler（Mangum）
│   │   ├── ai.py         Bedrock（Claude）呼び出し、生成と修正、リトライとフォールバック、プロンプト（SYSTEM_PROMPT / REVISE_PROMPT）
│   │   ├── image.py      画像生成（Stable Image Core、us-west-2）、ImageGenerationError、build_prompt
│   │   ├── pencil.py     AI 出力の検証・補正（normalize_pencil）、上限定数
│   │   ├── engine.py     バトルエンジン（apply_face、resolve_turn、_judge）。外部依存なし
│   │   ├── store.py      状態保存（DynamoDB / メモリ）
│   │   ├── presets.py    組み込みバトエン（DEFAULT_PENCIL、CPU_PENCILS 3 本）
│   │   ├── schemas.py    データ型（Face / Character / Pencil / BattleState）とゲーム定数
│   │   └── i18n.py       バックエンドの多言語対応
│   ├── tests/            pytest（AWS に接続しない）
│   └── requirements.txt
├── frontend/
│   ├── index.html        画面構造（S-01〜S-05）。Three.js を import map で読み込む
│   ├── app.js            画面遷移、API 呼び出し、バトル演出、3D えんぴつ（PencilView）
│   ├── battle-plan.js    ターン演出の計画（planTurn）、ポップアップの表示モデル・配置・時間計算
│   ├── session.js        セッション関連
│   ├── i18n.js           UI の日英対応
│   ├── styles.css        全体スタイル（ダーク + ネオン）、バトル画面
│   ├── tests/            vitest のテスト
│   └── package.json      テスト専用（アプリの実行には使わない）
├── docs/
│   ├── input-prompt.md       企画段階の元の依頼
│   ├── basic-design.md       基本設計書
│   ├── detailed-design.md    詳細設計書
│   └── architecture.drawio   構成図
└── README.md
```

## 画面

| ID | 要素 ID | 内容 |
|---|---|---|
| S-01 | `screen-title` | タイトル |
| S-02 | `screen-theme` | テーマ入力、生成 |
| S-03 | `screen-confirm` | バトエン確認、修正（差分表示「改」）、イラスト生成、えんぴつの長さ、対戦開始 |
| S-04 | `screen-battle` | 机の背景、双方の 3D えんぴつ、キャラクター、HP ゲージ、ターンバナー、技の発動結果ポップアップ、ログ、コマンド |
| S-05 | `screen-result` | 勝敗、ターン数、もう一度遊ぶ |

## API

| メソッド | パス | 役割 |
|---|---|---|
| POST | `/api/battle-pencils` | テーマから生成 |
| POST | `/api/battle-pencils/{id}/revise` | 自然言語で修正（最大 3 回） |
| POST | `/api/battle-pencils/{id}/image` | キャラクター画像を生成（data URL で返す） |
| POST | `/api/battles` | 対戦開始（CPU のえんぴつはランダム） |
| POST | `/api/battles/{id}/roll` | 双方が 1 回転がして同時適用 |
| POST | `/api/battles/{id}/command` | `surrender` / `use_item` / `swap_pencil` |
| GET | `/api/battles/{id}` | 対戦状態を取得 |

## DynamoDB のキー

テーブル `battoen-state`（パーティションキー `pk`）。値は `body` 属性に JSON 文字列で入れる。

- `pencil#<pencil_id>`: `{ "pencil": Pencil, "revise_count": int }`
- `battle#<battle_id>`: BattleState 全体

## 変更時に合わせて直す場所

- ゲームルールや定数を変えたら、`pencil.py` / `schemas.py`、AI プロンプト（`ai.py`）、`docs/basic-design.md` 6 章、`docs/detailed-design.md` 3 章を揃える。
- 画面の「TURN n / 20」の `/ 20` は HTML の固定値で `schemas.MAX_TURNS` と連動していない。最大ターンを変えるときは両方直す。
- API の入出力を変えたら `schemas.py`、`app.js` の呼び出し側、`docs/detailed-design.md` 6 章を揃える。
- 実装が設計書と違う点は `docs/detailed-design.md` の「11. Known Issues and Differences from the Basic Design」に記録する。

## Spec の運用

機能追加やバグ修正は `.kiro/specs/<kebab-case 名>/` に spec を作る。新しい spec を追加したら README の「How Kiro was used」の表にも追記する。
