"""외교부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 첫 묶음).

중년 여성 직원. 뒤로 틀어 올린 검은 머리, 남색 재킷과 목에 두른 하늘색 스카프, 남색 바지, 검은 구두,
목에 건 공무원증. 맨몸으로 싸운다(맨몸 자세, 주먹). 악수에서 이어지는 붙잡기(잡기형).
기관 로고·정부 상징은 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f5cca4", "skinS": "#dc9670", "skinL": "#8c5232", "blush": "#f79a8c", "mouth": "#a8433a",
    "hair": "#2e272c", "hairS": "#1a151c", "hairH": "#51464f", "hairL": "#0b090c",
    "navy": "#2c3e6b", "navyS": "#1e2b4d", "navyH": "#4a5f93", "navyL": "#101830",
    "scarf": "#7cc4ec", "scarfS": "#4f97c4", "scarfL": "#2a5878",
    "shoe": "#33343c", "shoeS": "#1f2026", "shoeL": "#0d0e11",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 날씬한 몸, 기본 눈·바깥이 올라간 눈썹·작은 입.
GIRTH, LIMB = 0.94, 0.95          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(brow="arched", mouth="small")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)
FIST = 4.4


def _toward(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _bun(c, k):
    with c.moved(k.hx, k.hy):            # 뒤통수에 틀어 올린 쪽머리
        c.shade(lambda p: ell(p, -20, 24, 8.5, 8.5), "hair", "hairS", 1.5, -1.5)
        c.fill(lambda p: caps(p, -25, 21, -16, 21, 1.6), "hairH")


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 9.5)
        caps(p, *k.kn_b, *k.an_b, 9)
    c.shade(leg, "navyS", "navyL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4, k.an_b[1] + 3, 6), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "navy", "navyS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 6.5, k.an_f[1] + 3, 6),
            "shoe", "shoeS", 0, -2)


def _arm(c, k, shoulder, elbow, hand, sleeve: str, cuff: str) -> None:
    """긴소매 재킷: 손목 앞에 소맷부리, 손은 주먹."""
    def arm(p):
        caps(p, *shoulder, *elbow, 7.6)
        caps(p, *elbow, *_toward(elbow, hand, 0.8), 7.2)
    c.fill(arm, sleeve)
    c.fill(lambda p: caps(p, *_toward(elbow, hand, 0.62), *_toward(elbow, hand, 0.8), 7.6), cuff)


def _back_arm(c, k):
    _arm(c, k, k.sh_b, k.el_b, k.bh, "navyS", "navyL")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(12, 73)
        p.lineTo(-11, 73)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(jacket, "navy", "navyS", 3.5, -2)
        c.fill(lambda p: poly(p, [(1, 45), (6.5, 50), (4, 52.5), (-1, 47)]), "navyH")           # 깃 접힘
        c.fill(lambda p: caps(p, -8, 45.5, 12, 45.5, 3.4), "scarf")                             # 목에 두른 스카프
        c.fill(lambda p: poly(p, [(-9, 46), (-4, 46), (-3, 57), (-9.5, 55)]), "scarfS")         # 늘어뜨린 끝
        c.fill(lambda p: caps(p, 2, 49, 1, 56, 1.3), "cord")
        c.fill(lambda p: p.addRect(-2.5, 56, 5.6, 7), "card")


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


def _head(c, k):
    def hair(p):                         # 단정히 넘겨 묶은 머리: 귀 뒤로 넘어간다
        p.moveTo(-14, 5)
        p.quadTo(5, -3, 21, 9)
        p.lineTo(21.5, 20)
        p.lineTo(13, 15.5)
        p.lineTo(-4, 18)
        p.quadTo(-12, 26, -12, 36)
        p.quadTo(-21, 36, -22, 25)
        p.quadTo(-22, 11, -14, 5)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.shade(hair, "hair", "hairS", 3, -3)
        c.fill(lambda p: caps(p, -4, 8, 11, 6.5, 2.6), "hairH")                                 # 넘긴 머리 결


def _front_arm(c, k):
    _arm(c, k, k.sh_f, k.el_f, k.fh, "navy", "navyS")


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("hairL", _bun),
    Part("navyL", _back_leg),
    Part("navyL", _front_leg),
    Part("navyL", _back_arm),
    Part("navyL", _torso),
    Part("skinL", _back_fist),
    Part("hairL", _head, face=True),
    Part("navyL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
