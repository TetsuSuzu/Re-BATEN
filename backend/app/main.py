"""REST API（基本設計書 8）。Lambda では Mangum 経由で動かす。"""

import asyncio
import random
import uuid

from fastapi import FastAPI, HTTPException
from mangum import Mangum
from pydantic import BaseModel, Field

from app import ai
from app.engine import new_battle, resolve_turn
from app.presets import CPU_PENCILS
from app.schemas import BattleState, Pencil
from app.store import create_store

app = FastAPI(title="バトエン復活API", version="0.1.0")
store = create_store()
rng = random.Random()


class ThemeIn(BaseModel):
    theme: str = Field(min_length=1, max_length=40)


class RevisionIn(BaseModel):
    instruction: str = Field(min_length=1, max_length=200)


class BattleIn(BaseModel):
    pencil_id: str


def _load_pencil(pencil_id: str) -> Pencil:
    item = store.get(f"pencil#{pencil_id}")
    if item is None:
        raise HTTPException(status_code=404, detail="バトエンが見つかりません")
    return Pencil.model_validate(item["pencil"])


def _save_pencil(pencil_id: str, pencil: Pencil) -> None:
    store.put(f"pencil#{pencil_id}", {"pencil": pencil.model_dump()})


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
    _save_pencil(pencil_id, pencil)
    return {"id": pencil_id, "pencil": pencil.model_dump()}


@app.post("/api/battle-pencils/{pencil_id}/revise")
def revise_pencil(pencil_id: str, body: RevisionIn) -> dict:
    pencil = ai.revise_pencil(_load_pencil(pencil_id), body.instruction)
    _save_pencil(pencil_id, pencil)
    return {"id": pencil_id, "pencil": pencil.model_dump()}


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
    return {
        "player": {
            "face": player_out.face.face,
            "name": player_out.face.name,
            "type": player_out.face.type,
            "damage": player_out.damage,
            "heal": player_out.heal,
            "hp": battle.player_hp,
        },
        "cpu": {
            "face": cpu_out.face.face,
            "name": cpu_out.face.name,
            "type": cpu_out.face.type,
            "damage": cpu_out.damage,
            "heal": cpu_out.heal,
            "hp": battle.cpu_hp,
        },
        "turn": battle.turn,
        "result": battle.result,
        "log": battle.log[-2:],
    }


@app.get("/api/battles/{battle_id}")
def get_battle(battle_id: str) -> dict:
    return _load_battle(battle_id).model_dump()


# Python 3.14 では現在のイベントループが無いと Mangum（0.19）が失敗するため、先に用意する。
asyncio.set_event_loop(asyncio.new_event_loop())
handler = Mangum(app, lifespan="off")
