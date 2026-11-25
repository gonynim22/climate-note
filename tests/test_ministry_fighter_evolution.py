"""「정부대전」 진화 장면의 시간표와 번쩍임(진화 보스 설계 8절, 진화 보스 계획 과제 7). Qt를 쓰지 않는다."""
from pathlib import Path

import pytest

from ministry_fighter import content, evolution

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def edition_with_bosses():
    return content.load_edition(DATA)


def _swings(series: list) -> list:
    """밝기가 0.1 이상 오르내린 틱들(어두운 쪽이 0.8 미만일 때만). 오프닝 시험의 셈과 문턱은 같고, 여러 틱에 걸쳐
    천천히 오르는 변화도 쌓아 센다(진화 장면의 번쩍은 12틱 동안 밝아진다). 반대 방향 둘이 번쩍 하나."""
    marks, low, high, direction = [], series[0], series[0], 0
    for tick, value in enumerate(series[1:], 1):
        if direction <= 0 and value >= low + 0.1 and low < 0.8:
            marks.append(tick)
            direction, high = 1, value
        elif direction >= 0 and value <= high - 0.1 and value < 0.8:
            marks.append(tick)
            direction, low = -1, value
        if direction <= 0:
            low = min(low, value)
        if direction >= 0:
            high = max(high, value)
    return marks


def test_the_scene_runs_eight_and_a_half_seconds_in_order():
    """보통 모습(0~1.5초) → 기운(1.5~3초) → 그림자(3~4초) → 변함(4~5초) → 번쩍(5~5.25초) → 진화 모습 → 이름 띠(5.5초~) →
    한마디(6.5초~), 8.5초(손질 다섯 설계 7.2절)."""
    assert (evolution.LENGTH, evolution.STILL) == (510, 180)
    parts = [evolution.part(clock) for clock in range(evolution.LENGTH)]
    order = [part for index, part in enumerate(parts) if index == 0 or parts[index - 1] != part]
    assert order == ["normal", "aura", "shadow", "morph", "flash", "boss", "band", "line"]
    starts = {name: parts.index(name) for name in order}
    assert starts == {"normal": 0, "aura": 90, "shadow": 180, "morph": 240, "flash": 300, "boss": 315, "band": 330,
                      "line": 390}


def test_one_white_flash_between_five_and_five_and_a_half_seconds():
    alphas = [evolution.flash(clock) for clock in range(evolution.LENGTH)]
    lit = [clock for clock, alpha in enumerate(alphas) if alpha]
    assert lit[0] >= 300 and lit[-1] < 330 and lit == list(range(lit[0], lit[-1] + 1))
    assert alphas[315] == max(alphas) and 0 < max(alphas) <= 255     # 가장 밝을 때 진화 모습으로 바뀐다
    assert evolution.flash(-1) == evolution.flash(evolution.LENGTH) == 0


def test_swings_count_a_slow_white_flash_as_two():
    ramp = [step / 10 for step in range(10)]
    assert len(_swings([0.0] * 5 + ramp + ramp[::-1] + [0.0] * 5)) == 2
    assert _swings([0.1, 0.15, 0.12, 0.18, 0.1]) == []                         # 작은 흔들림은 세지 않는다


def test_evolution_flashes_at_most_three_times_a_second():
    light = [evolution.flash(clock) / 255 for clock in range(evolution.LENGTH)]
    marks = _swings(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 60) for start in range(evolution.LENGTH - 60))
    assert marks and worst // 2 <= 3, marks


def test_a_still_scene_shows_the_settled_boss():
    """움직임 끄기: 화면 시계는 언제나 한마디까지 다 나온 한 틱(번쩍 없음)."""
    for clock in (0, 50, evolution.STILL - 1):
        settled = evolution.view_clock(clock, False)
        assert evolution.part(settled) == "line" and evolution.flash(settled) == 0
        assert settled == evolution.view_clock(0, False)
    assert [evolution.view_clock(clock, True) for clock in (0, 315, 509)] == [0, 315, 509]


def test_the_scene_names_its_pictures(edition_with_bosses):
    pictures = evolution.pictures(edition_with_bosses, "boss_budget")
    assert set(pictures) == {"art:budget", "art:boss_budget", "burst", "sparkle"}
    assert pictures[0] == "art:boss_budget"                # 처음 읽는 그림이 가장 큰 진화 일러스트
