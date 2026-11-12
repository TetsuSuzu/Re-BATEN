import * as THREE from "three";

// ---- 画面の切り替え ----
const screens = document.querySelectorAll(".screen");
function show(id) {
  screens.forEach((s) => s.classList.toggle("active", s.id === id));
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

// ---- 共通のUI部品 ----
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
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `通信に失敗しました（${res.status}）`);
  }
  return res.json();
}

async function withLoading(task) {
  loading.hidden = false;
  try {
    return await task();
  } catch (error) {
    toast(error.message);
    return null;
  } finally {
    loading.hidden = true;
  }
}

// ---- 3D 六角形鉛筆 ----
const TYPE_LABEL = { attack: "攻撃", heal: "回復", miss: "ミス", boost: "強化" };
const UP = new THREE.Vector3(0, 1, 0);
const LENGTH = 3.2;
const RADIUS = 0.36;

class PencilView {
  constructor() {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
    this.camera.position.set(0, 1.4, 6);
    this.camera.lookAt(0, 0, 0);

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
    this.buildBody();

    this.faceNormals = Array.from({ length: 6 }, (_, i) => {
      const angle = ((30 + 60 * i) * Math.PI) / 180; // 側面の中心角（CylinderGeometry の並び）
      return new THREE.Vector3(Math.sin(angle), 0, Math.cos(angle)).applyEuler(this.body.rotation);
    });
    this.rolling = false;
    this.mounted = null;
    this.render();
  }

  buildBody() {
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
window.addEventListener("resize", () => {
  pencilView.resize();
  pencilView.render();
});
// 浮遊感（ゆっくり上下する）。面の向きは変えないので、転がし後の姿勢はずれない
function idle() {
  if (!pencilView.rolling) {
    pencilView.pivot.position.y = Math.sin(performance.now() / 1200) * 0.06;
    pencilView.render();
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
let maxReviseCount = 3;
const REVISE_PLACEHOLDER = "例：もっと強そうにして";

// 改造回数の状態を画面に反映する（残り表示・長さインジケーター・ボタン/入力欄の有効無効）
function renderReviseState() {
  const remaining = Math.max(maxReviseCount - reviseCount, 0);
  const ratio = maxReviseCount > 0 ? remaining / maxReviseCount : 0;
  document.getElementById("pencil-length-count").textContent = `残り${remaining}回`;
  document.getElementById("pencil-length-fill").style.width = `${ratio * 100}%`;

  const segments = document.getElementById("pencil-length-segments");
  segments.innerHTML = "";
  for (let i = 0; i < maxReviseCount; i++) {
    segments.appendChild(document.createElement("span"));
  }

  const exhausted = remaining <= 0;
  const input = document.getElementById("revise-input");
  document.getElementById("revise-btn").disabled = exhausted;
  input.disabled = exhausted;
  input.placeholder = exhausted ? "改造の上限に達しました" : REVISE_PLACEHOLDER;
}

function applyReviseState(data) {
  reviseCount = data.revise_count ?? 0;
  maxReviseCount = data.max_revise_count ?? 3;
  renderReviseState();
}

// ---- S-02：生成 ----
document.getElementById("generate-btn").addEventListener("click", async () => {
  const theme = document.getElementById("theme-input").value.trim();
  if (!theme) return toast("テーマを入力してください");
  const data = await withLoading(() =>
    api("/api/battle-pencils", { method: "POST", body: JSON.stringify({ theme }) })
  );
  if (!data) return;
  pencilId = data.id;
  document.getElementById("revise-input").value = "";
  applyReviseState(data);
  setPencil(data.pencil);
  show("screen-confirm");
});

// ---- S-03：確認・改造 ----
function setPencil(p) {
  pencil = p;
  document.getElementById("pencil-name").textContent = p.name;
  document.getElementById("char-name").textContent = p.character.name;
  document.getElementById("char-desc").textContent = p.character.description;
  resetImage();
  renderFaces(p.faces);
  pencilView.mount(document.getElementById("stage-confirm"));
  pencilView.showFace(1);
}

// 画像生成（Bedrock us-west-2 / Stable Image Core）。保存はされないので生成のたびに取得する。
function resetImage() {
  document.getElementById("char-image").hidden = true;
  document.getElementById("char-canvas").hidden = false;
  document.getElementById("image-btn").textContent = "イラストを生成";
}

document.getElementById("image-btn").addEventListener("click", async () => {
  const data = await withLoading(() =>
    api(`/api/battle-pencils/${pencilId}/image`, { method: "POST" })
  );
  if (!data) return;
  const url = data.image;
  if (!url) return toast("画像を取得できませんでした");
  const img = document.getElementById("char-image");
  img.src = url;
  img.hidden = false;
  document.getElementById("char-canvas").hidden = true;
  document.getElementById("image-btn").textContent = "再生成";
});

function renderFaces(faces, hitFace = null) {
  const list = document.getElementById("faces");
  list.innerHTML = "";
  for (const f of faces) {
    const li = document.createElement("div");
    li.className = "face" + (hitFace === f.face ? " hit" : "");
    li.dataset.face = f.face;
    const power = f.type === "miss" ? "" : `（${f.power}）`;
    li.innerHTML = `
      <div class="face-head">
        <span class="face-no">${f.face}</span>
        <span class="face-name"></span>
        <span class="badge ${f.type}">${TYPE_LABEL[f.type]}${power}</span>
      </div>
      <p class="face-text"></p>`;
    li.querySelector(".face-name").textContent = f.name;
    li.querySelector(".face-text").textContent = f.text;
    list.appendChild(li);
  }
}

document.getElementById("revise-btn").addEventListener("click", async () => {
  if (maxReviseCount - reviseCount <= 0) return toast("これ以上改造できません");
  const instruction = document.getElementById("revise-input").value.trim();
  if (!instruction) return toast("改造の指示を入力してください");
  const data = await withLoading(() =>
    api(`/api/battle-pencils/${pencilId}/revise`, {
      method: "POST",
      body: JSON.stringify({ instruction }),
    })
  );
  if (!data) return;
  document.getElementById("revise-input").value = "";
  applyReviseState(data);
  setPencil(data.pencil);
});

// ---- S-04：対戦 ----
document.getElementById("start-btn").addEventListener("click", async () => {
  const data = await withLoading(() =>
    api("/api/battles", { method: "POST", body: JSON.stringify({ pencil_id: pencilId }) })
  );
  if (!data) return;
  battle = data;
  battleId = data.id;
  document.getElementById("cpu-fighter-name").textContent = data.cpu.character.name;
  document.getElementById("battle-log").innerHTML = "";
  document.getElementById("roll-result-player").hidden = true;
  document.getElementById("roll-result-cpu").hidden = true;
  pencilView.mount(document.getElementById("stage-battle-player"));
  pencilView.showFace(1);
  setBanner("あなたのターン！", "player");
  renderBattle();
  show("screen-battle");
});

// 対戦中の状態。busy の間はコマンドを受け付けない（ターンの区切りを守るため）
let busy = false;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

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

function setBanner(text, who) {
  document.getElementById("turn-banner").className = `turn-banner ${who}`;
  document.getElementById("turn-banner-text").textContent = text;
}

// 1ターンの流れ：自分の行動 → 自分の結果 → CPUのターン → CPUの結果 → 自分のターン
async function takeAction(request, { cpuActs, revealPlayer, revealCpu }) {
  if (busy || !battle || battle.result) return;
  busy = true;
  renderCommands();
  try {
    setBanner("あなたのターン！", "player");
    const res = await request();
    await revealPlayer(res);
    if (cpuActs) {
      await sleep(700);
      setBanner("CPUのターン", "cpu");
      await sleep(1000);
      revealCpu(res);
      await sleep(900);
    }
    applyState(res);
    if (res.result) {
      await sleep(400);
      showResult(res.result);
      return;
    }
    setBanner("あなたのターン！", "player");
  } catch (error) {
    toast(error.message);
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
  document.getElementById(`${side}-hp-fill`).style.width = `${hp}%`;
  document.getElementById(`${side}-hp-text`).textContent = hp;
}

document.getElementById("roll-btn").addEventListener("click", () =>
  takeAction(() => api(`/api/battles/${battleId}/roll`, { method: "POST" }), {
    cpuActs: true,
    revealPlayer: async (res) => {
      // 鉛筆の転がし（プレイヤーの面に止める）
      await pencilView.roll(res.player.face);
      showRollRow("player", res.player);
    },
    revealCpu: (res) => {
      showRollRow("cpu", res.cpu);
      appendLog(res.log);
    },
  })
);

// 対戦中のコマンド（アイテム・鉛筆交換・降参）
function sendCommand(body, reveals) {
  return takeAction(
    () =>
      api(`/api/battles/${battleId}/command`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    reveals
  );
}

document.querySelectorAll("[data-item]").forEach((btn) =>
  btn.addEventListener("click", () =>
    sendCommand(
      { command: "use_item", item_name: btn.dataset.item },
      {
        // アイテムはターンを消費するので、CPUも行動する
        cpuActs: true,
        revealPlayer: (res) => appendLog([res.message]),
        revealCpu: (res) => appendLog(res.log.slice(-1)),
      }
    )
  )
);

document.getElementById("swap-btn").addEventListener("click", () =>
  sendCommand(
    { command: "swap_pencil" },
    {
      // 交換はターンを消費しない
      cpuActs: false,
      revealPlayer: (res) => {
        battle.player = res.player;
        appendLog([res.message]);
      },
      revealCpu: () => { },
    }
  )
);

document.getElementById("surrender-btn").addEventListener("click", () =>
  sendCommand(
    { command: "surrender" },
    {
      cpuActs: false,
      revealPlayer: (res) => appendLog([res.message]),
      revealCpu: () => { },
    }
  )
);

function showRollRow(side, r) {
  document.getElementById(`roll-face-${side}`).textContent = `面${r.face}`;
  document.getElementById(`roll-effect-${side}`).textContent =
    `${r.name}（${effectText(r)}）`;
  document.getElementById(`roll-result-${side}`).hidden = false;
}

function effectText(side) {
  if (side.type === "attack") return `${side.damage}ダメージ`;
  if (side.type === "heal") return `HP${side.heal}回復`;
  if (side.type === "boost") return "次の攻撃を強化";
  return "何も起こらない";
}

function appendLog(lines) {
  const log = document.getElementById("battle-log");
  for (const line of lines) {
    const li = document.createElement("li");
    li.textContent = line;
    log.prepend(li);
  }
}

// ---- S-05：結果 ----
const RESULT_TEXT = { win: "勝ち！", lose: "負け…", draw: "引き分け" };

function showResult(result) {
  document.getElementById("result-text").textContent = RESULT_TEXT[result];
  document.getElementById("result-detail").textContent =
    `あなた HP ${battle.player_hp} ／ CPU HP ${battle.cpu_hp}（${battle.turn - 1}ターン）`;
  show("screen-result");
}

document.getElementById("again-btn").addEventListener("click", () => {
  show("screen-theme");
});

// 初期表示：面の一覧は確認画面で描く
window.addEventListener("load", () => pencilView.resize());
