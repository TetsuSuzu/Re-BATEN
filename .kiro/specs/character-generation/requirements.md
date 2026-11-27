# Requirements Document

## Introduction

キャラクター（バトエン）の生成、改造、画像生成、確認画面での表示に関する要件。

| 項目 | 内容 |
|---|---|
| 生成と改造のプロンプト | キャラクター名と説明をテーマに沿わせる。モンスターの多様性を求める文言は持たない |
| 画像プロンプト | 90 年代のバトル鉛筆のトイであることを示す `PROMPT_HEAD` と `PROMPT_STYLE` に、キャラクター名と説明、英訳したテーマ（`Theme: …`）を足して組み立てる |
| テーマの保存 | `pencil#<id>` の項目に `theme` と、画像用の英訳 `theme_en` を持つ |
| 画像の表示 | 縦横比を保って枠に収める（`contain`）。確認画面に 3D 鉛筆は出さない |

範囲外: 画像の保存、CPU の画像生成、画像生成のリトライ、人型・モンスターの出し分け。

## Glossary

- **Pencil**: バトエン。`name`、`character`（`name`、`description`）、`hp`、`faces`（6 面）
- **Theme**: プレイヤーが入力した 1〜40 文字の文字列
- **Theme_En**: Theme を画像生成用に英訳した短い名詞句。最大 120 文字、1 行
- **SYSTEM_PROMPT** / **REVISE_PROMPT**: `ai.py` の、生成と改造のシステムプロンプト（日本語。英語版は `ui-localization` の対象）
- **Image_Prompt**: `image.build_prompt` が作る画像生成のプロンプト
- **Confirm_Screen**: S-03（`#screen-confirm`）
- **Art**: キャラクター画像（`data:image/jpeg;base64,...`）
- **Fallback_Pencil**: 組み込みの既定のバトエン（`presets.default_pencil_for`）

## Requirements

### Requirement 1: テーマからの生成

**User Story:** プレイヤーとして、入力したテーマに沿ったキャラクターとバトエンを作りたい。

#### Acceptance Criteria

1. WHEN プレイヤーがテーマを送る, THE Battle_API SHALL テーマを 1〜40 文字で受け付ける。空、または 40 文字を超える場合は 422 を返す
2. WHEN バトエンを生成する, THE Battle_API SHALL `ai.generate_pencil` で AI（Claude）に 1 回問い合わせ、`name`、`character`、`hp`、`faces` を JSON で受け取る
3. THE SYSTEM_PROMPT SHALL 「character の name と description に、テーマの要素（種類・特徴・職業・属性など）を含め、テーマに沿わせる」というルールを持つ
4. THE SYSTEM_PROMPT SHALL 「faces は 1〜6 をすべて含める」「type は attack / heal / miss / boost」「power の範囲（attack 0〜30、heal 0〜20、boost 0〜15、miss 0）」「種類をバランスよく散らす」というルールを持つ
5. THE SYSTEM_PROMPT SHALL モンスターの多様性を求める文言（`モンスター名`、人型に寄せない指示、種類・体型の指定、見た目が絵にできる指示）を持たない
6. THE Battle_API SHALL `character` の JSON 例を `{"name": "キャラクター名", "description": "短い説明"}` にする
7. THE Battle_API SHALL 生成した Pencil の HP を、AI の出力にかかわらず 100 にする（`normalize_pencil`）
8. WHEN 生成に成功する, THE Battle_API SHALL `{id, pencil, revise_count: 0, max_revise_count: 3}` を返し、`pencil#<id>` に `pencil`、`revise_count`、`theme` を保存する
9. IF AI の呼び出しまたは応答の検証に失敗する, THEN THE Battle_API SHALL 1 回だけ再試行し、それでも失敗したときは Fallback_Pencil を返す（ゲームを遊べる状態を保つ）

### Requirement 2: AI 出力の検証と補正

**User Story:** 開発者として、AI の出力を信用せず、ゲームのルールに収めたい。

#### Acceptance Criteria

1. THE Battle_API SHALL 応答から最初の `{` から最後の `}` までを JSON として取り出す。見つからなければ失敗として扱う
2. THE Battle_API SHALL 面が 1〜6 をすべて含まない応答を拒否する（`ValueError`）
3. THE Battle_API SHALL 範囲外の `type` を `miss` に補正し、`power` を種類ごとの上限（`POWER_CAP`）でクリップする。`miss` の `power` は 0 にする
4. THE Battle_API SHALL 文字列を上限で切る: 技名 20、技説明 60、キャラクター名 20、キャラクター説明 120、鉛筆名 30
5. THE Battle_API SHALL 欠けた技名、キャラクター名、鉛筆名を、Locale に応じた代替値で補う

### Requirement 3: 改造

**User Story:** プレイヤーとして、自然言語の指示で技を修正したい。ただしキャラクターはテーマから離れないでほしい。

#### Acceptance Criteria

1. WHEN プレイヤーが改造の指示を送る, THE Battle_API SHALL 指示を 1〜200 文字で受け付ける
2. IF 改造回数が上限（`MAX_REVISE_COUNT` = 3）に達している, THEN THE Battle_API SHALL 409 を返す
3. WHEN 改造する, THE Battle_API SHALL 現在の Pencil の JSON、指示、保存済みの Theme を AI に渡す。Theme が無い旧データでは Theme を渡さずに実行する
4. THE REVISE_PROMPT SHALL 次のルールを持つ: 変更した面は技名と効果の説明を付け直し、技名は変更前と同じにしない。変更しなかった面はそのまま残す。キャラクターの見た目や設定を変える指示のときは `character` も更新する。それ以外のとき、`character` はテーマに沿ったまま保つ
5. THE REVISE_PROMPT SHALL モンスターや人型に関する行を持たない
6. WHEN 改造に成功する, THE Battle_API SHALL 改造回数を 1 増やし、`theme` と `theme_en` を保ったまま保存し、`{id, pencil, revise_count, max_revise_count}` を返す
7. IF AI の呼び出しまたは応答の検証が（1 回の再試行の後も）失敗する, THEN THE Battle_API SHALL 改造前の Pencil を返す。改造回数は増える（現在の実装）

### Requirement 4: キャラクター画像の生成

**User Story:** プレイヤーとして、キャラクターの画像を見たい。テーマが反映されていてほしい。

#### Acceptance Criteria

1. WHEN 画像生成を要求する, THE Battle_API SHALL 保存済みの Pencil と Theme を読み、Image_Prompt を作って Stable Image Core（`IMAGE_MODEL_ID`、`IMAGE_BEDROCK_REGION`）を 1 回呼ぶ。リトライはしない
2. THE Image_Prompt SHALL `PROMPT_HEAD`（90 年代のバトル鉛筆のトイであること）、`character.name`、`character.description`、Theme を使った補足（`Theme: …. `。Theme が無ければ省く）、`PROMPT_STYLE`（レトロな 90 年代の画風、はっきりした色、太い輪郭、六角形の鉛筆、中央、無地の背景）の順で組み立てる
3. THE Image_Prompt SHALL モンスター多様性を求める文言（`creature or monster`、`Follow the type and body shape`、`generous margin`）を持たない
4. WHEN Theme_En が保存されていない, THE Battle_API SHALL Theme を `ai.translate_theme` で英訳し、成功したら `theme_en` として保存する。以降の画像生成では保存した値を使う
5. THE `translate_theme` SHALL 結果を空白で 1 行にまとめ、120 文字に切る。失敗または空の結果では `None` を返し、リトライしない
6. IF Theme_En が得られない, THEN THE Battle_API SHALL Theme をそのまま Image_Prompt に使う
7. IF 保存済みの Pencil に Theme が無い（旧データ）, THEN THE Battle_API SHALL Theme の補足なしで画像を生成する。エラーにしない
8. THE Battle_API SHALL リクエストを `aspect_ratio: "1:1"`、`output_format: "jpeg"`、固定の `negative_prompt` で送る
9. IF 画像生成の呼び出しが失敗する、`finish_reasons` に値がある、または `images` が空である, THEN THE Battle_API SHALL `ImageGenerationError` を 502 に変換して返す
10. THE Battle_API SHALL 画像を保存せず、`{id, image: "data:image/jpeg;base64,..."}` として返す（DynamoDB の 400KB 制限を避ける）
11. IF 指定の ID の Pencil が無い, THEN THE Battle_API SHALL 404 を返す
12. THE Battle_API SHALL 画像生成の IAM 権限を、us-west-2 の対象モデルへの `bedrock:InvokeModel` だけに保つ

### Requirement 5: 確認画面でのキャラクターの表示

**User Story:** プレイヤーとして、生成されたキャラクターを、見切れずに確認したい。

#### Acceptance Criteria

1. WHEN 画像が生成される, THE Confirm_Screen SHALL Art を縦横比を保ち枠内に収めて表示する（`.confirm-stage.has-art` は `background-size: contain`、`.char-image` は `object-fit: contain`、対戦画面のアバターは `contain`）
2. THE Confirm_Screen SHALL 六角形の 3D 鉛筆を表示しない。`show("screen-confirm")` で `pencilView.unmount()` を呼び、`setPencil` は鉛筆を取り付けない
3. WHILE Art が未生成である, THE Confirm_Screen SHALL 既定の背景を表示し、対戦画面のアバターにはキャラクター名の頭文字を表示する
4. THE Confirm_Screen SHALL 鉛筆名、キャラクター名、キャラクター説明（3 行で省略）、6 面の一覧（技名、種類と威力のバッジ、効果）、鉛筆の長さ（残りの改造回数）、改造入力を表示する
5. WHEN 改造した結果が改造前と違う, THE Confirm_Screen SHALL 変わった面に「改」のタグと差分の文を表示する。差分は技名、種類と威力、説明のいずれか
6. WHEN 対戦を開始する, THE Battle_Screen SHALL プレイヤーの Art を対戦画面のアバターに使う。CPU の Art は生成しない
7. WHEN 対戦画面に入る, THE Battle_Screen SHALL 3D 鉛筆の長さを改造回数に応じて短くする（`setShave(reviseCount)`。1 回あたり 15%）

### Requirement 6: 画像の自動生成とコスト

**User Story:** プレイヤーとして、画像の自動生成をオフにして費用を抑えたい。

#### Acceptance Criteria

1. WHILE チェックボックス `#auto-art` がオンである, THE Confirm_Screen SHALL 生成の後と改造の後に、画像生成を自動で要求する
2. WHILE `#auto-art` がオフである, THE Confirm_Screen SHALL ボタン `#image-btn` を押したときだけ画像生成を要求する
3. WHEN 画像生成を要求する, THE Confirm_Screen SHALL 要求ごとに `artToken` を増やし、古い要求の応答（トークンが違うもの）を捨てる
4. WHEN 画像生成の要求が失敗する, THE Confirm_Screen SHALL 失敗の文言を表示し、前の画像を保つ。操作は続けられる
5. THE Battle_API SHALL CPU 用の Pencil を AI で生成せず、組み込みのものからランダムに選ぶ（コストの削減）
