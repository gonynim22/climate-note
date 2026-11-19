"""정부대전을 할 수 있는 시각인가(근무시간 잠금 설계 1절, 2026-11-20 사용자 결정 "게임이잖아. 근무시간에 하면 안돼").

일하는 날의 09:00~12:00과 13:00~18:00(시작 포함·끝 제외)만 닫는다. 점심 12~13시와 출근 전·퇴근 뒤는 연다.
쉬는 날은 토·일과 공휴일 자료에 있는 날이고, 공휴일 판단은 인자로 받는다(계산하지 않는다: 자료 밖 연도의 평일은
일하는 날). 시각은 PC 시계를 그대로 믿는다. Qt도 앱 모듈도 쓰지 않는다(표준 라이브러리만): release 검사 프로세스가
src/ 경로 없이 부른다(tools/smoke_release.ministry_fighter_closed_now). 그래서 근무시간 글도 labels가 아니라 여기 둔다.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta

WORK_START, LUNCH_START, LUNCH_END, WORK_END = time(9, 0), time(12, 0), time(13, 0), time(18, 0)
WARN_BEFORE = timedelta(minutes=5)          # 닫히기 이만큼 전에 알린다

# 글: 주머니 안내 두 줄, 닫히기 5분 전 게임 화면 위 띠, 게임 창 아래 띠
CLOSED_TEXT = "근무시간에는 열리지 않습니다"
OPENS_TEXT = "오늘 {time}부터 할 수 있습니다"
WARNING_TEXT = "{time}부터 근무시간입니다 · 그때 저장하고 닫습니다"
STATUS_TEXT = "{time}에 닫힘(근무시간)"


@dataclass(frozen=True)
class PlayStatus:
    now: datetime
    open: bool
    closes_at: datetime | None              # 열려 있을 때, 같은 날 안의 다음 닫힘(09:00·13:00). 없으면 None
    opens_at: datetime | None               # 닫혀 있을 때, 같은 날 안의 다음 열림(12:00·18:00)

    @property
    def warning_due(self) -> bool:
        return self.open and self.closes_at is not None and self.closes_at - self.now <= WARN_BEFORE


def now() -> datetime:
    """지금 PC 시각(시험이 바꿔 끼운다)."""
    return datetime.now()


def status(moment: datetime, is_holiday: Callable[[str], bool]) -> PlayStatus:
    if moment.weekday() >= 5 or is_holiday(moment.strftime("%Y-%m-%d")):
        return PlayStatus(moment, True, None, None)
    clock = moment.time()

    def today(at: time) -> datetime:
        return datetime.combine(moment.date(), at)

    if clock < WORK_START:
        return PlayStatus(moment, True, today(WORK_START), None)
    if clock < LUNCH_START:
        return PlayStatus(moment, False, None, today(LUNCH_START))
    if clock < LUNCH_END:
        return PlayStatus(moment, True, today(LUNCH_END), None)
    if clock < WORK_END:
        return PlayStatus(moment, False, None, today(WORK_END))
    return PlayStatus(moment, True, None, None)


def notice(state: PlayStatus) -> str | None:
    """닫혀 있으면 주머니 안내 글(두 줄), 열려 있으면 None."""
    if state.open:
        return None
    return f"{CLOSED_TEXT}\n{OPENS_TEXT.format(time=f'{state.opens_at:%H:%M}')}"
