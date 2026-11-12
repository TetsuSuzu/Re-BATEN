// Bug condition exploration (pencil-sharpen-remodel-limit, Property 1)
// 未修正コードでは失敗する。Validates: Requirements 1.1-1.5
// app.js は three.js と DOM に依存するため、ここでは契約を静的に検査する。
// 手動確認: 改造成功後に「残り2回」、3回成功後にボタン/入力欄が disabled、クリックしても fetch されない。
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../app.js", import.meta.url), "utf8");

test("レスポンスの revise_count / max_revise_count を使う", () => {
  assert.match(src, /revise_count/);
  assert.match(src, /max_revise_count/);
});

test("残り回数を pencil-length-count に描画する", () => {
  assert.match(src, /pencil-length-count/);
  assert.match(src, /残り/);
});

test("インジケーターを更新する", () => {
  assert.match(src, /pencil-length-fill/);
});

test("残り0で revise-btn / revise-input を disabled にする", () => {
  assert.match(src, /revise-btn[\s\S]{0,400}disabled|disabled[\s\S]{0,400}revise-btn/);
  assert.match(src, /revise-input[\s\S]{0,400}disabled|disabled[\s\S]{0,400}revise-input/);
});
