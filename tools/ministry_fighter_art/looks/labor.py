"""고용노동부 겉모습(초안, 사용자 승인 전. 설계 5절·13절, 4단계 2묶음).

청년 남성 직원. 노란 안전모, 형광 연두 안전 조끼(빛 반사 띠 둘)와 회색 반소매 티셔츠, 남색 작업 바지, 검은 안전화,
앞 손목의 손목시계, 목에 건 공무원증. 맨몸으로 싸운다(맨몸 자세, 어깨·팔꿈치·주먹). 돌진형.
안전모·조끼에 글자나 표시를 넣지 않는다. 기관 로고·정부 상징은 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f9cfa4", "skinS": "#e19a6b", "skinL": "#93532f", "blush": "#ff9e8f", "mouth": "#a8433a",
    "hair": "#3a2c25", "hairS": "#241a15", "hairL": "#0f0a08",
    "hat": "#ffd23f", "hatS": "#e0a619", "hatH": "#fff0a0", "hatL": "#6b4c05",
    "vest": "#b6ef3a", "vestS": "#8bc31c", "vestL": "#3c580a", "strip": "#e9eef2",
    "tee": "#9aa0aa", "teeS": "#747a85", "teeL": "#363a42",
    "pant": "#33437a", "pantS": "#253259", "pantL": "#0f1530",
    "shoe": "#2c2d33", "shoeS": "#18191d", "shoeL": "#060608",
    "watch": "#22242a",
    "card": "#e8f0ff", "cord": "#3a6ea5",
}

# 몸 다양화(설계 6절, 2026-11-14): 큰 몸(몸통·팔다리 굵게), 매서운 눈·화난 눈썹·넓은 입·코.
GIRTH, LIMB = 1.2, 1.2          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="angry", mouth="wide", nose=True, blush=False)


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)
FIST = 4.7


def _toward(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, shoe: str, shoe_dark: str, toe: float) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.5)
    c.shade(leg, cloth, dark, 2, -1)
    c.shade(lambda p: caps(p, ankle[0] - 4, ankle[1] + 3, ankle[0] + toe, ankle[1] + 3, 7), shoe, shoe_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 10, "pantS", "pantL", "shoeS", "shoeL", 5)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10.5, "pant", "pantS", "shoe", "shoeS", 7.5)


def _arm(c, shoulder, elbow, hand, sleeve: str, skin: str) -> None:
    """반소매: 위팔 반쯤까지 티셔츠, 그 아래는 맨팔. 손은 주먹."""
    def bare(p):
        caps(p, *_toward(shoulder, elbow, 0.45), *elbow, 6.8)
        caps(p, *elbow, *_toward(elbow, hand, 0.82), 6.4)
    c.fill(bare, skin)
    c.fill(lambda p: caps(p, *shoulder, *_toward(shoulder, elbow, 0.55), 8.2), sleeve)


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "teeS", "skinS")


def _torso(c, k):
    def body(p):
        p.moveTo(-10.5, 44)
        p.lineTo(10.5, 44)
        p.quadTo(14.5, 45, 14.5, 50)
        p.lineTo(12.5, 72)
        p.lineTo(-11.5, 72)
        p.lineTo(-13.5, 50)
        p.quadTo(-13.5, 45, -10.5, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(body, "vest", "vestS", 3.5, -2)
        c.fill(lambda p: poly(p, [(0.5, 44), (9.5, 44), (7.5, 72), (2.5, 72)]), "tee")          # 조끼 앞섶 사이 티셔츠
        c.fill(lambda p: poly(p, [(1.5, 44), (8.5, 44), (5, 48)]), "skin")                      # 목
        for y in (56, 63.5):                                                                    # 빛 반사 띠
            c.fill(lambda p, y=y: poly(p, [(-13.4, y), (0.5, y), (0.5, y + 2.6), (-13.2, y + 2.6)]), "strip")
            c.fill(lambda p, y=y: poly(p, [(9.2, y), (14.2, y), (14, y + 2.6), (9, y + 2.6)]), "strip")
        c.fill(lambda p: caps(p, -1, 47, -4.5, 53, 1.3), "cord")
        c.fill(lambda p: p.addRect(-8.4, 51.5, 5.6, 4.2), "card")                               # 띠 위로 보이는 공무원증


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


def _head(c, k):
    def helmet(p):                       # 둥근 안전모: 정수리를 덮고 앞으로 짧은 챙
        p.moveTo(-20, 18)
        p.quadTo(-20, 1, 2, 0)
        p.quadTo(22, 1, 23, 16)
        p.lineTo(28, 17)
        p.lineTo(28, 20)
        p.lineTo(-21, 20.5)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: ell(p, -3, 26, 18, 14), "hair")                                        # 안전모 아래 뒷머리
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, [(-15, 19), (21, 19), (19, 23.5), (-13, 24)]), "hair")          # 짧은 앞머리
        c.shade(helmet, "hat", "hatS", 2.5, -2.5)
        c.fill(lambda p: caps(p, -6, 6, 9, 3.5, 2.2), "hatH")                                   # 안전모 윤기
        c.fill(lambda p: caps(p, 2, 1.5, 2, 18, 1.5), "hatS")                                   # 가운데 골


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "tee", "skin")
    c.fill(lambda p: caps(p, *_toward(k.el_f, k.fh, 0.7), *_toward(k.el_f, k.fh, 0.78), 6.8), "watch")   # 손목시계


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("teeL", _back_arm),
    Part("vestL", _torso),
    Part("skinL", _back_fist),
    Part("hatL", _head, face=True),
    Part("teeL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
