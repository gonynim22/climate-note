"""해양수산부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절, 4단계 4묶음).

노년 남성 직원(폭풍을 웃어넘긴 늙은 선장). 흰 수염·흰 눈썹, 남색 털모자, 천 안대(흉터 없음, 명단에서 한 명), 크림색
꽈배기 스웨터, 초록 방수 바지, 검은 장화, 목에 건 출입증. 두 손으로 드는 나무 노(날이 앞 끝), 노 뒤끝에 부표 달린 그물
꾸러미가 매달려 있다. 장비 자세를 쓴다(봉 자리에 노). 잡기형.
노를 두 어깨 높이에 가로로 걸친 대기 자세에서는 노를 머리 뒤에 그린다(국토부 표지판처럼). 노 뒤끝은 국토부 기둥처럼
짧게 끊어 벽에 붙어도 그물이 화면 안이게 한다. 그물은 노 기울기와 무관하게 아래로 늘어진다.
자세 값 cast가 0보다 크면 노 날 끝에 펼친 그물을 그린다(던진 그물, 크기는 cast에 비례). cast가 0.5 이상이면 뒤끝의
그물 꾸러미는 던진 것이라 그리지 않는다(4묶음 계획 과제 4).
겉모습은 대표 일러스트(reference/ocean.png)를 따른다. 선장 제복·계급장·기관 로고·글자는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#2a2420", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f2c19c", "skinS": "#d6916a", "skinL": "#8a5233", "blush": "#f2938a", "mouth": "#9e3436",
    "beard": "#f4f4f1", "beardS": "#c6cad1", "beardL": "#666b75",
    "hat": "#2c3a66", "hatS": "#1c2747", "hatH": "#45598f", "hatL": "#0a0f22",
    "knit": "#efe2c2", "knitS": "#cbb88f", "knitH": "#fbf4df", "knitL": "#6c5b38",
    "wader": "#2f6b52", "waderS": "#1f4c3a", "waderH": "#4d8e72", "waderL": "#0a2217",
    "boot": "#1e1f24", "bootS": "#0f1013", "bootL": "#020203",
    "oar": "#a8663a", "oarS": "#7a4524", "oarH": "#c98a52", "oarL": "#3a1c0a",
    "rope": "#e6d3a8", "ropeS": "#b29766", "buoy": "#ff7a2e",
    "card": "#e8f0ff", "cord": "#2b3f7a",
}

# 몸 다양화(설계 6절): 큰 몸(몸통 넓게, 팔다리 조금 굵게). 웃어 감긴 눈·진한 흰 눈썹·넓게 벌린 입·코·주름·안대.
GIRTH, LIMB = 1.16, 1.08         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sleepy", brow="thick", brow_color="beard", mouth="wide", nose=True, wrinkle=True,
                  eyewear="eyepatch")
OAR_BACK = 18                    # 노 뒤끝(봉 뒤끝에서 앞으로, 뒷손 6 뒤). 벽에 붙어도 그물이 화면 안이게 짧게 끊는다
BLADE = 17                       # 노 날 길이(앞 끝에서 뒤로)
NET_LOW = 79                     # 그물 꾸러미 위 끝의 가장 낮은 자리(아래 끝이 땅 위 96)


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, boot: str, boot_dark: str) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.5)
    c.shade(leg, cloth, dark, 2, -1)
    c.shade(lambda p: caps(p, *_along(knee, ankle, 0.45), ankle[0], ankle[1] + 2, width + 0.6), boot, boot_dark,
            1, -1)                                                                              # 긴 장화 목
    c.shade(lambda p: caps(p, ankle[0] - 4.5, ankle[1] + 3, ankle[0] + 7, ankle[1] + 3, 7), boot, boot_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 10.5, "waderS", "waderL", "bootS", "bootL")


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 11, "wader", "waderS", "boot", "bootS")


def _sleeve(c, shoulder, elbow, hand, cloth: str, dark: str) -> None:
    def arm(p):
        caps(p, *shoulder, *elbow, 9.4)
        caps(p, *elbow, *_along(elbow, hand, 0.78), 8.6)
    c.shade(arm, cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.66), *_along(elbow, hand, 0.8), 9), dark)        # 골지 소맷단


def _back_arm(c, k):
    _sleeve(c, k.sh_b, k.el_b, k.bh, "knitS", "knitL")


def _torso(c, k):
    def sweater(p):
        p.moveTo(-11, 44)
        p.lineTo(11, 44)
        p.quadTo(15.5, 45, 15.5, 51)
        p.lineTo(14, 72)
        p.lineTo(-13, 72)
        p.lineTo(-14.5, 51)
        p.quadTo(-14.5, 45, -11, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(sweater, "knit", "knitS", 3.5, -2)
        for x in (-7, 1.5, 9):                                                                  # 꽈배기 무늬
            c.fill(lambda p, x=x: caps(p, x, 50, x, 66, 1.3), "knitS")
            for y in (52, 57, 62):
                c.fill(lambda p, x=x, y=y: caps(p, x - 1.2, y, x + 1.2, y + 2, 1), "knitH")
        c.fill(lambda p: poly(p, [(-13, 68), (14.2, 68), (14, 72), (-13, 72)]), "knitS")        # 골지 밑단
        c.fill(lambda p: caps(p, -3, 46, 1, 54, 1.3), "cord")
        c.fill(lambda p: p.addRect(-2, 54, 5.6, 6.4), "card")


def _head(c, k):
    """남색 털모자, 모자 아래 흰 머리, 흰 수염(입 둘레를 덮고 가슴까지)."""
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, -15, 30, 6, 7), "beard", "beardS", 1, -1)                       # 뒤통수 흰 머리
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")

        def beard(p):
            p.moveTo(-3, 31)
            p.quadTo(-6, 46, 2, 53)
            p.quadTo(10, 58, 18, 50)
            p.quadTo(24, 42, 22, 31)
            p.quadTo(19, 36, 14, 36.5)
            p.lineTo(4, 36.5)
            p.quadTo(-1, 36, -3, 31)
            p.closeSubpath()
        c.shade(beard, "beard", "beardS", 1.5, -1.5)
        c.fill(lambda p: caps(p, 3, 38, 16, 38, 3), "beard")                                    # 콧수염
        c.fill(lambda p: caps(p, -11, 24, -9, 34, 4), "beard")                                  # 옆머리

        def beanie(p):
            p.moveTo(-17, 22)
            p.quadTo(-15, 0, 4, -1)
            p.quadTo(24, 0, 24, 18)
            p.closeSubpath()
        c.shade(beanie, "hat", "hatS", 2, -2)
        c.shade(lambda p: poly(p, [(-18, 17), (24, 13.5), (25, 21), (-17, 24)]), "hatH", "hat", 0, -1)   # 접은 챙
        for x in (-12, -5, 2, 9, 16):                                                           # 챙의 골지
            c.fill(lambda p, x=x: caps(p, x, 16.5 - (x + 18) * 0.08, x, 22 - (x + 18) * 0.08, 1), "hatS")


def _oar_shape(c, k):
    """나무 노(앞 끝이 날, 뒤끝 손잡이 혹)와 뒤끝에 매달린 그물 꾸러미·부표 둘(아래로 늘어진다)."""
    tilt = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    back = (k.tail[0] + math.cos(tilt) * OAR_BACK, k.tail[1] + math.sin(tilt) * OAR_BACK)
    neck = (k.tip[0] - math.cos(tilt) * BLADE, k.tip[1] - math.sin(tilt) * BLADE)
    c.shade(lambda p: caps(p, *back, *neck, 2.8), "oar", "oarS", 0.6, -0.6)
    c.fill(lambda p: ell(p, back[0], back[1], 1.9, 1.9), "oarS")                                # 손잡이 혹
    with c.moved(k.tip[0], k.tip[1], tilt):
        c.shade(lambda p: poly(p, [(-BLADE, -1.4), (-11, -4.4), (-1.2, -4.8), (0, -3), (0, 3), (-1.2, 4.8),
                                   (-11, 4.4), (-BLADE, 1.4)]), "oar", "oarS", 0, 1.2)
        c.fill(lambda p: caps(p, -BLADE + 3, -1, -2, -2.2, 1), "oarH")                            # 날의 나뭇결
    if k.cast > 0.01:
        _cast_net(c, k)
    if k.cast >= 0.5:
        return
    x, y = back[0], min(back[1], NET_LOW)                                                       # 노가 낮으면 그물은 땅에 얹힌다
    c.fill(lambda p: caps(p, *back, x - 0.5, y + 4, 1.2), "rope")                               # 매단 밧줄
    c.shade(lambda p: poly(p, [(x - 1.5, y + 3.5), (x + 3, y + 5), (x + 4.5, y + 11), (x + 1.5, y + 17),
                               (x - 4, y + 17), (x - 6.5, y + 11), (x - 5, y + 5)]), "rope", "ropeS", 0.8, -0.8)
    for dx in (-3.5, 0.5):                                                                      # 그물코
        c.fill(lambda p, dx=dx: caps(p, x + dx, y + 6, x + dx + 2.5, y + 15, 0.8), "ropeS")
    c.fill(lambda p: ell(p, x - 3, y + 12, 2.6, 2.6), "buoy")
    c.fill(lambda p: ell(p, x + 1.8, y + 14.5, 2.4, 2.4), "buoy")
    c.fill(lambda p: caps(p, x - 5.4, y + 12, x - 0.6, y + 12, 1), "white")                       # 부표 흰 띠
    c.fill(lambda p: caps(p, x - 0.4, y + 14.5, x + 4, y + 14.5, 1), "white")


def _cast_net(c, k) -> None:
    """노 날 끝에서 앞·아래로 펼친 그물(밧줄 빛 그물코, 가장자리 부표 둘). 땅 밑으로 들어가지 않는다."""
    size = k.cast
    x, y = k.tip
    rim = [(x + 3 * size, y - 7 * size), (x + 15 * size, y - 3 * size), (x + 17 * size, y + 9 * size),
           (x + 9 * size, y + 17 * size), (x - 2 * size, y + 13 * size)]
    rim = [(px, min(py, 96)) for px, py in rim]
    c.shade(lambda p: poly(p, [(x, y)] + rim), "rope", "ropeS", 0.8, -0.8)
    for (ax, ay), (bx, by) in zip(rim, rim[2:]):                                                # 그물코
        c.fill(lambda p, ax=ax, ay=ay, bx=bx, by=by: caps(p, ax, ay, bx, by, 0.8), "ropeS")
    for px, py in (rim[1], rim[3]):
        c.fill(lambda p, px=px, py=py: ell(p, px, py, 2.3 * max(0.6, size), 2.3 * max(0.6, size)), "buoy")


def _shouldered(k) -> bool:
    """노를 두 어깨 높이에 가로로 걸쳤다(대기): 두 손이 몸 양쪽 어깨 높이에 있고 노가 거의 수평이다. 머리 뒤에 그린다."""
    level = abs(k.tip[1] - k.tail[1]) < 0.12 * abs(k.tip[0] - k.tail[0])
    return level and k.bh[0] < k.ux - 6 and k.fh[0] > k.ux + 6 and max(k.bh[1], k.fh[1]) < 56 + k.uy


def _oar_behind(c, k):
    if _shouldered(k):
        _oar_shape(c, k)


def _oar(c, k):
    if not _shouldered(k):
        _oar_shape(c, k)


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.9, 4.9), "skinS")


def _front_arm(c, k):
    _sleeve(c, k.sh_f, k.el_f, k.fh, "knit", "knitS")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 5, 5), "skin")


PARTS = (
    Part("waderL", _back_leg),
    Part("waderL", _front_leg),
    Part("knitL", _back_arm),
    Part("knitL", _torso),
    Part("oarL", _oar_behind),           # 어깨에 걸친 노는 머리 뒤
    Part("hatL", _head, face=True),
    Part("oarL", _oar),
    Part("skinL", _back_hand),
    Part("knitL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
