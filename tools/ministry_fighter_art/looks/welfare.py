"""보건복지부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절, 4단계 5묶음).

노년 여성 직원. 은백색 곱슬 파마, 흰 터틀넥, 라벤더 누빔 조끼(마름모 누빔·주머니), 회색 바지, 흰 운동화, 목에 건
출입증. 맨몸으로 싸운다(맨몸 자세). 손은 검지·중지를 세운 지압 손이다. 빠른 연타형. 체력을 회복하는 기술은 없다(설계 5절).
겉모습은 대표 일러스트(reference/welfare.png)를 따른다. 기관 로고·정부 상징·출입증의 글자는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f3c9a6", "skinS": "#d69472", "skinL": "#875036", "blush": "#ef8f8c", "mouth": "#a5404a",
    "hair": "#e6e7ee", "hairS": "#b3b5c4", "hairH": "#ffffff", "hairL": "#5d6072",
    "knit": "#f5f5f2", "knitS": "#cfd1d8", "knitL": "#676b78",
    "vest": "#b99ae0", "vestS": "#9677c4", "vestH": "#d6c4f0", "vestL": "#3b2763",
    "pant": "#8a8d96", "pantS": "#686b74", "pantL": "#26282e",
    "shoe": "#f6f7f9", "shoeS": "#c3c9d2", "shoeL": "#5d6673",
    "card": "#e8f0ff", "cord": "#7b55b8",
}

# 몸 다양화(설계 6절): 작고 가는 몸(몸통·팔다리 가늘게, 키 33칸). 가는 웃음 눈·바깥이 올라간 흰 눈썹·웃는 입·주름.
GIRTH, LIMB = 0.95, 0.92         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="narrow", brow="arched", brow_color="hairS", mouth="smile", wrinkle=True)


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, shoe: str, shoe_dark: str) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.4)
    c.shade(leg, cloth, dark, 2, -1)
    c.shade(lambda p: caps(p, ankle[0] - 3.5, ankle[1] + 3, ankle[0] + 6.5, ankle[1] + 3, 6.8), shoe, shoe_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 9.6, "pantS", "pantL", "shoeS", "shoeL")


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10, "pant", "pantS", "shoe", "shoeS")


def _arm(c, shoulder, elbow, hand, cloth: str, dark: str) -> None:
    """흰 터틀넥 소매(손목에서 조금 넉넉한 시보리)."""
    def arm(p):
        caps(p, *shoulder, *elbow, 7.4)
        caps(p, *elbow, *_along(elbow, hand, 0.82), 7)
    c.shade(arm, cloth, dark, 1.6, -1.2)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.72), *_along(elbow, hand, 0.84), 7.6), dark)


def _fingers(c, elbow, hand, skin: str, dark: str, length: float) -> None:
    """검지·중지를 세운 지압 손: 아래팔 방향으로 두 손가락을 뻗고 나머지는 쥔다. 뒷손은 턱 아래에 오는 자세가 많아
    손가락을 짧게 그린다(얼굴을 가리지 않게)."""
    angle = math.atan2(hand[1] - elbow[1], hand[0] - elbow[0])
    with c.moved(hand[0], hand[1], angle):
        c.shade(lambda p: ell(p, 0, 0, 3.8, 3.6), skin, dark, 0.6, -0.6)
        c.fill(lambda p: caps(p, 1.5, -1.8, 1.5 + length, -2.2, 2), skin)                       # 검지
        c.fill(lambda p: caps(p, 1.5, 0.4, 1 + length, 0.8, 2), skin)                           # 중지
        c.fill(lambda p: caps(p, 2, -0.7, length, -0.7, 0.5), dark)                             # 손가락 사이


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "knitS", "knitL")


def _back_hand(c, k):
    _fingers(c, k.el_b, k.bh, "skin", "skinS", 3.6)


def _torso(c, k):
    def vest(p):
        p.moveTo(-10, 45)
        p.lineTo(10, 45)
        p.quadTo(13.5, 46, 13.5, 51)
        p.lineTo(12.5, 71)
        p.lineTo(-11, 71)
        p.lineTo(-12.5, 51)
        p.quadTo(-12.5, 46, -10, 45)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.fill(lambda p: poly(p, [(-10, 68), (11.5, 68), (11, 73), (-9.5, 73)]), "knit")         # 조끼 아래 터틀넥 단
        c.shade(vest, "vest", "vestS", 3.5, -2)
        c.fill(lambda p: poly(p, [(2, 45), (9.5, 45), (7, 66), (4, 66)]), "knit")                # 앞섶 사이 터틀넥
        c.shade(lambda p: p.addRoundedRect(0.5, 40.5, 10, 6.2, 2, 2), "knit", "knitS", 0, 1)    # 접은 목(터틀넥)
        for x, y in ((-7, 52), (-3, 57), (-8, 61), (0, 63)):                                    # 마름모 누빔
            c.fill(lambda p, x=x, y=y: poly(p, [(x, y - 1.6), (x + 1.6, y), (x, y + 1.6), (x - 1.6, y)]), "vestH")
        c.fill(lambda p: p.addRect(-10.5, 62.5, 6.5, 4.5), "vestS")                             # 주머니
        c.fill(lambda p: caps(p, 1, 47, -2, 54, 1.2), "cord")
        c.fill(lambda p: p.addRect(-5.2, 54, 5.4, 6.4), "card")


def _head(c, k):
    """은백색 곱슬 파마: 머리를 크게 감싸는 동그란 곱슬 덩어리(이마 위·옆·뒤통수), 귀."""
    curls = ((-18, 18, 7.5), (-12, 8, 8), (-1, 3.5, 8.5), (11, 4.5, 8), (20, 11, 6.5), (-21, 30, 6.5),
             (-14, 36, 5.5), (23, 18.5, 4.5))
    with c.moved(k.hx, k.hy):
        for x, y, r in curls:
            c.shade(lambda p, x=x, y=y, r=r: ell(p, x, y, r, r), "hair", "hairS", 1.5, -1.5)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        for x, y, r in ((-8, 13, 5), (3, 10, 5.5), (13, 12.5, 4.5), (20, 16.5, 3)):               # 이마 위 앞 곱슬
            c.shade(lambda p, x=x, y=y, r=r: ell(p, x, y, r, r * 0.9), "hair", "hairS", 1, -1.2)
        for x, y in ((-12, 6), (1, 1), (12, 3)):
            c.fill(lambda p, x=x, y=y: caps(p, x - 2, y + 1, x + 2, y - 0.5, 1.2), "hairH")
        c.fill(lambda p: ell(p, -8.5, 27, 3, 4), "skinS")                                       # 귀


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "knit", "knitS")


def _front_hand(c, k):
    _fingers(c, k.el_f, k.fh, "skin", "skinS", 6.2)


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("knitL", _back_arm),
    Part("vestL", _torso),
    Part("skinS", _back_hand),           # 몸 앞으로 낸 뒷손(맨몸 자세의 뒷주먹처럼 몸통 위, 조끼 위 얼룩처럼 보이지 않게 옅은 테)
    Part("hairL", _head, face=True),
    Part("knitL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
