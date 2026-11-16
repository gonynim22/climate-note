"""행정안전부 겉모습(2026-11-15 사용자 승인. 설계 5절·13절, 4단계 3묶음).

중년 남성 직원. 가르마 탄 숱 많은 검은 머리, 겨자색 바람막이와 흰 셔츠 깃, 갈색 바지, 검은 구두, 목에 건 공무원증.
앞손 하나로 드는 흰 확성기(나팔 끝이 봉 끝 자리, 안쪽 빨강), 뒷손은 빈손. 장비 자세를 쓴다(봉 자리에 확성기). 원거리형.
겉모습은 대표 일러스트(reference/interior.png)를 따른다. 민방위복·기관 로고·정부 상징·글자는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#3b2a20", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f3c9a0", "skinS": "#d99266", "skinL": "#8c5334", "blush": "#f39686", "mouth": "#9e3832",
    "hair": "#28272d", "hairS": "#15141a", "hairH": "#4d4b56", "hairL": "#060608",
    "jacket": "#e1a82a", "jacketS": "#b98318", "jacketH": "#f2c75a", "jacketL": "#583c06",
    "collar": "#f6f6f3",
    "pant": "#7e5333", "pantS": "#5c3b22", "pantL": "#26160a",
    "shoe": "#1e1e23", "shoeS": "#0f0f12", "shoeL": "#020203",
    "horn": "#f4f4f1", "hornS": "#c2c7ce", "hornL": "#4c535c", "hornR": "#d63c35", "grip": "#3b3e46",
    "card": "#e8f0ff", "cord": "#2b3f7a",
}

# 몸 다양화(설계 6절): 보통 몸. 매서운 눈·화난 눈썹·작게 벌린 입(외치는 입)·눈가 주름.
GIRTH, LIMB = 1.0, 1.0           # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="angry", brow_color="hairS", mouth="small", wrinkle=True)
HORN = 34                        # 나팔 길이(봉 앞끝에서 뒤로, 앞손 6 뒤까지). 손 사이가 달라져도 길이가 같다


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
    c.shade(lambda p: caps(p, k.an_b[0] - 4, k.an_b[1] + 3, k.an_b[0] + 4.5, k.an_b[1] + 3, 6.2), "shoeS", "shoeL", 0, -2)


def _front_leg(c, k):
    def leg(p):
        caps(p, *k.hip_f, *k.kn_f, 10)
        caps(p, *k.kn_f, *k.an_f, 9.5)
    c.shade(leg, "pant", "pantS", 2.5, -1)
    c.shade(lambda p: caps(p, k.an_f[0] - 2.5, k.an_f[1] + 3, k.an_f[0] + 7, k.an_f[1] + 3, 6.2),
            "shoe", "shoeS", 0, -2)


def _sleeve(c, shoulder, elbow, hand, cloth: str, dark: str) -> None:
    def arm(p):
        caps(p, *shoulder, *elbow, 8)
        caps(p, *elbow, *_along(elbow, hand, 0.78), 7.4)
    c.shade(arm, cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.7), *_along(elbow, hand, 0.8), 7.8), dark)   # 소매 고무단


def _back_arm(c, k):
    _sleeve(c, k.sh_b, k.el_b, k.bh, "jacketS", "jacketL")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(12, 72)
        p.lineTo(-11, 72)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(jacket, "jacket", "jacketS", 3.5, -2)
        c.fill(lambda p: poly(p, [(0.5, 43.5), (9.5, 43.5), (5, 49.5)]), "collar")              # 흰 셔츠 깃
        c.fill(lambda p: poly(p, [(3, 44), (7, 44), (5, 46.5)]), "skin")                        # 목
        c.fill(lambda p: caps(p, 5, 50, 5, 71, 1.2), "jacketS")                                 # 지퍼 줄
        c.fill(lambda p: poly(p, [(-11.2, 68.5), (12.3, 68.5), (12, 72), (-11, 72)]), "jacketS")  # 고무 밑단
        c.fill(lambda p: caps(p, 1, 46, -3, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-6.6, 55, 5.4, 6.4), "card")


def _head(c, k):
    def volume(p):                       # 숱 많은 머리: 가르마(뒤쪽)에서 앞으로 부풀려 넘긴 윗머리와 짧은 뒷머리
        p.moveTo(-19, 30)
        p.quadTo(-23, 16, -16, 9)
        p.lineTo(-8, 7)
        p.quadTo(-2, -2, 12, 1)
        p.quadTo(25, 5, 25, 15)
        p.lineTo(20, 20)
        p.lineTo(-11, 27)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(volume, "hair", "hairS", 2.5, -2.5)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, [(-12, 12), (-6, 10.5), (-4, 15), (3, 11.5), (14, 12.5), (23, 17), (22, 20),
                                  (12, 17.5), (2, 18), (-4, 19), (-10, 24), (-12, 33), (-16, 31)]), "hair")
        c.fill(lambda p: caps(p, -9, 8, -6.5, 15, 1.2), "hairS")                                 # 가르마
        for y in (5.5, 9.5):                                                                    # 앞으로 넘긴 결
            c.fill(lambda p, y=y: caps(p, -3, y, 14, y - 1.5, 1.6), "hairH")


def _megaphone(c, k):
    """흰 확성기: 앞손 하나로 든다. 나팔 끝(봉 끝 자리) 안쪽은 빨강, 손 아래로 짧은 손잡이. 뒷손은 빈손이다."""
    angle = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    with c.moved(k.tip[0], k.tip[1], angle):
        c.fill(lambda p: p.addRect(-HORN + 4.5, 1.5, 2.8, 6), "grip")                            # 손잡이
        c.shade(lambda p: poly(p, [(-HORN, -2.6), (-2, -7.2), (0, -7.4), (0, 7.4), (-2, 7.2), (-HORN, 2.6)]),
                "horn", "hornS", 1, -1.2)
        c.fill(lambda p: ell(p, -0.6, 0, 1.6, 6.2), "hornR")                                     # 나팔 안쪽
        c.fill(lambda p: p.addRect(-HORN, -3.2, 3, 6.4), "hornR")                                # 입 대는 쪽 띠


def _back_hand(c, k):
    c.fill(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS")


def _front_arm(c, k):
    _sleeve(c, k.sh_f, k.el_f, k.fh, "jacket", "jacketS")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("jacketL", _back_arm),
    Part("jacketL", _torso),
    Part("hairL", _head, face=True),
    Part("hornL", _megaphone),
    Part("skinL", _back_hand),
    Part("jacketL", _front_arm),
    Part("skinL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
