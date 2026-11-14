"""국방부 겉모습(초안, 사용자 승인 전. 설계 5절·13절).

청년 여성 직원. 턱선까지 오는 단발 검은 머리와 작은 머리핀, 국방색(올리브) 반팔 훈련 티를 카키 바지에 넣어 입고
허리띠, 목에 건 공무원증, 흰 손목 보호대, 짙은 회색 운동화. 맨몸으로 싸운다(맨몸 자세, 주먹).
계급장·부대 표지·위장무늬·무기는 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff",
    "skin": "#f7cfa6", "skinS": "#e09a6e", "skinL": "#94573a", "blush": "#ff9e8f", "mouth": "#a8433a",
    "hair": "#3b2f2a", "hairS": "#251d1a", "hairH": "#5e4c42", "hairL": "#120d0b",
    "olive": "#6f8a3c", "oliveS": "#4f6a2a", "oliveH": "#94ad5a", "oliveL": "#2f4018",
    "khaki": "#c2ab7a", "khakiS": "#9a8455", "khakiL": "#5a4a2a",
    "shoe": "#4a4d57", "shoeS": "#2f3138", "shoeL": "#16171b",
    "guard": "#f4f6f8", "guardS": "#c5ced6", "guardL": "#6a7682",
    "card": "#e8f0ff", "cord": "#3a6ea5", "pin": "#d0d6de", "sky": "#6fc3f0",
}

# 몸 다양화(설계 6절, 2026-11-14): 작고 단단한 몸(팔다리 굵게), 동그란 눈·진한 일자 눈썹.
GIRTH, LIMB = 1.0, 1.08          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="round", brow="thick")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)
FIST = 4.6


def _toward(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 10)
        caps(p, *k.kn_b, *k.an_b, 9.5)
    c.shade(leg, "khakiS", "khakiL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4, k.an_b[1] + 3, 6.5), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10.5)
        caps(p, *k.kn_f, *k.an_f, 10)
    c.shade(leg, "khaki", "khakiS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 6.5, k.an_f[1] + 3, 6.5),
            "shoe", "shoeS", 0, -2)


def _arm(c, k, shoulder, elbow, hand, skin: str, sleeve: str, guard: str) -> None:
    """반팔: 어깨에서 위팔 절반까지 소매, 그 아래는 맨살, 손목 앞에 보호대."""
    def bare(p):
        caps(p, *shoulder, *elbow, 6.8)
        caps(p, *elbow, *hand, 6.4)
    c.fill(bare, skin)
    c.fill(lambda p: caps(p, *shoulder, *_toward(shoulder, elbow, 0.55), 8.6), sleeve)
    c.fill(lambda p: caps(p, *_toward(elbow, hand, 0.58), *_toward(elbow, hand, 0.84), 7.6), guard)


def _back_arm(c, k):
    _arm(c, k, k.sh_b, k.el_b, k.bh, "skinS", "oliveS", "guardS")


def _torso(c, k):
    def shirt(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(11.5, 72)
        p.lineTo(-10.5, 72)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(shirt, "olive", "oliveS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-1, 44), (8, 44), (3.5, 49)]), "skin")                          # 둥근 목
        c.fill(lambda p: poly(p, [(-11.6, 66.5), (12.1, 66.5), (11.7, 72), (-10.6, 72)]), "khakiS")  # 허리띠
        c.fill(lambda p: p.addRect(4, 67, 3.5, 4), "pin")                                         # 띠 고리
        c.fill(lambda p: caps(p, 1, 46, -3.5, 55, 1.3), "cord")                                   # 공무원증 줄
        c.fill(lambda p: p.addRect(-7, 55, 5.6, 7), "card")                                       # 공무원증


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


def _head(c, k):
    def fringe(p):                       # 옆으로 넘긴 앞머리와 턱선까지 내려오는 옆머리
        p.moveTo(-16, 14)
        p.quadTo(4, 1, 23.5, 15)
        for point in ((23.5, 19), (14, 16.5), (6, 20.5), (-2, 18.5), (-8, 23), (-11.5, 33), (-13, 43),
                      (-19.5, 41), (-20.5, 25)):
            p.lineTo(*point)
        p.closeSubpath()
    def bob(p):                          # 단발 뒷머리: 앞쪽 아래 끝은 얼굴 뒤에 숨어 턱 밑으로 보이지 않는다
        p.moveTo(-13, 4)
        p.quadTo(6, -3, 21, 10)
        p.lineTo(22, 24)
        p.lineTo(14, 35)
        p.quadTo(-4, 42, -17, 44)
        p.quadTo(-24, 40, -22.5, 26)
        p.quadTo(-22, 10, -13, 4)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(bob, "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        c.fill(lambda p: caps(p, -6, 7.5, 9, 5.5, 3), "hairH")
        c.fill(lambda p: caps(p, -9, 14.5, -3.5, 12.5, 1.8), "pin")                             # 머리핀


def _front_arm(c, k):
    _arm(c, k, k.sh_f, k.el_f, k.fh, "skin", "olive", "guard")


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("khakiL", _back_leg),
    Part("khakiL", _front_leg),
    Part("skinL", _back_arm),
    Part("oliveL", _torso),
    Part("skinL", _back_fist),
    Part("hairL", _head, face=True),
    Part("skinL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
