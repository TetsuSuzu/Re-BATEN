// テスト用ヘルパー。サーバー式（backend/app/engine.py の resolve_turn）を写したオラクルとジェネレータ。
// アプリ本体からは参照しない。
const fc = require("fast-check");

const MAX_HP = 100;
const clamp = (n) => Math.max(0, Math.min(MAX_HP, n));

/** engine.apply_face と同じ。boost はこの面を出した側の次の攻撃の強化量。 */
function applyFace(face, boost = 0) {
  if (face.type === "attack") return { damage: face.power + boost, heal: 0 };
  if (face.type === "heal") return { damage: 0, heal: face.power };
  return { damage: 0, heal: 0 };
}

/** engine.resolve_turn の HP 計算：回復してから相手の攻撃を受け、0〜100 に丸める（同時適用）。 */
function resolveHp(before, playerOut, cpuOut) {
  return {
    player: clamp(before.player + playerOut.heal - cpuOut.damage),
    cpu: clamp(before.cpu + cpuOut.heal - playerOut.damage),
  };
}

/** roll 応答を、サーバーと同じ式で組み立てる。 */
function buildRollResponse(before, playerFace, cpuFace, boosts = { player: 0, cpu: 0 }) {
  const p = applyFace(playerFace, boosts.player);
  const c = applyFace(cpuFace, boosts.cpu);
  const after = resolveHp(before, p, c);
  const side = (face, out, hp) => ({
    face: face.face,
    name: face.name,
    type: face.type,
    damage: out.damage,
    heal: out.heal,
    boost: face.type === "boost" ? face.power : 0,
    hp,
  });
  let result = null;
  if (after.player <= 0 && after.cpu <= 0) result = "draw";
  else if (after.player <= 0) result = "lose";
  else if (after.cpu <= 0) result = "win";
  return {
    player: side(playerFace, p, after.player),
    cpu: side(cpuFace, c, after.cpu),
    turn: 2,
    result,
    log: ["あなたの行動", "CPUの行動"],
    player_boost: 0,
    cpu_boost: 0,
  };
}

/** /command（回復薬など）応答。回復薬は +30（100 で頭打ち）、その後 CPU の行動を適用する。 */
function buildItemResponse(before, item, cpuFace, cpuBoost = 0) {
  let playerHp = before.player;
  if (item === "potion") playerHp = clamp(playerHp + 30);
  const c = applyFace(cpuFace, cpuBoost);
  const player_hp = clamp(playerHp - c.damage);
  const cpu_hp = clamp(before.cpu + c.heal);
  return {
    message: "",
    player_hp,
    cpu_hp,
    turn: 2,
    result: player_hp <= 0 ? "lose" : null,
    cpu_face_type: cpuFace.type,
    log: ["あなたはアイテムを使った", cpuFace.type === "boost" ? "CPUの次の攻撃を強化" : "CPUの行動"],
    player_items: {},
    player_boost: 0,
    cpu_boost: 0,
  };
}

// ---- ジェネレータ ----
const arbHp = fc.integer({ min: 1, max: 100 });
const arbHpAny = fc.integer({ min: 0, max: 100 });
const arbBefore = fc.record({ player: arbHp, cpu: arbHp });
const arbPower = fc.integer({ min: 0, max: 40 });
const arbFace = fc.record({
  face: fc.integer({ min: 1, max: 6 }),
  name: fc.string({ minLength: 1, maxLength: 8 }),
  type: fc.constantFrom("attack", "heal", "boost", "miss"),
  power: arbPower,
});
const arbBoost = fc.integer({ min: 0, max: 20 });
const arbBoosts = fc.record({ player: arbBoost, cpu: arbBoost });

/** { before, playerFace, cpuFace, boosts, res } を生成する。res は buildRollResponse の結果。 */
const arbRollCase = fc
  .tuple(arbBefore, arbFace, arbFace, arbBoosts)
  .map(([before, playerFace, cpuFace, boosts]) => ({
    before,
    playerFace,
    cpuFace,
    boosts,
    res: buildRollResponse(before, playerFace, cpuFace, boosts),
  }));

module.exports = {
  MAX_HP,
  clamp,
  applyFace,
  resolveHp,
  buildRollResponse,
  buildItemResponse,
  arbHp,
  arbHpAny,
  arbBefore,
  arbPower,
  arbFace,
  arbBoosts,
  arbRollCase,
};
