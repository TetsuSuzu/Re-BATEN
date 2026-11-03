"""組み込みのバトエン。AIが使えないときの代替と、CPUの鉛筆に使う（基本設計書 7.3 / 10）。"""

from app.schemas import Character, Face, Pencil


def _faces(*rows: tuple[str, str, int, str]) -> list[Face]:
    return [
        Face(face=i + 1, name=name, type=kind, power=power, text=text)
        for i, (name, kind, power, text) in enumerate(rows)
    ]


DEFAULT_PENCIL = Pencil(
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

CPU_PENCILS: list[Pencil] = [
    DEFAULT_PENCIL,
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
