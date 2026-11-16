"""중소벤처기업부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절, 4단계 4묶음).

청년 여성 직원. 연필을 꽂은 높은 올림머리(흑갈색), 소매를 걷은 데님 재킷과 흰 티, 검은 조거, 빨간 하이탑, 목에 건
출입증. 앞손 하나로 펼쳐 든 은색 노트북(봉 자리, 행안부 확성기처럼 한 손), 뒷손은 주먹. 장비 자세를 쓴다. 돌진형.
자세 값 boost가 0보다 크면 두 뒤꿈치 뒤에 로켓 불꽃을 그린다(4묶음 계획 '정한 것', 크기는 boost에 비례).
겉모습은 대표 일러스트(reference/sme.png)를 따른다. 노트북·출입증의 글자와 로고는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f4c9a2", "skinS": "#d9916a", "skinL": "#8c5134", "blush": "#f39686", "mouth": "#a23a3a",
    "hair": "#2b211e", "hairS": "#17110f", "hairH": "#4e3c34", "hairL": "#070504",
    "denim": "#3b5694", "denimS": "#28406f", "denimH": "#6a88c4", "denimL": "#0f1a38", "stitch": "#d9a35a",
    "tee": "#f4f4f0", "teeS": "#c9ccd2",
    "jog": "#2a2a31", "jogS": "#18181d", "jogL": "#050507",
    "shoe": "#d6303c", "shoeS": "#a01e28", "shoeL": "#480a10", "sole": "#f2f2ee",
    "laptop": "#c9ced6", "laptopS": "#959dab", "laptopL": "#3f4652",
    "pencil": "#f2c230", "pencilS": "#c98f1a", "eraser": "#ee7a92",
    "rocket": "#ffb02e", "rocketS": "#ff6a1e", "rocketH": "#fff0a0",
    "card": "#e8f0ff", "cord": "#2b2f6a",
}

# 몸 다양화(설계 6절): 날렵한 몸(몸통·팔다리 가늘게). 매서운 눈·진한 눈썹·이를 드러낸 넓은 입.
GIRTH, LIMB = 0.94, 0.92         # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="thick", brow_color="hairS", mouth="wide")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _rocket(c, ankle, boost: float) -> None:
    """뒤꿈치 뒤 로켓 불꽃: 뒤로 조금 아래로 뻗는 세 겹 불꽃. 길이는 boost에 비례한다."""
    if boost <= 0.01:
        return
    x, y = ankle[0] - 4.5, ankle[1] + 4
    length = 3 + 11 * boost
    c.fill(lambda p: poly(p, [(x, y - 3.2), (x - length, y + 1.2), (x, y + 2.6)]), "rocketS")
    c.fill(lambda p: poly(p, [(x, y - 2), (x - length * 0.72, y + 0.8), (x, y + 1.6)]), "rocket")
    c.fill(lambda p: poly(p, [(x, y - 0.9), (x - length * 0.4, y + 0.5), (x, y + 0.8)]), "rocketH")


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, shoe: str, shoe_dark: str, boost: float) -> None:
    _rocket(c, ankle, boost)

    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *_along(knee, ankle, 0.82), width + 0.6)                                   # 넉넉한 조거
    c.shade(leg, cloth, dark, 2, -1)
    c.fill(lambda p: caps(p, *_along(knee, ankle, 0.76), *_along(knee, ankle, 0.92), width - 1.2), "jogS")  # 발목 고무단
    c.shade(lambda p: caps(p, ankle[0] - 4, ankle[1] + 3, ankle[0] + 6, ankle[1] + 3, 6.6), shoe, shoe_dark, 0, -2)
    c.shade(lambda p: caps(p, ankle[0] - 2.5, ankle[1] - 1, ankle[0] + 0.5, ankle[1] + 2, 6), shoe, shoe_dark, 0.6, -0.6)
    c.fill(lambda p: poly(p, [(ankle[0] - 7, ankle[1] + 5.3), (ankle[0] + 9.2, ankle[1] + 5.3),
                              (ankle[0] + 9.2, ankle[1] + 6.4), (ankle[0] - 7, ankle[1] + 6.4)]), "sole")


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 9.6, "jogS", "jogL", "shoeS", "shoeL", k.boost)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10, "jog", "jogS", "shoe", "shoeS", k.boost)


def _sleeve(c, shoulder, elbow, hand, cloth: str, dark: str, skin: str) -> None:
    """소매를 걷은 데님: 팔꿈치 아래 접은 단, 그 아래는 맨팔."""
    def denim(p):
        caps(p, *shoulder, *elbow, 7.8)
        caps(p, *elbow, *_along(elbow, hand, 0.4), 7.6)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.3), *_along(elbow, hand, 0.82), 6), skin)
    c.shade(denim, cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.3), *_along(elbow, hand, 0.45), 8.2), "denimH")    # 접은 단


def _back_arm(c, k):
    _sleeve(c, k.sh_b, k.el_b, k.bh, "denimS", "denimL", "skinS")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(12.5, 68)
        p.lineTo(-11, 68)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.fill(lambda p: poly(p, [(-9, 66), (11, 66), (10.5, 72), (-9.5, 72)]), "tee")          # 재킷 아래 흰 티
        c.shade(jacket, "denim", "denimS", 3.5, -2)
        c.fill(lambda p: poly(p, [(2, 44), (9, 44), (8, 64), (3.5, 64)]), "tee")                  # 열린 앞섶 사이 흰 티
        c.fill(lambda p: poly(p, [(3, 44), (7, 44), (5, 47)]), "skin")                          # 목
        c.fill(lambda p: poly(p, [(-2, 43), (2.5, 43.5), (4, 50), (0, 47)]), "denimH")          # 깃
        c.fill(lambda p: caps(p, -10, 54, -1, 54, 0.9), "stitch")                               # 가슴 주머니 박음질
        c.fill(lambda p: caps(p, 3, 46, 0, 54, 1.2), "cord")
        c.fill(lambda p: p.addRect(-2.6, 54, 5.4, 6.4), "card")


def _head(c, k):
    """높은 올림머리(연필을 꽂음)와 흐트러진 앞머리·옆머리."""
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, -5, 2, 9, 7.5), "hair", "hairS", 1.5, -1.5)                     # 올림머리
        c.fill(lambda p: caps(p, -15, 8, 3, -8, 2.2), "pencil")                                 # 꽂은 연필
        c.fill(lambda p: caps(p, 2, -7, 4, -9, 2.2), "eraser")
        c.fill(lambda p: caps(p, -15, 8, -13, 6, 1.4), "pencilS")

        def crown(p):
            p.moveTo(-19, 30)
            p.quadTo(-22, 12, -10, 8)
            p.quadTo(4, 4, 16, 9)
            p.quadTo(24, 13, 23, 20)
            p.lineTo(-12, 26)
            p.closeSubpath()
        c.shade(crown, "hair", "hairS", 2, -2)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, [(-12, 13), (-2, 12), (5, 17), (8, 11), (13, 18), (17, 13), (22, 19), (19, 21),
                                  (12, 19.5), (6, 21), (-1, 18), (-9, 24), (-12, 32), (-16, 29)]), "hair")   # 흐트러진 앞머리
        c.fill(lambda p: caps(p, 21, 18, 23, 30, 1.6), "hair")                                  # 볼에 늘어진 머리칼
        c.fill(lambda p: caps(p, -8, 6, 2, 4.5, 1.4), "hairH")


def _back_hand(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], 4.2, 4.2), "skinS", "skinL", 0.7, -0.7)         # 쥔 주먹


def _front_arm(c, k):
    _sleeve(c, k.sh_f, k.el_f, k.fh, "denim", "denimS", "skin")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.2, 4.2), "skin")


def _laptop(c, k):
    """앞손 위에 펼쳐 든 은색 노트북: 손바닥 위의 바닥판과 먼 쪽 경첩에서 세운 화면(화면이 나를 본다, 로고 없음)."""
    angle = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    with c.moved(k.fh[0], k.fh[1], angle):
        c.shade(lambda p: poly(p, [(-5, -6.8), (12.5, -6.8), (12.5, -3.6), (-5, -3.6)]), "laptop", "laptopS", 0, 0.9)
        c.shade(lambda p: poly(p, [(9.6, -5.6), (12.5, -5), (16.6, -20.5), (13.6, -21.4)]), "laptop", "laptopS",
                -0.8, 0)                                                                        # 먼 쪽 경첩에서 세운 화면


PARTS = (
    Part("jogL", _back_leg),
    Part("jogL", _front_leg),
    Part("denimL", _back_arm),
    Part("denimL", _torso),
    Part("skinL", _back_hand),
    Part("hairL", _head, face=True),
    Part("denimL", _front_arm),
    Part("skinL", _front_hand),
    Part("laptopL", _laptop),
)

LOOK = Look(PAL, PARTS, FACE)
