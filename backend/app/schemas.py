"""バトエンのデータ構造（基本設計書 7.1 / 9）。"""

from typing import Literal

from pydantic import BaseModel, Field

FaceType = Literal["attack", "heal", "miss", "boost"]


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
