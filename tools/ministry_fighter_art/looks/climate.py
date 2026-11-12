"""기후에너지환경부 겉모습(사용자 승인 기준 캐릭터, 설계 5절).

청년 여성 주무관. 청록 바람막이 점퍼, 노란 머리띠와 날리는 끈, 높게 묶은 머리, 머리 위 새싹, 공무원증,
남색 바지와 흰 운동화, 바람개비 봉. 승인받은 겉모습·배색이므로 임의로 바꾸지 않는다(설계 13절).
부위는 뒤에서 앞 순서다. 좌표는 시안 character-motion.html의 PARTS와 같다.
"""
import math

from tools.ministry_fighter_art.raster import Look, Part, caps, ell, poly
from tools.ministry_fighter_art.rig import js_round

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff",
    "skin": "#ffd9b3", "skinS": "#eda77c", "skinL": "#9a5a3a", "blush": "#ff9e8f", "mouth": "#a8433a",
    "hair": "#5a3626", "hairS": "#3a211a", "hairH": "#8a5a3c", "hairL": "#2a1714",
    "teal": "#25a797", "tealS": "#177a78", "tealH": "#6fd9c4", "tealL": "#0e4f52",
    "yel": "#ffd84a", "yelS": "#e3a52c", "yelL": "#8a5a14",
    "navy": "#34477a", "navyS": "#222f55", "navyL": "#141c38",
    "shoe": "#f4f6f8", "shoeS": "#b5c2cc", "shoeL": "#5a6672",
    "wood": "#b9824a", "woodL": "#6b4423",
    "leaf": "#7ed06b", "leafS": "#4ba24f", "leafL": "#2c6b3a",
    "sky": "#6fc3f0", "org": "#ff9f4a", "pinL": "#3a4a6a", "card": "#e8f0ff",
}


def _ponytail(c, k):
    s = k.sw

    def shape(p):
        p.moveTo(-10, 7)
        p.cubicTo(-26, -1, -45 + s, 9, -46 + s, 31)
        p.cubicTo(-39 + s, 25, -29, 28, -16, 27)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(shape, "hair", "hairS", 2, -3)


def _ribbons(c, k):
    t = k.fl
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: poly(p, [(-19, 14), (-37 + t, 15), (-36 + t, 20), (-19, 19)]), "yel")
        c.fill(lambda p: poly(p, [(-19, 17), (-33 - t * 0.6, 26), (-30 - t * 0.6, 30), (-18, 21)]), "yelS")


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 9.5)
        caps(p, *k.kn_b, *k.an_b, 9)
    c.shade(leg, "navyS", "navyL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4, k.an_b[1] + 3, 6.5), "shoe", "shoeS", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "navy", "navyS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 6.5, k.an_f[1] + 3, 6.5),
            "shoe", "shoeS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7)
        caps(p, *k.el_b, *k.bh, 7)
    c.fill(arm, "tealS")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(14, 45, 14, 50)
        p.lineTo(12, 72)
        p.lineTo(-11, 72)
        p.lineTo(-13, 50)
        p.quadTo(-13, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy):
        c.shade(jacket, "teal", "tealS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-11.6, 68), (12.4, 68), (12, 72), (-11, 72)]), "tealS")     # 밑단
        c.fill(lambda p: caps(p, 4.5, 46, 5, 68, 2.2), "yel")                                   # 지퍼 줄
        c.fill(lambda p: poly(p, [(-1, 44), (10, 44), (5, 52)]), "white")                       # 깃
        c.fill(lambda p: p.addRect(-7, 55, 5.6, 7), "card")                                     # 공무원증


def _head(c, k):
    def fringe(p):
        p.moveTo(-15, 13)
        p.quadTo(4, 2, 23.5, 15)
        for point in ((23.5, 21), (19, 18), (15, 23.5), (10, 18), (5, 24), (0, 18), (-5, 24.5), (-9, 19),
                      (-13, 30), (-15.5, 39), (-20, 26)):
            p.lineTo(*point)
        p.closeSubpath()

    def band(p):
        p.moveTo(-21.5, 16)
        p.quadTo(2, 7, 24.5, 14)
        p.lineTo(24.5, 18.5)
        p.quadTo(2, 11.5, -21.5, 20.5)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, 0, 22, 22, 20.5), "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        c.fill(lambda p: caps(p, -7, 7.5, 9, 5.5, 3), "hairH")
        c.fill(band, "yel")


def _sprout(c, k):
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: caps(p, 3, 3, 3, -1, 1.8), "leafS")
        with c.moved(-1.5, -3, -0.6):
            c.fill(lambda p: ell(p, 0, 0, 5.2, 2.7), "leaf")
        with c.moved(7.5, -3.5, 0.6):
            c.fill(lambda p: ell(p, 0, 0, 5.2, 2.7), "leafS")


def _staff(c, k):
    c.fill(lambda p: caps(p, *k.tail, *k.tip, 3.2), "wood")


def _pinwheel(c, k):
    r = 15.5
    for index, color in enumerate(("yel", "leaf", "sky", "org")):
        with c.moved(k.tip[0], k.tip[1], k.ang + index * math.pi / 2):
            c.fill(lambda p: poly(p, [(0, 0), (r, 0), (r * 0.5, -r * 0.62)]), color)
    c.fill(lambda p: ell(p, k.tip[0], k.tip[1], 2.4, 2.4), "white")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 8)
        caps(p, *k.el_f, *k.fh, 7.5)
    c.shade(arm, "teal", "tealS", 2, -1.5)


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


def face(put, s: float, ox: int, oy: int, mood: str = "open") -> None:
    """눈·볼·입을 칸 수로 찍는다(두 눈의 폭이 달라지지 않게). (ox, oy)는 머리 기준점의 칸이다.

    표정: open(뜬 눈), shut(질끈 감은 눈), happy(웃는 눈과 벌린 입), tired(처진 눈과 땀방울).
    """
    ew, eh = max(1, js_round(4.2 * s)), max(2, js_round(7 * s))
    ey, e1, e2 = js_round(oy + 26.6 * s), js_round(ox + 0.4 * s), js_round(ox + 11.6 * s)
    lid = max(1, eh // 3)
    for ex in (e1, e2):
        if mood == "open":
            put(ex, ey, ew, eh, "eye")
            if ew >= 2:
                put(ex, ey, max(1, js_round(ew / 3)), max(1, js_round(eh / 4)), "white")
        else:                            # 감은 눈은 가로 한 줄: 웃으면 위, 질끈 감으면 가운데, 지치면 아래
            row = {"happy": 0, "shut": eh // 2, "tired": eh - lid}[mood]
            put(ex, ey + row, ew, lid, "eye")
        if s >= 0.48:
            put(ex - 1, ey - max(2, js_round(3 * s)), ew + 1, max(1, js_round(1.2 * s)), "hairS")
    bh, by = max(1, js_round(1.7 * s)), ey + eh + max(0, js_round(0.6 * s))
    if mood != "tired":
        put(e1 - max(1, js_round(1.6 * s)), by, ew, bh, "blush")
        put(e2 + max(1, js_round(1.2 * s)), by, ew, bh, "blush")
    mw, mh = max(2, js_round(3.6 * s)), max(1, js_round(1.8 * s))
    mx, my = js_round((e1 + e2 + ew) / 2 - mw / 2) + 1, by + bh + max(0, js_round(0.7 * s))
    if mood == "happy":
        put(mx - 1, my - 1, mw + 1, mh + 1, "mouth")
    else:
        put(mx, my, mw, mh, "mouth")
    if mood == "tired":                  # 관자놀이의 땀방울
        put(e2 + ew + max(1, js_round(4 * s)), ey - 1, 1, max(2, js_round(5 * s)), "sky")


PARTS = (
    Part("hairL", _ponytail),
    Part("yelL", _ribbons),
    Part("navyL", _back_leg),
    Part("navyL", _front_leg),
    Part("tealL", _back_arm),
    Part("tealL", _torso),
    Part("hairL", _head, face=True),
    Part("leafL", _sprout),
    Part("woodL", _staff),
    Part("pinL", _pinwheel),
    Part("skinL", _back_hand),
    Part("tealL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, face)
