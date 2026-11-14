"""문화체육관광부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 첫 묶음).

청년 남성 직원. 짧은 갈색 머리와 흰 머리띠, 보라색 운동복 윗도리(소매에 흰 줄 둘, 흰 지퍼)와 검은 운동복 바지(옆에
흰 줄), 흰 운동화, 목에 건 공무원증. 맨몸으로 싸운다(맨몸 자세, 주먹·발차기). 빠른 연타형.
기관 로고·정부 상징은 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#ffd5ad", "skinS": "#e9a173", "skinL": "#985733", "blush": "#ff9e8f", "mouth": "#a8433a",
    "hair": "#6b4428", "hairS": "#4a2d19", "hairH": "#8f623e", "hairL": "#24160c",
    "band": "#f6f6f6", "bandS": "#c6ccd4",
    "purp": "#7a4fc4", "purpS": "#5a3797", "purpH": "#9d76e0", "purpL": "#2e1a55",
    "pant": "#2d2f3a", "pantS": "#1c1d26", "pantL": "#0c0c12",
    "shoe": "#f4f6f8", "shoeS": "#b5c2cc", "shoeL": "#5a6672",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 운동선수 몸(팔다리 굵게), 큰 눈·진한 눈썹·넓은 입.
GIRTH, LIMB = 1.06, 1.1          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="big", brow="thick", mouth="wide")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)
FIST = 4.6


def _toward(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, stripe: str, shoe: str, shoe_dark: str,
         toe: float) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.5)
    c.shade(leg, cloth, dark, 2, -1)
    c.fill(lambda p: caps(p, *_toward(hip, knee, 0.15), *_toward(knee, ankle, 0.85), 1.6), stripe)   # 옆 줄
    c.shade(lambda p: caps(p, ankle[0] - 3.5, ankle[1] + 3, ankle[0] + toe, ankle[1] + 3, 6.5), shoe, shoe_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 9.5, "pantS", "pantL", "bandS", "shoeS", "shoeL", 4.5)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10, "pant", "pantS", "band", "shoe", "shoeS", 7)


def _arm(c, k, shoulder, elbow, hand, sleeve: str, stripe: str) -> None:
    """긴소매 운동복: 소매에 흰 줄 둘, 손은 주먹."""
    def arm(p):
        caps(p, *shoulder, *elbow, 7.8)
        caps(p, *elbow, *_toward(elbow, hand, 0.82), 7.2)
    c.fill(arm, sleeve)
    c.fill(lambda p: caps(p, *_toward(shoulder, elbow, 0.1), *_toward(elbow, hand, 0.7), 1.6), stripe)


def _back_arm(c, k):
    _arm(c, k, k.sh_b, k.el_b, k.bh, "purpS", "bandS")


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
        c.shade(jacket, "purp", "purpS", 3.5, -2)
        c.fill(lambda p: poly(p, [(-11.6, 68.5), (12.8, 68.5), (12.5, 72), (-11.5, 72)]), "purpS")   # 밑단 고무줄
        c.fill(lambda p: caps(p, 5, 46, 5, 68, 1.4), "band")                                    # 흰 지퍼
        c.fill(lambda p: poly(p, [(0, 44), (10, 44), (5, 49)]), "skin")                         # 목
        c.fill(lambda p: caps(p, -1, 46, -4.5, 55, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.4, 55, 5.6, 7), "card")


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


def _head(c, k):
    def hair(p):                         # 짧게 세운 머리
        p.moveTo(-17, 18)
        p.lineTo(-19, 9)
        p.lineTo(-13, 7)
        p.lineTo(-11, 1)
        p.lineTo(-4, 3)
        p.lineTo(0, -2)
        p.lineTo(6, 2)
        p.lineTo(12, -1)
        p.lineTo(15, 4)
        p.lineTo(22, 4)
        p.lineTo(22, 12)
        p.quadTo(24, 18, 22, 22)
        p.lineTo(-14, 22)
        p.closeSubpath()

    def band(p):
        p.moveTo(-20, 15)
        p.quadTo(2, 7.5, 24.5, 13)
        p.lineTo(24.5, 18)
        p.quadTo(2, 12, -20, 20)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: ell(p, -1, 23, 20, 18), "hair", "hairS", 3, -3)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(hair, "hair")
        c.fill(lambda p: caps(p, -6, 6, 8, 4.5, 2.4), "hairH")
        c.fill(band, "band")
        c.fill(lambda p: poly(p, [(-20, 16), (-28, 21), (-26, 24), (-19, 20)]), "bandS")         # 머리띠 끝


def _front_arm(c, k):
    _arm(c, k, k.sh_f, k.el_f, k.fh, "purp", "band")


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("purpL", _back_arm),
    Part("purpL", _torso),
    Part("skinL", _back_fist),
    Part("hairL", _head, face=True),
    Part("purpL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
