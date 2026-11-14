"""재정경제부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 첫 묶음).

노년 남성 직원. 옆머리만 남은 흰머리와 흰 콧수염, 갈색 니트 조끼와 하늘색 셔츠, 남색 넥타이, 베이지 바지, 갈색 구두,
목에 건 공무원증. 두 손으로 드는 큰 나무 주판(갈색 틀·주황 알). 장비 자세를 쓴다(주판이 봉 자리에 놓인다).
실존 인물을 닮게 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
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
    "knit": "#8b5a36", "knitS": "#6a4227", "knitH": "#a87348", "knitL": "#3a2414",
    "shirt": "#a9d3f0", "shirtS": "#7fb0d4", "shirtL": "#3f6684",
    "tie": "#2f3f6e",
    "pant": "#cdb790", "pantS": "#a8936b", "pantL": "#5e5136",
    "shoe": "#6b4226", "shoeS": "#4a2c18", "shoeL": "#24150b",
    "wood": "#9a6334", "woodS": "#6d4322", "woodL": "#3a2412", "bead": "#f08a3c", "beadS": "#c0642a",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 배가 나온 몸통, 동그란 눈·흰 가는 눈썹·웃는 입.
GIRTH, LIMB = 1.15, 1.0          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="round", brow="thin", brow_color="hair", mouth="smile")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 10)
        caps(p, *k.kn_b, *k.an_b, 9.5)
    c.shade(leg, "pantS", "pantL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4.5, k.an_b[1] + 3, 6.5), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10.5)
        caps(p, *k.kn_f, *k.an_f, 10)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7, k.an_f[1] + 3, 6.5),
            "shoe", "shoeS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7.2)
        caps(p, *k.el_b, *k.bh, 6.8)
    c.fill(arm, "shirtS")


def _torso(c, k):
    def vest(p):                         # 몸통이 조금 넓다(노년의 체형)
        p.moveTo(-11, 44)
        p.lineTo(11, 44)
        p.quadTo(15, 45, 15, 51)
        p.lineTo(13, 72)
        p.lineTo(-12, 72)
        p.lineTo(-14, 51)
        p.quadTo(-14, 45, -11, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(vest, "knit", "knitS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-3, 44), (11, 44), (4, 58)]), "shirt")                       # 셔츠 깃
        c.fill(lambda p: poly(p, [(2.6, 46), (5.4, 46), (6.2, 56), (4, 59), (1.8, 56)]), "tie")  # 넥타이
        c.fill(lambda p: poly(p, [(1.5, 44), (7, 44), (4.2, 47)]), "skin")                      # 목
        for y in (61, 66):                                                                      # 니트 단추
            c.fill(lambda p, y=y: ell(p, 6.2, y, 1.4, 1.4), "knitH")
        c.fill(lambda p: caps(p, -1, 47, -4.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.6, 55, 5.6, 7), "card")


def _head(c, k):
    def sides(p):                        # 옆·뒤로만 남은 흰머리(정수리는 벗겨졌다)
        p.moveTo(-21, 17)
        p.quadTo(-25, 30, -15, 40)
        p.quadTo(-6, 43, -2, 39)
        p.lineTo(-8, 30)
        p.lineTo(-12, 18)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, 0, 22, 21, 19.5), "skin", "skinS", 3, -3)                      # 벗겨진 머리
        c.fill(sides, "hair")
        c.fill(lambda p: caps(p, 17, 16, 23, 22, 3.2), "hair")                                  # 앞쪽 옆머리
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: ell(p, -6, 6, 4, 2.4), "white")                                        # 머리 윤기
        c.fill(lambda p: poly(p, [(1.5, 36), (8.5, 35.4), (15.5, 36), (17, 39.5), (8.5, 38.2), (0, 39.5)]),
               "hair")                                                                          # 흰 콧수염(입 위)


def _abacus(c, k):
    """두 손이 쥔 봉 자리의 큰 주판: 갈색 나무틀 안에 주황 알이 줄지어 있다."""
    tail, tip = _along(k.tail, k.tip, 0.1), _along(k.tail, k.tip, 0.97)
    angle = math.atan2(tip[1] - tail[1], tip[0] - tail[0])
    length = math.hypot(tip[0] - tail[0], tip[1] - tail[1])
    with c.moved(tail[0], tail[1], angle):                         # 주판을 봉 방향으로 눕혀 그린다(x가 봉을 따라간다)
        c.shade(lambda p: p.addRoundedRect(0, -6.5, length, 13, 2.5, 2.5), "wood", "woodS", 1, -1)
        c.fill(lambda p: p.addRect(3, -4.2, length - 6, 8.4), "woodS")                          # 알이 놓이는 안쪽
        c.fill(lambda p: p.addRect(3, -1, length - 6, 2), "wood")                               # 가운데 가름대
        for index in range(int((length - 8) // 5.2)):
            x = 6 + index * 5.2
            c.fill(lambda p, x=x: ell(p, x, -2.8, 2.2, 1.5), "bead")                            # 윗알
            c.fill(lambda p, x=x: ell(p, x, 2.8, 2.2, 1.5), "beadS" if index % 2 else "bead")   # 아랫알


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.4, 4.4), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 7.8)
        caps(p, *k.el_f, *k.fh, 7.4)
    c.shade(arm, "shirt", "shirtS", 2, -1.5)


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.5, 4.5), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("shirtL", _back_arm),
    Part("knitL", _torso),
    Part("skinL", _head, face=True),
    Part("woodL", _abacus),
    Part("skinL", _back_hand),
    Part("shirtL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
