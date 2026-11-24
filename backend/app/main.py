"""REST API（基本設計書 8）。Lambda では Mangum 経由で動かす。"""

import asyncio
import base64
import random
import uuid
from typing import Literal

from fastapi import FastAPI, HTTPException
from mangum import Mangum
from pydantic import BaseModel, Field

from app import ai, image
from app.engine import new_battle, resolve_turn
from app.pencil import MAX_HP
from app.presets import CPU_PENCILS
from app.schemas import MAX_REVISE_COUNT, BattleState, Pencil
from app.store import create_store

app = FastAPI(title="バトエン復活API", version="0.2.0")
store = create_store()
rng = random.Random()


class ThemeIn(BaseModel):
    theme: str = Field(min_length=1, max_length=40)


class RevisionIn(BaseModel):
    instruction: str = Field(min_length=1, max_length=200)


class BattleIn(BaseModel):
    pencil_id: str


class CommandIn(BaseModel):
    command: Literal["surrender", "use_item", "swap_pencil"]
    item_name: str | None = None  # use_item のとき
    pencil_id: str | None = None  # swap_pencil のとき


def _load_pencil(pencil_id: str) -> Pencil:
    item = store.get(f"pencil#{pencil_id}")
    if item is None:
        raise HTTPException(status_code=404, detail="バトエンが見つかりません")
    return Pencil.model_validate(item["pencil"])


def _save_pencil(
    pencil_id: str,
    pencil: Pencil,
    revise_count: int = 0,
    theme: str | None = None,
    theme_en: str | None = None,
) -> None:
    item: dict = {
        "pencil": pencil.model_dump(),
        "revise_count": revise_count,
    }
    if theme is not None:
        item["theme"] = theme
    if theme_en is not None:
        item["theme_en"] = theme_en
    store.put(f"pencil#{pencil_id}", item)


def _load_pencil_meta(pencil_id: str) -> tuple[Pencil, int]:
    """鉛筆と改造回数を返す。"""
    item = store.get(f"pencil#{pencil_id}")
    if item is None:
        raise HTTPException(status_code=404, detail="バトエンが見つかりません")
    return Pencil.model_validate(item["pencil"]), item.get("revise_count", 0)


def _load_item(pencil_id: str) -> tuple[Pencil, int, str | None, str | None]:
    """鉛筆、改造回数、テーマ、テーマの英訳を返す（旧データではテーマは None）。"""
    item = store.get(f"pencil#{pencil_id}")
    if item is None:
        raise HTTPException(status_code=404, detail="バトエンが見つかりません")
    return (
        Pencil.model_validate(item["pencil"]),
        item.get("revise_count", 0),
        item.get("theme"),
        item.get("theme_en"),
    )


def _load_battle(battle_id: str) -> BattleState:
    item = store.get(f"battle#{battle_id}")
    if item is None:
        raise HTTPException(status_code=404, detail="対戦が見つかりません")
    return BattleState.model_validate(item)


def _save_battle(battle: BattleState) -> None:
    store.put(f"battle#{battle.id}", battle.model_dump())


@app.post("/api/battle-pencils")
def create_pencil(body: ThemeIn) -> dict:
    pencil = ai.generate_pencil(body.theme)
    pencil_id = uuid.uuid4().hex
    _save_pencil(pencil_id, pencil, revise_count=0, theme=body.theme)
    return {
        "id": pencil_id,
        "pencil": pencil.model_dump(),
        "revise_count": 0,
        "max_revise_count": MAX_REVISE_COUNT,
    }


@app.post("/api/battle-pencils/{pencil_id}/revise")
def revise_pencil(pencil_id: str, body: RevisionIn) -> dict:
    pencil, revise_count, theme, theme_en = _load_item(pencil_id)
    if revise_count >= MAX_REVISE_COUNT:
        raise HTTPException(
            status_code=409,
            detail=f"改造は最大{MAX_REVISE_COUNT}回までです。鉛筆が短くなりすぎました！",
        )
    pencil = ai.revise_pencil(pencil, body.instruction, theme=theme)
    revise_count += 1
    _save_pencil(
        pencil_id, pencil, revise_count=revise_count, theme=theme, theme_en=theme_en
    )
    return {
        "id": pencil_id,
        "pencil": pencil.model_dump(),
        "revise_count": revise_count,
        "max_revise_count": MAX_REVISE_COUNT,
    }


@app.post("/api/battle-pencils/{pencil_id}/image")
def create_pencil_image(pencil_id: str) -> dict:
    """バトエンのキャラクター画像を生成して返す（DynamoDB の容量制限のため保存はしない）。"""
    pencil, revise_count, theme, theme_en = _load_item(pencil_id)
    if theme and not theme_en:
        theme_en = ai.translate_theme(theme)
        if theme_en:
            _save_pencil(
                pencil_id, pencil, revise_count=revise_count, theme=theme, theme_en=theme_en
            )
    try:
        png = image.generate_image(pencil, theme=(theme_en or theme) if theme else None)
    except image.ImageGenerationError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {
        "id": pencil_id,
        "image": "data:image/jpeg;base64," + base64.b64encode(png).decode("ascii"),
    }


@app.post("/api/battles")
def start_battle(body: BattleIn) -> dict:
    player = _load_pencil(body.pencil_id)
    battle = new_battle(player, rng.choice(CPU_PENCILS))
    _save_battle(battle)
    return battle.model_dump()


@app.post("/api/battles/{battle_id}/roll")
def roll(battle_id: str) -> dict:
    battle = _load_battle(battle_id)
    if battle.result is not None:
        raise HTTPException(status_code=409, detail="対戦は既に終了しています")

    player_out, cpu_out = resolve_turn(battle, rng)
    _save_battle(battle)

    # ターン上限で終了した場合のメッセージ
    turn_limit_reached = battle.result is not None and battle.turn > 1 and (battle.turn - 1) >= 20

    return {
        "player": {
            "face": player_out.face.face,
            "name": player_out.face.name,
            "type": player_out.face.type,
            "damage": player_out.damage,
            "heal": player_out.heal,
            "boost": player_out.boost_after,
            "hp": battle.player_hp,
        },
        "cpu": {
            "face": cpu_out.face.face,
            "name": cpu_out.face.name,
            "type": cpu_out.face.type,
            "damage": cpu_out.damage,
            "heal": cpu_out.heal,
            "boost": cpu_out.boost_after,
            "hp": battle.cpu_hp,
        },
        "turn": battle.turn,
        "result": battle.result,
        "log": battle.log[-2:],
        "turn_limit_reached": turn_limit_reached,
        "player_boost": battle.player_boost,
        "cpu_boost": battle.cpu_boost,
    }


@app.post("/api/battles/{battle_id}/command")
def execute_command(battle_id: str, body: CommandIn) -> dict:
    """降参・アイテム使用・鉛筆交換コマンドを処理する。"""
    battle = _load_battle(battle_id)
    if battle.result is not None:
        raise HTTPException(status_code=409, detail="対戦は既に終了しています")

    message = ""

    if body.command == "surrender":
        # 降参：プレイヤーの敗北
        battle.result = "lose"
        battle.log.append("あなたは降参しました。")
        message = "降参しました。"

    elif body.command == "use_item":
        item = body.item_name
        if item not in battle.player_items or battle.player_items[item] <= 0:
            raise HTTPException(status_code=400, detail="そのアイテムは持っていません")

        battle.player_items[item] -= 1

        if item == "heal_potion":
            # 回復薬：HP を 30 回復する
            before_hp = battle.player_hp
            battle.player_hp = min(MAX_HP, battle.player_hp + 30)
            healed = battle.player_hp - before_hp
            battle.log.append(f"あなたは回復薬を使った！ HP {healed}回復")
            message = f"回復薬を使いました。HP が {healed} 回復しました！"

        elif item == "power_stone":
            # パワーストーン：次の攻撃を 20 強化する
            battle.player_boost = min(battle.player_boost + 20, 30)
            battle.log.append("あなたはパワーストーンを使った！ 次の攻撃が大幅強化")
            message = f"パワーストーンを使いました。次の攻撃が +20 強化されます！"

        # アイテム使用ターン：CPUも行動する
        from app.engine import apply_face
        cpu_face = rng.choice(battle.cpu.faces)
        cpu_out = apply_face(cpu_face, battle.cpu_boost)
        battle.player_hp = max(0, min(MAX_HP, battle.player_hp - cpu_out.damage))
        battle.cpu_hp = max(0, min(MAX_HP, battle.cpu_hp + cpu_out.heal))
        battle.cpu_boost = cpu_out.boost_after
        battle.log.append(_cpu_describe(cpu_out))

        from app.engine import _judge
        battle.result = _judge(battle.player_hp, battle.cpu_hp, battle.turn)
        battle.turn += 1

    elif body.command == "swap_pencil":
        # 鉛筆交換：CPU_PENCILS から別の鉛筆に交換する（同一は除く）
        from app.presets import CPU_PENCILS as PRESETS
        alternatives = [p for p in PRESETS if p.name != battle.player.name]
        if not alternatives:
            raise HTTPException(status_code=400, detail="交換できる鉛筆がありません")
        # 1回だけ（消耗品扱い）：アイテム扱いでカウント
        swap_key = "pencil_swap"
        if battle.player_items.get(swap_key, 0) <= 0:
            raise HTTPException(status_code=400, detail="鉛筆交換はすでに使いました")
        new_pencil = rng.choice(alternatives)
        battle.player = new_pencil
        battle.player_items[swap_key] = battle.player_items.get(swap_key, 1) - 1
        battle.log.append(f"あなたは鉛筆を「{new_pencil.name}」に交換した！")
        message = f"鉛筆を「{new_pencil.name}」（{new_pencil.character.name}）に交換しました！"

    _save_battle(battle)

    return {
        "message": message,
        "player_hp": battle.player_hp,
        "cpu_hp": battle.cpu_hp,
        "turn": battle.turn,
        "result": battle.result,
        "log": battle.log[-2:],
        "player_items": battle.player_items,
        "player": battle.player.model_dump(),
        "player_boost": battle.player_boost,
        "cpu_boost": battle.cpu_boost,
    }


@app.get("/api/battles/{battle_id}")
def get_battle(battle_id: str) -> dict:
    return _load_battle(battle_id).model_dump()


def _cpu_describe(out) -> str:
    detail = {
        "attack": f"{out.damage}ダメージ",
        "heal": f"HP{out.heal}回復",
        "boost": "次の攻撃を強化",
        "miss": "何も起こらない",
    }[out.face.type]
    return f"CPUの{out.face.face}面「{out.face.name}」：{detail}"


# Python 3.14 では現在のイベントループが無いと Mangum（0.19）が失敗するため、先に用意する。
asyncio.set_event_loop(asyncio.new_event_loop())
handler = Mangum(app, lifespan="off")
