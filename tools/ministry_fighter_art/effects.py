"""효과 그림(캐릭터 시트와 따로 굽는다). 좌표는 키 100 단위이고 (0, 0)이 효과의 기준점이다.

- breeze: 기후부 「바람도 출근한다」의 작은 회오리(시안의 회오리 모양·색). 기준점은 한가운데.
- gale: 필살기의 큰 회오리. 기준점은 한가운데.
- breeze_ex: 강화판 「바람도 출근한다」의 금빛 회오리. ex_spark: 강화판을 낼 때 몸에 붙는 금빛 고리. 기준점은 한가운데.
- hit_star: 맞았을 때의 별. block_puff: 막았을 때의 바람 고리. 기준점은 한가운데.
- dust: 착지·넘어질 때 발밑 먼지. 기준점은 땅에 닿는 가운데.
- coin: 재정경제부 「티끌 모아 태산」의 도는 금빛 동전. coin_ex: 강화판의 동전 셋. 기준점은 한가운데(4단계).
피·상처는 그리지 않는다(설계 2절). 타격은 별·먼지·바람으로만 보인다.
"""
from dataclasses import dataclass
import math
from types import SimpleNamespace
from typing import Callable

from tools.ministry_fighter_art import raster
from tools.ministry_fighter_art.raster import Look, Part, ell, poly

TAU = math.pi * 2
BOUNDS = (56, 56, 112, 112)              # 기준점이 칸 한가운데에 온다
PAL = {
    "line": "#1a1c2c", "white": "#ffffff",
    "teal": "#25a797", "tealS": "#177a78", "tealH": "#6fd9c4",
    "yel": "#ffd84a", "yelS": "#e3a52c",
    "sky": "#6fc3f0", "skyS": "#3f8fc4",
    "dust": "#e4dccd", "dustS": "#aea392",
    "gold": "#ffcc33", "goldS": "#d99a1e", "goldL": "#8a5a10",
}
COIN_WIDTH = (6.5, 4, 1.6, 4)            # 동전이 도는 모습: 장마다 가로 반지름


@dataclass(frozen=True)
class Effect:
    frames: int
    tint: str
    draw: Callable                       # draw(canvas, 장 번호)


def _whirl(c, radius: float, turn: float, rings, width: float) -> None:
    with c.moved(0, 0, turn):
        for scale, color, start in rings:
            c.stroke_arc(radius * scale, start, start + 4.4, width, color)


def _breeze(c, index: int) -> None:
    _whirl(c, 14, -index * TAU / 4, ((1, "tealH", 0), (0.62, "white", 2.2), (0.26, "tealH", 4.1)), 3.2)


def _breeze_ex(c, index: int) -> None:
    _whirl(c, 16, -index * TAU / 4, ((1, "yel", 0), (0.62, "white", 2.2), (0.26, "yel", 4.1)), 3.6)


def _ex_spark(c, index: int) -> None:
    radius = (8, 13, 17)[index]
    for start in (0.2, 1.8, 3.4, 5.0):
        c.stroke_arc(radius, start, start + 1.1 - index * 0.2, 3, "yel" if start < 3 else "white")


def _gale(c, index: int) -> None:
    rings = ((1, "tealH", 0), (0.8, "white", 1.4), (0.6, "tealH", 2.9), (0.4, "white", 4.3), (0.2, "tealH", 5.6))
    _whirl(c, 31, -index * TAU / 4, rings, 3.6)


def _star(points: int, outer: float, inner: float, turn: float = 0.0):
    return [(math.cos(turn + i * TAU / (points * 2)) * (inner if i % 2 else outer),
             math.sin(turn + i * TAU / (points * 2)) * (inner if i % 2 else outer)) for i in range(points * 2)]


def _hit_star(c, index: int) -> None:
    size = (10, 16, 12)[index]
    c.fill(lambda p: poly(p, _star(4, size, size * 0.36, index * 0.4)), "white")
    if index:
        c.fill(lambda p: poly(p, _star(4, size * 0.45, size * 0.2, index * 0.4)), "yel")


def _block_puff(c, index: int) -> None:
    radius = (7, 11, 14)[index]
    for start in (0.3, 2.4, 4.5):
        c.stroke_arc(radius, start, start + 1.3 - index * 0.25, 3, "white" if start < 2 else "sky")


def _dust(c, index: int) -> None:
    spread, size, lift = ((5, 6.5, 4), (10, 6, 6), (15, 4.5, 9))[index]
    for side in (-1, 1):
        c.fill(lambda p: ell(p, side * spread, -lift, size, size * 0.8), "dust")
        c.fill(lambda p: ell(p, side * (spread + 4), -lift + 2, size * 0.6, size * 0.5), "dustS")


def _coin_at(c, x: float, y: float, width: float, radius: float = 6.5) -> None:
    c.fill(lambda p: ell(p, x, y, width, radius), "gold")
    if width > 3:                        # 앞면이 보일 때만 안쪽 테와 빛
        c.fill(lambda p: ell(p, x - width * 0.2, y - radius * 0.25, width * 0.35, radius * 0.3), "white")
        c.fill(lambda p: ell(p, x + width * 0.25, y + radius * 0.3, width * 0.3, radius * 0.25), "goldS")


def _coin(c, index: int) -> None:
    _coin_at(c, 0, 0, COIN_WIDTH[index])


def _coin_ex(c, index: int) -> None:
    for number, (x, y) in enumerate(((-7, 4), (7, 4), (0, -7))):
        _coin_at(c, x, y, COIN_WIDTH[(index + number) % 4], 5.2)


EFFECTS = {
    "breeze": Effect(4, "tealS", _breeze),
    "breeze_ex": Effect(4, "yelS", _breeze_ex),
    "gale": Effect(4, "tealS", _gale),
    "ex_spark": Effect(3, "yelS", _ex_spark),
    "hit_star": Effect(3, "yelS", _hit_star),
    "block_puff": Effect(3, "skyS", _block_puff),
    "dust": Effect(3, "dustS", _dust),
    "coin": Effect(4, "goldL", _coin),
    "coin_ex": Effect(4, "goldL", _coin_ex),
}


def frames(name: str, n: int = 36) -> list:
    effect = EFFECTS[name]
    still = SimpleNamespace(tilt=0, shadow_x=0)
    result = []
    for index in range(effect.frames):
        look = Look(PAL, (Part(effect.tint, lambda c, k, i=index: effect.draw(c, i)),))
        result.append(raster.render(look, still, n, BOUNDS))
    return result
