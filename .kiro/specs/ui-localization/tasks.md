# Implementation Plan

実装済みの内容を、現在のソースコードに合わせて記録する。未着手のタスクは「残課題」にだけ置く。

## 実装済み

- [x] 1. フロントエンド
  - [x] 1.1 `frontend/i18n.js`: `CATALOG`、`normalizeLocale`、`resolveInitialLocale`、`validateCatalog`、`t`、`isSwitcherVisible`（要件 2、3）
  - [x] 1.2 `frontend/session.js`: `initialPlayState`、`resetPlayState`（要件 8）
  - [x] 1.3 `frontend/app.js`: `Localizer`、`tr`、`api()` の `locale` クエリ、`updateSwitcherVisibility`、`discardPlaySession`（要件 1、2、4、8）
  - [x] 1.4 `frontend/index.html`、`styles.css`: `data-i18n` と `data-i18n-attr`、`#lang-switcher` を `#screen-title` 内へ配置、結果画面の `#to-title-btn`（要件 1）
  - [x] 1.5 `frontend/battle-plan.js`: Skill_Result_Popup と強化ラベルの文言を `I18n.t` から取得（要件 3.3）
- [x] 2. バックエンド
  - [x] 2.1 `app/i18n.py`: 対戦ログ、`message`、`detail`、代替値のカタログ（要件 4）
  - [x] 2.2 `app/presets.py`: 日英のプリセットと `_check_parity`（要件 6）
  - [x] 2.3 `app/engine.py`、`app/main.py`: すべてのエンドポイントで `locale` を処理、`cpu_face_type` を応答に追加（要件 4、5）
  - [x] 2.4 `app/ai.py`、`app/pencil.py`: 英語のプロンプト、`validate_english_output`、`_ask_with_retry`（要件 7）
- [x] 3. 運用
  - [x] 3.1 README と `tech.md` にローカル起動の `uvicorn app.main:app --reload` を記載（要件 9.1）

## 残課題

- [ ] 4. `frontend/tests/` に `i18n.js`（`resolveInitialLocale`、`validateCatalog`、`t`、`isSwitcherVisible`）と `session.js` のテストを追加する（P1、P6）
- [ ] 5. `backend/tests/` に Locale のテストを追加する: `normalize_locale`、`en` のエンドポイント応答、`validate_english_output`、`_ask_with_retry` の再試行とフォールバック（P2、P3）、`ja` と `en` で同じ乱数の HP 推移（P4）
- [ ] 6. 実機の Bedrock で `locale=en` の生成と改造を確認する（手動）
