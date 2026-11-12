"""승인된 시안(character-motion.html)의 4초 움직임 48장을 그대로 다시 만든다.

숨 고르기 → 찌르기 → 바람개비를 돌려 회오리 날리기. 그림 방식을 옮긴 결과가 시안과 같은지 대조하는 데만
쓴다(tests/test_ministry_fighter_art.py). 게임의 동작은 poses/ 자료에서 나온다.
"""
import math

from tools.ministry_fighter_art import raster, rig
from tools.ministry_fighter_art.looks import climate
from tools.ministry_fighter_art.raster import Look, Part, poly
from tools.ministry_fighter_art.rig import TAU, Pose

FRAMES = 48
K0 = Pose()
KEYS = [
    (0, K0), (15, K0),
    (17, K0.but(ux=-4, uy=1, bh=(-20, 63), fh=(12, 53), ffx=15, ffl=2, bob=0)),
    (19, K0.but(ux=10, uy=4, bh=(2, 60), fh=(36, 52), ffx=31, bob=0, amp=2)),
    (21, K0.but(ux=10, uy=4, bh=(2, 60), fh=(36, 52), ffx=31, bob=0)),
    (24, K0), (27, K0),
    (29, K0.but(ux=-4, uy=1, bh=(-14, 58), fh=(18, 55), spin=TAU / 5, amp=2.5, bob=0)),
    (33, K0.but(ux=-4, uy=1, bh=(-14, 58), fh=(18, 55), spin=TAU / 4, amp=3, bob=0)),
    (35, K0.but(ux=6, uy=2, bh=(-4, 57), fh=(30, 53), ffx=22, spin=TAU / 6, amp=2, bob=0)),
    (39, K0.but(ux=6, uy=2, bh=(-4, 57), fh=(30, 53), ffx=22, spin=TAU / 10, amp=1.5, bob=0)),
    (44, K0), (48, K0),
]


def _wind(c, k):
    wind = k.fx.get("wind")
    if wind is None:
        return
    x, y, r, rotation = wind
    with c.moved(x, y, rotation):
        for radius, color, start in ((r, "tealH", 0), (r * 0.62, "white", 2.2), (r * 0.26, "tealH", 4.1)):
            c.stroke_arc(radius, start, start + 4.4, 3.2, color)


def _spark(c, k):
    spark = k.fx.get("spark")
    if spark is None:
        return
    x, y, size = spark
    points = []
    for index in range(8):
        radius, angle = (size * 0.36 if index % 2 else size), index * TAU / 8
        points.append((x + math.cos(angle) * radius, y + math.sin(angle) * radius))
    c.fill(lambda p: poly(p, points), "white")


LOOK = Look(climate.PAL, climate.PARTS + (Part("tealS", _wind), Part("yelS", _spark)), climate.face)


def skeletons(n: int = 36) -> list:
    result, poses = rig.animate(KEYS, FRAMES, n=n, loop=True)
    blow_from = rig.staff_of(poses[35])[1]
    for t, skeleton in enumerate(result):
        if 35 <= t <= 45:
            k = t - 35
            radius = (8 + k * 0.45) * {44: 0.65, 45: 0.35}.get(t, 1)
            skeleton.fx["wind"] = (blow_from[0] + 8 + k * 4.4, blow_from[1] - 3, radius, -k * 0.9)
        if t in (19, 20):
            skeleton.fx["spark"] = (skeleton.tip[0] + 18, skeleton.tip[1] - 1, 9 if t == 19 else 6)
    return result


def frames(n: int = 36) -> list:
    return [raster.render(LOOK, skeleton, n) for skeleton in skeletons(n)]
