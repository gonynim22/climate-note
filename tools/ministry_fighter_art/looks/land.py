"""국토교통부 겉모습(2026-11-15 사용자 승인. 설계 5절·13절, 4단계 3묶음).

중년 남성 직원. 짧게 뻗친 검은 스포츠 머리와 옆머리의 흰머리 몇 가닥, 선글라스(명단에서 한 명), 흰 반사띠 두 줄을 두른
청회색 점퍼와 흰 셔츠 깃, 검은 바지와 구두, 목에 건 공무원증. 두 손으로 창처럼 드는 은회색 기둥 끝의 파란 둥근 표지판
(흰 화살표, 글자 없음). 장비 자세를 쓴다(봉 자리에 표지판 기둥). 돌진형.
겉모습은 대표 일러스트(reference/land.png)를 따른다. 기관 로고·정부 상징·표지판 글자는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art import rig
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f4c79c", "skinS": "#d98f60", "skinL": "#8c5132", "blush": "#f39383", "mouth": "#a8433a",
    "hair": "#23242b", "hairS": "#131419", "hairH": "#9a9ea8", "hairL": "#050507",
    "lens": "#0a0b10",              # 선글라스 알: 머리에 칠하는 어떤 색보다 어둡다(섞인 가장자리 칸이 알 색으로 맞춰지지 않게)
    "jacket": "#3e4d7a", "jacketS": "#2c385b", "jacketH": "#5a6d9f", "jacketL": "#101830",
    "stripe": "#eef1f5", "collar": "#f5f6f8",
    "pant": "#2a2b31", "pantS": "#1b1c21", "pantL": "#08080a",
    "shoe": "#1d1e23", "shoeS": "#0f1013", "shoeL": "#020203",
    "pole": "#bcc2cb", "poleS": "#8a929e", "poleL": "#3c424b",
    "sign": "#2462d2", "signS": "#1a4aa3", "signL": "#0a2052",
    "card": "#e8f0ff", "cord": "#2f5fc4",
}

# 몸 다양화(설계 6절): 큰 몸(어깨 넓게). 동그란 눈(선글라스 아래)·화난 눈썹·웃는 입(여유 있는 웃음)·코·선글라스.
GIRTH, LIMB = 1.14, 1.08         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="round", brow="angry", brow_color="hairS", mouth="smile", nose=True, blush=False,
                  eyewear="sunglasses")
POLE_BACK = 18                   # 기둥 뒤끝(봉 뒤끝에서 앞으로, 쥔 자리 6 뒤). 39칸에서 벽에 붙어도 화면 안이게 짧게 끊는다
_REST = rig.solve(rig.Pose(), n=36, tick=0, vel=0, angle=0)
REST_TILT = math.atan2(_REST.tip[1] - _REST.tail[1], _REST.tip[0] - _REST.tail[0])   # 서 있을 때 기둥 기울기


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _back_leg(c, k):
    def leg(p):
        caps(p, *k.hip_b, *k.kn_b, 10)
        caps(p, *k.kn_b, *k.an_b, 9.5)
    c.shade(leg, "pantS", "pantL", 2, -1)
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 5, k.an_b[1] + 3, 6.5), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10.5)
        caps(p, *k.kn_f, *k.an_f, 10)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7, k.an_f[1] + 3, 6.5),
            "shoe", "shoeS", 0, -2)


def _sleeve(c, shoulder, elbow, hand, cloth: str, dark: str) -> None:
    def arm(p):
        caps(p, *shoulder, *elbow, 8.4)
        caps(p, *elbow, *_along(elbow, hand, 0.8), 7.8)
    c.shade(arm, cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(shoulder, elbow, 0.3), *_along(shoulder, elbow, 0.42), 8.6), "stripe")


def _back_arm(c, k):
    _sleeve(c, k.sh_b, k.el_b, k.bh, "jacketS", "jacketL")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-11, 44)
        p.lineTo(11, 44)
        p.quadTo(15, 45, 15, 51)
        p.lineTo(13, 72)
        p.lineTo(-12, 72)
        p.lineTo(-14, 51)
        p.quadTo(-14, 45, -11, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(jacket, "jacket", "jacketS", 3.5, -2)
        c.fill(lambda p: poly(p, [(1, 44), (9, 44), (5, 50)]), "collar")                        # 흰 셔츠 깃
        c.fill(lambda p: poly(p, [(3, 44), (7, 44), (5, 47)]), "skin")                          # 목
        for y in (52, 57):                                                                      # 흰 반사띠 두 줄
            c.fill(lambda p, y=y: poly(p, [(-13.8, y), (14.6, y), (14.4, y + 2.2), (-13.6, y + 2.2)]), "stripe")
        c.fill(lambda p: poly(p, [(-12.2, 69), (13.2, 69), (13, 72), (-12, 72)]), "jacketS")    # 골지 밑단
        c.fill(lambda p: caps(p, 1, 46, -3.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-7, 59.5, 5.6, 6.6), "card")                                 # 띠 아래 공무원증


def _head(c, k):
    def crown(p):                        # 짧게 뻗친 스포츠 머리
        p.moveTo(-19, 22)
        for point in ((-21, 12), (-16, 9), (-15, 3), (-8, 4), (-4, -1), (2, 3), (8, -1), (11, 4), (18, 2),
                      (19, 8), (24, 9), (22.5, 17), (21, 20)):
            p.lineTo(*point)
        p.lineTo(-12, 22)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(crown, "hair", "hairS", 2.5, -2.5)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, [(-12, 13), (-3, 11.5), (12, 13.5), (22, 16), (22, 19.5), (10, 17),
                                  (-2, 18.5), (-10, 23), (-12, 30), (-16, 28)]), "hair")        # 앞머리·옆머리
        c.fill(lambda p: caps(p, -13, 17, -11.5, 26, 2.4), "hairH")                             # 옆머리 흰머리
        c.fill(lambda p: caps(p, -16, 12, -10, 8.5, 2.2), "hairH")


def _sign_shape(c, k):
    """은회색 기둥 끝의 파란 둥근 표지판(흰 테두리, 흰 화살표). 화살표는 서 있을 때 앞을 가리키고 기둥이 기운 만큼만
    함께 돈다(k.ang는 기후부 바람개비가 도는 값이라 쓰지 않는다)."""
    tilt = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    start = (k.tail[0] + math.cos(tilt) * POLE_BACK, k.tail[1] + math.sin(tilt) * POLE_BACK)
    c.shade(lambda p: caps(p, *start, *_along(k.tail, k.tip, 0.93), 2.8), "pole", "poleS", 0.6, -0.6)
    c.fill(lambda p: ell(p, k.tip[0], k.tip[1], 9.6, 9.6), "white")
    c.shade(lambda p: ell(p, k.tip[0], k.tip[1], 8.3, 8.3), "sign", "signS", 1.2, -1.2)
    with c.moved(k.tip[0], k.tip[1], tilt - REST_TILT):
        c.fill(lambda p: poly(p, [(-5, -1.4), (0.8, -1.4), (0.8, -4.2), (5.6, 0), (0.8, 4.2), (0.8, 1.4),
                                  (-5, 1.4)]), "white")


def _shouldered(k) -> bool:
    """표지판이 몸 뒤로 넘어가 있다(어깨에 멘 대기 자세): 머리 뒤에 그린다."""
    return k.tip[0] < k.hx


def _sign_behind(c, k):
    if _shouldered(k):
        _sign_shape(c, k)


def _sign(c, k):
    if not _shouldered(k):
        _sign_shape(c, k)


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.6, 4.6), "skinS")


def _front_arm(c, k):
    _sleeve(c, k.sh_f, k.el_f, k.fh, "jacket", "jacketS")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.7, 4.7), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("jacketL", _back_arm),
    Part("jacketL", _torso),
    Part("signL", _sign_behind),         # 어깨에 멘 표지판은 머리 뒤
    Part("hairL", _head, face=True),
    Part("signL", _sign),
    Part("skinL", _back_hand),
    Part("jacketL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
