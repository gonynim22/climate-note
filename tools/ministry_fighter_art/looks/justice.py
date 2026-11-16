"""법무부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절, 4단계 5묶음).

중년 남성 직원. 흰 줄 한 가닥이 있는 넘긴 검은 머리(안경 없음), 검은 정장, 흰 셔츠, 금색 넥타이, 검은 구두, 목에 건
출입증. 앞손으로 금빛 저울(위 고리를 쥐고 가로대 양끝에 접시 둘이 매달림)을 들고, 뒷손으로 붉은 법전을 가슴에 안는다.
장비 자세를 쓴다(저울·법전은 행안부 확성기·교육부 책처럼 손에 붙은 고정 크기). 받아넘기기형.
저울 가로대는 숨 박자(k.sw)로 조금씩 기울어 두 접시가 번갈아 오르내린다.
겉모습은 대표 일러스트(reference/justice.png)를 따른다. 법복·기관 로고·정부 상징, 법전·출입증의 글자는 그리지 않는다
(설계 2절). 얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을
본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f2c7a0", "skinS": "#d58f66", "skinL": "#874d30", "blush": "#ee9484", "mouth": "#94393a",
    "hair": "#26272d", "hairS": "#131418", "hairH": "#50535d", "hairL": "#050506", "streak": "#d8dbe2",
    "suit": "#30323a", "suitS": "#1e1f25", "suitH": "#565a66", "suitL": "#07080a",
    "shirt": "#f4f4f2", "shirtS": "#c7cad1",
    "tie": "#e7b638", "tieS": "#b8861c",
    "shoe": "#25262d", "shoeS": "#121317", "shoeH": "#6b6f7c", "shoeL": "#030304",
    "gold": "#f2c84a", "goldS": "#c48d1e", "goldH": "#fff0a8", "goldL": "#563a0a",
    "book": "#b22a3a", "bookS": "#7a1a28", "bookL": "#320910", "page": "#ecc970",
    "card": "#e8f0ff", "cord": "#2d3f78",
}

# 몸 다양화(설계 6절): 보통 몸에 조금 긴 팔다리(키 38칸). 매서운 눈·찌푸린 눈썹·다문 입·코(대표 일러스트의 꿰뚫는 눈).
GIRTH, LIMB = 1.0, 1.02          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="sharp", brow="angry", brow_color="hairS", mouth="flat", nose=True, blush=False)


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, shoe: str, shoe_dark: str) -> None:
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *ankle, width - 0.6)
    c.shade(leg, cloth, dark, 2, -1)
    c.shade(lambda p: caps(p, ankle[0] - 3.5, ankle[1] + 3.2, ankle[0] + 6.5, ankle[1] + 3.2, 6),
            shoe, shoe_dark, 0, -2)                                                              # 끈 구두
    c.fill(lambda p: caps(p, ankle[0] + 1.5, ankle[1] + 1.4, ankle[0] + 5, ankle[1] + 1.4, 1.2), "shoeH")   # 구두 광


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 9.4, "suitS", "suitL", "shoeS", "shoeL")


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 9.8, "suit", "suitS", "shoe", "shoeS")


def _sleeve(c, shoulder, elbow, hand, cloth: str, dark: str) -> None:
    """정장 소매와 손목의 흰 셔츠 단."""
    def arm(p):
        caps(p, *shoulder, *elbow, 7.6)
        caps(p, *elbow, *_along(elbow, hand, 0.78), 7.2)
    c.shade(arm, cloth, dark, 2, -1.5)
    c.fill(lambda p: caps(p, *_along(elbow, hand, 0.7), *_along(elbow, hand, 0.84), 6.4), "shirt")


def _back_arm(c, k):
    _sleeve(c, k.sh_b, k.el_b, k.bh, "suitS", "suitL")


def _torso(c, k):
    def jacket(p):
        p.moveTo(-10, 44)
        p.lineTo(10, 44)
        p.quadTo(13.5, 45, 13.5, 50)
        p.lineTo(12.5, 73)
        p.lineTo(-11.5, 73)
        p.lineTo(-12.5, 50)
        p.quadTo(-12.5, 45, -10, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.shade(jacket, "suit", "suitS", 3.5, -2)
        c.fill(lambda p: poly(p, [(1, 44), (10, 44), (6.5, 58), (4.5, 58)]), "shirt")            # 셔츠 앞섶
        c.fill(lambda p: poly(p, [(3, 44), (8, 44), (5.5, 47.5)]), "skin")                      # 목
        c.fill(lambda p: poly(p, [(4.6, 47), (6.6, 47), (7.2, 56), (5.6, 58.5), (4, 56)]), "tie")   # 금색 넥타이
        c.fill(lambda p: poly(p, [(4.4, 46.4), (6.8, 46.4), (6.2, 48.6), (5, 48.6)]), "tieS")   # 매듭
        c.fill(lambda p: poly(p, [(0, 44), (3, 44), (5, 58), (2, 52)]), "suitH")                # 깃(라펠)
        for y in (61, 66.5):                                                                    # 단추
            c.fill(lambda p, y=y: ell(p, 4, y, 1.1, 1.1), "suitL")
        c.fill(lambda p: caps(p, -1, 46, -4, 54, 1.2), "cord")
        c.fill(lambda p: p.addRect(-7.4, 54, 5.4, 6.6), "card")


def _head(c, k):
    """넘긴 검은 머리(앞머리 없이 뒤로 빗음)와 흰 줄 한 가닥, 귀."""
    def swept(p):
        p.moveTo(-20, 30)
        p.quadTo(-25, 12, -10, 5)
        p.quadTo(6, -1, 19, 7)
        p.quadTo(26, 12, 24, 19)
        p.quadTo(14, 13, 4, 15)
        p.quadTo(-4, 16, -9, 22)
        p.lineTo(-12, 32)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.shade(swept, "hair", "hairS", 2, -2)
        c.fill(lambda p: poly(p, [(8, 5), (16, 7), (16.5, 9.5), (9, 8)]), "streak")    # 이마 위에서 뒤로 넘긴 흰 줄 한 가닥
        c.fill(lambda p: caps(p, -14, 12, -6, 8, 1.4), "hairH")
        c.fill(lambda p: ell(p, -8.5, 27, 3, 4), "skinS")                                       # 귀


def _book(c, k):
    """뒷손이 가슴에 안은 붉은 법전(몸 앞, 글자 없음). 손에서 조금 위에 세워 쥔다."""
    with c.moved(k.bh[0] + 1, k.bh[1] - 6):
        c.shade(lambda p: p.addRoundedRect(-6, -8, 12, 16, 1.2, 1.2), "book", "bookS", 1.2, -1.2)
        c.fill(lambda p: p.addRect(4.2, -7, 1.8, 14), "page")                                   # 금빛 책장 끝
        c.fill(lambda p: p.addRect(-6, -8, 2.2, 16), "bookS")                                   # 책등
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], 4, 3.6), "skin", "skinS", 0.6, -0.6)            # 책을 받친 손


def _front_arm(c, k):
    _sleeve(c, k.sh_f, k.el_f, k.fh, "suit", "suitS")


def _front_hand(c, k):
    c.shade(lambda p: ell(p, k.fh[0], k.fh[1], 4.2, 4.2), "skin", "skinS", 0.7, -0.7)          # 고리를 쥔 주먹


def _scales(c, k):
    """앞 주먹에 매단 금빛 저울(도트 두세 칸 굵기로 또렷하게): 주먹 바로 아래 가로대, 양끝에서 늘어진 한 줄 사슬,
    얕은 접시 둘. 가로대는 숨 박자로 조금 기울어 두 접시가 번갈아 오르내린다."""
    x, y = k.fh
    tilt = k.sw * 0.06
    half = 11
    dx, dy = half * math.cos(tilt), half * math.sin(tilt)
    c.fill(lambda p: caps(p, x - dx, y + 4.5 - dy, x + dx, y + 4.5 + dy, 2.4), "gold")           # 가로대
    for ex, ey in ((x - dx, y + 4.5 - dy), (x + dx, y + 4.5 + dy)):
        c.fill(lambda p, ex=ex, ey=ey: caps(p, ex, ey, ex, ey + 8, 2.4), "goldS")               # 사슬
        c.shade(lambda p, ex=ex, ey=ey: poly(p, [(ex - 6, ey + 8), (ex + 6, ey + 8), (ex + 3.6, ey + 12),
                                                (ex - 3.6, ey + 12)]), "gold", "goldS", 0, -1.2)    # 접시
    c.fill(lambda p: ell(p, x, y + 4.5, 2, 2), "goldH")                                         # 가로대 가운데 장식


PARTS = (
    Part("suitL", _back_leg),
    Part("suitL", _front_leg),
    Part("suitL", _back_arm),
    Part("suitL", _torso),
    Part("hairL", _head, face=True),
    Part("bookL", _book),
    Part("suitL", _front_arm),
    Part("skinL", _front_hand),
    Part("goldL", _scales),
)

LOOK = Look(PAL, PARTS, FACE)
