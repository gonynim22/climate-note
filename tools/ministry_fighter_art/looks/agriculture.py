"""농림축산식품부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절, 4단계 5묶음).

청년 여성 직원. 땋아 늘인 갈색 머리, 분홍 리본을 맨 밀짚모자, 크림 블라우스와 연보라 팔토시, 보라 조끼, 보라 꽃무늬
일바지(발목을 오므림), 초록 장화, 목에 건 출입증. 두 손으로 드는 삽(봉 자리, 손잡이 끝 D자 손잡이·앞 끝 은색 날)과
등에 멘 흰 쌀 포대. 장비 자세를 쓴다. 기본형.
겉모습은 대표 일러스트(reference/agriculture.png)를 따른다. 포대·출입증의 글자와 로고는 그리지 않는다(설계 2절).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
import math

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps as _caps

PAL = {
    "line": "#1a1c2c", "eye": "#22243a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#f6caa2", "skinS": "#dc9168", "skinL": "#8e5133", "blush": "#f28a86", "mouth": "#b03b45",
    "hair": "#6a3e22", "hairS": "#4a2914", "hairH": "#8f5c38", "hairL": "#1f1006",
    "straw": "#e9c47a", "strawS": "#c49a4e", "strawH": "#f6dea2", "strawL": "#5c4216",
    "ribbon": "#ee6f9c", "ribbonS": "#c44b78",
    "blouse": "#f6eedc", "blouseS": "#d6c8ac", "cuff": "#c9b4ea", "cuffS": "#9f88cc",
    "vest": "#6a3f96", "vestS": "#4c2b70", "vestH": "#8a62b6", "vestL": "#1e0d33",
    "pant": "#7a4aa6", "pantS": "#58337e", "pantL": "#240f3d", "flower": "#f6dbe8", "flowerC": "#f08fb0",
    "boot": "#5f8f3e", "bootS": "#41692a", "bootH": "#8fbe68", "bootL": "#16280c",
    "sack": "#f1ece0", "sackS": "#cfc6b2", "sackL": "#625a48", "tie": "#b9a47c",
    "steel": "#c6ccd4", "steelS": "#8e97a4", "steelL": "#3b424c",
    "wood": "#9a6236", "woodS": "#6d4122", "woodL": "#2c1709",
    "card": "#e8f0ff", "cord": "#2b5d8a",
}

# 몸 다양화(설계 6절): 조금 다부진 몸(보통 덩치). 둥근 눈·바깥이 올라간 눈썹·크게 웃는 입·볼 홍조.
GIRTH, LIMB = 1.04, 1.0          # 몸통 가로 배율, 굵은 막대(팔다리·신발) 배율
FACE = faces.make(eye="round", brow="arched", mouth="wide")


def caps(path, x1, y1, x2, y2, width):
    """굵은 막대(폭 5 이상: 팔다리·신발)만 덩치만큼 굵게 그린다. 가는 줄·소품은 그대로."""
    _caps(path, x1, y1, x2, y2, width * LIMB if width >= 5 else width)


def _along(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _sack(c, k):
    """등에 멘 흰 쌀 포대: 등 뒤로 불룩 나온 자루와 위로 묶은 주둥이(몸통 위, 땋은 머리 아래). 윗몸을 따라 움직인다."""
    if k.sack > 0.5:
        return
    with c.moved(k.ux - 18, k.uy + 53, -0.6):
        c.shade(lambda p: ell(p, 0, 0, 8.5, 6.8), "sack", "sackS", 1.6, -1.6)
        c.fill(lambda p: caps(p, 7.5, -1, 11, -2.4, 2.6), "sack")                               # 주둥이
        c.fill(lambda p: caps(p, 7.6, -1.6, 8.6, -1.2, 2.8), "tie")                             # 묶은 끈


def _leg(c, hip, knee, ankle, width: float, cloth: str, dark: str, boot: str, boot_dark: str, flowers: bool) -> None:
    """넉넉한 일바지(무릎 아래로 부풀었다 발목에서 오므림)와 초록 장화."""
    def leg(p):
        caps(p, *hip, *knee, width)
        caps(p, *knee, *_along(knee, ankle, 0.62), width + 1.6)
    c.shade(lambda p: caps(p, *_along(knee, ankle, 0.55), ankle[0], ankle[1] + 2, 7.2), boot, boot_dark, 1.2, -1)
    c.shade(lambda p: caps(p, ankle[0] - 3, ankle[1] + 3.2, ankle[0] + 6.5, ankle[1] + 3.2, 6.4),
            boot, boot_dark, 0, -2)
    c.shade(leg, cloth, dark, 2, -1)
    if flowers:                                                                                 # 꽃무늬 두 송이
        for t, side in ((0.35, 1.6), (0.85, -1.4)):
            x, y = _along(hip, knee, t) if t < 0.5 else _along(knee, ankle, t - 0.5)
            c.fill(lambda p, x=x, y=y: ell(p, x + side, y, 1.6, 1.6), "flower")
            c.fill(lambda p, x=x, y=y: ell(p, x + side, y, 0.6, 0.6), "flowerC")


def _back_leg(c, k):
    _leg(c, k.hip_b, k.kn_b, k.an_b, 10, "pantS", "pantL", "bootS", "bootL", False)


def _front_leg(c, k):
    _leg(c, k.hip_f, k.kn_f, k.an_f, 10.4, "pant", "pantS", "boot", "bootS", True)


def _arm(c, shoulder, elbow, hand, cloth: str, cuff: str) -> None:
    """크림 블라우스 소매와 아래팔의 연보라 팔토시."""
    c.fill(lambda p: caps(p, *shoulder, *elbow, 8), cloth)
    c.fill(lambda p: caps(p, *elbow, *_along(elbow, hand, 0.8), 8.2), cuff)


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "blouseS", "cuffS")


def _torso(c, k):
    def vest(p):
        p.moveTo(-10.5, 44)
        p.lineTo(10.5, 44)
        p.quadTo(14, 45, 14, 50)
        p.lineTo(13, 70)
        p.lineTo(-11.5, 70)
        p.lineTo(-13, 50)
        p.quadTo(-13, 45, -10.5, 44)
        p.closeSubpath()
    with c.moved(k.ux, k.uy), c.widened(0, GIRTH):
        c.fill(lambda p: poly(p, [(-11, 66), (12.5, 66), (12, 72), (-10.5, 72)]), "pant")       # 일바지 허리
        c.shade(vest, "vest", "vestS", 3.5, -2)
        c.fill(lambda p: poly(p, [(1, 44), (9.5, 44), (6, 57), (4, 57)]), "blouse")              # 블라우스 앞섶
        c.fill(lambda p: poly(p, [(2.5, 44), (8, 44), (5.2, 47.5)]), "skin")                    # 목
        c.fill(lambda p: poly(p, [(-1, 43.5), (4, 43.5), (2, 47)]), "blouse")                    # 둥근 깃
        c.fill(lambda p: p.addRect(-10, 60, 7, 5), "vestH")                                     # 주머니
        c.fill(lambda p: ell(p, 5, 61, 1.2, 1.2), "vestL")                                      # 단추
        c.fill(lambda p: caps(p, 1, 46, -2, 53, 1.2), "cord")
        c.fill(lambda p: p.addRect(-5.2, 53, 5.4, 6.4), "card")


def _braid(c, k):
    """뒤통수에서 등으로 늘어진 땋은 머리(두 마디와 분홍 끈)."""
    with c.moved(k.hx, k.hy):
        for y, rx in ((33, 4.4), (40, 4), (46.5, 3.6)):
            c.shade(lambda p, y=y, rx=rx: ell(p, -15 + (y - 33) * 0.1, y, rx, 3.8), "hair", "hairS", 0.8, -0.8)
        c.fill(lambda p: ell(p, -13.6, 50.4, 2.2, 1.4), "ribbon")


def _head(c, k):
    """옆으로 넘긴 갈색 앞머리와 귀 뒤로 흐르는 머리, 분홍 리본 밀짚모자(챙이 넓다)."""
    def hair(p):
        p.moveTo(-19, 32)
        p.quadTo(-23, 14, -8, 9)
        p.quadTo(8, 5, 20, 11)
        p.quadTo(25, 15, 24, 22)
        p.quadTo(14, 15, 3, 18)
        p.lineTo(-8, 24)
        p.lineTo(-11, 34)
        p.closeSubpath()

    def brim(p):
        p.moveTo(-24, 12)
        p.quadTo(4, 4, 33, 12)
        p.quadTo(34, 15, 30, 15)
        p.quadTo(4, 9, -22, 16)
        p.quadTo(-27, 15, -24, 12)
        p.closeSubpath()

    def crown(p):
        p.moveTo(-14, 12)
        p.quadTo(-12, -4, 4, -4)
        p.quadTo(19, -4, 20, 11)
        p.closeSubpath()
    with c.moved(k.hx, k.hy):
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.shade(hair, "hair", "hairS", 2, -2)
        c.fill(lambda p: caps(p, 21, 18, 23, 29, 1.6), "hair")
        c.fill(lambda p: ell(p, -8.5, 27, 3, 4), "skinS")                                       # 귀
        c.shade(crown, "straw", "strawS", 1.6, -1.6)
        c.fill(lambda p: poly(p, [(-14, 7.5), (20, 7.5), (20.3, 11), (-14.4, 11)]), "ribbon")   # 모자 띠
        c.shade(brim, "straw", "strawS", 0, 1)
        c.fill(lambda p: caps(p, -9, 1, 8, -1, 1.2), "strawH")
        c.fill(lambda p: poly(p, [(-14, 9), (-23, 3), (-24, 11)]), "ribbon")                    # 뒤로 늘어진 리본
        c.fill(lambda p: poly(p, [(-14, 10), (-22, 16), (-18, 18)]), "ribbonS")


def _shovel(c, k):
    """두 손이 쥔 봉 자리의 삽: 나무 자루, 뒤 끝 D자 손잡이, 앞 끝 은색 날(끝이 뾰족한 둥근 날)."""
    angle = math.atan2(k.tip[1] - k.tail[1], k.tip[0] - k.tail[0])
    c.shade(lambda p: caps(p, *k.tail, *_along(k.tail, k.tip, 0.8), 2.6), "wood", "woodS", 0.5, 0.5)
    with c.moved(k.tail[0], k.tail[1], angle):
        c.fill(lambda p: poly(p, [(4.4, -3.2), (0, -3.2), (0, 3.2), (4.4, 3.2), (4.4, 1.8), (1.4, 1.8),
                                  (1.4, -1.8), (4.4, -1.8)]), "wood")                            # D자 손잡이(자루 끝 안쪽, 벽 시험)
    with c.moved(k.tip[0], k.tip[1], angle):
        c.shade(lambda p: poly(p, [(-12.4, -4.2), (-4.9, -4.2), (0, 0), (-4.9, 4.2), (-12.4, 4.2)]),
                "steel", "steelS", 0, 1)                                                        # 날(끝이 봉 끝, 벽 시험)
        c.fill(lambda p: caps(p, -11.4, 0, -4.4, 0, 0.9), "steelS")                             # 날 가운데 골


def _back_hand(c, k):
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS", "skinL", 0.7, -0.7)


SACK_OVERHEAD = 8                # 뒷손이 뒷어깨보다 이만큼 넘게 높으면 포대를 머리 뒤에 그린다(얼굴을 가리지 않게)


def _sack_shape(c, k) -> None:
    angle = math.atan2(k.bh[1] - k.sh_b[1], k.bh[0] - k.sh_b[0])
    with c.moved(k.bh[0], k.bh[1], angle):
        c.shade(lambda p: ell(p, 10, 0, 9.5, 7.6), "sack", "sackS", 1.6, -1.6)
        c.fill(lambda p: caps(p, -0.5, 0, 2.5, 0, 2.8), "tie")                                # 묶은 주둥이
    c.shade(lambda p: ell(p, k.bh[0], k.bh[1], 4.3, 4.3), "skinS", "skinL", 0.7, -0.7)       # 주둥이를 쥔 손


def _overhead(k) -> bool:
    return k.sh_b[1] - k.bh[1] > SACK_OVERHEAD


def _sack_raised(c, k):
    """자세 값 sack이 0.5를 넘고 뒷손을 머리 위로 들었으면 쌀 포대를 머리 뒤에 그린다(머리보다 먼저)."""
    if k.sack > 0.5 and _overhead(k):
        _sack_shape(c, k)


def _sack_in_hand(c, k):
    """자세 값 sack이 0.5를 넘으면 쌀 포대를 등에서 내려 뒷손(뗀 손)으로 주둥이를 쥔다: 자루는 어깨에서 손으로 가는 방향으로
    손 너머에 매달린다(휘두르는 기술: 산지 직송·밥심). 머리 위로 든 때 말고는 맨 앞에 그린다."""
    if k.sack > 0.5 and not _overhead(k):
        _sack_shape(c, k)


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "blouse", "cuff")


def _front_hand(c, k):
    c.fill(lambda p: ell(p, k.fh[0], k.fh[1], 4.4, 4.4), "skin")


PARTS = (
    Part("pantL", _back_leg),
    Part("pantL", _front_leg),
    Part("vestL", _back_arm),
    Part("vestL", _torso),
    Part("sackL", _sack),
    Part("hairL", _braid),
    Part("sackL", _sack_raised),
    Part("hairL", _head, face=True),
    Part("woodL", _shovel),
    Part("skinL", _back_hand),
    Part("vestL", _front_arm),
    Part("skinL", _front_hand),
    Part("sackL", _sack_in_hand),        # 앞으로 휘두르는 포대는 맨 앞
)

LOOK = Look(PAL, PARTS, FACE)
