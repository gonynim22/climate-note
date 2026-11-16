"""통일부 겉모습(2026-11-15 사용자 승인. 설계 5절·13절, 4단계 3묶음).

중년 여성 직원. 흑갈색 짧은 뽀글 파마, 진달래색 누빔 조끼와 흰 반소매 티, 허리에 감아 앞에서 묶은 흰 샅바, 짙은 회색
바지, 흰 운동화, 목에 건 공무원증. 맨몸으로 싸운다(맨몸 자세, 주먹). 잡기형(씨름 메치기).
겉모습은 대표 일러스트(reference/unification.png)를 따른다. 비둘기는 일러스트의 분위기 소품이라 몸 그림에 넣지 않는다.
기관 로고·정부 상징·한반도 무늬는 그리지 않는다(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다.
부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f7cda6", "skinS": "#df9a70", "skinL": "#93573a", "blush": "#ff8f8f", "mouth": "#a8433a",
    "hair": "#3e2720", "hairS": "#271712", "hairH": "#62433a", "hairL": "#110906",
    "vest": "#d94c86", "vestS": "#ac3266", "vestH": "#ee7aa8", "vestL": "#4e1130",
    "tee": "#f2f2ee", "teeS": "#c6cad0", "teeL": "#666b74",
    "sash": "#fbfbf8", "sashS": "#d3d6db",
    "pant": "#4b4d55", "pantS": "#34363d", "pantL": "#131418",
    "shoe": "#eef1f4", "shoeS": "#bcc3cc", "shoeL": "#56606b",
    "card": "#e8f0ff", "cord": "#2b2f3a",
}

# 몸 다양화(설계 6절): 단단한 몸(몸통 넓게, 팔다리 조금 굵게). 웃느라 가늘게 감은 눈·가는 눈썹·웃는 입·볼 홍조.
GIRTH, LIMB = 1.18, 1.1          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="narrow", brow="thin", brow_color="hairS", mouth="smile")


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
    c.shade(lambda p: caps(p, ankle[0] - 4, ankle[1] + 3, ankle[0] + toe, ankle[1] + 3, 6.8), shoe, shoe_dark, 0, -2)


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 10, "pantS", "pantL", "shoeS", "shoeL", 5)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10.5, "pant", "pantS", "shoe", "shoeS", 7)


def _arm(c, shoulder, elbow, hand, sleeve: str, skin: str) -> None:
    """흰 반소매: 위팔 반쯤까지 티셔츠, 그 아래는 맨팔. 손은 주먹."""
    def bare(p):
        caps(p, *_toward(shoulder, elbow, 0.45), *elbow, 6.8)
        caps(p, *elbow, *_toward(elbow, hand, 0.82), 6.4)
    c.fill(bare, skin)
    c.fill(lambda p: caps(p, *shoulder, *_toward(shoulder, elbow, 0.55), 8.4), sleeve)


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "teeS", "skinS")


def _torso(c, k):
    def vest(p):
        p.moveTo(-10.5, 44)
        p.lineTo(10.5, 44)
        p.quadTo(14.5, 45, 14.5, 51)
        p.lineTo(13, 72)
        p.lineTo(-12, 72)
        p.lineTo(-13.5, 51)
        p.quadTo(-13.5, 45, -10.5, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(vest, "vest", "vestS", 3.5, -2)
        c.fill(lambda p: poly(p, [(0.5, 44), (9, 44), (6.5, 56), (3, 56)]), "tee")              # 조끼 앞섶 사이 흰 티
        c.fill(lambda p: poly(p, [(2, 44), (8, 44), (5, 48)]), "skin")                          # 목
        c.fill(lambda p: poly(p, [(-1, 43), (2.5, 43), (2.5, 47.5), (-1, 46)]), "vestH")        # 세운 깃
        for y in (51.5, 58):                                                                    # 누빔 줄
            c.fill(lambda p, y=y: poly(p, [(-13.3, y), (0, y), (0, y + 1.3), (-13.1, y + 1.3)]), "vestS")
        c.fill(lambda p: caps(p, 0, 46, -4, 53, 1.3), "cord")
        c.fill(lambda p: p.addRect(-7.4, 52.5, 5.4, 6.4), "card")                               # 공무원증
        c.shade(lambda p: poly(p, [(-13, 63), (13.7, 63), (13.5, 68.5), (-12.6, 68.5)]),
                "sash", "sashS", 0, -1.5)                                                       # 허리에 감은 샅바


def _knot(c, k):
    """샅바 매듭과 늘어진 두 끝(앞)."""
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(lambda p: ell(p, 7, 66, 3.6, 3.2), "sash", "sashS", 0.6, -0.6)
        c.shade(lambda p: poly(p, [(5, 67), (8.5, 67), (8, 77), (4.2, 76)]), "sash", "sashS", 0.8, -0.8)
        c.shade(lambda p: poly(p, [(8.4, 67), (11, 67), (12.6, 75), (9.4, 75.5)]), "sash", "sashS", 0.8, -0.8)


def _back_fist(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], FIST, FIST), "skinS", "skinL", 0.8, -0.8)


CURL_MASS = ((-8, 18, 13), (5, 12, 12), (-14, 30, 9))           # 파마의 큰 덩어리(가운데)
CURLS_EDGE = ((-22, 26, 5), (-21, 17, 5), (-17, 9, 5), (-10, 3.5, 5), (-1, 0.5, 5), (8, 0.5, 5), (16, 4, 5),
              (21.5, 10, 4.5), (-21, 35, 4.5), (-17, 41, 4.2))   # 둘레의 작은 곱슬(테두리가 울퉁불퉁하게)
CURLS_FRONT = ((-3, 15.5, 4.2), (4.5, 13.5, 4.2), (12, 13.5, 4), (19, 16.5, 3.4), (-9, 22, 4))
CURL_SHINE = ((-14, 13), (-5, 6), (5, 4.5), (13, 7), (-17, 25), (-11, 20), (-1, 11), (-16, 34))


def _head(c, k):
    """짧은 뽀글 파마: 큰 덩어리에 둘레의 작은 곱슬을 붙이고, 곱슬마다 윤기 한 점, 이마에 작은 곱슬 몇 개."""
    with c.moved(k.hx, k.hy):
        def perm(p):
            for x, y, r in CURL_MASS + CURLS_EDGE:
                ell(p, x, y, r, r)
        c.shade(perm, "hair", "hairS", 1.5, -1.5)
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        for x, y, r in CURLS_FRONT:
            c.fill(lambda p, x=x, y=y, r=r: ell(p, x, y, r, r * 0.8), "hair")
        for x, y in CURL_SHINE:                                                                 # 곱슬 윤기
            c.fill(lambda p, x=x, y=y: ell(p, x, y, 1.6, 1.3), "hairH")


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "tee", "skin")


def _front_fist(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], FIST, FIST), "skin", "skinS", 0.8, -0.8)


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("teeL", _back_arm),
    Part("vestL", _torso),
    Part("teeL", _knot),
    Part("skinL", _back_fist),
    Part("hairL", _head, face=True),
    Part("teeL", _front_arm),
    Part("skinL", _front_fist),
)

LOOK = Look(PAL, PARTS, FACE)
