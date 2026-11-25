// @vitest-environment jsdom
// Property 2: Preservation - 対戦画面の鉛筆表示と確認画面の他要素
// three.js（importmap の CDN 配信で、node_modules に無い）をスタブ化し、frontend/app.js の import 行だけ差し替えて実行し、DOM 経由で操作する。
// **Validates: Requirements 3.8, 3.9**
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import fc from "fast-check";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(__dirname, "..");
const APP_SOURCE = fs.readFileSync(path.join(ROOT, "app.js"), "utf8");
const I18N_SOURCE = fs.readFileSync(path.join(ROOT, "i18n.js"), "utf8");
const PLAN_SOURCE = fs.readFileSync(path.join(ROOT, "battle-plan.js"), "utf8");
const SESSION_SOURCE = fs.readFileSync(path.join(ROOT, "session.js"), "utf8");
const INDEX_HTML = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const BODY_HTML = INDEX_HTML.match(/<body[^>]*>([\s\S]*)<\/body>/i)[1].replace(/<script[\s\S]*?<\/script>/gi, "");

// ---- three.js のスタブ（描画しない。canvas と render 呼び出しだけ記録する） ----
function makeThree() {
  class Vec {
    constructor(x = 0, y = 0, z = 0) { Object.assign(this, { x, y, z }); }
    set(x, y, z) { Object.assign(this, { x, y, z }); return this; }
    applyEuler() { return this; }
    copy() { return this; }
  }
  class Quat {
    copy() { return this; }
    premultiply() { return this; }
    setFromUnitVectors() { return this; }
    setFromAxisAngle() { return this; }
  }
  class Obj {
    constructor() {
      this.children = [];
      this.position = new Vec();
      this.rotation = new Vec();
      this.quaternion = new Quat();
    }
    add(c) { this.children.push(c); }
    remove(c) { this.children = this.children.filter((x) => x !== c); }
    lookAt() { }
  }
  class Geo { dispose() { } }
  class Mat { }
  class Mesh extends Obj { constructor(g) { super(); this.geometry = g; } }
  class Renderer {
    constructor() {
      this.domElement = document.createElement("canvas");
      this.renders = []; // render 時点の親要素 id
      (globalThis.__renderers ??= []).push(this);
    }
    setPixelRatio() { }
    setSize() { }
    render() { this.renders.push(this.domElement.parentElement?.id ?? null); }
  }
  return {
    Vector3: Vec,
    Quaternion: Quat,
    Group: Obj,
    Scene: Obj,
    PerspectiveCamera: class extends Obj { updateProjectionMatrix() { } },
    AmbientLight: Obj,
    DirectionalLight: Obj,
    PointLight: Obj,
    Mesh,
    LineSegments: Mesh,
    CylinderGeometry: Geo,
    ConeGeometry: Geo,
    EdgesGeometry: Geo,
    MeshStandardMaterial: Mat,
    LineBasicMaterial: Mat,
    WebGLRenderer: Renderer,
  };
}

const $ = (id) => document.getElementById(id);
const settle = () => new Promise((r) => setTimeout(r, 0));

function makeFaces(seed) {
  return [1, 2, 3, 4, 5, 6].map((n) => ({
    face: n, name: `技${seed}-${n}`, type: n % 4 === 0 ? "miss" : "attack", power: n * 3, text: `説明${n}`,
  }));
}
const fighter = (name) => ({ name, character: { name: `${name}キャラ`, description: "説明" }, faces: makeFaces(name) });

function installFetch({ reviseCount = 0, maxRevise = 3, image = "data:image/png;base64,AAA=" } = {}) {
  globalThis.fetch = vi.fn(async (rawUrl) => {
    const url = String(rawUrl).split(/[?#]/)[0]; // locale クエリ等を除いたパスで判定する
    const body = url.endsWith("/image")
      ? { image }
      : url.endsWith("/api/battle-pencils")
        ? { id: "p1", revise_count: reviseCount, max_revise_count: maxRevise, pencil: fighter("自分") }
        : { id: "b1", player: fighter("自分"), cpu: fighter("敵"), player_hp: 100, cpu_hp: 100, turn: 1, player_items: {}, result: null };
    return { ok: true, json: async () => body };
  });
}

async function boot(fetchOpts) {
  globalThis.__renderers = [];
  document.body.innerHTML = BODY_HTML;
  window.localStorage.setItem("re-baten:locale", "ja"); // 文言の期待値は日本語
  installFetch(fetchOpts);
  const code = APP_SOURCE.replace(/^import \* as THREE from "three";/m, "const THREE = globalThis.__THREE;");
  globalThis.__THREE = makeThree();
  // app.js が参照する window.I18n / window.BattlePlan（index.html では通常 script で先に読み込まれる）
  new Function(I18N_SOURCE)();
  new Function(PLAN_SOURCE)();
  new Function(SESSION_SOURCE)();
  new Function(code)();
  return { player: globalThis.__renderers[0], cpu: globalThis.__renderers[1] };
}

async function generate() {
  $("theme-input").value = "テーマ";
  $("generate-btn").click();
  await settle(); await settle(); await settle();
}
async function startBattle() {
  $("start-btn").click();
  await settle(); await settle();
}

beforeEach(() => { window.scrollTo = () => { }; });
afterEach(() => { delete globalThis.__renderers; });

describe("対戦画面の鉛筆マウント（修正前後で不変）", () => {
  it("対戦開始で pencilView が stage-battle-player、cpuView が stage-battle-cpu に載り、マウント後に showFace の描画が走る", async () => {
    const { player, cpu } = await boot({ reviseCount: 2 });
    await generate();
    await startBattle();
    expect(player.domElement.parentElement.id).toBe("stage-battle-player");
    expect(cpu.domElement.parentElement.id).toBe("stage-battle-cpu");
    expect($("stage-battle-player").querySelectorAll("canvas")).toHaveLength(1);
    expect($("stage-battle-cpu").querySelectorAll("canvas")).toHaveLength(1);
    // マウント後（親が対戦枠の状態）で setShave/showFace による描画が行われている
    expect(player.renders).toContain("stage-battle-player");
    expect(cpu.renders).toContain("stage-battle-cpu");
  });

  it("対戦画面が表示され、鉛筆の canvas は 2 つ（プレイヤー側・相手側）だけ", async () => {
    await boot();
    await generate();
    await startBattle();
    expect($("screen-battle").classList.contains("active")).toBe(true);
    expect(document.querySelectorAll("#screen-battle canvas")).toHaveLength(2);
  });
});

describe("roll / refreshViews / idle は app.js に残っている（ソース観測）", () => {
  it("PencilView.roll と、対戦の再生での roll 呼び出し", () => {
    expect(APP_SOURCE).toMatch(/\n\s+roll\(faceNo, duration = 1100\)/);
    expect(APP_SOURCE).toMatch(/\(phase\.actor === "player" \? pencilView : cpuView\)\.roll\(phase\.rollFace\)/);
  });
  it("refreshViews と idle（view.mounted で描画を判定）", () => {
    expect(APP_SOURCE).toMatch(/function refreshViews\(\)/);
    expect(APP_SOURCE).toMatch(/function idle\(\)[\s\S]*view\.mounted/);
  });
  it("対戦開始処理が mount の直後に setShave(reviseCount) と showFace(1) を呼ぶ", () => {
    expect(APP_SOURCE).toMatch(
      /pencilView\.mount\(document\.getElementById\("stage-battle-player"\)\);\s*pencilView\.setShave\(reviseCount\);[^\n]*\n\s*pencilView\.showFace\(1\);\s*cpuView\.mount\(document\.getElementById\("stage-battle-cpu"\)\);\s*cpuView\.showFace\(1\);/
    );
  });
});

describe("確認画面の他要素（面の一覧・改造回数・改造入力・setArt）は不変", () => {
  it("任意の面構成・reviseCount で、面の一覧と改造回数インジケーターと改造入力が描かれる", async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.integer({ min: 1, max: 5 }),
        fc.integer({ min: 0, max: 5 }),
        async (maxRevise, rawRevise) => {
          const reviseCount = Math.min(rawRevise, maxRevise);
          await boot({ maxRevise, reviseCount });
          await generate();
          const left = maxRevise - reviseCount;
          expect(document.querySelectorAll("#faces .face")).toHaveLength(6);
          expect($("faces").querySelector(".face-name").textContent).toBe("技自分-1");
          expect($("pencil-length-count").textContent).toBe(`残り${left}回`);
          expect($("pencil-length-fill").style.width).toBe(`${(left / maxRevise) * 100}%`);
          expect($("pencil-length-segments").children).toHaveLength(maxRevise);
          expect($("revise-btn").disabled).toBe(left === 0);
          expect($("revise-input")).not.toBeNull();
          expect($("screen-confirm").classList.contains("active")).toBe(true);
        }
      ),
      { numRuns: 15 }
    );
  });

  it("setArt: 生成後に画像が --art と has-art として #stage-confirm に設定される", async () => {
    await boot({ image: "data:image/png;base64,ZZZ=" });
    await generate();
    await settle(); await settle();
    const stage = $("stage-confirm");
    expect(stage.classList.contains("has-art")).toBe(true);
    expect(stage.style.getPropertyValue("--art")).toContain("data:image/png;base64,ZZZ=");
  });
});

describe("確認 → 対戦 → 確認（修正前は失敗してよい。タスク 7.3 で通ることを確認する）", () => {
  it("確認画面に戻った時点で #stage-confirm に canvas が残らない", async () => {
    await boot();
    await generate();
    await startBattle();
    document.querySelector('[data-go="screen-theme"]').click(); // 作り直す
    await generate(); // 再生成で確認画面へ戻る
    expect($("screen-confirm").classList.contains("active")).toBe(true);
    expect($("stage-confirm").querySelectorAll("canvas")).toHaveLength(0);
  });
});
