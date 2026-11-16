"""산업통상부 겉모습(2026-11-15 사용자 승인. 설계 5절·13절, 4단계 3묶음).

청년 남성 직원. 헝클어진 갈색 머리, 소매를 걷은 와인색 작업 점퍼와 흰 티, 베이지 작업 바지, 갈색 안전화, 목에 건
공무원증. 두 손으로 드는 큰 은색 렌치(앞 끝이 벌린 입, 뒤 끝이 고리). 장비 자세를 쓴다(봉 자리에 렌치). 빠른 연타형.
설계 5절 씨앗의 컨테이너는 그리지 않고 기술 이름('선적 완료')으로만 남긴다.
겉모습은 대표 일러스트(reference/industry.png)를 따른다. 기관 로고·정부 상징은 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#3a2418", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f8cfa6", "skinS": "#e09b6e", "skinL": "#94573a", "blush": "#ff9e8f", "mouth": "#9a3a32",
    "hair": "#8c4c22", "hairS": "#663414", "hairH": "#b26c38", "hairL": "#2c1406",
    "jacket": "#a02c3c", "jacketS": "#78202d", "jacketH": "#c04858", "jacketL": "#3a0a12",
    "tee": "#f3f3ef", "teeS": "#c8ccd2",
    "pant": "#d5bb8e", "pantS": "#ae9568", "pantL": "#5a4a2c",
    "boot": "#8c4b25", "bootS": "#603116", "bootL": "#25110a",
    "metal": "#d4d9df", "metalS": "#9ba3ae", "metalH": "#f4f6f8", "metalL": "#3e444d",
    "card": "#e8f0ff", "cord": "#2b3a55",
}

# 몸 다양화(설계 6절): 날렵한 몸(몸통 조금 좁게, 팔다리 가늘게). 기본 눈·진한 눈썹·넓은 입(자신만만한 웃음).
GIRTH, LIMB = 0.95, 0.92         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="tall", brow="thick", brow_color="hairS", mouth="wide")
GRIP_BACK = 19                   # 렌치 자루 뒤끝(봉 뒤끝에서 앞으로, 뒷손이 쥔 자리 5 뒤)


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
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 5, k.an_b[1] + 3, 7), "bootS", "bootL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7.5, k.an_f[1] + 3, 7),
            "boot", "bootS", 0, -2)


def _arm(c, shoulder, elbow, hand, cloth: str, dark: str, skin: str) -> None:
    """걷은 소매: 팔꿈치까지 점퍼(팔꿈치에 걷어 올린 주름), 그 아래는 맨팔."""
    c.fill(lambda p: caps(p, *elbow, *_along(elbow, hand, 0.85), 6.4), skin)
    c.shade(lambda p: caps(p, *shoulder, *_along(shoulder, elbow, 0.86), 8), cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(shoulder, elbow, 0.78), *_along(shoulder, elbow, 1.02), 8.6), dark)


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "jacketS", "jacketL", "skinS")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(12, 70)
        p.lineTo(-11, 70)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.fill(lambda p: poly(p, [(-11, 66), (12, 66), (11.5, 72), (-10.5, 72)]), "teeS")       # 점퍼 아래 티 자락
        c.shade(jacket, "jacket", "jacketS", 3.5, -2)
        c.fill(lambda p: poly(p, [(0.5, 44), (9.5, 44), (7.5, 70), (2.5, 70)]), "tee")          # 열린 앞섶 사이 흰 티
        c.fill(lambda p: poly(p, [(2, 44), (8, 44), (5, 48)]), "skin")                          # 목
        c.fill(lambda p: poly(p, [(-1.5, 43), (2.5, 43), (2.5, 49), (-1, 47)]), "jacketH")      # 점퍼 깃
        c.fill(lambda p: p.addRect(-9.5, 50, 5.5, 4.2), "jacketS")                              # 가슴 주머니 덮개
        c.fill(lambda p: caps(p, 1, 46, -2.5, 56, 1.3), "cord")
        c.fill(lambda p: p.addRect(-5.8, 56, 5.4, 6.4), "card")


def _head(c, k):
    def mop(p):                          # 헝클어진 갈색 머리(뻗친 끝 여럿)
        p.moveTo(-20, 26)
        for point in ((-23, 17), (-19, 15), (-21, 7), (-13, 7), (-12, 0), (-4, 3), (1, -3), (6, 3), (13, 0),
                      (14, 6), (22, 5), (21, 12), (26, 15), (22.5, 19), (20, 21)):
            p.lineTo(*point)
        p.lineTo(-13, 24)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(mop, "hair", "hairS", 2.5, -2.5)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, [(-12, 13), (0, 11), (10, 12), (20, 15.5), (23, 21), (16, 18), (12, 21),
                                  (8, 17.5), (2, 20.5), (-4, 18), (-10, 24), (-13, 32), (-17, 30)]), "hair")
        c.fill(lambda p: caps(p, -7, 7, 6, 4.5, 2), "hairH")


def _wrench(c, k):
    """큰 은색 렌치: 자루는 두 손 사이를 지나고 앞 끝은 벌린 입, 뒤 끝은 고리."""
    angle = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    grip = (k.tail[0] + math.cos(angle) * GRIP_BACK, k.tail[1] + math.sin(angle) * GRIP_BACK)
    c.shade(lambda p: caps(p, *grip, *_along(k.tail, k.tip, 0.9), 3.6), "metal", "metalS", 0.7, -0.7)
    c.shade(lambda p: ell(p, grip[0], grip[1], 3.4, 3.4), "metal", "metalS", 0.6, -0.6)
    c.fill(lambda p: ell(p, grip[0], grip[1], 1.2, 1.2), "metalL")                              # 고리 구멍
    def head(p):                         # 둥근 머리와 앞으로 벌린 두 갈래(사이는 비어 바탕이 보인다)
        ell(p, -2, 0, 5.4, 5.4)
        poly(p, [(-2, -5.4), (5, -7.8), (9.2, -6.4), (8.6, -3), (2.6, -2.8)])
        poly(p, [(-2, 5.4), (5, 7.8), (9.2, 6.4), (8.6, 3), (2.6, 2.8)])
    with c.moved(k.tip[0], k.tip[1], angle):
        c.shade(head, "metal", "metalS", 1, -1)
        c.fill(lambda p: caps(p, -5, -2.8, -1.5, -4.4, 1.4), "metalH")                          # 윤기


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.2, 4.2), "skinS")


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "jacket", "jacketS", "skin")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.3, 4.3), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("jacketL", _back_arm),
    Part("jacketL", _torso),
    Part("hairL", _head, face=True),
    Part("metalL", _wrench),
    Part("skinL", _back_hand),
    Part("jacketL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
