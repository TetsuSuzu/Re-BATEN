import random

import pytest

from app.engine import apply_face, new_battle, resolve_turn
from app.pencil import normalize_pencil
from app.presets import CPU_PENCILS, DEFAULT_PENCIL
from app.schemas import Face


def _face(kind: str, power: int) -> Face:
    return Face(face=1, name="x", type=kind, power=power)


def test_attack_adds_pending_boost_and_clears_it():
    out = apply_face(_face("attack", 15), boost=10)
    assert out.damage == 25
    assert out.boost_after == 0


def test_boost_stacks_with_cap():
    assert apply_face(_face("boost", 10), boost=0).boost_after == 10
    assert apply_face(_face("boost", 15), boost=25).boost_after == 30


def test_heal_keeps_boost_and_miss_does_nothing():
    heal = apply_face(_face("heal", 10), boost=5)
    assert (heal.heal, heal.boost_after) == (10, 5)
    miss = apply_face(_face("miss", 0), boost=5)
    assert (miss.damage, miss.heal, miss.boost_after) == (0, 0, 5)


def test_normalize_clamps_power_and_replaces_unknown_type():
    raw = {
        "name": "テスト",
        "character": {"name": "テスト"},
        "faces": [
            {"face": 1, "name": "強攻", "type": "attack", "power": 999},
            {"face": 2, "name": "回復", "type": "heal", "power": 99},
            {"face": 3, "name": "謎", "type": "explode", "power": 50},
            {"face": 4, "name": "ミス", "type": "miss", "power": 7},
            {"face": 5, "name": "強化", "type": "boost", "power": 40},
            {"face": 6, "name": "普通", "type": "attack", "power": 5},
        ],
    }
    pencil = normalize_pencil(raw)
    powers = [(f.type, f.power) for f in pencil.faces]
    assert powers == [
        ("attack", 30),
        ("heal", 20),
        ("miss", 0),
        ("miss", 0),
        ("boost", 15),
        ("attack", 5),
    ]
    assert pencil.hp == 100


def test_normalize_rejects_missing_face():
    raw = {"character": {"name": "x"}, "faces": [{"face": 1, "type": "attack", "power": 1}]}
    with pytest.raises(ValueError):
        normalize_pencil(raw)


def test_turn_applies_both_sides_at_once_and_judges_draw():
    battle = new_battle(DEFAULT_PENCIL, CPU_PENCILS[0])
    battle.player_hp = 10
    battle.cpu_hp = 10
    # 両者とも攻撃で倒れる場合は引き分け
    for face in battle.player.faces + battle.cpu.faces:
        face.type, face.power = "attack", 30
    resolve_turn(battle, random.Random(0))
    assert battle.result == "draw"
    assert battle.player_hp == 0 and battle.cpu_hp == 0


def test_resolve_turn_rejects_finished_battle():
    battle = new_battle(DEFAULT_PENCIL, CPU_PENCILS[0])
    battle.result = "win"
    with pytest.raises(ValueError):
        resolve_turn(battle, random.Random(0))


def test_battle_eventually_ends():
    rng = random.Random(42)
    battle = new_battle(DEFAULT_PENCIL, CPU_PENCILS[1])
    for _ in range(200):
        if battle.result is not None:
            break
        resolve_turn(battle, rng)
    assert battle.result in {"win", "lose", "draw"}
    assert min(battle.player_hp, battle.cpu_hp) == 0 or battle.result is None
