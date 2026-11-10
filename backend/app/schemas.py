"""バトエンのデータ構造（基本設計書 7.1 / 9）。"""

from typing import Literal

from pydantic import BaseModel, Field

FaceType = Literal["attack", "heal", "miss", "boost"]

# ゲームバランス定数
MAX_REVISE_COUNT = 3   # 改造できる最大回数（削るほど短くなるイメージ）
MAX_TURNS = 20         # 最大ターン数（双方回復を繰り返した際の上限）


class Face(BaseModel):
    face: int = Field(ge=1, le=6)
    name: str = Field(min_length=1, max_length=20)
    type: FaceType
    power: int = Field(default=0, ge=0)
    text: str = Field(default="", max_length=60)


class Character(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    description: str = Field(default="", max_length=120)


class Pencil(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    character: Character
    hp: int = 100
    faces: list[Face]


class BattleState(BaseModel):
    id: str
    player: Pencil
    cpu: Pencil
    player_hp: int
    cpu_hp: int
    player_boost: int = 0
    cpu_boost: int = 0
    turn: int = 1
    log: list[str] = []
    result: Literal["win", "lose", "draw"] | None = None
    # アイテムストック（バトル中に使えるアイテム）
    # pencil_swap は鉛筆交換（1回限り）の残数
    player_items: dict[str, int] = Field(
        default_factory=lambda: {"heal_potion": 2, "power_stone": 1, "pencil_swap": 1}
    )
