"""잡기 경로: 붙드는 동안 잡힌 쪽이 갈 자리. Qt를 쓰지 않는다.

설계 docs/superpowers/specs/2026-11-27-ministry-fighter-throw-carry-design.md. 잡히면 처음 CARRY_PULL틱에 잡은 쪽 손 앞
(붙는 자리)으로 끌려와 땅에서 CARRY_LIFT만큼 들리고, 놓을 때까지 그 자리를 따른다. 휘돌림(외교부 반갑게 악수)은 그 뒤
머리 위를 지나 조금 뒤까지 갔다가 놓는 틱에 다시 앞 붙는 자리로 내려온다. 좌표는 1/16 도트 정수다.
"""
import math

from ministry_fighter.view_math import SUB

CARRY_PULL = 4           # 붙는 자리까지 끌어오는 틱
CARRY_LIFT = 6 * SUB     # 붙든 동안 땅에서 들리는 높이
CARRY_DROP = 3 * SUB     # 공중에서 받힌 쪽이 한 틱에 내려오는 높이의 한도
SWING_TOP = 6 * SUB      # 휘돌림 꼭대기: 잡은 쪽 키 위로 더 오르는 높이
# 휘돌림 키 프레임(끌어오기 뒤 남은 틱의 비율): 앞 붙는 자리 → 머리 위(앞쪽 1/4) → 머리 위(뒤쪽) → 앞 붙는 자리
_OVER, _BACK = 0.55, 0.75


def grip_distance(attacker_width: int, defender_width: int) -> int:
    """잡은 쪽 x에서 붙는 자리까지(1/16 도트): 두 몸이 맞닿는 거리에서 2도트 겹친다(손에 잡힌 듯)."""
    return (attacker_width + defender_width) * SUB // 2 - 2 * SUB


def _ease(a: tuple, b: tuple, f: float) -> tuple[int, int]:
    s = (1 - math.cos(math.pi * max(0.0, min(1.0, f)))) / 2
    return round(a[0] + (b[0] - a[0]) * s), round(a[1] + (b[1] - a[1]) * s)


def carry_point(tick: int, hold: int, start: tuple[int, int], grip: tuple[int, int], *, center: int,
                swing: bool = False, top: int = 0, back: int = 0) -> tuple[int, int]:
    """붙든 지 tick틱째 잡힌 쪽이 갈 자리 (x, y). start는 잡힌 순간 자리, grip은 앞 붙는 자리, center는 잡은 쪽 x.
    swing이면 top은 꼭대기 높이, back은 꼭대기 뒤쪽 끝이 center에서 떨어진 x(부호 포함)."""
    if tick < CARRY_PULL:
        return _ease(start, grip, tick / CARRY_PULL)
    if not swing or hold <= CARRY_PULL or tick >= hold:
        return grip
    u = (tick - CARRY_PULL) / (hold - CARRY_PULL)
    over = (round(center + (grip[0] - center) * 0.25), top)
    behind = (center + back, top)
    if u < _OVER:
        return _ease(grip, over, u / _OVER)
    if u < _BACK:
        return _ease(over, behind, (u - _OVER) / (_BACK - _OVER))
    return _ease(behind, grip, (u - _BACK) / (1 - _BACK))
