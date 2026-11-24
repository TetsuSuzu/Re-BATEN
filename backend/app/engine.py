"""バトルエンジン（基本設計書 6）。純粋なロジックで、外部サービスには依存しない。"""

import random
import uuid
from dataclasses import dataclass

from app.i18n import DEFAULT_LOCALE, t
from app.pencil import BOOST_STACK_CAP, MAX_HP
from app.schemas import MAX_TURNS, BattleState, Face, Pencil


@dataclass
class Outcome:
    face: Face
    damage: int = 0
    heal: int = 0
    boost_after: int = 0


def apply_face(face: Face, boost: int) -> Outcome:
    """1面の効果を計算する。boost は、この面を出した側が持っている次の攻撃の強化量。"""
    if face.type == "attack":
        return Outcome(face=face, damage=face.power + boost, boost_after=0)
    if face.type == "heal":
        return Outcome(face=face, heal=face.power, boost_after=boost)
    if face.type == "boost":
        return Outcome(face=face, boost_after=min(boost + face.power, BOOST_STACK_CAP))
    return Outcome(face=face, boost_after=boost)


def new_battle(player: Pencil, cpu: Pencil) -> BattleState:
    return BattleState(
        id=uuid.uuid4().hex,
        player=player,
        cpu=cpu,
        player_hp=MAX_HP,
        cpu_hp=MAX_HP,
    )


def resolve_turn(
    battle: BattleState, rng: random.Random, locale: str = DEFAULT_LOCALE
) -> tuple[Outcome, Outcome]:
    """両者が1回ずつ転がし、同時に結果を適用する。battle を書き換えて両方の結果を返す。"""
    if battle.result is not None:
        raise ValueError(t(locale, "error.battle_finished"))

    player_face = rng.choice(battle.player.faces)
    cpu_face = rng.choice(battle.cpu.faces)
    player_out = apply_face(player_face, battle.player_boost)
    cpu_out = apply_face(cpu_face, battle.cpu_boost)

    # 同時適用：回復してから相手の攻撃を受ける。HPは0未満にしない。
    battle.player_hp = max(0, min(MAX_HP, battle.player_hp + player_out.heal - cpu_out.damage))
    battle.cpu_hp = max(0, min(MAX_HP, battle.cpu_hp + cpu_out.heal - player_out.damage))
    battle.player_boost = player_out.boost_after
    battle.cpu_boost = cpu_out.boost_after

    battle.log.append(_describe(t(locale, "log.side.player"), player_out, locale))
    battle.log.append(_describe(t(locale, "log.side.cpu"), cpu_out, locale))
    battle.result = _judge(battle.player_hp, battle.cpu_hp, battle.turn)
    battle.turn += 1
    return player_out, cpu_out


def _judge(player_hp: int, cpu_hp: int, turn: int) -> str | None:
    if player_hp <= 0 and cpu_hp <= 0:
        return "draw"
    if player_hp <= 0:
        return "lose"
    if cpu_hp <= 0:
        return "win"
    # 最大ターン数に達したら HP が多い方の勝ち（同じなら引き分け）
    if turn >= MAX_TURNS:
        if player_hp > cpu_hp:
            return "win"
        if cpu_hp > player_hp:
            return "lose"
        return "draw"
    return None


def _describe(side: str, out: Outcome, locale: str = DEFAULT_LOCALE) -> str:
    detail = t(
        locale,
        f"log.action.detail.{out.face.type}",
        damage=out.damage,
        heal=out.heal,
    )
    return t(locale, "log.action", side=side, face=out.face.face, name=out.face.name, detail=detail)
