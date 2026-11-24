"""AIの出力を検証し、上限に収める（基本設計書 6 / 7.1）。

AIの出力は信用せず、サーバー側で必ず検証する。
- 面は1〜6を必ず含む。欠けていれば ValueError にして再生成へ回す。
- 技の種類が範囲外なら miss に補正する。
- 攻撃力・回復量・次の攻撃の強化量は上限でクリップする。
"""

from app.i18n import t
from app.schemas import Character, Face, Pencil

MAX_HP = 100
POWER_CAP = {"attack": 30, "heal": 20, "boost": 15, "miss": 0}
BOOST_STACK_CAP = 30
VALID_TYPES = set(POWER_CAP)

# ひらがな・カタカナ・CJK統合漢字・半角カタカナ
_JAPANESE_RANGES = (
    (0x3040, 0x309F),
    (0x30A0, 0x30FF),
    (0x4E00, 0x9FFF),
    (0xFF66, 0xFF9F),
)


def contains_japanese_script(text: str) -> bool:
    """日本語の文字（かな・漢字・半角カナ）を1文字でも含むか。"""
    return any(lo <= ord(ch) <= hi for ch in text for lo, hi in _JAPANESE_RANGES)


def display_text_fields(pencil: Pencil) -> dict[str, str]:
    """表示用の文字列15個（鉛筆名、キャラクター名・説明、各面の技名・効果説明）を返す。"""
    fields: dict[str, str] = {
        "name": pencil.name,
        "character.name": pencil.character.name,
        "character.description": pencil.character.description,
    }
    for face in pencil.faces:
        fields[f"faces[{face.face}].name"] = face.name
        fields[f"faces[{face.face}].text"] = face.text
    return fields


def validate_english_output(pencil: Pencil) -> None:
    """表示用文字列に日本語の文字が含まれていれば ValueError。

    メッセージには検出フィールド名のみを含め、応答本文は含めない。
    """
    for field, value in display_text_fields(pencil).items():
        if contains_japanese_script(value):
            raise ValueError(f"英語出力に日本語の文字が含まれています: {field}")


def normalize_pencil(raw: dict, locale: str = "ja") -> Pencil:
    """AIが返したdictを検証・補正して Pencil を返す。不正なら ValueError。"""
    faces_raw = raw.get("faces")
    if not isinstance(faces_raw, list):
        raise ValueError("faces が配列ではありません")

    faces: dict[int, Face] = {}
    for item in faces_raw:
        if not isinstance(item, dict):
            continue
        try:
            number = int(item.get("face"))
        except (TypeError, ValueError):
            continue
        if not 1 <= number <= 6:
            continue

        face_type = item.get("type") if item.get("type") in VALID_TYPES else "miss"
        power = _to_int(item.get("power"), default=0)
        power = max(0, min(power, POWER_CAP[face_type]))
        if face_type == "miss":
            power = 0

        faces[number] = Face(
            face=number,
            name=str(item.get("name") or t(locale, "pencil.default.face_name", number=number))[:20],
            type=face_type,
            power=power,
            text=str(item.get("text") or "")[:60],
        )

    if set(faces) != {1, 2, 3, 4, 5, 6}:
        raise ValueError("面は1〜6をすべて含む必要があります")

    character_raw = raw.get("character") if isinstance(raw.get("character"), dict) else {}
    character = Character(
        name=str(character_raw.get("name") or raw.get("name") or t(locale, "pencil.default.character_name"))[:20],
        description=str(character_raw.get("description") or "")[:120],
    )

    return Pencil(
        name=str(raw.get("name") or t(locale, "pencil.default.pencil_name", character=character.name))[:30],
        character=character,
        hp=MAX_HP,
        faces=[faces[n] for n in range(1, 7)],
    )


def _to_int(value: object, default: int) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
