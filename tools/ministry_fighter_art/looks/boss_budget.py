"""기획예산처 · 진화 겉모습(최종 보스, 진화 보스 설계 6.2. 사용자 승인 전).

기획처 그 사람이 진짜 실력을 드러낸 모습: 더 부풀어 오른 곱슬 파마(짙은 갈색), 붉은 눈, 흰 깃 위로 붉은 테를 두른
숯빛 긴 코트(무릎 아래까지, 은 단추), 은 어깨 갑옷과 은 팔 보호대, 회색 바지와 은빛 구두. 두 손으로 드는 몸보다 긴
빨간 펜 창(흰 뚜껑·은 펜촉)과 앞팔의 붉은 테 계산기 방패, 등 뒤에 떠 있는 체크 리본. 몸 둘레에 은은한 붉은 점(아우라,
raster.Look.aura)과 떠오르는 알갱이 셋. 불꽃 모양은 그리지 않는다(사용자 2026-11-15).
대표 그림 reference/boss_budget.png를 따른다. 악당·괴물처럼 그리지 않는다(진화 보스 설계 2절).
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#b3182a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f6cfa8", "skinS": "#dc9a70", "skinL": "#8f5536", "blush": "#f59a8a", "mouth": "#a8433a",
    "hair": "#5a3a2a", "hairS": "#3a2419", "hairH": "#7e5642", "hairL": "#1c120d",
    "coat": "#3e3f48", "coatS": "#2a2b32", "coatH": "#5a5c68", "coatL": "#121318",
    "trim": "#d42a2a", "collar": "#f2f2ee",
    "silver": "#d4d9e2", "silverS": "#9aa2b0", "silverL": "#4c535f",
    "pant": "#80858f", "pantS": "#5f646e", "pantL": "#33363e",
    "pen": "#e0302c", "penS": "#a3201d", "penL": "#5e1612", "cap": "#f4f4f4", "nib": "#b8bec8",
    "calc": "#4e5562", "calcS": "#363c46", "calcL": "#1c2027", "lcd": "#a9dba0", "key": "#e4e8ee",
    "ribbon": "#e8323a", "ribbonS": "#a81e26", "ribbonL": "#5a0e12",
    "aura": "#f0a3a8",
}

# 매서운 눈(붉은 눈)·바깥이 올라간 눈썹·작게 다문 입. 키가 커도 몸 비율은 같다.
GIRTH, LIMB = 1.0, 1.0           # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="arched", mouth="small")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _sparks(k) -> list:
    """머리 위·어깨 둘레에 떠오르는 알갱이 셋(몸짓 sw를 따라 위아래로 조금 움직인다)."""
    lift = k.sw * 0.8
    return [(k.ux - 19, 30 + k.uy - lift), (k.ux + 26, 22 + k.uy + lift), (k.hx - 6, -6 + k.hy - lift)]


def _ribbons(c, k):
    """등 뒤에 떠 있는 체크 리본 둘(몸 뒤로 휘어 오른 ✓ 모양)."""
    for y, size in ((50, 0.85), (70, 0.72)):
        def check(p, y=y + k.uy, size=size):
            x = k.ux - 22                # 벽에 붙어도 화면 안(46칸에서 몸 뒤 17도트까지, 테·아우라 점 포함)
            p.moveTo(x - 8 * size, y)
            p.lineTo(x - 2 * size, y + 6 * size)
            p.lineTo(x + 12 * size, y - 10 * size)
            p.lineTo(x + 10 * size, y - 13 * size)
            p.lineTo(x - 2 * size, y + 1 * size)
            p.lineTo(x - 6 * size, y - 3 * size)
            p.closeSubpath()
        c.shade(check, "ribbon", "ribbonS", 1, -1)


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 9.5)
        caps(p, *k.kn_b, *k.an_b, 9)
    c.shade(leg, "pantS", "pantL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4, k.an_b[1] + 3, 6), "silverS", "silverL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 6.5, k.an_f[1] + 3, 6),
            "silver", "silverS", 0, -2)


def _back_arm(c, k):
    def arm(p):
        caps(p, *k.sh_b, *k.el_b, 7.2)
        caps(p, *k.el_b, *k.bh, 6.8)
    c.fill(arm, "coatS")
    c.fill(lambda p: caps(p, *_along(k.el_b, k.bh, 0.4), *_along(k.el_b, k.bh, 0.8), 7.6), "silverS")


def _coat(c, k):
    """숯빛 긴 코트: 어깨에서 무릎 아래까지, 붉은 테, 은 단추. 아랫자락은 두 다리 사이를 따라 벌어진다."""
    hem = 86 + k.uy * 0.5
    spread = (k.an_f[0] - k.an_b[0]) * 0.25

    def coat(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(13 + spread, hem)
        p.lineTo(-12.5 - spread, hem)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy * 0.5), c.widened(0, GIRTH):
        c.shade(coat, "coat", "coatS", 3.5, -2)
        c.fill(lambda p: p.addRect(-12.5 - spread, hem - 2.2, 25.5 + 2 * spread, 2.2), "trim")   # 아랫단 붉은 테
        c.fill(lambda p: caps(p, 5.5, 47, 5.5 + spread * 0.4, hem - 2, 1.4), "trim")           # 여밈 붉은 테
        for y in (54, 61, 68, 75):                                                            # 은 단추
            c.fill(lambda p, y=y: ell(p, 8.3, y, 1.3, 1.3), "silver")
        c.fill(lambda p: poly(p, [(-1, 42), (9, 42), (6, 49), (4, 46), (2, 49)]), "collar")   # 흰 깃
        c.fill(lambda p: poly(p, [(-3, 44), (1.5, 44), (3.5, 51), (-0.5, 50)]), "trim")       # 붉은 옷깃


def _head(c, k):
    def perm(p):                         # 더 부풀어 오른 곱슬 파마: 귀를 덮고 턱선 아래까지
        p.moveTo(-17, 2)
        p.quadTo(4, -10, 25, 4)
        p.quadTo(32, 14, 28, 28)
        p.lineTo(24, 36)
        p.quadTo(4, 46, -16, 43)
        p.quadTo(-30, 36, -27, 20)
        p.quadTo(-25, 6, -17, 2)
        p.closeSubpath()

    def fringe(p):
        p.moveTo(-18, 13)
        p.quadTo(4, -3, 26, 13)
        for point in ((26, 19.5), (19, 16.5), (13, 20.5), (7, 16.5), (1, 20.5), (-5, 17.5), (-10, 24),
                      (-13, 33), (-20, 30)):
            p.lineTo(*point)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(perm, "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(fringe, "hair")
        for x, y in ((-14, 6.5), (-4, 0.5), (8, 0.5), (19, 6), (26, 18), (-24, 22)):        # 곱슬 결
            c.fill(lambda p, x=x, y=y: ell(p, x, y, 3.4, 2.4), "hairH")


def _pauldrons(c, k):
    """은 어깨 갑옷 둘(붉은 테)."""
    for shoulder, dark in ((k.sh_b, True), (k.sh_f, False)):
        x, y = shoulder
        c.shade(lambda p, x=x, y=y: p.addRoundedRect(x - 7, y - 6.5, 14, 8, 3, 3),
                "silverS" if dark else "silver", "silverL" if dark else "silverS", 1, -1)
        c.fill(lambda p, x=x, y=y: p.addRect(x - 7, y + 0.2, 14, 1.3), "trim")


def _pen(c, k):
    """몸보다 긴 빨간 펜 창: 뒤 끝은 흰 뚜껑(클립), 앞 끝은 은 펜촉."""
    tail, tip = _along(k.tail, k.tip, 0.2), _along(k.tail, k.tip, 1.0)    # 벽에 붙어 휘둘러도 화면 안
    c.shade(lambda p: caps(p, *tail, *tip, 4.8), "pen", "penS", 1.2, -1.2)
    c.fill(lambda p: caps(p, *tail, *_along(tail, tip, 0.18), 5), "cap")
    c.fill(lambda p: caps(p, *_along(tail, tip, 0.18), *_along(tail, tip, 0.21), 5), "penS")
    c.fill(lambda p: caps(p, *_along(tail, tip, 0.9), *tip, 3.2), "nib")


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    def arm(p):
        caps(p, *k.sh_f, *k.el_f, 7.6)
        caps(p, *k.el_f, *k.fh, 7.2)
    c.shade(arm, "coat", "coatS", 2, -1.5)


def _calculator(c, k):
    """앞팔에 끼운 붉은 테 계산기 방패(바탕보다 조금 크다)."""
    middle = _along(k.el_f, k.fh, 0.4)
    angle = math.atan2(k.fh[1] - k.el_f[1], k.fh[0] - k.el_f[0])
    with c.moved(middle[0], middle[1], angle):
        c.fill(lambda p: p.addRoundedRect(-10, -12, 20, 24, 3, 3), "trim")
        c.shade(lambda p: p.addRoundedRect(-8.5, -10.5, 17, 21, 2.5, 2.5), "calc", "calcS", 1.4, -1.4)
        c.fill(lambda p: p.addRect(-6, -8, 12, 5), "lcd")
        for row in range(3):
            for column in range(3):
                c.fill(lambda p, x=-6 + column * 4.4, y=-1 + row * 3.8: p.addRect(x, y, 3, 2.8), "key")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("ribbonL", _ribbons),
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("coatL", _back_arm),
    Part("coatL", _coat),
    Part("silverL", _pauldrons),
    Part("hairL", _head, face=True),
    Part("penL", _pen),
    Part("skinL", _back_hand),
    Part("coatL", _front_arm),
    Part("calcL", _calculator),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE, aura="aura", aura_points=_sparks)
