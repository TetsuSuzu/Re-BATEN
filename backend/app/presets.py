"""組み込みのバトエン。AIが使えないときの代替と、CPUの鉛筆に使う（基本設計書 7.3 / 10）。"""

from app.i18n import Locale, normalize_locale
from app.schemas import Character, Face, Pencil


def _faces(*rows: tuple[str, str, int, str]) -> list[Face]:
    return [
        Face(face=i + 1, name=name, type=kind, power=power, text=text)
        for i, (name, kind, power, text) in enumerate(rows)
    ]


_DEFAULT_JA = Pencil(
    name="校長先生ペンシル",
    character=Character(name="校長先生", description="長い話が得意な威厳ある校長"),
    hp=100,
    faces=_faces(
        ("朝礼ロング", "attack", 15, "長い話で精神を削る"),
        ("訓示", "boost", 10, "次の攻撃が強化される"),
        ("うっかり居眠り", "miss", 0, "何も起こらない"),
        ("ホイッスル", "attack", 20, "笛で相手をひるませる"),
        ("お茶の時間", "heal", 10, "一服して回復する"),
        ("説教", "attack", 25, "長い説教で大ダメージ"),
    ),
)

_PENCILS_JA: list[Pencil] = [
    _DEFAULT_JA,
    Pencil(
        name="炎の猫ペンシル",
        character=Character(name="炎の猫", description="しっぽに火をともす気まぐれな猫"),
        hp=100,
        faces=_faces(
            ("ひっかき", "attack", 12, "鋭い爪で引き裂く"),
            ("毛づくろい", "heal", 12, "毛づくろいで回復する"),
            ("昼寝", "miss", 0, "何も起こらない"),
            ("火の尻尾", "attack", 22, "しっぽの炎で焼く"),
            ("威嚇", "boost", 12, "毛を逆立てて次の攻撃を強める"),
            ("大ジャンプ", "attack", 18, "高く跳んで踏みつける"),
        ),
    ),
    Pencil(
        name="宇宙飛行士ペンシル",
        character=Character(name="宇宙飛行士", description="無重力での戦いが得意な探検家"),
        hp=100,
        faces=_faces(
            ("無重力パンチ", "attack", 14, "浮かせてから殴る"),
            ("酸素補給", "heal", 15, "酸素を吸って回復する"),
            ("通信エラー", "miss", 0, "何も起こらない"),
            ("ロケット噴射", "attack", 24, "噴射で体当たりする"),
            ("計画修正", "boost", 15, "作戦を練り直して次の攻撃を強める"),
            ("隕石落下", "attack", 20, "隕石を呼び寄せる"),
        ),
    ),
]


# 英語版。faces[i] の type / power は日本語版と完全に一致させる（要件7.4）。
# 文字数は schemas.py の上限（face.name 20 / text 60、character.name 20 / description 120、pencil.name 30）内。
_DEFAULT_EN = Pencil(
    name="Principal Pencil",
    character=Character(name="Principal", description="A dignified principal who loves long speeches"),
    hp=100,
    faces=_faces(
        ("Endless Assembly", "attack", 15, "Wears down the foe with a long speech"),
        ("Address", "boost", 10, "Powers up the next attack"),
        ("Nodding Off", "miss", 0, "Nothing happens"),
        ("Whistle", "attack", 20, "A whistle makes the foe flinch"),
        ("Tea Time", "heal", 10, "Takes a break and recovers"),
        ("Lecture", "attack", 25, "A long lecture deals big damage"),
    ),
)

_PENCILS_EN: list[Pencil] = [
    _DEFAULT_EN,
    Pencil(
        name="Flame Cat Pencil",
        character=Character(name="Flame Cat", description="A moody cat with a flame at the tip of its tail"),
        hp=100,
        faces=_faces(
            ("Scratch", "attack", 12, "Slashes with sharp claws"),
            ("Grooming", "heal", 12, "Licks its fur to recover"),
            ("Catnap", "miss", 0, "Nothing happens"),
            ("Fire Tail", "attack", 22, "Burns the foe with its tail flame"),
            ("Hiss", "boost", 12, "Bristles its fur to power up the next attack"),
            ("Big Jump", "attack", 18, "Leaps high and stomps down"),
        ),
    ),
    Pencil(
        name="Astronaut Pencil",
        character=Character(name="Astronaut", description="An explorer who fights well in zero gravity"),
        hp=100,
        faces=_faces(
            ("Zero-G Punch", "attack", 14, "Floats the foe, then punches"),
            ("Oxygen Refill", "heal", 15, "Breathes in oxygen to recover"),
            ("Comms Error", "miss", 0, "Nothing happens"),
            ("Rocket Burst", "attack", 24, "Rams into the foe with thrusters"),
            ("Replan", "boost", 15, "Rethinks the plan to power up the next attack"),
            ("Meteor Fall", "attack", 20, "Summons a meteor"),
        ),
    ),
]


def _check_parity() -> None:
    assert len(_PENCILS_JA) == len(_PENCILS_EN), "preset pencil count mismatch"
    for ja, en in zip(_PENCILS_JA, _PENCILS_EN):
        assert len(ja.faces) == len(en.faces) == 6, f"face count mismatch: {en.name}"
        assert ja.hp == en.hp, f"hp mismatch: {en.name}"
        for fj, fe in zip(ja.faces, en.faces):
            assert fj.face == fe.face, f"face number mismatch: {en.name}"
            assert fj.type == fe.type, f"face type mismatch: {en.name} #{fe.face}"
            assert fj.power == fe.power, f"face power mismatch: {en.name} #{fe.face}"


_check_parity()

# 既存コード互換（日本語版）。
DEFAULT_PENCIL = _DEFAULT_JA
CPU_PENCILS: list[Pencil] = _PENCILS_JA


def cpu_pencils_for(locale: Locale | str | None) -> list[Pencil]:
    """Locale に対応する CPU 用プリセット鉛筆の一覧を返す。不正値は ja。"""
    return list(_PENCILS_EN if normalize_locale(locale) == "en" else _PENCILS_JA)


def default_pencil_for(locale: Locale | str | None) -> Pencil:
    """Locale に対応するフォールバック用の既定鉛筆を返す。不正値は ja。"""
    return _DEFAULT_EN if normalize_locale(locale) == "en" else _DEFAULT_JA
