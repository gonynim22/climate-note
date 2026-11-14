"""과학기술정보통신부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 2묶음).

청년 여성 직원. 짧은 검은 단발과 이마에 올린 고글, 주황 후드 집업(흰 지퍼·끈), 회색 바지, 흰 운동화, 목에 건 공무원증.
두 손으로 드는 은색 안테나 봉(마디 띠 둘, 끝에 작은 원판). 장비 자세를 쓴다(봉 자리에 안테나가 놓인다).
드론은 탄 효과 그림이다(effects.py). 기관 로고·정부 상징은 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#ffd7b0", "skinS": "#eba476", "skinL": "#9a5a35", "blush": "#ff9e8f", "mouth": "#a8433a",
    "hair": "#2b2a33", "hairS": "#17161d", "hairH": "#4b4a58", "hairL": "#08080c",
    "strap": "#3a3f4a", "lens": "#8fd8ff", "rim": "#e8ecf2",
    "hood": "#f08a2c", "hoodS": "#c2651a", "hoodH": "#ffae5e", "hoodL": "#683006",
    "pant": "#8b909c", "pantS": "#6a6f7b", "pantL": "#33363e",
    "shoe": "#f4f6f8", "shoeS": "#b5c2cc", "shoeL": "#5a6672",
    "rod": "#c9d1db", "rodS": "#8c95a3", "rodL": "#454c57",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 가는 몸, 큰 눈·가는 눈썹·작은 입.
GIRTH, LIMB = 0.92, 0.9          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="big", brow="thin", mouth="small")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 9.5)
        caps(p, *k.kn_b, *k.an_b, 9)
    c.shade(leg, "pantS", "pantL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4.5, k.an_b[1] + 3, 6.5), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7, k.an_f[1] + 3, 6.5),
            "shoe", "shoeS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7.6)
        caps(p, *k.el_b, *k.bh, 7.2)
    c.fill(arm, "hoodS")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10.5, 44)
        p.lineTo(10.5, 44)
        p.quadTo(14.5, 45, 14.5, 50)
        p.lineTo(12.5, 72)
        p.lineTo(-11.5, 72)
        p.lineTo(-13.5, 50)
        p.quadTo(-13.5, 45, -10.5, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(lambda p: ell(p, -9, 46, 7.5, 5), "hoodS", "hoodL", 1, -1)                      # 등에 넘긴 모자
        c.shade(jacket, "hood", "hoodS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-11.6, 68.5), (12.8, 68.5), (12.5, 72), (-11.5, 72)]), "hoodS")   # 밑단
        c.fill(lambda p: caps(p, 5, 47, 5, 68, 1.3), "white")                                   # 흰 지퍼
        c.fill(lambda p: poly(p, [(0.5, 44), (9.5, 44), (5, 48.5)]), "skin")                    # 목
        c.fill(lambda p: caps(p, 2.5, 48, 2, 53, 0.9), "white")                                 # 모자 끈 둘
        c.fill(lambda p: caps(p, 7.5, 48, 8, 53, 0.9), "white")
        c.fill(lambda p: caps(p, -1, 47, -4.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.4, 55, 5.6, 7), "card")


def _head(c, k):
    def bob(p):                          # 귀를 덮고 턱선에서 곧게 끝나는 단발
        p.moveTo(-16, 6)
        p.quadTo(4, -4, 22, 6)
        p.quadTo(27, 14, 25, 26)
        p.lineTo(23, 37)
        p.lineTo(14, 39)
        p.lineTo(-4, 41)
        p.lineTo(-17, 40)
        p.quadTo(-24, 30, -23, 18)
        p.quadTo(-22, 9, -16, 6)
        p.closeSubpath()

    def fringe(p):                       # 눈썹 위에서 곧게 자른 앞머리
        p.moveTo(-16, 15)
        p.quadTo(4, 2, 24, 14)
        p.lineTo(24, 20)
        p.lineTo(-10, 20)
        p.lineTo(-14, 30)
        p.lineTo(-19, 27)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(bob, "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        c.fill(lambda p: caps(p, -6, 6.5, 8, 4.5, 2.2), "hairH")
        c.fill(lambda p: poly(p, [(-20, 12), (2, 4), (24.5, 9), (24.5, 12.5), (2, 7.5), (-20, 15.5)]),
               "strap")                                                                         # 고글 끈
        for x in (7, 17):                                                                       # 이마에 올린 고글 알
            c.fill(lambda p, x=x: ell(p, x, 8.5, 4.6, 3.6), "rim")
            c.fill(lambda p, x=x: ell(p, x, 8.5, 3.2, 2.4), "lens")


def _antenna(c, k):
    """두 손이 쥔 봉 자리의 은색 안테나: 마디 띠 둘, 앞 끝에 작은 원판."""
    c.shade(lambda p: caps(p, *k.tail, *k.tip, 2.8), "rod", "rodS", 0.8, -0.8)
    for t in (0.42, 0.68):                                                                      # 접히는 마디
        c.fill(lambda p, t=t: caps(p, *_along(k.tail, k.tip, t), *_along(k.tail, k.tip, t + 0.03), 3.6), "rodS")
    c.shade(lambda p: ell(p, k.tip[0], k.tip[1], 3.4, 3.4), "rod", "rodS", 0.8, -0.8)
    c.fill(lambda p: ell(p, k.tip[0] - 0.8, k.tip[1] - 0.8, 1.2, 1.2), "white")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 8)
        caps(p, *k.el_f, *k.fh, 7.5)
    c.shade(arm, "hood", "hoodS", 2, -1.5)


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("hoodL", _back_arm),
    Part("hoodL", _torso),
    Part("hairL", _head, face=True),
    Part("rodL", _antenna),
    Part("skinL", _back_hand),
    Part("hoodL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
