"""기획예산처 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 첫 묶음).

중년 여성 직원. 짧은 파마 단발(짙은 갈색), 숯회색 정장 조끼와 흰 블라우스, 회색 바지, 검은 단화, 목에 건 공무원증.
두 손으로 창처럼 드는 큰 빨간 펜(흰 뚜껑 끝)과 앞팔에 끼운 회색 계산기 방패. 장비 자세를 쓴다.
(안경은 키 36칸에서 한 칸 줄로도 읽히지 않아 그리지 않는다.)
기관 로고·정부 상징은 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f6cfa8", "skinS": "#dc9a70", "skinL": "#8f5536", "blush": "#f59a8a", "mouth": "#a8433a",
    "hair": "#4a3428", "hairS": "#2f2019", "hairH": "#6e5040", "hairL": "#1c120d",
    "vest": "#4b5060", "vestS": "#353946", "vestH": "#6c7284", "vestL": "#1f222b",
    "blouse": "#f2f2ee", "blouseS": "#c3c7cf", "blouseL": "#6b7180",
    "pant": "#7a7f8c", "pantS": "#5a5f6b", "pantL": "#33363e",
    "shoe": "#34363f", "shoeS": "#202128", "shoeL": "#0e0f12",
    "pen": "#e0453a", "penS": "#a82d26", "penL": "#5e1612", "cap": "#f4f4f4", "nib": "#3a3a40",
    "calc": "#6f7a8a", "calcS": "#4f5866", "calcL": "#2a3039", "lcd": "#a9dba0", "key": "#e4e8ee",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 보통 몸, 매서운 눈·바깥이 올라간 눈썹.
GIRTH, LIMB = 1.0, 1.0          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="arched")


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
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4, k.an_b[1] + 3, 6), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 6.5, k.an_f[1] + 3, 6),
            "shoe", "shoeS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7)
        caps(p, *k.el_b, *k.bh, 6.6)
    c.fill(arm, "blouseS")


def _torso(c, k):
    def vest(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(11.5, 72)
        p.lineTo(-10.5, 72)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(vest, "vest", "vestS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-2.5, 44), (10, 44), (4, 57)]), "blouse")                    # 블라우스 V 깃
        c.fill(lambda p: poly(p, [(1.5, 44), (7, 44), (4.2, 48.5)]), "skin")                    # 목
        c.fill(lambda p: caps(p, 4.6, 59, 4.6, 70, 1.3), "vestH")                               # 조끼 단추 줄
        c.fill(lambda p: caps(p, -1, 46, -4.5, 55, 1.3), "cord")                                # 공무원증 줄
        c.fill(lambda p: p.addRect(-8.2, 55, 5.6, 7), "card")                                   # 공무원증


def _head(c, k):
    def perm(p):                         # 부피 있는 짧은 파마: 귀를 덮고 턱선 위에서 끝난다
        p.moveTo(-15, 5)
        p.quadTo(4, -5, 22, 7)
        p.quadTo(28, 15, 25, 26)
        p.lineTo(21, 33)
        p.quadTo(4, 43, -14, 41)
        p.quadTo(-26, 35, -24, 21)
        p.quadTo(-23, 9, -15, 5)
        p.closeSubpath()

    def fringe(p):                       # 옆으로 넘긴 곱슬 앞머리
        p.moveTo(-17, 14)
        p.quadTo(4, -1, 25, 14)
        for point in ((25, 19.5), (19, 16.5), (13, 20.5), (7, 16.5), (1, 20.5), (-5, 17.5), (-10, 24),
                      (-13, 33), (-19.5, 30)):
            p.lineTo(*point)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(perm, "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        for x, y in ((-12, 8.5), (-2, 3.5), (9, 3.5), (18.5, 9)):                              # 파마 결
            c.fill(lambda p, x=x, y=y: ell(p, x, y, 3.2, 2.2), "hairH")


def _pen(c, k):
    """두 손이 쥔 봉 자리의 큰 빨간 펜: 뒤 끝은 흰 뚜껑, 앞 끝은 펜촉."""
    tail = _along(k.tail, k.tip, 0.07)   # 봉보다 굵어서 뒤 끝을 조금 줄인다(넘어질 때 칸 밖으로 나가지 않게)
    c.shade(lambda p: caps(p, *tail, *k.tip, 4.4), "pen", "penS", 1.2, -1.2)
    c.fill(lambda p: caps(p, *tail, *_along(k.tail, k.tip, 0.22), 4.4), "cap")
    c.fill(lambda p: caps(p, *_along(k.tail, k.tip, 0.22), *_along(k.tail, k.tip, 0.26), 4.4), "penS")   # 뚜껑 띠
    c.fill(lambda p: caps(p, *_along(k.tail, k.tip, 0.9), *k.tip, 3), "nib")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 7.6)
        caps(p, *k.el_f, *k.fh, 7.2)
    c.shade(arm, "blouse", "blouseS", 2, -1.5)


def _calculator(c, k):
    """앞팔에 끼운 계산기 방패(받아넘기기형). 긴 변이 팔과 엇갈리게 놓인다."""
    middle = _along(k.el_f, k.fh, 0.4)
    angle = math.atan2(k.fh[1] - k.el_f[1], k.fh[0] - k.el_f[0])
    with c.moved(middle[0], middle[1], angle):
        c.shade(lambda p: p.addRoundedRect(-8.5, -10.5, 17, 21, 2.5, 2.5), "calc", "calcS", 1.4, -1.4)
        c.fill(lambda p: p.addRect(-6, -8, 12, 5), "lcd")                                       # 숫자 창
        for row in range(3):                                                                    # 단추 3×3
            for column in range(3):
                c.fill(lambda p, x=-6 + column * 4.4, y=-1 + row * 3.8: p.addRect(x, y, 3, 2.8), "key")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("blouseL", _back_arm),
    Part("vestL", _torso),
    Part("hairL", _head, face=True),
    Part("penL", _pen),
    Part("skinL", _back_hand),
    Part("blouseL", _front_arm),
    Part("calcL", _calculator),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
