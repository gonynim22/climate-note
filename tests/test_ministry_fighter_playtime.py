"""정부대전 근무시간 판단(설계 docs/superpowers/specs/2026-11-20-ministry-fighter-work-hours-design.md 1절).

평일 09~18시는 닫고 그중 점심 12~13시만 연다. 쉬는 날(토·일·공휴일 자료에 있는 날)은 언제나 연다.
"""
from datetime import datetime

import pytest

import holidays
from ministry_fighter import playtime

FRI = (2026, 11, 20)          # 금요일(일하는 날)
SAT = (2026, 11, 21)          # 토요일


def no_holiday(day: str) -> bool:
    return False


def at(day, hour, minute=0, second=0) -> datetime:
    return datetime(*day, hour, minute, second)


@pytest.mark.parametrize("clock, is_open, closes, opens", [
    ((8, 59, 59), True, (9, 0), None),
    ((9, 0, 0), False, None, (12, 0)),
    ((11, 59, 59), False, None, (12, 0)),
    ((12, 0, 0), True, (13, 0), None),
    ((12, 59, 59), True, (13, 0), None),
    ((13, 0, 0), False, None, (18, 0)),
    ((17, 59, 59), False, None, (18, 0)),
    ((18, 0, 0), True, None, None),
    ((0, 0, 0), True, (9, 0), None),
])
def test_workday_boundaries(clock, is_open, closes, opens):
    now = at(FRI, *clock)
    state = playtime.status(now, no_holiday)
    assert state.now == now and state.open is is_open
    assert state.closes_at == (at(FRI, *closes) if closes else None)
    assert state.opens_at == (at(FRI, *opens) if opens else None)


def test_weekend_is_always_open():
    for hour in (0, 9, 10, 12, 14, 17, 23):
        state = playtime.status(at(SAT, hour), no_holiday)
        assert state.open and state.closes_at is None and state.opens_at is None, hour


def test_weekday_holiday_is_always_open():
    seen = []

    def holiday(day: str) -> bool:
        seen.append(day)
        return day == "2026-11-20"

    state = playtime.status(at(FRI, 10), holiday)
    assert state.open and state.closes_at is None and state.opens_at is None
    assert seen == ["2026-11-20"]                 # 공휴일 자료는 'YYYY-MM-DD'로 묻는다


def test_real_holiday_data_opens_a_weekday_holiday():
    """2026-10-09(금) 한글날은 앱 공휴일 자료에 있다."""
    assert holidays.is_holiday("2026-10-09")
    assert playtime.status(datetime(2026, 10, 9, 10, 0), holidays.is_holiday).open


def test_weekday_after_holiday_data_ends_counts_as_workday():
    """자료 밖 연도(2051년)는 공휴일을 계산해 채우지 않는다: 1월 2일(월) 10시는 닫힘."""
    assert holidays.holiday_last_year() < 2051
    assert not playtime.status(datetime(2051, 1, 2, 10, 0), holidays.is_holiday).open


@pytest.mark.parametrize("clock, due", [
    ((12, 54, 59), False), ((12, 55, 0), True), ((12, 59, 59), True),
    ((8, 54, 59), False), ((8, 55, 0), True), ((12, 0, 0), False), ((18, 30, 0), False),
])
def test_warning_is_due_five_minutes_before_closing(clock, due):
    assert playtime.status(at(FRI, *clock), no_holiday).warning_due is due


def test_closed_state_never_warns():
    assert not playtime.status(at(FRI, 10), no_holiday).warning_due


@pytest.mark.parametrize("clock, text", [
    ((10, 0), "근무시간에는 열리지 않습니다\n오늘 12:00부터 할 수 있습니다"),
    ((14, 0), "근무시간에는 열리지 않습니다\n오늘 18:00부터 할 수 있습니다"),
    ((12, 30), None),
    ((19, 0), None),
])
def test_notice_text(clock, text):
    assert playtime.notice(playtime.status(at(FRI, *clock), no_holiday)) == text


def test_now_is_the_local_clock():
    before = datetime.now()
    value = playtime.now()
    assert before <= value <= datetime.now()
