// 対戦演出の計画を作る純粋ロジック。DOM には触れない。
// ブラウザでは window.BattlePlan、Node では module.exports で公開する。
(function (root) {
  "use strict";

  const MAX_HP = 100;
  const ROLL_MS = 1100;
  const EFFECT_MAX_MS = 1500;
  const GAP_MS = 50;
  const ENDING_DELAY_MS = 700;

  // I18n の解決。Node では require、ブラウザでは window.I18n。
  let I18n = root.I18n;
  if (!I18n && typeof require === "function") {
    try {
      I18n = require("./i18n.js");
    } catch (e) {
      I18n = null;
    }
  }
  let currentLocale = "ja";
  /** 現在の表示言語を設定する（app.js から呼ぶ）。省略時は ja。 */
  function setLocale(locale) {
    currentLocale = locale === "en" ? "en" : "ja";
  }
  const FALLBACK_JA = {
    "battle.boostFloat": "強化！",
    "popup.actor.player": "あなた",
    "popup.actor.cpu": "CPU",
    "popup.face": "面{n}",
    "popup.unknown": "不明",
    "popup.effect.attack": "{n}ダメージ",
    "popup.effect.heal": "HP{n}回復",
    "popup.effect.boost": "次の攻撃を強化",
    "popup.effect.miss": "何も起こらない",
  };
  /** locale 省略時は setLocale で設定された現在 Locale（既定 ja）を使う。 */
  function tr(locale, key, params) {
    const I = I18n || root.I18n;
    const loc = locale || currentLocale || "ja";
    if (I && typeof I.t === "function") return I.t(loc, key, params);
    return String(FALLBACK_JA[key] || key).replace(/\{(\w+)\}/g, (w, n) =>
      params && n in params ? params[n] : w,
    );
  }
  const boostLabel = (locale) => tr(locale, "battle.boostFloat");

  const clampHp = (n) => Math.max(0, Math.min(MAX_HP, n));

  function requireHp(value, label) {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new TypeError(`${label} がありません`);
    }
    return clampHp(value);
  }

  /**
   * 前HP・技・最終 HP から、2 段階の HP 遷移の途中値を導出する。
   * プレイヤー側は回復先行、CPU 側は被弾先行。最終値は必ずサーバー値 F になる。
   * @param {{player:number, cpu:number}} before
   * @param {{player:{heal:number, damage:number}, cpu:{heal:number, damage:number}}} out 各側の技の効果
   * @param {{player:number, cpu:number}} finalHp サーバーの最終 HP
   * @returns {{player:number, cpu:number}} 1 段目の後の表示 HP
   */
  function deriveHpSteps(before, out, finalHp) {
    const playerMid = Math.min(MAX_HP, before.player + out.player.heal);
    const lo = finalHp.cpu > 0 ? 1 : 0;
    const cpuMid = Math.min(before.cpu, Math.max(before.cpu - out.player.damage, lo));
    return { player: playerMid, cpu: cpuMid };
  }

  /** 大ダメージほど強い演出にするための係数。 */
  function intensityOf(damage) {
    if (!(damage > 0)) return { flashScale: 0, shakePx: 0 };
    if (damage >= 20) return { flashScale: 1.6, shakePx: 12 };
    return { flashScale: 1.0, shakePx: 6 };
  }

  /** 計画の所要時間（ミリ秒）の見積もり。API 待ちは含めない。 */
  function estimateDuration(plan) {
    let total = 0;
    plan.phases.forEach((phase, i) => {
      const last = i === plan.phases.length - 1;
      total += phase.rollFace ? ROLL_MS : 0;
      total += phase.skillPopup ? SKILL_POPUP_MS : 0;
      total += EFFECT_MAX_MS;
      total += last && plan.result ? ENDING_DELAY_MS : GAP_MS;
    });
    return total;
  }

  const other = (side) => (side === "player" ? "cpu" : "player");

  /** 技の種類から Effect の種類を決める。 */
  function fxTypeOf(r) {
    if (r.type === "attack") return "attack";
    if (r.type === "heal") return "heal";
    if (r.type === "miss") return "miss";
    if (r.type === "boost") return "boost";
    return "none";
  }

  function planRoll(before, res, locale) {
    const p = res && res.player;
    const c = res && res.cpu;
    if (!p || !c) throw new TypeError("応答に player / cpu がありません");
    const finalHp = { player: requireHp(p.hp, "player.hp"), cpu: requireHp(c.hp, "cpu.hp") };
    const b = { player: requireHp(before.player, "前HP"), cpu: requireHp(before.cpu, "前HP") };
    const out = {
      player: { damage: p.damage || 0, heal: p.heal || 0 },
      cpu: { damage: c.damage || 0, heal: c.heal || 0 },
    };
    const mid = deriveHpSteps(b, out, finalHp);
    const log = Array.isArray(res.log) ? res.log : [];

    const resp = { player: p, cpu: c };
    const skippedCpuPhase = res.result === "win" && finalHp.cpu === 0;

    /** actor の手番の Phase を作る。HP ステップは設計の表に従う。 */
    function makePhase(actor, hp, logLine) {
      const r = resp[actor];
      const type = fxTypeOf(r);
      const target = type === "attack" ? other(actor) : actor;
      const fx = { type, target, magnitude: type === "attack" ? out[actor].damage : 0 };
      const steps = [];
      if (type === "attack") {
        steps.push({ side: target, from: hp.from[target], to: hp.to[target], float: `-${out[actor].damage}` });
      } else if (type === "heal") {
        steps.push({
          side: actor,
          from: hp.from[actor],
          to: hp.to[actor],
          float: `+${hp.to[actor] - hp.from[actor]}`,
        });
      }
      const phase = {
        actor,
        rollFace: typeof r.face === "number" ? r.face : null,
        fx,
        hp: steps,
        logLines: logLine === undefined ? [] : [logLine],
        skillPopup: skillPopupOf(actor, r, locale),
      };
      if (type === "boost") phase.label = boostLabel(locale);
      return phase;
    }

    const phases = [
      makePhase("player", { from: b, to: mid }, log[0]),
    ];
    if (!skippedCpuPhase) {
      phases.push(makePhase("cpu", { from: mid, to: finalHp }, log[1]));
    }

    return {
      phases,
      skippedCpuPhase,
      finalHp,
      result: res.result || null,
      nextTurn: res.turn,
    };
  }

  const SKILL_POPUP_MS = 2200;
  const POPUP_TIMEOUT_MS = 5000;
  const UNKNOWN_TEXT = "不明";
  const ACTOR_LABEL = { player: "あなた", cpu: "CPU" };

  /** 0 以上の整数に丸める。数値でなければ 0。 */
  function toCount(n) {
    if (typeof n !== "number" || !Number.isFinite(n)) return 0;
    return Math.max(0, Math.trunc(n));
  }

  /** 効果内容の文言。 */
  function effectText(r, locale) {
    const type = r && r.type;
    if (type === "attack") return tr(locale, "popup.effect.attack", { n: toCount(r.damage) });
    if (type === "heal") return tr(locale, "popup.effect.heal", { n: toCount(r.heal) });
    if (type === "boost") return tr(locale, "popup.effect.boost");
    return tr(locale, "popup.effect.miss");
  }

  /** ポップアップの表示モデル。欠損は「不明」で補う。 */
  function skillPopupOf(actor, r, locale) {
    const face = r && r.face;
    const name = r && r.name;
    return {
      actor,
      actorLabel: tr(locale, `popup.actor.${actor}`),
      face:
        Number.isInteger(face) && face >= 1
          ? tr(locale, "popup.face", { n: face })
          : tr(locale, "popup.unknown"),
      name: typeof name === "string" && name !== "" ? name : tr(locale, "popup.unknown"),
      effect: effectText(r, locale),
    };
  }

  /**
   * ポップアップの位置と寸法（Battle_Stages 座標。stagesRect の左上が原点）。
   * 矩形は { left, top, right, bottom }（すべてビューポート座標）。Actor によらず、
   * 中心を Desk_Center（deskRect の中央）に一致させる。
   * 前提: deskRect は stagesRect の内側にあり、hpAreaRect と重ならない（ここでは補正しない）。
   */
  // eslint-disable-next-line no-unused-vars
  function popupPlacementOf({ deskRect, hpAreaRect, stagesRect, popupWidth, popupHeight, margin }) {
    const deskW = deskRect.right - deskRect.left;
    const deskH = deskRect.bottom - deskRect.top;
    const width = Math.max(0, Math.min(popupWidth, deskW - 2 * margin, stagesRect.right - stagesRect.left));
    const height = Math.max(0, Math.min(popupHeight, deskH - 2 * margin, stagesRect.bottom - stagesRect.top));
    const centerX = (deskRect.left + deskRect.right) / 2;
    const centerY = (deskRect.top + deskRect.bottom) / 2;
    return {
      left: centerX - width / 2 - stagesRect.left,
      top: centerY - height / 2 - stagesRect.top,
      width,
      height,
    };
  }

  const POTION_HEAL = 30;

  /** /command 応答（use_item / swap_pencil / surrender）から計画を作る。 */
  function planCommand(before, res, kind, opts) {
    if (!res) throw new TypeError("応答がありません");
    const F = { player: requireHp(res.player_hp, "player_hp"), cpu: requireHp(res.cpu_hp, "cpu_hp") };
    const B = { player: requireHp(before.player, "前HP"), cpu: requireHp(before.cpu, "前HP") };
    const result = res.result || null;
    const log = Array.isArray(res.log) ? res.log : [];
    const base = { skippedCpuPhase: false, finalHp: F, result, nextTurn: res.turn };

    // 降参・交換は Effect も CPU 手番も持たない（要件 2.8）。
    if (kind === "surrender") return { ...base, phases: [], result: "lose" };
    if (kind === "swap_pencil") return { ...base, phases: [] };

    const item = opts && opts.item;
    const isPotion = item === "potion" || item === "heal_potion";

    // Player 手番
    const P1 = isPotion ? Math.min(MAX_HP, B.player + POTION_HEAL) : B.player;
    const playerPhase = {
      actor: "player",
      rollFace: null,
      fx: { type: isPotion ? "heal" : "none", target: "player", magnitude: 0 },
      hp: isPotion ? [{ side: "player", from: B.player, to: P1, float: `+${P1 - B.player}` }] : [],
      logLines: log[0] === undefined ? [] : [log[0]],
      skillPopup: null,
    };

    // CPU 手番は前HPと最終 HP から逆算する
    const dmgEff = Math.max(0, P1 - F.player);
    const healEff = Math.max(0, F.cpu - B.cpu);
    let cpuType;
    if (dmgEff > 0) cpuType = "attack";
    else if (healEff > 0) cpuType = "heal";
    else cpuType = res.cpu_face_type === "boost" ? "boost" : "miss";

    const cpuHp = [];
    if (cpuType === "attack") {
      cpuHp.push({ side: "player", from: P1, to: F.player, float: `-${dmgEff}` });
    } else if (cpuType === "heal") {
      cpuHp.push({ side: "cpu", from: B.cpu, to: F.cpu, float: `+${healEff}` });
    }
    const cpuPhase = {
      actor: "cpu",
      rollFace: null,
      fx: {
        type: cpuType,
        target: cpuType === "attack" ? "player" : "cpu",
        magnitude: cpuType === "attack" ? dmgEff : 0,
      },
      hp: cpuHp,
      logLines: log.length > 1 ? [log[log.length - 1]] : [],
      skillPopup: null,
    };
    if (cpuType === "boost") cpuPhase.label = boostLabel(opts && opts.locale);

    return { ...base, phases: [playerPhase, cpuPhase] };
  }

  /**
   * @param {{player:number, cpu:number}} before 直前に表示していた HP
   * @param {object} res API 応答
   * @param {"roll"|"use_item"|"swap_pencil"|"surrender"} kind
   * @param {{item?: string}} [opts]
   */
  function planTurn(before, res, kind, opts) {
    if (kind === "roll") return planRoll(before, res, opts && opts.locale);
    if (kind === "use_item" || kind === "swap_pencil" || kind === "surrender") {
      return planCommand(before, res, kind, opts);
    }
    throw new Error(`未対応のコマンド: ${kind}`);
  }

  const api = {
    planTurn,
    deriveHpSteps,
    intensityOf,
    estimateDuration,
    clampHp,
    effectText,
    skillPopupOf,
    popupPlacementOf,
    setLocale,
    SKILL_POPUP_MS,
    POPUP_TIMEOUT_MS,
    UNKNOWN_TEXT,
    ACTOR_LABEL,
    ROLL_MS,
    EFFECT_MAX_MS,
    GAP_MS,
    ENDING_DELAY_MS,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.BattlePlan = api;
})(typeof window !== "undefined" ? window : globalThis);
