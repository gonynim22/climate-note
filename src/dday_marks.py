# dday_marks.py - D-Day 달력 표식 계산(표시 전용, Qt 없음)
"""열린 D-Day를 달력 칸·일정 목록에 보일 날짜별 표식으로 묶는다.

DB를 읽거나 쓰지 않는다. 호출하는 쪽이 `database.get_open_dday_widgets()` 결과와
커버색 해석 함수(저장색 → 화면 색, 공휴일 테마면 테마 색)를 넘긴다.
"""
from dataclasses import dataclass
from datetime import date
from typing import Callable


@dataclass(frozen=True)
class DDayMark:
    widget_id: int
    name: str
    target_date: str
    label: str
    past: bool
    cover: str


def dday_label(target: date, today: date) -> tuple[str, bool]:
    """위젯과 같은 표기(D-N / D-Day / D+N)와 지났는지 여부."""
    delta = (target - today).days
    if delta > 0:
        return f"D-{delta}", False
    if delta == 0:
        return "D-Day", False
    return f"D+{-delta}", True


def marks_by_date(widgets: list[dict], first: str, last: str, today: date,
                  cover_for: Callable[[str], str]) -> dict[str, list[DDayMark]]:
    """first~last(양끝 포함) 안의 D-Day를 날짜별로, 날짜마다 id 오름차순으로 묶는다."""
    start = date.fromisoformat(first)
    end = date.fromisoformat(last)
    marks: dict[str, list[DDayMark]] = {}
    for widget in sorted(widgets, key=lambda w: w["id"]):
        try:
            target = date.fromisoformat(widget.get("target_date"))
        except (ValueError, TypeError):
            continue  # 날짜를 읽을 수 없는 D-Day는 위젯처럼 '?'일 뿐 달력에 놓을 자리가 없다
        if not start <= target <= end:
            continue
        label, past = dday_label(target, today)
        key = target.isoformat()
        marks.setdefault(key, []).append(DDayMark(
            widget["id"], widget.get("name", ""), key, label, past,
            cover_for(widget.get("color")),
        ))
    return marks
