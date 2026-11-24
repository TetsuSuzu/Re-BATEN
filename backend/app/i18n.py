"""バックエンド用メッセージカタログ。対戦ログ・コマンド応答の message・HTTPException の detail を Locale 別に返す。"""

from typing import Literal

Locale = Literal["ja", "en"]

DEFAULT_LOCALE: Locale = "ja"

CATALOG: dict[str, dict[str, str]] = {
    "ja": {
        # 対戦ログ
        "log.side.player": "あなた",
        "log.side.cpu": "CPU",
        "log.action": "{side}の{face}面「{name}」：{detail}",
        "log.action.detail.attack": "{damage}ダメージ",
        "log.action.detail.heal": "HP{heal}回復",
        "log.action.detail.boost": "次の攻撃を強化",
        "log.action.detail.miss": "何も起こらない",
        "log.surrender": "あなたは降参しました。",
        "log.heal_potion": "あなたは回復薬を使った！ HP {healed}回復",
        "log.power_stone": "あなたはパワーストーンを使った！ 次の攻撃が大幅強化",
        "log.swap_pencil": "あなたは鉛筆を「{name}」に交換した！",
        # コマンド応答の message
        "message.surrender": "降参しました。",
        "message.heal_potion": "回復薬を使いました。HP が {healed} 回復しました！",
        "message.power_stone": "パワーストーンを使いました。次の攻撃が +20 強化されます！",
        "message.swap_pencil": "鉛筆を「{name}」（{character}）に交換しました！",
        # HTTPException の detail
        "error.pencil_not_found": "バトエンが見つかりません",
        "error.battle_not_found": "対戦が見つかりません",
        "error.battle_finished": "対戦は既に終了しています",
        "error.revise_limit": "改造は最大{max}回までです。鉛筆が短くなりすぎました！",
        "error.item_not_owned": "そのアイテムは持っていません",
        "error.no_swap_candidate": "交換できる鉛筆がありません",
        "error.swap_used": "鉛筆交換はすでに使いました",
        # normalize_pencil の代替値
        "pencil.default.face_name": "技{number}",
        "pencil.default.character_name": "名無し",
        "pencil.default.pencil_name": "{character}ペンシル",
    },
    "en": {
        # Battle log
        "log.side.player": "You",
        "log.side.cpu": "CPU",
        "log.action": "{side}: face {face} \"{name}\": {detail}",
        "log.action.detail.attack": "{damage} damage",
        "log.action.detail.heal": "Healed {heal} HP",
        "log.action.detail.boost": "Boosts the next attack",
        "log.action.detail.miss": "Nothing happens",
        "log.surrender": "You surrendered.",
        "log.heal_potion": "You used a healing potion! Healed {healed} HP",
        "log.power_stone": "You used a power stone! Next attack greatly boosted",
        "log.swap_pencil": "You swapped your pencil for \"{name}\"!",
        # Command response message
        "message.surrender": "You surrendered.",
        "message.heal_potion": "You used a healing potion. Healed {healed} HP!",
        "message.power_stone": "You used a power stone. Your next attack gets +20!",
        "message.swap_pencil": "You swapped your pencil for \"{name}\" ({character})!",
        # HTTPException detail
        "error.pencil_not_found": "Battle pencil not found",
        "error.battle_not_found": "Battle not found",
        "error.battle_finished": "The battle has already ended",
        "error.revise_limit": "You can revise at most {max} times. The pencil is too short!",
        "error.item_not_owned": "You don't have that item",
        "error.no_swap_candidate": "There is no pencil to swap to",
        "error.swap_used": "You have already used the pencil swap",
        # Fallback values for normalize_pencil
        "pencil.default.face_name": "Move {number}",
        "pencil.default.character_name": "Nameless",
        "pencil.default.pencil_name": "{character}'s Pencil",
    },
}


def normalize_locale(value: str | None) -> Locale:
    """ja/en 以外、または None は ja として扱う。"""
    if value == "en":
        return "en"
    return "ja"


def t(locale: str | None, key: str, **params) -> str:
    """キーに対応するテンプレートへ params を差し込んで返す。

    locale に該当キーが無ければ ja にフォールバックし、ja にも無ければキー名を返す。
    """
    loc = normalize_locale(locale)
    template = CATALOG[loc].get(key)
    if template is None:
        template = CATALOG["ja"].get(key)
    if template is None:
        return key
    return template.format(**params)
