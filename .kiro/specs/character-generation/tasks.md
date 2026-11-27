# Implementation Plan

実装済みの内容を、現在のソースコードに合わせて記録する。未着手のタスクは「残課題」にだけ置く。

## 実装済み

- [x] 1. 生成と検証
  - [x] 1.1 `ai.generate_pencil`、`_ask_with_retry`、`bedrock_invoke`（要件 1）
  - [x] 1.2 `SYSTEM_PROMPT` にテーマ反映のルールを 1 行追加。モンスター多様性の文言は持たない（要件 1.3、1.5、1.6）
  - [x] 1.3 `pencil.normalize_pencil`、`POWER_CAP`、`MAX_HP`（要件 2）
- [x] 2. 改造
  - [x] 2.1 `ai.revise_pencil` にテーマを渡す。`REVISE_PROMPT` に「character はテーマに沿ったまま保つ」を 1 行追加（要件 3.3、3.4）
  - [x] 2.2 `main.revise_pencil`（上限 409、`theme` と `theme_en` を保ったまま保存）（要件 3.2、3.6）
- [x] 3. テーマの保存と画像生成
  - [x] 3.1 `main._save_pencil` / `_load_item`（`theme`、`theme_en`。旧データは `None`）（要件 1.8、4.7）
  - [x] 3.2 `image.build_prompt(pencil, theme)`、`PROMPT_HEAD`、`PROMPT_STYLE`（要件 4.2、4.3）
  - [x] 3.3 `ai.translate_theme` と `theme_en` のキャッシュ（要件 4.4〜4.6）
  - [x] 3.4 `image.generate_image`、`ImageGenerationError`、502 への変換（要件 4.8〜4.10）
- [x] 4. フロントエンド
  - [x] 4.1 画像を `contain` で表示（`.confirm-stage.has-art`、`.char-image`、`.avatar`）（要件 5.1）
  - [x] 4.2 確認画面で 3D 鉛筆を出さない（`show` と `setPencil`）（要件 5.2）
  - [x] 4.3 `requestArt`、`artToken`、`#auto-art`、`#image-btn`（要件 6）
  - [x] 4.4 面の一覧、改造差分、鉛筆の長さ（要件 5.4、5.5）
- [x] 5. テスト（`backend/tests/`、92 件が通る）
  - [x] 5.1 `test_theme_alignment.py`、`test_theme_preservation.py`（テーマの保存、画像プロンプト、英訳、旧データ）
  - [x] 5.2 `test_prompt_revert.py`、`test_prompt_preservation.py`、`test_preservation.py`（プロンプトの差分、ルールの維持、画像リクエスト、CSS）
  - [x] 5.3 `test_bug_condition.py`（CSS の `contain`、確認画面で鉛筆を取り付けない）、`test_image.py`、`test_ai.py`

## 残課題

- [ ] 6. `test_prompt_revert.py` のファイル名と docstring を、検証している内容（プロンプトのルールと禁止文言、画像プロンプトの組み立て）に合う名前にする
- [ ] 7. 改造の失敗時に `revise_count` を増やさない方がよいかを決める（要件 3.7 は現状の挙動を記録している）
- [ ] 8. 実機の Bedrock で、テーマ反映の効果と画像の見た目（人型への偏り、見切れ）を目視で確認する（手動）
