import * as THREE from "three";

// ---- 画面の切り替え ----
const screens = document.querySelectorAll(".screen");

// Language_Switcher は「タイトル画面かつローディングでない」ときだけ表示する
function updateSwitcherVisibility() {
  const switcher = document.getElementById("lang-switcher");
  if (!switcher) return;
  const activeScreen = document.querySelector(".screen.active")?.id ?? null;
  const isLoading = !document.getElementById("loading").hidden;
  switcher.hidden = !window.I18n.isSwitcherVisible({ activeScreen, loading: isLoading });
}

// Play_Session の状態を破棄する。タイトル画面の表示（show）からだけ呼ぶ。Locale は変えない
function discardPlaySession() {
  const next = window.Session.resetPlayState({
    pencilId, pencil, battleId, battle, reviseCount, maxRevise, artUrl, lastRevisePrev,
  });
  pencilId = next.pencilId;
  pencil = next.pencil;
  battleId = next.battleId;
  battle = next.battle;
  reviseCount = next.reviseCount;
  maxRevise = next.maxRevise;
  lastRevisePrev = next.diff;
  artToken++; // 遅れて届くイラスト応答を無視する
  setArt(next.image);
  setArtStatus("");
  busy = false;
  pendingLogFlush = null;

  // 3D 鉛筆・演出
  pencilView.unmount();
  cpuView.unmount();
  pencilView.setShave(0);
  effectLayer().replaceChildren();
  setActive(null);

  // 入力・確認画面
  document.getElementById("theme-input").value = "";
  document.getElementById("revise-input").value = "";
  for (const id of ["pencil-name", "char-name"]) document.getElementById(id).textContent = "―";
  document.getElementById("char-desc").textContent = "";
  document.getElementById("faces").replaceChildren();
  document.getElementById("pencil-length-count").textContent = "";
  document.getElementById("pencil-length-fill").style.width = "100%";
  document.getElementById("pencil-length-segments").replaceChildren();
  document.getElementById("image-btn").disabled = false;
  document.getElementById("revise-btn").disabled = false;

  // 対戦画面
  document.getElementById("battle-log").replaceChildren();
  document.getElementById("player-char-mini").replaceChildren();
  document.getElementById("cpu-char-mini").replaceChildren();
  setHp("player", 100);
  setHp("cpu", 100);
  document.getElementById("turn-no").textContent = "1";
  document.getElementById("turn-banner").className = "turn-banner";

  // 結果画面
  document.getElementById("result-text").textContent = "―";
  document.getElementById("result-detail").textContent = "";
  document.getElementById("result-emblem").replaceChildren();

  // 破棄で空にした data-i18n 付きの固定文言（名前・バナー）を現在の Locale に戻す
  for (const id of ["player-fighter-name", "cpu-fighter-name", "turn-banner-text"]) {
    const el = document.getElementById(id);
    el.textContent = tr(el.dataset.i18n);
  }
}

function show(id) {
  // 確認画面には 3D 鉛筆を置かない（対戦画面から戻ったときに canvas を残さない）
  if (id === "screen-confirm") pencilView.unmount();
  if (id === "screen-title") discardPlaySession();
  screens.forEach((s) => s.classList.toggle("active", s.id === id));
  updateSwitcherVisibility();
  window.scrollTo({ top: 0 });
  // 表示されてから大きさを合わせる（非表示のままでは幅が 0 になるため）
  requestAnimationFrame(() => {
    pencilView.resize();
    pencilView.render();
  });
}
document.querySelectorAll("[data-go]").forEach((btn) =>
  btn.addEventListener("click", () => show(btn.dataset.go))
);

// ---- 表示言語（Localizer） ----
const LOCALE_STORAGE_KEY = "re-baten:locale";

const Localizer = {
  current: "ja",

  // 起動時に保存値とブラウザ言語から Locale を決めて適用する
  init() {
    let storedLocale = null;
    try {
      storedLocale = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    } catch (error) {
      storedLocale = null; // 読めなくてもメモリ上で動作を続ける
    }
    const navigatorLanguages =
      (typeof navigator !== "undefined" && (navigator.languages?.length ? navigator.languages : [navigator.language])) || [];
    this.current = window.I18n.resolveInitialLocale({ storedLocale, navigatorLanguages });
    document.querySelectorAll("#lang-switcher .lang-btn[data-lang]").forEach((btn) =>
      btn.addEventListener("click", () => this.setLocale(btn.dataset.lang))
    );
    this.apply();
  },

  setLocale(locale) {
    const next = window.I18n.normalizeLocale(locale);
    if (!next) return;
    this.current = next;
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
    } catch (error) {
      // 保存できなくても、メモリ上の Locale で動作を続ける（エラーは表示しない）
    }
    this.apply();
  },

  // 静的UI・html lang・title・切り替えボタンを現在の Locale に合わせる。生成済みの状態は触らない
  apply() {
    const locale = this.current;
    const t = (key) => window.I18n.t(locale, key);
    document.documentElement.lang = locale;
    document.title = t("doc.title");
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-attr]").forEach((el) => {
      for (const pair of el.dataset.i18nAttr.split(",")) {
        const index = pair.indexOf(":");
        if (index < 0) continue;
        const attr = pair.slice(0, index).trim();
        const key = pair.slice(index + 1).trim();
        if (attr && key) el.setAttribute(attr, t(key));
      }
    });
    document.querySelectorAll("#lang-switcher .lang-btn[data-lang]").forEach((btn) => {
      const on = btn.dataset.lang === locale;
      btn.setAttribute("aria-pressed", String(on));
      btn.classList.toggle("active", on);
    });
    window.BattlePlan?.setLocale?.(locale);
  },
};
window.Localizer = Localizer;

// ---- 共通のUI部品 ----
// 現在の Locale で文言を取得する（描画の時点で呼ぶ）
const tr = (key, params) => window.I18n.t(Localizer.current, key, params);
const loading = document.getElementById("loading");
const toastEl = document.getElementById("toast");
let toastTimer = null;

function toast(message) {
  toastEl.textContent = message;
  toastEl.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toastEl.hidden = true), 3500);
}

async function api(path, options = {}) {
  // リクエスト時点の Locale を locale クエリとして付ける（既存クエリ・フラグメントを保つ）
  const url = new URL(path, window.location.origin);
  url.searchParams.set("locale", Localizer.current);
  const target = url.pathname + url.search + url.hash;
  let res;
  try {
    res = await fetch(target, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    // 通信自体に失敗（ステータスなし）
    throw new Error(tr("error.network", { status: 0 }));
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || tr("error.network", { status: res.status }));
  }
  return res.json();
}

async function withLoading(task) {
  loading.hidden = false;
  updateSwitcherVisibility();
  try {
    return await task();
  } catch (error) {
    toast(error.message);
    return null;
  } finally {
    loading.hidden = true;
    updateSwitcherVisibility();
  }
}

// ---- 3D 六角形鉛筆 ----
const typeLabel = (type) => tr(`face.type.${type}`);
const UP = new THREE.Vector3(0, 1, 0);
const LENGTH = 3.2;
const RADIUS = 0.36;
const SHAVE_STEP = 0.15; // 改造1回あたりに短くなる割合（3回で約55%の長さ）

class PencilView {
  constructor() {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
    // 机の上の鉛筆を、斜め上から見下ろす画角
    this.camera.position.set(0, 3.0, 5.2);
    this.camera.lookAt(0, -0.1, 0);

    this.scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const key = new THREE.DirectionalLight(0xffffff, 1.0);
    key.position.set(3, 6, 4);
    this.scene.add(key);
    const neon = new THREE.PointLight(0xa855f7, 6, 20);
    neon.position.set(-4, 1, 3);
    this.scene.add(neon);

    // pivot は位置と回転を持つ。mesh は鉛筆の形（長い軸は X 方向）
    this.pivot = new THREE.Group();
    this.scene.add(this.pivot);
    this.body = new THREE.Group();
    this.pivot.add(this.body);
    this.body.rotation.z = Math.PI / 2;
    this.length = LENGTH;
    this.buildBody();

    this.faceNormals = Array.from({ length: 6 }, (_, i) => {
      const angle = ((30 + 60 * i) * Math.PI) / 180; // 側面の中心角（CylinderGeometry の並び）
      return new THREE.Vector3(Math.sin(angle), 0, Math.cos(angle)).applyEuler(this.body.rotation);
    });
    this.rolling = false;
    this.mounted = null;
    this.render();
  }

  // 改造（削る）のたびに鉛筆を短くする。count は改造した回数
  setShave(count) {
    const length = LENGTH * Math.max(0.4, 1 - SHAVE_STEP * count);
    if (Math.abs(length - this.length) < 1e-6) return;
    this.length = length;
    for (const child of [...this.body.children]) {
      child.geometry?.dispose();
      this.body.remove(child);
    }
    this.buildBody();
    this.render();
  }

  buildBody() {
    const LENGTH = this.length;
    const wood = new THREE.MeshStandardMaterial({ color: 0xffd23f, roughness: 0.5, metalness: 0.05 });
    const tipWood = new THREE.MeshStandardMaterial({ color: 0xf3e3c3, roughness: 0.7 });
    const lead = new THREE.MeshStandardMaterial({ color: 0x1f1b2e, roughness: 0.4, metalness: 0.2 });
    const eraser = new THREE.MeshStandardMaterial({ color: 0xf472b6, roughness: 0.6 });
    const edgeMat = new THREE.LineBasicMaterial({ color: 0x22d3ee, transparent: true, opacity: 0.8 });

    // 六角形の胴体（CylinderGeometry の radialSegments = 6）
    const bodyGeo = new THREE.CylinderGeometry(RADIUS, RADIUS, LENGTH, 6, 1, false);
    const bodyMesh = new THREE.Mesh(bodyGeo, wood);
    this.body.add(bodyMesh);
    this.body.add(new THREE.LineSegments(new THREE.EdgesGeometry(bodyGeo), edgeMat));

    // 先端（円錐）と芯
    const tipGeo = new THREE.ConeGeometry(RADIUS, 0.7, 6);
    const tip = new THREE.Mesh(tipGeo, tipWood);
    tip.position.y = LENGTH / 2 + 0.35;
    this.body.add(tip);
    const leadMesh = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.25, 12), lead);
    leadMesh.position.y = LENGTH / 2 + 0.7 - 0.12;
    this.body.add(leadMesh);

    // 後端（消しゴム）
    const eraserMesh = new THREE.Mesh(new THREE.CylinderGeometry(RADIUS * 0.98, RADIUS * 0.98, 0.35, 6), eraser);
    eraserMesh.position.y = -LENGTH / 2 - 0.175;
    this.body.add(eraserMesh);
  }

  unmount() {
    this.renderer.domElement.parentNode?.removeChild(this.renderer.domElement);
    this.mounted = null;
  }

  mount(container) {
    if (this.mounted === container) return;
    container.appendChild(this.renderer.domElement);
    this.mounted = container;
    this.resize();
  }

  resize() {
    if (!this.mounted) return;
    const { clientWidth: w, clientHeight: h } = this.mounted;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    // 幅の狭い枠（対戦画面の左右）では、鉛筆が切れないようにカメラを引く
    const k = this.camera.aspect < 2 ? 1.35 : 1;
    this.camera.position.set(0, 3.0 * k, 5.2 * k);
    this.camera.lookAt(0, -0.1, 0);
    this.camera.updateProjectionMatrix();
  }

  // 指定した面（1〜6）が真上に来る姿勢
  orientationFor(faceNo) {
    const normal = this.faceNormals[faceNo - 1];
    return new THREE.Quaternion().setFromUnitVectors(normal, UP);
  }

  showFace(faceNo) {
    this.pivot.quaternion.copy(this.orientationFor(faceNo));
    this.render();
  }

  // 転がす演出：長い軸まわりに回転しながら、指定の面で止まる
  roll(faceNo, duration = 1100) {
    if (this.rolling) return Promise.resolve();
    this.rolling = true;
    const target = this.orientationFor(faceNo);
    const axis = new THREE.Vector3(1, 0, 0);
    const start = performance.now();
    return new Promise((resolve) => {
      const step = (now) => {
        const t = Math.min((now - start) / duration, 1);
        const ease = 1 - Math.pow(1 - t, 3);
        const spin = new THREE.Quaternion().setFromAxisAngle(axis, (1 - ease) * Math.PI * 6);
        this.pivot.quaternion.copy(target).premultiply(spin);
        this.render();
        if (t < 1) {
          requestAnimationFrame(step);
        } else {
          this.pivot.quaternion.copy(target);
          this.render();
          this.rolling = false;
          resolve();
        }
      };
      requestAnimationFrame(step);
    });
  }

  render() {
    this.renderer.render(this.scene, this.camera);
  }
}

const pencilView = new PencilView();
const cpuView = new PencilView(); // 対戦画面の相手側
// 非表示の画面にいる間は枠の大きさが 0 なので、画面を表示した後に呼び直す
function refreshViews() {
  for (const view of [pencilView, cpuView]) {
    view.resize();
    view.render();
  }
}
window.addEventListener("resize", refreshViews);
// 浮遊感（ゆっくり上下する）。面の向きは変えないので、転がし後の姿勢はずれない
function idle() {
  for (const [view, phase] of [[pencilView, 0], [cpuView, 600]]) {
    if (!view.rolling && view.mounted) {
      view.pivot.position.y = Math.sin((performance.now() + phase) / 1200) * 0.06;
      view.render();
    }
  }
  requestAnimationFrame(idle);
}
idle();

// ---- 状態 ----
let pencilId = null;
let pencil = null;
let battleId = null;
let battle = null;
let reviseCount = 0;
let maxRevise = 3;
let artUrl = null; // 生成したキャラクターのイラスト（data URL）
let artToken = 0; // 古い生成結果が後から届いたときに捨てるための番号

// ---- S-02：生成 ----
document.getElementById("generate-btn").addEventListener("click", async () => {
  const theme = document.getElementById("theme-input").value.trim();
  if (!theme) return toast(tr("toast.themeRequired"));
  const data = await withLoading(() =>
    api("/api/battle-pencils", { method: "POST", body: JSON.stringify({ theme }) })
  );
  if (!data) return;
  pencilId = data.id;
  reviseCount = data.revise_count ?? 0;
  maxRevise = data.max_revise_count ?? 3;
  artToken++;
  setArt(null);
  setPencil(data.pencil);
  show("screen-confirm");
  refreshViews();
  if (autoArt()) requestArt();
});

// ---- S-03：確認・改造 ----
let lastRevisePrev = null; // 直近の改造前の鉛筆（差分文を言語切り替え時に描き直すため）
function setPencil(p, { prev = null } = {}) {
  pencil = p;
  lastRevisePrev = prev;
  document.getElementById("pencil-name").textContent = p.name;
  document.getElementById("char-name").textContent = p.character.name;
  document.getElementById("char-desc").textContent = p.character.description;
  const changed = renderFaces(p.faces, { prev });
  renderLength();
  return changed;
}

// 鉛筆の長さ（残りの改造回数）。改造するたびに短くなる
function renderLength() {
  const left = Math.max(0, maxRevise - reviseCount);
  document.getElementById("pencil-length-fill").style.width = `${(left / maxRevise) * 100}%`;
  document.getElementById("pencil-length-count").textContent = tr("confirm.pencilLength.remaining", { count: left });
  const seg = document.getElementById("pencil-length-segments");
  seg.replaceChildren();
  for (let i = 0; i < maxRevise; i++) seg.appendChild(document.createElement("i"));
  document.getElementById("revise-btn").disabled = left === 0;
}

// キャラクターのイラスト（Bedrock us-west-2 / Stable Image Core）。保存はされない
const autoArt = () => document.getElementById("auto-art").checked;

function setArt(url) {
  artUrl = url;
  const stage = document.getElementById("stage-confirm");
  if (url) {
    stage.style.setProperty("--art", `url("${url}")`);
    stage.classList.add("has-art");
  } else {
    stage.style.removeProperty("--art");
    stage.classList.remove("has-art");
  }
}

function setArtStatus(text) {
  const el = document.getElementById("art-status");
  el.textContent = text;
  el.hidden = !text;
}

async function requestArt() {
  const token = ++artToken;
  const id = pencilId;
  const btn = document.getElementById("image-btn");
  btn.disabled = true;
  setArtStatus(tr("confirm.art.generating"));
  try {
    const data = await api(`/api/battle-pencils/${id}/image`, { method: "POST" });
    if (token !== artToken) return; // 新しい要求が出ているので捨てる
    setArt(data.image);
    setArtStatus("");
  } catch (error) {
    if (token !== artToken) return;
    setArtStatus(tr("confirm.art.failed"));
  } finally {
    if (token === artToken) btn.disabled = false;
  }
}

document.getElementById("image-btn").addEventListener("click", requestArt);

const faceLabel = (f) =>
  f.type === "miss"
    ? tr("face.label.noPower", { type: typeLabel(f.type) })
    : tr("face.label.withPower", { type: typeLabel(f.type), power: f.power });

// 改造前後の違いを文章にする。変わっていなければ null
function faceDiff(before, after) {
  const parts = [];
  if (before.name !== after.name) parts.push(tr("revise.diff.nameChange", { before: before.name, after: after.name }));
  if (before.type !== after.type || before.power !== after.power) {
    let line = tr("revise.diff.typeChange", { before: faceLabel(before), after: faceLabel(after) });
    if (before.type === after.type && before.type !== "miss") {
      const d = after.power - before.power;
      line += tr("revise.diff.deltaSeparator") + (d > 0 ? tr("revise.diff.up", { delta: d }) : tr("revise.diff.down", { delta: -d }));
    }
    parts.push(line);
  }
  if (!parts.length && before.text !== after.text) parts.push(tr("revise.diff.textChanged"));
  return parts.length ? parts.join(tr("revise.diff.separator")) : null;
}

// 面の一覧を描く。prev があれば、変わった面に「改」を付けて差分を示す。変わった面の数を返す
function renderFaces(faces, { hitFace = null, prev = null } = {}) {
  const list = document.getElementById("faces");
  list.innerHTML = "";
  let changed = 0;
  for (const f of faces) {
    const before = prev?.faces.find((x) => x.face === f.face);
    const diff = before ? faceDiff(before, f) : null;
    if (diff) changed++;
    const li = document.createElement("div");
    li.className = "face" + (hitFace === f.face ? " hit" : "") + (diff ? " changed" : "");
    li.dataset.face = f.face;
    li.innerHTML = `
      <div class="face-head">
        <span class="face-no">${f.face}</span>
        <span class="face-name"></span>
        ${diff ? '<span class="changed-tag"></span>' : ""}
        <span class="badge ${f.type}"></span>
      </div>
      <p class="face-text"></p>
      ${diff ? '<p class="face-diff"></p>' : ""}`;
    li.querySelector(".face-name").textContent = f.name;
    li.querySelector(".badge").textContent = faceLabel(f);
    if (diff) li.querySelector(".changed-tag").textContent = tr("revise.diff.changedTag");
    li.querySelector(".face-text").textContent = f.text;
    if (diff) li.querySelector(".face-diff").textContent = diff;
    list.appendChild(li);
  }
  return changed;
}

document.getElementById("revise-btn").addEventListener("click", async () => {
  const instruction = document.getElementById("revise-input").value.trim();
  if (!instruction) return toast(tr("toast.reviseRequired"));
  const before = pencil;
  const data = await withLoading(() =>
    api(`/api/battle-pencils/${pencilId}/revise`, {
      method: "POST",
      body: JSON.stringify({ instruction }),
    })
  );
  if (!data) return;
  document.getElementById("revise-input").value = "";
  reviseCount = data.revise_count ?? reviseCount + 1;
  maxRevise = data.max_revise_count ?? maxRevise;
  const changed = setPencil(data.pencil, { prev: before });
  if (!changed) toast(tr("toast.noChange"));
  if (autoArt()) requestArt(); // 改造後のキャラクターに合わせてイラストも作り直す
});

// ---- S-04：対戦 ----
document.getElementById("start-btn").addEventListener("click", async () => {
  const data = await withLoading(() =>
    api("/api/battles", { method: "POST", body: JSON.stringify({ pencil_id: pencilId }) })
  );
  if (!data) return;
  battle = data;
  battleId = data.id;
  document.getElementById("cpu-fighter-name").textContent = data.cpu.name;
  fillFighter("player", data.player, artUrl);
  fillFighter("cpu", data.cpu, null);
  document.getElementById("battle-log").innerHTML = "";
  pencilView.mount(document.getElementById("stage-battle-player"));
  pencilView.setShave(reviseCount); // 削った分だけ短い鉛筆で戦う
  pencilView.showFace(1);
  cpuView.mount(document.getElementById("stage-battle-cpu"));
  cpuView.showFace(1);
  setBanner(bannerText("player"), "player");
  renderBattle();
  show("screen-battle");
  refreshViews();
});

// 対戦中の状態。busy の間はコマンドを受け付けない（ターンの区切りを守るため）
let busy = false;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 対戦画面のキャラクター表示（イラストがあれば丸いアイコンに使う）
function fillFighter(side, p, art) {
  const box = document.getElementById(`${side}-char-mini`);
  box.replaceChildren();
  const avatar = document.createElement("div");
  avatar.className = "avatar";
  if (art) avatar.style.backgroundImage = `url("${art}")`;
  else avatar.textContent = p.character.name.slice(0, 1);
  const text = document.createElement("div");
  text.className = "char-text";
  const name = document.createElement("strong");
  name.textContent = p.character.name;
  const desc = document.createElement("span");
  desc.textContent = p.character.description;
  text.append(name, desc);
  box.append(avatar, text);
}

function renderBattle() {
  setHp("player", battle.player_hp);
  setHp("cpu", battle.cpu_hp);
  document.getElementById("turn-no").textContent = battle.turn;
  document.getElementById("player-fighter-name").textContent = battle.player.name;
  renderCommands();
}

function renderCommands() {
  const items = battle.player_items;
  const finished = Boolean(battle.result);
  document.getElementById("item-heal-count").textContent = `×${items.heal_potion ?? 0}`;
  document.getElementById("item-power-count").textContent = `×${items.power_stone ?? 0}`;
  document.getElementById("swap-count").textContent = `×${items.pencil_swap ?? 0}`;
  document.getElementById("roll-btn").disabled = busy || finished;
  document.getElementById("surrender-btn").disabled = busy || finished;
  document.getElementById("item-heal-btn").disabled = busy || finished || !items.heal_potion;
  document.getElementById("item-power-btn").disabled = busy || finished || !items.power_stone;
  document.getElementById("swap-btn").disabled = busy || finished || !items.pencil_swap;
}

const bannerText = (who) => tr(`battle.turnBanner.${who}`);

function setBanner(text, who) {
  document.getElementById("turn-banner").className = `turn-banner ${who}`;
  document.getElementById("turn-banner-text").textContent = text;
}

// ---- 対戦演出：Skill_Result_Popup・Active_Highlight・各エフェクト ----
const EFFECT_TIMEOUT_MS = 10000;
const BOLT_MS = 450; // 弾が Target に届くまで（HP 反映もこの時点。500ms 以内）
const FLASH_MS = 400;
const SHAKE_MS = 400;
const FLOAT_MS = 700;
const MISS_MS = 700;
const WOBBLE_MS = 300;
const SPARKLE_COUNT = 8;
const HEAL_HP_DELAY_MS = 300;
const BOOST_MS = 1300; // 粒（最大遅延 280ms + 1000ms）が終わるまで。1500ms 以内

const POPUP_MARGIN_PX = 8; // ポップアップと .desk-bg の縁の間隔

const effectLayer = () => document.getElementById("effect-layer");

// 指定ミリ秒を超えたら reject する（Effect の停止対策）
function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(tr("error.effectTimeout"))), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

// Effect_Layer 上の座標に直した要素の矩形
function rectInLayer(el) {
  const base = effectLayer().getBoundingClientRect();
  const r = el.getBoundingClientRect();
  return {
    left: r.left - base.left,
    top: r.top - base.top,
    width: r.width,
    height: r.height,
    cx: r.left - base.left + r.width / 2,
    cy: r.top - base.top + r.height / 2,
  };
}

const stageWrapOf = (side) => document.querySelector(`.${side}-stage-wrap`);
const panelOf = (side) => document.querySelector(`.battle-fighter.${side}-side`);

function addFx(tag, className, props = {}) {
  const el = document.createElement("div");
  el.className = `${tag} ${className}`.trim();
  const { text, style, vars } = props;
  if (text !== undefined) el.textContent = text; // innerHTML は使わない
  if (style) for (const [k, v] of Object.entries(style)) el.style[k] = `${v}px`;
  if (vars) for (const [k, v] of Object.entries(vars)) el.style.setProperty(k, v);
  effectLayer().append(el);
  return el;
}

// 手番側にだけ Active_Highlight を付ける（両側を外してから 1 側だけ付ける）
function setActive(side) {
  for (const s of ["player", "cpu"]) {
    const on = s === side;
    panelOf(s).classList.toggle("active", on);
    stageWrapOf(s).classList.toggle("active", on);
  }
}

// Effect_Layer 内の Skill_Result_Popup をすべて取り除く
function clearSkillPopups() {
  effectLayer().querySelectorAll(".skill-popup").forEach((el) => el.remove());
}

// Skill_Result_Popup を 1 つ表示し、SKILL_POPUP_MS 後に取り除く
async function showSkillPopup(model) {
  clearSkillPopups(); // 同時に 1 つだけにする
  const el = document.createElement("div");
  el.className = `skill-popup ${model.actor}`;
  const parts = [
    ["skill-popup-actor", model.actorLabel],
    ["skill-popup-face", model.face],
    ["skill-popup-name", model.name],
    ["skill-popup-effect", model.effect],
  ];
  for (const [cls, text] of parts) {
    const child = document.createElement("span");
    child.className = cls;
    child.textContent = text; // innerHTML は使わない
    el.append(child);
  }
  effectLayer().append(el);
  try {
    // すべてビューポート座標の矩形。Actor・鉛筆は使わず、HP は HP_Area 全体を使う
    const deskRect = document.querySelector(".desk-bg").getBoundingClientRect();
    const hpAreaRect = document.querySelector(".battle-hp-area").getBoundingClientRect();
    const stagesRect = document.querySelector(".battle-stages").getBoundingClientRect();
    const layerRect = effectLayer().getBoundingClientRect();
    const size = el.getBoundingClientRect();
    // Battle_Stages 座標の位置
    const pos = window.BattlePlan.popupPlacementOf({
      deskRect,
      hpAreaRect,
      stagesRect,
      popupWidth: size.width,
      popupHeight: size.height,
      margin: POPUP_MARGIN_PX,
    });
    // Effect_Layer 座標へ換算する
    el.style.left = `${pos.left + (stagesRect.left - layerRect.left)}px`;
    el.style.top = `${pos.top + (stagesRect.top - layerRect.top)}px`;
    el.style.maxWidth = `${pos.width}px`;
    el.style.maxHeight = `${pos.height}px`;
    await sleep(window.BattlePlan.SKILL_POPUP_MS);
  } finally {
    el.remove();
  }
}

// Floating_Number：Target の Fighter_Panel 付近（パネル内）に表示し、1000ms 後に除去
function showFloat(side, text, created) {
  const r = rectInLayer(panelOf(side));
  const kind = text.startsWith("+") ? "heal" : "damage";
  const el = addFx("fx-float", kind, { text, style: { left: r.cx, top: r.cy } });
  created.push(el);
  setTimeout(() => el.remove(), FLOAT_MS);
}

function applyHpSteps(steps, created) {
  for (const step of steps) {
    setHp(step.side, step.to);
    if (step.float != null) showFloat(step.side, step.float, created);
  }
}

function shakeFor(side, strong) {
  for (const el of [stageWrapOf(side), panelOf(side)]) {
    el.classList.remove("shake", "strong");
    void el.offsetWidth; // アニメーションを再始動させる
    el.classList.add("shake");
    el.classList.toggle("strong", strong);
    setTimeout(() => el.classList.remove("shake", "strong"), SHAKE_MS);
  }
}

async function attackEffect(phase, created) {
  const { fx } = phase;
  const damage = fx.magnitude;
  const from = rectInLayer(stageWrapOf(phase.actor));
  const to = rectInLayer(stageWrapOf(fx.target));
  if (damage > 0) {
    const bolt = addFx("fx-bolt", "", {
      style: { left: from.cx, top: from.cy },
      vars: { "--dx": `${to.cx - from.cx}px`, "--dy": `${to.cy - from.cy}px` },
    });
    bolt.style.animationDuration = `${BOLT_MS}ms`;
    created.push(bolt);
    await sleep(BOLT_MS);
    bolt.remove();
    const { flashScale, shakePx } = window.BattlePlan.intensityOf(damage);
    const flash = addFx("fx-flash", "", {
      style: { left: to.left, top: to.top, width: to.width, height: to.height },
      vars: { "--flash-scale": String(flashScale) },
    });
    created.push(flash);
    setTimeout(() => flash.remove(), FLASH_MS); // Reduced_Motion でも 400ms で除去
    shakeFor(fx.target, shakePx >= 12);
    applyHpSteps(phase.hp, created);
    await sleep(FLOAT_MS);
  } else {
    // ダメージ 0：閃光と揺れなし。数値 -0 のみ表示し、HP は変えない
    applyHpSteps(phase.hp, created);
    await sleep(FLOAT_MS);
  }
}

async function healEffect(phase, created) {
  const side = phase.fx.target;
  const r = rectInLayer(stageWrapOf(side));
  for (let i = 0; i < SPARKLE_COUNT; i++) {
    const x = r.left + ((i + 0.5) / SPARKLE_COUNT) * r.width;
    const el = addFx("fx-sparkle", "", {
      style: { left: x, top: r.top + r.height * 0.8 },
      vars: { "--delay": `${i * 40}ms` },
    });
    created.push(el);
  }
  await sleep(HEAL_HP_DELAY_MS);
  applyHpSteps(phase.hp, created);
  await sleep(FLOAT_MS);
}

// Boost：Heal と同じ上昇する粒をオレンジ色で出し、「強化！」を 1000ms 浮かべる
async function boostEffect(phase, created) {
  const side = phase.fx.target;
  const r = rectInLayer(stageWrapOf(side));
  for (let i = 0; i < SPARKLE_COUNT; i++) {
    const x = r.left + ((i + 0.5) / SPARKLE_COUNT) * r.width;
    const el = addFx("fx-sparkle", "boost", {
      style: { left: x, top: r.top + r.height * 0.8 },
      vars: { "--delay": `${i * 40}ms` },
    });
    created.push(el);
  }
  const p = rectInLayer(panelOf(side));
  const label = addFx("fx-float", "boost", {
    text: tr("battle.boostFloat"), // textContent で設定される
    style: { left: p.cx, top: p.cy },
  });
  created.push(label);
  setTimeout(() => label.remove(), FLOAT_MS);
  await sleep(BOOST_MS);
}
async function missEffect(phase, created) {
  const side = phase.actor;
  const r = rectInLayer(stageWrapOf(side));
  const el = addFx("fx-miss", "", { text: tr("battle.miss"), style: { left: r.cx, top: r.cy } });
  created.push(el);
  const stage = document.getElementById(`stage-battle-${side}`);
  stage.classList.add("miss-wobble");
  setTimeout(() => stage.classList.remove("miss-wobble"), WOBBLE_MS);
  await sleep(MISS_MS);
}

// phase.fx の種類に応じた Effect を再生する。終了時に作った要素をすべて除去する
async function playEffect(phase) {
  const created = [];
  try {
    const type = phase.fx.type;
    if (type === "attack") await attackEffect(phase, created);
    else if (type === "heal") await healEffect(phase, created);
    else if (type === "boost") await boostEffect(phase, created);
    else if (type === "miss") await missEffect(phase, created);
    else applyHpSteps(phase.hp, created); // none：HP 反映とログのみ
  } finally {
    for (const el of created) el.remove();
  }
}

const withPlan = () => window.BattlePlan;

// 再生中の Roll_Phase の flushLog。決着時の追記漏れ防止に使う
let pendingLogFlush = null;

// 計画を順に再生する。完了後にサーバーの最終 HP と状態へ合わせる
async function runPlan(plan, res) {
  const { GAP_MS, ENDING_DELAY_MS } = withPlan();
  try {
    for (const [i, phase] of plan.phases.entries()) {
      setActive(phase.actor);
      setBanner(bannerText(phase.actor), phase.actor);
      let logged = false;
      const flushLog = () => {
        // Phase につき 1 回だけ追記する
        if (logged) return;
        logged = true;
        pendingLogFlush = null;
        appendLog(phase.logLines);
      };
      if (phase.skillPopup) {
        // Roll_Phase：回転・表示中はログを追記せず、除去と同じ tick で追記する
        pendingLogFlush = flushLog;
        try {
          if (phase.rollFace) await (phase.actor === "player" ? pencilView : cpuView).roll(phase.rollFace);
          await withTimeout(showSkillPopup(phase.skillPopup), withPlan().POPUP_TIMEOUT_MS);
        } finally {
          clearSkillPopups(); // 失敗・タイムアウトでも取り除く
          flushLog();
        }
      } else {
        // Item・交換・降参：従来どおり Phase 先頭で追記する
        appendLog(phase.logLines);
        if (phase.rollFace) await (phase.actor === "player" ? pencilView : cpuView).roll(phase.rollFace);
        clearSkillPopups();
      }
      try {
        await withTimeout(playEffect(phase), EFFECT_TIMEOUT_MS);
      } catch (error) {
        // 決着がある場合は Effect を打ち切って結果へ進む。無ければ失敗として扱う
        if (!plan.result) throw error;
        break;
      }
      setActive(null);
      const last = i === plan.phases.length - 1;
      await sleep(last && plan.result ? ENDING_DELAY_MS : GAP_MS);
    }
    // 降参など Effect の無い決着も、結果画面の前に間を置く
    if (!plan.phases.length && plan.result) await sleep(ENDING_DELAY_MS);
    setActive(null);
    applyState(res); // サーバーの最終 HP、turn-no、残数に合わせる
  } finally {
    effectLayer().replaceChildren();
    setActive(null);
  }
}

// 1ターンの流れ：応答を受けて計画を作り、順に再生する
async function takeAction(request, kind, { opts, prepare } = {}) {
  if (busy || !battle || battle.result) return;
  busy = true;
  renderCommands();
  try {
    const res = await request();
    const plan = withPlan().planTurn({ player: battle.player_hp, cpu: battle.cpu_hp }, res, kind, opts);
    if (prepare) prepare(res, plan); // 計画の作成に成功してから、画面の状態を書き換える
    await runPlan(plan, res);
    if (plan.result) {
      showResult(plan.result);
      return;
    }
    setBanner(bannerText("player"), "player");
  } catch (error) {
    toast(error.message);
    renderBattle(); // 途中まで動いた HP の表示を、保持している値へ戻す
  } finally {
    busy = false;
    renderCommands();
  }
}
// ロール結果とコマンド結果の形の違いをここで吸収する
function applyState(res) {
  battle.player_hp = res.player_hp ?? res.player.hp;
  battle.cpu_hp = res.cpu_hp ?? res.cpu.hp;
  battle.turn = res.turn;
  battle.result = res.result ?? null;
  if (res.player_items) battle.player_items = res.player_items;
  renderBattle();
}

function setHp(side, hp) {
  const value = Math.max(0, Math.min(100, Number(hp) || 0));
  document.getElementById(`${side}-hp-fill`).style.width = `${value}%`;
  document.getElementById(`${side}-hp-text`).textContent = value;
}

document.getElementById("roll-btn").addEventListener("click", () =>
  takeAction(() => api(`/api/battles/${battleId}/roll`, { method: "POST" }), "roll")
);

// 対戦中のコマンド（アイテム・鉛筆交換・降参）
function sendCommand(body, kind, options) {
  return takeAction(
    () =>
      api(`/api/battles/${battleId}/command`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    kind,
    options
  );
}

document.querySelectorAll("[data-item]").forEach((btn) =>
  btn.addEventListener("click", () =>
    sendCommand({ command: "use_item", item_name: btn.dataset.item }, "use_item", {
      opts: { item: btn.dataset.item },
      // Player 手番のログはサーバーのメッセージを使う
      prepare: (res, plan) => {
        if (plan.phases[0]) plan.phases[0].logLines = [res.message];
      },
    })
  )
);

document.getElementById("swap-btn").addEventListener("click", () =>
  sendCommand({ command: "swap_pencil" }, "swap_pencil", {
    prepare: (res) => {
      // 交換はターンを消費せず、CPU も行動しない
      battle.player = res.player;
      fillFighter("player", res.player, null); // 交換後の鉛筆にはイラストが無い
      pencilView.setShave(0);
      pencilView.showFace(1);
      appendLog([res.message]);
    },
  })
);

document.getElementById("surrender-btn").addEventListener("click", () =>
  sendCommand({ command: "surrender" }, "surrender", {
    prepare: (res) => appendLog([res.message]),
  })
);
function appendLog(lines) {
  const log = document.getElementById("battle-log");
  for (const line of lines) {
    const li = document.createElement("li");
    li.textContent = line;
    log.prepend(li);
  }
}

// ---- S-05：結果 ----

function showResult(result) {
  pendingLogFlush?.();
  clearSkillPopups();
  renderResultText(result);
  show("screen-result");
}

// 結果文言と詳細の描画
function renderResultText(result) {
  document.getElementById("result-text").textContent = tr(`result.${result}`);
  document.getElementById("result-detail").textContent = tr("result.detail", {
    playerHp: battle.player_hp,
    cpuHp: battle.cpu_hp,
    turns: battle.turn - 1,
  });
}

document.getElementById("again-btn").addEventListener("click", () => {
  show("screen-theme");
});

// 初期表示：面の一覧は確認画面で描く
window.addEventListener("load", () => pencilView.resize());

Localizer.init();
updateSwitcherVisibility();
