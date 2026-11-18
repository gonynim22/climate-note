"""효과 그림(캐릭터 시트와 따로 굽는다). 좌표는 키 100 단위이고 (0, 0)이 효과의 기준점이다.

- breeze: 기후부 「바람도 출근한다」의 작은 회오리(시안의 회오리 모양·색). 기준점은 한가운데.
- gale: 필살기의 큰 회오리. 기준점은 한가운데.
- breeze_ex: 강화판 「바람도 출근한다」의 금빛 회오리. ex_spark: 강화판을 낼 때 몸에 붙는 금빛 고리. 기준점은 한가운데.
- hit_star: 맞았을 때의 별. block_puff: 막았을 때의 바람 고리. 기준점은 한가운데.
- super_star: 초필살기(그 탄 포함)가 맞힌 큰 별(흰 여덟 갈래 + 금빛 속, 장마다 커졌다 줄며 돈다). 기준점은 한가운데
  (2026-11-18 초필살기 컷인 설계, 모든 캐릭터 같은 색).
- dust: 착지·넘어질 때 발밑 먼지. 기준점은 땅에 닿는 가운데.
- coin: 재정경제부 「티끌 모아 태산」의 도는 금빛 동전. coin_ex: 강화판의 동전 셋. 기준점은 한가운데(4단계).
- drone: 과학기술정보통신부 「신호 양호」의 옆에서 본 작은 드론(은색 몸통·주황 띠, 날개가 돈다). drone_ex: 강화판의
  금빛 드론(조금 크다). 기준점은 한가운데(4단계 2묶음).
- sound: 행정안전부 「안내 방송」·「질서 있는 대피」의 앞으로 벌어지는 겹친 호 셋(흰색·하늘색). sound_ex: 강화판과
  「골든 타임」의 금빛 호 넷(조금 크다). sound_low: 「질서 있는 대피」의 바닥을 타고 가는 낮은 호 둘(땅 밑으로 내려가지
  않게 납작하다). 기준점은 한가운데(4단계 3묶음).
- ribbon: 기획처·진화 「꼼꼼한 검토」의 곧게 나는 빨간 체크 리본(흰 윤기). ribbon_ex: 강화판의 리본 셋.
  coin_rain: 재경부·진화 「안정 성장」의 쏟아지는 금화 비(넓은 띠, 장마다 아래로 흐른다). 기준점은 한가운데(진화 보스).
- heart: 성평등가족부 「따뜻한 안부」의 천천히 떠가는 빨간 하트 불씨(가운데 금빛 작은 하트, 흰 윤기, 장마다 살짝 뛴다).
  heart_ex: 강화판의 큰 하트와 둘레의 금빛 작은 하트 둘. 기준점은 한가운데(4단계 4묶음). 앞 효과와 같은 색만 쓴다.
- wave: 해양수산부 「깨끗한 바다」의 바닥을 타고 가는 낮은 파도(하늘색 물마루와 흰 물보라, 장마다 마루가 말린다).
  wave_ex: 강화판의 높은 파도 둘. 기준점은 한가운데(땅 밑으로 내려가지 않게 납작하다, 4단계 4묶음). 앞 효과와 같은 색만 쓴다.
피·상처는 그리지 않는다(설계 2절). 타격은 별·먼지·바람으로만 보인다.
"""
from dataclasses import dataclass
import math
from types import SimpleNamespace
from typing import Callable

from tools.ministry_fighter_art import raster
from tools.ministry_fighter_art.raster import Look, Part, caps, ell, poly

TAU = math.pi * 2
BOUNDS = (56, 56, 112, 112)              # 기준점이 칸 한가운데에 온다
PAL = {
    "line": "#1a1c2c", "white": "#ffffff",
    "teal": "#25a797", "tealS": "#177a78", "tealH": "#6fd9c4",
    "yel": "#ffd84a", "yelS": "#e3a52c",
    "sky": "#6fc3f0", "skyS": "#3f8fc4",
    "dust": "#e4dccd", "dustS": "#aea392",
    "gold": "#ffcc33", "goldS": "#d99a1e", "goldL": "#8a5a10",
    "drone": "#e3e8ef", "droneS": "#9aa4b4", "droneL": "#454d5c", "orange": "#ff8a3d", "led": "#4fdc8a",
    "ribbon": "#e8323a", "ribbonS": "#a81e26", "ribbonL": "#5a0e12",
}
COIN_WIDTH = (6.5, 4, 1.6, 4)            # 동전이 도는 모습: 장마다 가로 반지름
ROTOR_WIDTH = (7, 4.5, 1.5, 4.5)               # 드론 날개가 도는 모습: 장마다 가로 반지름(두 날개는 반 바퀴 어긋난다)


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


def _super_star(c, index: int) -> None:
    size = (30, 44, 37)[index]
    turn = index * 0.25
    c.fill(lambda p: poly(p, _star(8, size, size * 0.42, turn)), "white")
    c.fill(lambda p: poly(p, _star(8, size * 0.6, size * 0.3, turn + 0.2)), "gold")
    c.fill(lambda p: poly(p, _star(4, size * 0.3, size * 0.14, turn)), "white")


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


def _drone_at(c, index: int, body: str, shade: str, stripe: str, light: str, scale: float) -> None:
    """옆에서 본 작은 드론: 둥근 몸통·띠·앞 불빛, 두 팔 끝에서 도는 날개, 아래 발판. 장마다 위아래로 살짝 뜬다."""
    def at(x: float, y: float) -> tuple:
        return x * scale, y * scale + (0, -0.8, 0, 0.8)[index]

    for side in (-1, 1):
        c.fill(lambda p, side=side: caps(p, *at(side * 6, -2.5), *at(side * 13, -7), 2.8 * scale), shade)     # 팔
        c.fill(lambda p, side=side: caps(p, *at(side * 13, -7), *at(side * 13, -10), 2 * scale), shade)      # 날개 축
        width = ROTOR_WIDTH[(index + (2 if side > 0 else 0)) % 4] * scale
        c.fill(lambda p, side=side, width=width: ell(p, *at(side * 13, -10.5), width, 2 * scale), "white")
    for side in (-1, 1):                                                                                     # 발판 다리
        c.fill(lambda p, side=side: caps(p, *at(side * 4, 5), *at(side * 6.5, 9), 2 * scale), shade)
    c.fill(lambda p: caps(p, *at(-8, 9), *at(8, 9), 2 * scale), shade)                                      # 발판
    c.fill(lambda p: p.addRoundedRect(*at(-9, -5), 18 * scale, 11 * scale, 4.5 * scale, 4.5 * scale), body)
    c.fill(lambda p: p.addRect(*at(-9, 1.5), 18 * scale, 2.6 * scale), stripe)                              # 띠
    c.fill(lambda p: ell(p, *at(6, -1.6), 2.2 * scale, 2.2 * scale), light if index < 2 else "white")       # 앞 불빛


def _drone(c, index: int) -> None:
    _drone_at(c, index, "drone", "droneS", "orange", "led", 1.0)


def _drone_ex(c, index: int) -> None:
    _drone_at(c, index, "yel", "yelS", "white", "sky", 1.25)


SOUND_PULSE = (0, 2.5, 5, 2.5)          # 소리 탄이 울리는 모습: 장마다 호가 앞으로 나가는 양


def _sound_at(c, index: int, rings, reach: float, center: float, width: float) -> None:
    """앞(오른쪽)으로 벌어지는 겹친 호. rings는 (반지름, 색), reach는 호 끝 각도(라디안), center는 호 중심의 x."""
    shift = SOUND_PULSE[index]
    for number, (radius, color) in enumerate(rings):
        with c.moved(center + shift * (number + 1) / len(rings), 0):
            c.stroke_arc(radius, -reach, reach, width, color)


def _sound(c, index: int) -> None:
    _sound_at(c, index, ((13, "sky"), (25, "white"), (37, "white")), 0.85, -26, 3.2)


def _sound_ex(c, index: int) -> None:
    _sound_at(c, index, ((13, "yel"), (25, "white"), (37, "yel"), (49, "white")), 0.8, -34, 3.4)


def _sound_low(c, index: int) -> None:
    _sound_at(c, index, ((9, "sky"), (18, "white")), 0.75, -12, 3.0)


RIBBON_WAVE = (0, 1.2, 0, -1.2)          # 체크 리본이 날며 위아래로 조금 흔들리는 양(장마다)
RAIN = ((-34, -14), (-20, -4), (-6, -16), (8, -6), (22, -15), (34, -3), (-28, 8), (-12, 12), (4, 6), (18, 13),
        (30, 9))                         # 금화 비의 금화 자리(기준점에서, 키 100 단위)


def _check(c, x: float, y: float, size: float, wave: float, color: str, shade: str) -> None:
    """✓ 모양 리본 한 가닥(오른쪽으로 난다)."""
    def shape(p):
        p.moveTo(x - 12 * size, y - 1 * size + wave)
        p.lineTo(x - 5 * size, y + 6 * size)
        p.lineTo(x + 12 * size, y - 9 * size - wave)
        p.lineTo(x + 10 * size, y - 12 * size - wave)
        p.lineTo(x - 5 * size, y + 1 * size)
        p.lineTo(x - 9 * size, y - 4 * size + wave)
        p.closeSubpath()
    c.shade(shape, color, shade, 1, -1)
    c.fill(lambda p: caps(p, x - 3 * size, y - 1 * size, x + 8 * size, y - 9 * size - wave, 1.2), "white")


def _ribbon(c, index: int) -> None:
    _check(c, 0, 0, 1.0, RIBBON_WAVE[index], "ribbon", "ribbonS")


def _ribbon_ex(c, index: int) -> None:
    for number, (x, y) in enumerate(((-4, -11), (4, 0), (-4, 11))):
        _check(c, x, y, 0.85, RIBBON_WAVE[(index + number) % 4], "yel" if number == 1 else "ribbon",
               "yelS" if number == 1 else "ribbonS")


HEART_BEAT = (1.0, 1.08, 1.14, 1.06)    # 하트 불씨가 뛰는 모습: 장마다 크기 배율


def _heart_at(c, x: float, y: float, size: float, color: str, shade: str) -> None:
    """하트 하나(두 둥근 윗부분과 뾰족한 아래). size 1이면 폭 약 15."""
    def shape(p):
        ell(p, x - 3.4 * size, y - 2.4 * size, 4.2 * size, 4.2 * size)
        ell(p, x + 3.4 * size, y - 2.4 * size, 4.2 * size, 4.2 * size)
        poly(p, [(x - 7.4 * size, y - 1.2 * size), (x + 7.4 * size, y - 1.2 * size), (x, y + 7.6 * size)])
    c.shade(shape, color, shade, 0.8 * size, -0.8 * size)


def _heart(c, index: int) -> None:
    size = HEART_BEAT[index]
    _heart_at(c, 0, 0, size, "ribbon", "ribbonS")
    _heart_at(c, 0.4, 0.4, 0.42 * size, "gold", "goldS")
    c.fill(lambda p: ell(p, -3.8 * size, -3.6 * size, 1.4 * size, 1.4 * size), "white")


def _heart_ex(c, index: int) -> None:
    size = HEART_BEAT[index] * 1.3
    _heart_at(c, 0, 0, size, "ribbon", "ribbonS")
    _heart_at(c, 0.4, 0.4, 0.45 * size, "gold", "goldS")
    c.fill(lambda p: ell(p, -3.8 * size, -3.6 * size, 1.5 * size, 1.5 * size), "white")
    for number, (x, y) in enumerate(((-15, -10), (14, 9))):
        _heart_at(c, x, y + HEART_BEAT[(index + number) % 4] * 1.5, 0.42, "gold", "goldS")


WAVE_CURL = (0, 1.5, 3, 1.5)            # 파도 마루가 앞으로 말리는 양(장마다)


def _wave_at(c, x: float, height: float, curl: float) -> None:
    """앞(오른쪽)으로 말리는 낮은 파도 하나: 뒤는 낮고 앞 마루가 높다. 아래 끝은 기준점에서 6 아래."""
    def body(p):
        p.moveTo(x - 14, 6)
        p.quadTo(x - 6, 6 - height * 0.4, x + 2, -height + 2)
        p.quadTo(x + 7 + curl, -height - 1, x + 10 + curl, -height + 4)
        p.quadTo(x + 7, -height + 3, x + 8, 6)
        p.closeSubpath()
    c.shade(body, "sky", "skyS", -1, 1)
    c.fill(lambda p: caps(p, x - 1, -height + 3, x + 8 + curl, -height + 2, 2.2), "white")        # 물보라
    c.fill(lambda p: ell(p, x + 11 + curl, -height + 1, 1.4, 1.4), "white")


def _wave(c, index: int) -> None:
    _wave_at(c, 0, 9, WAVE_CURL[index])


def _wave_ex(c, index: int) -> None:
    _wave_at(c, -9, 10, WAVE_CURL[(index + 2) % 4])
    _wave_at(c, 7, 13, WAVE_CURL[index])


def _coin_rain(c, index: int) -> None:
    for number, (x, y) in enumerate(RAIN):
        _coin_at(c, x, y + index * 2.5 - (5 if number % 3 == 0 else 0), COIN_WIDTH[(index + number) % 4], 4.6)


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
    "drone": Effect(4, "droneL", _drone),
    "drone_ex": Effect(4, "goldL", _drone_ex),
    "sound": Effect(4, "skyS", _sound),
    "sound_ex": Effect(4, "yelS", _sound_ex),
    "sound_low": Effect(4, "skyS", _sound_low),
    "ribbon": Effect(4, "ribbonL", _ribbon),
    "ribbon_ex": Effect(4, "ribbonL", _ribbon_ex),
    "coin_rain": Effect(4, "goldL", _coin_rain),
    "heart": Effect(4, "ribbonL", _heart),
    "heart_ex": Effect(4, "ribbonL", _heart_ex),
    "wave": Effect(4, "skyS", _wave),
    "wave_ex": Effect(4, "skyS", _wave_ex),
    "super_star": Effect(3, "goldS", _super_star),
}


def frames(name: str, n: int = 36) -> list:
    effect = EFFECTS[name]
    still = SimpleNamespace(tilt=0, shadow_x=0)
    result = []
    for index in range(effect.frames):
        look = Look(PAL, (Part(effect.tint, lambda c, k, i=index: effect.draw(c, i)),))
        result.append(raster.render(look, still, n, BOUNDS))
    return result
