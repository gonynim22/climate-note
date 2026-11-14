"""교육부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 2묶음).

중년 여성 직원. 어깨에 닿는 밤색 생머리, 칠판색(짙은 녹색) 카디건과 흰 블라우스, 베이지 바지, 갈색 단화, 목에 건 공무원증.
두 손으로 드는 지시봉(밝은 나무색, 끝에 흰 분필)과 뒷팔에 낀 큰 책(적갈색 표지). 장비 자세를 쓴다(봉 자리에 지시봉).
설계 5절 씨앗의 '큰 책·분필'은 큰 책과 지시봉 끝의 분필로 남긴다(분필을 던지는 기술은 없다).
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
    "hair": "#7a4a2a", "hairS": "#57331c", "hairH": "#9c6a44", "hairL": "#2a170b",
    "knit": "#2f6b4f", "knitS": "#214f3a", "knitH": "#4a8c6c", "knitL": "#0f2a1d",
    "blouse": "#f4f4f0", "blouseS": "#c6cad0", "blouseL": "#6b7078",
    "pant": "#d8c7a3", "pantS": "#b3a17c", "pantL": "#5e5236",
    "shoe": "#7a4a2a", "shoeS": "#55321b", "shoeL": "#24140a",
    "stick": "#dcb57e", "stickS": "#a8814c", "stickL": "#5a4120", "chalk": "#f8f8f2",
    "book": "#b03c2c", "bookS": "#7e2a1f", "bookL": "#34100b", "page": "#f6eedc",
    "card": "#e8f0ff", "cord": "#3a6ea5",
    "frame": "#5a3a22",
}

# 몸 다양화(설계 6절, 2026-11-14): 보통 몸, 반쯤 감은 눈·바깥이 올라간 눈썹·웃는 입·안경(명단에서 하나).
GIRTH, LIMB = 1.0, 1.0          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sleepy", brow="arched", mouth="smile", eyewear="glasses")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _hair_back(c, k):
    """어깨에 닿는 뒷머리(머리보다 먼저, 몸 뒤에 그린다)."""
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: poly(p, [(-22, 18), (-4, 14), (8, 30), (6, 47), (-8, 49), (-20, 44), (-24, 30)]),
                "hairS", "hairL", 1.5, -1.5)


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
        caps(p, *k.sh_b, *k.el_b, 7.4)
        caps(p, *k.el_b, *k.bh, 7)
    c.fill(arm, "knitS")


BOOK_FRONT = 13                  # 뒷손이 어깨보다 이만큼 넘게 앞으로 나오면 책을 몸 앞에 그린다(내려치기·등장).
                                 # 공통 동작은 많아야 11.9라 승인된 그림은 바뀌지 않는다(2026-11-14 잼)


def _book_in_front(k) -> bool:
    return k.bh[0] - k.sh_b[0] > BOOK_FRONT


def _book_shape(c, middle, angle: float) -> None:
    with c.moved(middle[0], middle[1], angle):
        c.shade(lambda p: p.addRoundedRect(-9, -7.5, 18, 15, 1.5, 1.5), "book", "bookS", 1.2, -1.2)
        c.fill(lambda p: p.addRect(-9, 5, 18, 2.2), "page")                                     # 책장 끝
        c.fill(lambda p: p.addRect(-7, -5, 3, 9), "bookS")                                      # 책등 띠


def _book(c, k):
    """뒷팔에 낀 큰 책: 아래팔을 따라 세워 쥐고 표지가 보인다(몸 뒤)."""
    if not _book_in_front(k):
        _book_shape(c, _along(k.el_b, k.bh, 0.2), math.atan2(k.bh[1] - k.el_b[1], k.bh[0] - k.el_b[0]))


def _book_front(c, k):
    """앞으로 내민 뒷손이 쥔 큰 책(맨 앞): 손에서 아래팔 방향으로 조금 나간 자리."""
    if _book_in_front(k):
        _book_shape(c, _along(k.el_b, k.bh, 1.6), math.atan2(k.bh[1] - k.el_b[1], k.bh[0] - k.el_b[0]))


def _torso(c, k):
    def cardigan(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(11.5, 72)
        p.lineTo(-10.5, 72)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(cardigan, "knit", "knitS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-1.5, 44), (10, 44), (6.5, 62), (3.5, 62)]), "blouse")        # 블라우스 앞섶
        c.fill(lambda p: poly(p, [(1.5, 44), (7, 44), (4.2, 48.5)]), "skin")                    # 목
        for y in (63.5, 68):                                                                    # 카디건 단추
            c.fill(lambda p, y=y: ell(p, 5, y, 1.3, 1.3), "knitH")
        c.fill(lambda p: caps(p, -1, 46, -4.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.2, 55, 5.6, 7), "card")


def _head(c, k):
    def crown(p):                        # 가르마 없이 내린 생머리의 윗부분
        p.moveTo(-17, 8)
        p.quadTo(4, -4, 23, 9)
        p.quadTo(27, 16, 25, 24)
        p.lineTo(-20, 24)
        p.quadTo(-23, 14, -17, 8)
        p.closeSubpath()

    def fringe(p):                       # 옆으로 넘긴 앞머리와 귀를 덮는 옆머리
        p.moveTo(-17, 14)
        p.quadTo(5, 1, 25, 14)
        p.lineTo(25, 18)
        p.quadTo(12, 13, 2, 18)
        p.lineTo(-8, 23)
        p.lineTo(-10, 38)
        p.lineTo(-17, 37)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(crown, "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        c.fill(lambda p: caps(p, -5, 6, 9, 4, 2.2), "hairH")


def _stick(c, k):
    """두 손이 쥔 봉 자리의 지시봉: 밝은 나무색, 앞 끝에 흰 분필."""
    c.fill(lambda p: caps(p, *_along(k.tail, k.tip, 0.04), *k.tip, 2.6), "stick")
    c.fill(lambda p: caps(p, *_along(k.tail, k.tip, 0.9), *k.tip, 2.8), "chalk")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 7.8)
        caps(p, *k.el_f, *k.fh, 7.3)
    c.shade(arm, "knit", "knitS", 2, -1.5)


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("hairL", _hair_back),
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("knitL", _back_arm),
    Part("bookL", _book),
    Part("knitL", _torso),
    Part("hairL", _head, face=True),
    Part("stickL", _stick),
    Part("skinL", _back_hand),
    Part("knitL", _front_arm),
    Part("skinL", _front_hand),
    Part("bookL", _book_front),          # 내려치는 책은 맨 앞(앞팔에 가리지 않게)
)

LOOK = Look(PAL, PARTS, FACE)
