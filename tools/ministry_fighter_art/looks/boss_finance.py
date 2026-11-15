"""재정경제부 · 진화 겉모습(중간 보스, 진화 보스 설계 6.2. 사용자 승인 전).

재경부 그 사람이 진짜 실력을 드러낸 모습: 같은 흰 옆머리·흰 콧수염에 온화한 실눈 웃음(눈은 금빛), 하늘색 셔츠 소매와
남색 넥타이 위로 금화 비늘 갑옷(갈색 가죽 테), 주판 알이 박힌 어깨 보호대, 금테 팔 보호대, 베이지 바지와 금테 갈색
장화. 두 손으로 드는 몸보다 큰 금 주판(장비 봉 자리), 허리를 도는 금화 셋. 장비 자세를 쓴다.
대표 그림 reference/boss_finance.png를 따른다. 악당·괴물처럼 그리지 않는다(진화 보스 설계 2절).
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f2c9a0", "skinS": "#d8956a", "skinL": "#8a5233", "blush": "#f29484", "mouth": "#9c3f36",
    "hair": "#e9e9ec", "hairS": "#b3b8c2", "hairL": "#666b76",
    "gold": "#f5c02e", "goldS": "#c98a12", "goldH": "#fde58a", "goldL": "#5e3d06",
    "leather": "#7a4a26", "leatherS": "#55321a", "leatherL": "#2a180b",
    "shirt": "#b9d6f2", "shirtS": "#8fb3d6", "shirtL": "#3f6684",
    "tie": "#2f3f8e",
    "pant": "#d6c09a", "pantS": "#b29b73", "pantL": "#5e5136",
    "bead": "#e8862a",
}

# 실눈 웃음(넓게 웃는 입)·흰 가는 눈썹, 눈가에 금빛 반짝임(머리 부위가 찍는다. 눈 색은 바탕 그대로라야 얼굴 칸 시험이
# 갑옷의 금색 칸과 섞지 않는다). 배가 나온 바탕 몸에 갑옷을 입어 조금 더 넓다.
GIRTH, LIMB = 1.22, 1.05         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="narrow", brow="thin", brow_color="hair", mouth="wide")
COINS = (0.0, 2.1, 4.2)          # 허리를 도는 금화 셋의 처음 각(라디안). 몸짓(sw)을 따라 조금 돈다


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _coin_spots(k, behind: bool) -> list:
    """허리(y 66) 둘레 타원 위의 금화 자리. behind면 몸 뒤쪽(사인이 음수)만."""
    spots = []
    for start in COINS:
        angle = start + k.sw * 0.08
        x, depth = math.cos(angle) * 20 + k.ux, math.sin(angle)
        if (depth < 0) == behind:
            spots.append((x, 66 + k.uy + depth * 3, abs(math.cos(angle))))
    return spots


def _coins(c, k, behind: bool) -> None:
    for x, y, edge in _coin_spots(k, behind):
        c.fill(lambda p, x=x, y=y, edge=edge: ell(p, x, y, 2.2 + 1.6 * (1 - edge), 3.6), "gold")
        c.fill(lambda p, x=x, y=y: ell(p, x - 0.6, y - 1, 0.9, 1.2), "goldH")


def _back_coins(c, k):
    _coins(c, k, True)


def _front_coins(c, k):
    _coins(c, k, False)


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 10)
        caps(p, *k.kn_b, *k.an_b, 9.5)
    c.shade(leg, "pantS", "pantL", 2, -1)
    c.shade(lambda p: caps(p, *_along(k.kn_b, k.an_b, 0.55), *k.an_b, 10), "leatherS", "leatherL", 0, -1)   # 장화 목
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4.5, k.an_b[1] + 3, 6.8),
            "leatherS", "leatherL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10.5)
        caps(p, *k.kn_f, *k.an_f, 10)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, *_along(k.kn_f, k.an_f, 0.55), *k.an_f, 10.5), "leather", "leatherS", 1, -1)
    c.fill(lambda p: caps(p, *_along(k.kn_f, k.an_f, 0.55), *_along(k.kn_f, k.an_f, 0.6), 10.8), "gold")  # 금테
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7, k.an_f[1] + 3, 6.8),
            "leather", "leatherS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7.6)
        caps(p, *k.el_b, *k.bh, 7.2)
    c.fill(arm, "shirtS")
    c.fill(lambda p: caps(p, *_along(k.el_b, k.bh, 0.45), *_along(k.el_b, k.bh, 0.8), 8), "goldS")   # 팔 보호대


def _torso(c, k):
    def armor(p):                        # 금화 비늘 갑옷(바탕보다 아래로 조금 길다)
        p.moveTo(-12, 44)
        p.lineTo(12, 44)
        p.quadTo(16, 45, 16, 51)
        p.lineTo(14, 75)
        p.lineTo(-13, 75)
        p.lineTo(-15, 51)
        p.quadTo(-15, 45, -12, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(armor, "leather", "leatherS", 3.5, -2)
        for row, y in enumerate((50, 56, 62, 69)):                                            # 금화 비늘 줄
            for column in range(5):
                x = -11 + column * 5.4 + (2.7 if row % 2 else 0)
                if x < 14:
                    c.fill(lambda p, x=x, y=y: ell(p, x, y, 2.9, 2.6), "gold" if (row + column) % 2 else "goldS")
        c.fill(lambda p: poly(p, [(-3, 44), (11, 44), (4, 54)]), "shirt")                       # 셔츠 깃
        c.fill(lambda p: poly(p, [(2.6, 46), (5.4, 46), (6.6, 70), (4, 74), (1.4, 70)]), "tie")   # 길게 내린 넥타이
        c.fill(lambda p: poly(p, [(1.5, 44), (7, 44), (4.2, 47)]), "skin")                      # 목
        c.fill(lambda p: p.addRect(-14.5, 64, 29.5, 3), "leatherS")                             # 허리띠
        c.shade(lambda p: ell(p, 4, 65.5, 3, 2.6), "gold", "goldS", 0.8, -0.8)                  # 허리띠 금화 장식


def _head(c, k):
    def sides(p):                        # 옆·뒤로만 남은 흰머리(바탕 그대로)
        p.moveTo(-21, 17)
        p.quadTo(-25, 30, -15, 40)
        p.quadTo(-6, 43, -2, 39)
        p.lineTo(-8, 30)
        p.lineTo(-12, 18)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, 0, 22, 21, 19.5), "skin", "skinS", 3, -3)
        c.fill(sides, "hair")
        c.fill(lambda p: caps(p, 17, 16, 23, 22, 3.2), "hair")
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: ell(p, -6, 6, 4, 2.4), "white")
        c.fill(lambda p: poly(p, [(0.5, 36), (8.5, 35), (16.5, 36), (19, 40), (8.5, 38.4), (-1.5, 40)]),
               "hair")                                                                          # 흰 콧수염(조금 크게)
        c.fill(lambda p: poly(p, [(21.5, 24.5), (22.6, 26.6), (24.7, 27.7), (22.6, 28.8), (21.5, 30.9),
                                  (20.4, 28.8), (18.3, 27.7), (20.4, 26.6)]), "goldH")          # 눈가 금빛 반짝임


def _shoulders(c, k):
    """주판 알이 박힌 어깨 보호대 둘(앞·뒤 어깨 위)."""
    for shoulder, dark in ((k.sh_b, True), (k.sh_f, False)):
        x, y = shoulder
        c.shade(lambda p, x=x, y=y: p.addRoundedRect(x - 7.5, y - 6, 15, 8, 2, 2),
                "leatherS" if dark else "leather", "leatherL" if dark else "leatherS", 1, -1)
        for index in range(3):
            c.fill(lambda p, x=x + (index - 1) * 4.2, y=y: ell(p, x, y - 2, 1.7, 1.5), "bead")
        c.fill(lambda p, x=x, y=y: p.addRect(x - 7.5, y + 1, 15, 1.4), "gold")


def _abacus(c, k):
    """몸보다 큰 금 주판: 금틀 안에 주황 알이 두 줄로 놓인다(봉 방향으로 눕혀 그린다)."""
    tail, tip = _along(k.tail, k.tip, 0.1), _along(k.tail, k.tip, 1.0)       # 뒤 끝: 벽에서 화면 밖으로 나가지 않게
    angle = math.atan2(tip[1] - tail[1], tip[0] - tail[0])
    length = math.hypot(tip[0] - tail[0], tip[1] - tail[1])
    with c.moved(tail[0], tail[1], angle):
        c.shade(lambda p: p.addRoundedRect(0, -7.5, length, 15, 2, 2), "gold", "goldS", 1.2, -1.2)
        c.fill(lambda p: p.addRect(3, -5, length - 6, 10), "goldL")                             # 알이 놓이는 안쪽
        c.fill(lambda p: p.addRect(3, -1, length - 6, 2), "gold")                               # 가운데 가름대
        for index in range(int((length - 8) // 5.4)):
            x = 6 + index * 5.4
            c.fill(lambda p, x=x: ell(p, x, -3, 2.4, 1.7), "bead")
            c.fill(lambda p, x=x: ell(p, x, 3, 2.4, 1.7), "bead")
        for end in (1.5, length - 1.5):                                                         # 양 끝 금 마개
            c.fill(lambda p, end=end: p.addRect(end - 1.5, -8, 3, 16), "goldH")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.6, 4.6), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 8.2)
        caps(p, *k.el_f, *k.fh, 7.8)
    c.shade(arm, "shirt", "shirtS", 2, -1.5)
    c.shade(lambda p: caps(p, *_along(k.el_f, k.fh, 0.45), *_along(k.el_f, k.fh, 0.8), 8.6), "gold", "goldS", 1, -1)


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.7, 4.7), "skin")


PARTS = (
    Part("goldL", _back_coins),
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("shirtL", _back_arm),
    Part("leatherL", _torso),
    Part("leatherL", _shoulders),
    Part("skinL", _head, face=True),
    Part("goldL", _abacus),
    Part("skinL", _back_hand),
    Part("shirtL", _front_arm),
    Part("skinL", _front_hand),
    Part("goldL", _front_coins),
)

LOOK = Look(PAL, PARTS, FACE)
