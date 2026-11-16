"""성평등가족부 겉모습(2026-11-16 사용자 승인. 설계 5절·13절·16절, 4단계 4묶음).

등불 정령(성별·나이 없음, 사용자 결정 2026-11-15: "성평등부 캐릭터를 인간이 아닌 '정령'으로", 등불 정령,
"파란색만 있으면 너무 남성 같아, 빨간색도 섞어줘"). 파랑·빨강이 번갈아 섞인 불꽃 몸과 가운데 금빛 불씨, 위로 뻗은 불꽃 끝
머리, 다리 대신 불꽃 꼬리로 떠 있다. 파랑·빨강 줄무늬 뜨개 목도리와 목에 건 출입증(글자 없음). 앞손 빨강·뒷손 파랑.
맨몸 자세를 쓴다. 기본형. 겉모습은 대표 일러스트(reference/family.png)를 따른다.

꼬리는 다리 자리에 그리는 그림이다. 판정·몸 상자·그림자·뼈대는 사람과 같다(4묶음 계획 '정한 것'). 꼬리 끝은 서 있을 때
두 발목 가운데에서 위로 떠 있고, 앞발을 차거나 내밀면 그 발로 휩쓸려 간다(맨몸 공통 발차기의 판정이 발 자리에 있다).
얼굴은 기후부와 같은 칸 단위 얼굴을 쓴다. 부위는 뒤에서 앞 순서다. 좌표는 키 100 단위, 캐릭터는 오른쪽을 본다(rig.py).
"""
from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.raster import Look, Part, ell, poly
from tools.ministry_fighter_art.raster import caps

PAL = {
    "line": "#1a1c2c", "eye": "#1d3f9a", "white": "#ffffff", "sky": "#6fc3f0",
    "skin": "#fff3e2", "skinS": "#f2d6ae", "skinL": "#9a6a3a", "blush": "#ff9aa8", "mouth": "#a8324a",
    "hairS": "#1d3fa8",
    "flameR": "#e8323a", "flameRS": "#b01e2a", "flameRH": "#ff7a6a", "flameRL": "#5a0e14",
    "flameB": "#2f62e0", "flameBS": "#1a3a9c", "flameBH": "#7aa2ff", "flameBL": "#0e1d5a",
    "ember": "#ffc83a", "emberS": "#f0961e", "emberH": "#fff1a6",
    "knitR": "#c8283a", "knitB": "#2a4cc0",
    "card": "#e8f0ff", "cord": "#2b3f9a",
}

# 몸 다양화(설계 6절): 보통 몸. 큰 눈·눈썹 없음·웃는 입·볼 홍조(차분한 미소).
FACE = faces.make(eye="big", mouth="smile")
FLOAT = 4                        # 두 발이 다 땅에 있을 때 꼬리 끝이 발목 가운데에서 떠 있는 높이
FLOOR = 97.5                     # 꼬리 불꽃의 아래 끝(앉거나 넘어져도 땅 밑으로 들어가지 않는다)
KICK_X, KICK_LIFT = 8, 12        # 앞발이 서 있는 자리(20)보다 이만큼 나가거나 이만큼 들리면 꼬리 끝이 그 발로 다 간다


def _lerp(a, b, t: float) -> tuple:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _tail_tip(k) -> tuple:
    """꼬리 끝. 서 있으면 두 발목 가운데(조금 뒤, 위로 FLOAT), 앞발을 차거나 내밀면 그 발 끝 쪽으로."""
    rest = ((k.an_f[0] + k.an_b[0]) / 2 - 3, (k.an_f[1] + k.an_b[1]) / 2 - FLOAT)
    kick = (k.an_f[0] + 7, k.an_f[1] + 1)                                  # 발끝(신발 앞) 자리
    lift = 93 - k.an_f[1]
    weight = min(1.0, max(0.0, (k.an_f[0] - 20) / KICK_X + lift / KICK_LIFT))
    return _lerp(rest, kick, weight)


def _tail_points(k, shift: float = 0.0):
    """엉덩이 가운데에서 꼬리 끝까지 뒤로 휜 곡선 위의 (점, 반지름). 뒤로 갈수록 가늘다."""
    root = (k.ux * 0.6 + shift, 67 + k.uy)
    tip = _tail_tip(k)
    bend = ((root[0] + tip[0]) / 2 - 8, (root[1] + tip[1]) / 2 + 1)
    points = []
    for step in range(9):
        t = step / 8
        a, b = _lerp(root, bend, t), _lerp(bend, tip, t)
        (x, y), r = _lerp(a, b, t), 12 - 10.4 * t ** 0.8
        y = min(y, FLOOR - 1.5)
        points.append(((x, y), max(0.8, min(r, FLOOR - y))))
    return points


def _chain(path, points, scale: float = 1.0, dx: float = 0.0) -> None:
    for (x, y), r in points:
        ell(path, x + dx, y, max(0.8, r * scale), max(0.8, r * scale))
    for ((x1, y1), r1), ((x2, y2), _r2) in zip(points, points[1:]):
        caps(path, x1 + dx, y1, x2 + dx, y2, max(1.6, 2 * r1 * scale))


def _tail(c, k):
    """다리 대신 불꽃 꼬리: 빨강 바깥, 뒤쪽 파랑 갈래, 흰 결 한 줄."""
    points = _tail_points(k)
    c.shade(lambda p: _chain(p, points), "flameR", "flameRS", 1.5, -1)
    for (x, y), r in points[1:6]:                                                               # 뒤쪽 파랑 불꽃 혀
        c.fill(lambda p, x=x, y=y, r=r: poly(p, [(x - r * 0.95, y - 2), (x - r * 0.2, y - 1),
                                                 (x - r * 0.75, y + 3.5)]), "flameB")
    c.fill(lambda p: _chain(p, points[:3], 0.45, 1), "ember")                                  # 위쪽 금빛 속불
    for ((x1, y1), _r1), ((x2, y2), _r2) in zip(points[3:6], points[4:7]):
        c.fill(lambda p, x1=x1, y1=y1, x2=x2, y2=y2: caps(p, x1 + 2, y1, x2 + 1.2, y2, 1.1), "flameRH")


def _arm(c, shoulder, elbow, hand, base: str, dark: str, light: str) -> None:
    def arm(p):
        caps(p, *shoulder, *elbow, 7.6)
        caps(p, *elbow, *_lerp(elbow, hand, 0.8), 6.8)
    c.shade(arm, base, dark, 1.6, -1.2)
    c.fill(lambda p: caps(p, *_lerp(shoulder, elbow, 0.2), *_lerp(elbow, hand, 0.3), 1.3), light)       # 불꽃 결


def _back_arm(c, k):
    _arm(c, k.sh_b, k.el_b, k.bh, "flameB", "flameBS", "flameBH")


def _torso(c, k):
    """불꽃 몸: 뒤쪽 파랑, 앞쪽 빨강, 가운데 금빛 불씨. 목도리·출입증."""
    def body(p):
        p.moveTo(-10, 43)
        p.lineTo(11, 43)
        p.quadTo(16, 52, 12, 64)
        p.quadTo(8, 72, 0, 74)
        p.quadTo(-9, 72, -13, 63)
        p.quadTo(-15, 51, -10, 43)
        p.closeSubpath()
    with c.moved(k.ux, k.uy):
        c.shade(body, "flameB", "flameBS", 2, -1.5)
        c.fill(lambda p: poly(p, [(2, 44), (11, 43), (15, 52), (12, 64), (5, 71), (6, 62), (3, 55),
                                  (6, 50)]), "flameR")                                           # 앞쪽 빨강 갈래
        c.fill(lambda p: poly(p, [(-11, 47), (-7, 52), (-12, 60), (-8, 66), (-13, 63)]), "flameBH")
        c.shade(lambda p: ell(p, 1.5, 61, 6.2, 8.2), "ember", "emberS", 1, -1)                  # 가운데 금빛 불씨
        c.fill(lambda p: ell(p, 2.5, 59, 2.4, 3.6), "emberH")
        c.fill(lambda p: caps(p, -2, 46, 2, 54, 1.3), "cord")
        c.fill(lambda p: p.addRect(-0.8, 53.5, 5.6, 6.2), "card")                               # 출입증(글자 없음)


def _scarf(c, k):
    """파랑·빨강 줄무늬 뜨개 목도리와 앞으로 늘어진 두 끝."""
    with c.moved(k.ux, k.uy):
        c.fill(lambda p: caps(p, -10, 43, 12, 42, 6.4), "knitB")
        for x in (-6, 0, 6):
            c.fill(lambda p, x=x: poly(p, [(x, 39.5), (x + 3, 39.4), (x + 3, 45.6), (x, 45.7)]), "knitR")
        c.fill(lambda p: poly(p, [(5, 44), (11, 44), (12, 55), (6, 56)]), "knitR")              # 늘어진 끝
        for y in (47, 51):
            c.fill(lambda p, y=y: poly(p, [(5.2, y), (11.3, y), (11.5, y + 1.8), (5.5, y + 1.8)]), "knitB")


FLAMES_BACK = [(-17, 37), (-27, 27), (-20, 24), (-27, 12), (-17, 14), (-19, 1), (-9, 9), (-6, -4), (2, 6),
               (6, 12), (-3, 18), (-13, 26)]
FLAMES_TOP = [(-9, 14), (-5, -1), (2, 7), (8, -7), (12, 5), (19, -1), (19, 9), (26, 6), (23, 17), (11, 16), (0, 18)]
FRINGE = [(-7, 17), (-1, 9), (3, 15), (9, 8), (13, 15), (19, 11), (21, 19), (9, 20), (-4, 22)]


def _head(c, k):
    """크림빛 얼굴과 위로 뻗은 불꽃 머리(뒤 파랑, 위 빨강, 흰 결), 이마의 작은 불꽃 끝."""
    with c.moved(k.hx, k.hy):
        c.shade(lambda p: poly(p, FLAMES_BACK), "flameB", "flameBS", 1.5, -1.5)
        c.shade(lambda p: poly(p, FLAMES_TOP), "flameR", "flameRS", 1.5, -1.5)
        c.fill(lambda p: caps(p, -14, 22, -20, 9, 1.4), "white")
        c.fill(lambda p: caps(p, 4, 6, 8, -3, 1.4), "white")
        c.fill(lambda p: ell(p, 5, 27.5, 17.5, 15), "skin")
        c.fill(lambda p: poly(p, FRINGE), "flameR")
        c.fill(lambda p: poly(p, [(-7, 17), (-1, 9), (1, 14), (-3, 21)]), "flameB")


def _hand(c, center, base: str, dark: str, thumb_up: bool) -> None:
    """불꽃 손(벙어리장갑 모양): 손바닥과 엄지."""
    x, y = center
    c.shade(lambda p: ell(p, x, y, 4.6, 4.2), base, dark, 0.8, -0.8)
    c.fill(lambda p: ell(p, x + 2.6, y - 3.4 if thumb_up else y + 3.4, 1.7, 1.7), base)


def _back_hand(c, k):
    _hand(c, k.bh, "flameB", "flameBS", True)


def _front_arm(c, k):
    _arm(c, k.sh_f, k.el_f, k.fh, "flameR", "flameRS", "flameRH")


def _front_hand(c, k):
    _hand(c, k.fh, "flameR", "flameRS", True)


PARTS = (
    Part("flameRL", _tail),
    Part("flameBL", _back_arm),
    Part("flameBL", _torso),
    Part("flameBL", _scarf),
    Part("flameBL", _back_hand),
    Part("flameBL", _head, face=True),
    Part("flameRL", _front_arm),
    Part("flameRL", _front_hand),
)

LOOK = Look(PAL, PARTS, FACE)
