"""잡기 경로 계산(ministry_fighter/throws.py, 설계 2026-11-27 잡기가 진짜 붙잡아 던지게).

붙드는 동안 잡힌 쪽이 갈 자리를 정한다: 끌어와 손 앞에 붙이고, 외교부 휘돌림은 머리 위를 지나 다시 앞에서 놓는다.
"""
from ministry_fighter import throws
from ministry_fighter.view_math import SUB


def test_grip_distance_overlaps_the_bodies_by_two_dots():
    assert throws.grip_distance(13, 13) == 11 * SUB
    assert throws.grip_distance(13, 16) == (29 * SUB) // 2 - 2 * SUB


def test_plain_carry_reaches_the_grip_in_carry_pull_ticks():
    start, grip = (100 * SUB, 0), (120 * SUB, throws.CARRY_LIFT)
    points = [throws.carry_point(t, 8, start, grip, center=110 * SUB) for t in range(9)]
    assert points[0] == start and points[throws.CARRY_PULL] == grip and points[-1] == grip
    assert all(abs(b[0] - a[0]) <= 10 * SUB for a, b in zip(points, points[1:]))   # 4틱에 20도트, 한 틱 10도트 넘게 안 튐
    assert all(a[0] <= b[0] for a, b in zip(points, points[1:]))                   # 되돌아가지 않는다


def test_swing_goes_over_the_head_and_comes_back_to_the_grip():
    start, grip, center = (100 * SUB, 0), (120 * SUB, throws.CARRY_LIFT), 105 * SUB
    top = 40 * SUB
    points = [throws.carry_point(t, 18, start, grip, center=center, swing=True, top=top, back=-6 * SUB)
              for t in range(19)]
    assert max(y for _x, y in points) == top
    highest = [x for x, y in points if y == top]
    assert min(highest) <= center - 5 * SUB                           # 꼭대기에서 조금 뒤까지
    assert points[throws.CARRY_PULL] == grip                          # 끌어오기는 보통과 같다
    assert points[18] == grip                                         # 놓는 틱에 앞 붙는 자리


def test_points_are_whole_numbers():
    point = throws.carry_point(2, 18, (100 * SUB + 3, 7), (121 * SUB, throws.CARRY_LIFT), center=110 * SUB,
                               swing=True, top=40 * SUB, back=-6 * SUB)
    assert all(isinstance(value, int) for value in point)


def test_mirrored_paths_are_exact_mirrors():
    """좌우를 바꾼 판이 같은 결과를 내도록(겨루기 거울 시험) 경로도 화소까지 거울이다."""
    width = 320 * SUB
    for tick in range(19):
        for swing in (False, True):
            one = throws.carry_point(tick, 18, (101 * SUB + 3, 5), (117 * SUB + 1, throws.CARRY_LIFT),
                                     center=106 * SUB + 7, swing=swing, top=41 * SUB, back=-6 * SUB)
            two = throws.carry_point(tick, 18, (width - 101 * SUB - 3, 5), (width - 117 * SUB - 1, throws.CARRY_LIFT),
                                     center=width - 106 * SUB - 7, swing=swing, top=41 * SUB, back=6 * SUB)
            assert (width - one[0], one[1]) == two, (tick, swing)
