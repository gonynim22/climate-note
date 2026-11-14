"""국가보훈부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 2묶음).

노년 남성 직원. 짧게 깎은 흰 머리와 흰 눈썹, 짧은 흰 턱수염. 흰 생활한복 윗도리(먹색 깃)와 먹색 허리띠, 짙은 회색 바지,
흰 운동화, 목에 건 공무원증. 맨몸으로 싸운다(맨몸 자세, 정권·손바닥). 받아넘기기형.
실존 인물을 닮게 그리지 않고 군복·계급장·정부 상징은 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#efc49b", "skinS": "#d28d63", "skinL": "#84492c", "blush": "#ec8f80", "mouth": "#9c3f36",
    "hair": "#eceef1", "hairS": "#b3b8c2", "hairL": "#626875",
    "robe": "#f1efe8", "robeS": "#c8c4ba", "robeL": "#5f5b52",
    "ink": "#3b3f48", "inkS": "#26292f",
    "pant": "#565a64", "pantS": "#3e424b", "pantL": "#1b1d22",
    "shoe": "#f4f6f8", "shoeS": "#b5c2cc", "shoeL": "#5a6672",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 단단한 몸(몸통 넓게), 가는 눈·흰 진한 눈썹·눈가 주름.
GIRTH, LIMB = 1.1, 1.05          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="narrow", brow="thick", brow_color="hair", wrinkle=True, blush=False)


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)
FIST = 4.6


def _toward(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, shoe: str, shoe_dark: str, toe: float) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.5)
    c.shade(leg, cloth, dark, 2, -1)
    c.shade(lambda p: caps(p, ankle[0] - 3.5, ankle[1] + 3, ankle[0] + toe, ankle[1] + 3, 6.5), shoe, shoe_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 10, "pantS", "pantL", "shoeS", "shoeL", 4.5)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10.5, "pant", "pantS", "shoe", "shoeS", 7)


def _arm(c, shoulder, elbow, hand, sleeve: str) -> None:
    """품이 조금 넉넉한 생활한복 소매. 손은 주먹."""
    def arm(p):
        caps(p, *shoulder, *elbow, 8.4)
        caps(p, *elbow, *_toward(elbow, hand, 0.8), 8)
    c.fill(arm, sleeve)


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "robeS")


def _torso(c, k):
    def robe(p):                         # 몸통이 조금 넓다(노년의 체형)
        p.moveTo(-11, 44)
        p.lineTo(11, 44)
        p.quadTo(15, 45, 15, 51)
        p.lineTo(13, 72)
        p.lineTo(-12, 72)
        p.lineTo(-14, 51)
        p.quadTo(-14, 45, -11, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(robe, "robe", "robeS", 3.5, -2)
        c.fill(lambda p: poly(p, [(0, 44), (10, 44), (5, 48.5)]), "skin")                       # 목
        c.fill(lambda p: poly(p, [(-2.5, 44), (4, 44), (14, 58), (13.4, 64.5)]), "ink")         # 먹색 깃(비스듬히 여민다)
        c.fill(lambda p: poly(p, [(-13.2, 64), (13.8, 64), (13.4, 69), (-12.8, 69)]), "ink")    # 먹색 허리띠
        c.fill(lambda p: caps(p, 10, 69, 11.5, 72.5, 1.4), "inkS")                              # 띠 매듭 끝
        c.fill(lambda p: caps(p, -1, 47, -4.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.6, 55, 5.6, 7), "card")


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


def _head(c, k):
    def crop(p):                         # 짧게 깎은 흰 머리: 정수리·뒤통수만 덮고 귀 언저리와 목덜미는 살이 보인다
        p.moveTo(-19, 27)
        p.quadTo(-23, 9, -6, 3.5)
        p.quadTo(10, 0, 21, 9)
        p.quadTo(24, 13, 22, 16)
        p.quadTo(10, 11, -2, 15)
        p.lineTo(-9, 22)
        p.lineTo(-13, 31)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, -1, 23, 19.5, 18.5), "skin", "skinS", 3, -3)                  # 머리 모양(살)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.shade(crop, "hair", "hairS", 2, -2)
        c.fill(lambda p: ell(p, -8.5, 27, 3, 4), "skinS")                                       # 귀
        c.fill(lambda p: poly(p, [(-1, 38), (15, 38), (17.5, 40.5), (12, 44), (6, 45), (0.5, 44), (-3, 40.5)]),
               "hair")                                                                          # 짧은 흰 턱수염(입은 위에 찍힌다)


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "robe")


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("robeL", _back_arm),
    Part("robeL", _torso),
    Part("skinL", _back_fist),
    Part("hairL", _head, face=True),
    Part("robeL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
