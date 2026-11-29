"""D-Day 달력 표시(표시 전용): 칸의 알약·이름 칩(중간·크게)과 접힌 모서리(기본 크기)."""
from datetime import date, timedelta

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel

import database as db
from ui_main import MainCalendarWindow


@pytest.fixture(autouse=True)
def quiet_desktop(app_dir):
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")


def _iso(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _window(qtbot, scale: str, show_day: str):
    db.save_setting(db.SETTING_CALENDAR_SCALE, scale)
    win = MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    shown = date.fromisoformat(show_day)
    win._current_year, win._current_month = shown.year, shown.month
    win._refresh_calendar()
    QApplication.processEvents()
    return win


def _y(widget, win, dy: int = 0) -> int:
    return widget.mapTo(win, QPoint(0, dy)).y()


def test_large_cell_shows_pill_and_name_chip_above_schedules(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    db.add_schedule(day, "보고서 제출", "#FFD166")
    win = _window(qtbot, "large", day)
    cell = win._day_cells[day]
    pill = cell.dday_pill
    assert pill.isVisible()
    assert pill.text() == "D-11"
    assert pill.height() == 18
    assert pill.x() >= cell.day_label.geometry().right() + 6
    chips = cell.dday_chips()
    assert [c.text() for c in chips] == ["연말 보고"]
    assert chips[0].height() == 22
    # 이름 칩은 일정 칩 묶음(막대 오버레이 기준) 위에 놓인다.
    assert _y(chips[0], win, chips[0].height()) <= _y(cell.chips_container, win)


def test_medium_sizes(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "medium", day)
    cell = win._day_cells[day]
    assert cell.dday_pill.isVisible()
    assert cell.dday_pill.height() == 15
    assert cell.dday_chips()[0].height() == 16
    assert not cell.dday_mini_pill.isVisible()


def _x(widget, cell) -> int:
    return widget.mapTo(cell, QPoint(0, 0)).x()


def test_compact_shows_mini_pill_in_count_row(qtbot):
    """기본 크기(2026-11-29 A안): 칸 아래 '+N' 줄 가운데에 작은 D-값 알약만 둔다."""
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    cell = win._day_cells[day]
    mini = cell.dday_mini_pill
    assert mini.isVisible()
    assert mini.text() == "D-11"
    assert mini.height() == 12
    assert mini.cover == "#46679C"  # 옛 파스텔 저장색도 커버색으로 보인다
    assert mini.mapTo(cell, QPoint(0, 0)).y() == cell.count_label.mapTo(cell, QPoint(0, 0)).y()
    assert abs(_x(mini, cell) + mini.width() / 2 - cell.width() / 2) <= 1.5
    assert not cell.dday_pill.isVisible()
    assert cell.dday_chips() == []


def test_compact_mini_pill_sits_left_of_count(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    db.add_schedule(day, "회의", "#FFD166")
    db.add_schedule(day, "점심", "#FFD166")  # 같은 색 둘 → 네모 하나 + '+1'
    win = _window(qtbot, "compact", day)
    cell = win._day_cells[day]
    mini, count = cell.dday_mini_pill, cell.count_label
    assert count.text() == "+1"
    assert _x(count, cell) - (_x(mini, cell) + mini.width()) == 3
    left, right = _x(mini, cell), _x(count, cell) + count.width()
    assert abs((left + right) / 2 - cell.width() / 2) <= 1.5


def test_compact_past_mini_pill_uses_pale_tint_not_opacity(qtbot):
    day = _iso(-3)
    db.create_dday_widget("지난 일", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    mini = win._day_cells[day].dday_mini_pill
    assert mini.text() == "D+3"
    assert mini.graphicsEffect() is None
    from PySide6.QtGui import QColor
    from ui_dday_marks import dday_ink
    ink = QColor(dday_ink("#46679C"))
    assert "background:rgba(70,103,156,36)" in mini.styleSheet()  # 커버색 #46679C 14%
    assert f"color:rgba({ink.red()},{ink.green()},{ink.blue()},204)" in mini.styleSheet()  # 진한 커버색 80%


def test_compact_today_dday_mini_pill_is_white_on_today_cell(qtbot):
    from ui_main import NAVY
    day = _iso(0)
    db.create_dday_widget("오늘", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    mini = win._day_cells[day].dday_mini_pill
    assert mini.text() == "D-Day"
    assert "background:#FFFFFF" in mini.styleSheet()
    assert f"color:{NAVY}" in mini.styleSheet()


def test_compact_long_mini_pill_does_not_widen_its_column(qtbot):
    day = _iso(-1234)
    db.create_dday_widget("아주 오래전", day, x=100, y=100, color="#C4D5FF")
    for index in range(3):
        db.add_schedule(day, f"일정 {index}", "#FFD166")
    win = _window(qtbot, "compact", day)
    assert win._day_cells[day].dday_mini_pill.text() == "D+1234"
    widths = [cell.width() for key, cell in win._day_cells.items() if key[:7] == day[:7]]
    assert max(widths) - min(widths) <= 1


def test_past_dday_is_dimmed(qtbot):
    day = _iso(-3)
    db.create_dday_widget("지난 일", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    pill = win._day_cells[day].dday_pill
    assert pill.text() == "D+3"
    assert pill.graphicsEffect() is not None
    assert pill.graphicsEffect().opacity() == pytest.approx(0.55)


def test_three_ddays_same_day_collapse(qtbot):
    day = _iso(11)
    for name in ("가", "나", "다"):
        db.create_dday_widget(name, day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    assert [c.text() for c in win._day_cells[day].dday_chips()] == ["가", "+2 D-Day"]


def test_medium_crowded_day_still_shows_overflow(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    for index in range(6):
        db.add_schedule(day, f"일정 {index}", "#FFD166")
    win = _window(qtbot, "medium", day)
    cell = win._day_cells[day]
    shown = [c for c in cell.chips_container.findChildren(QLabel) if c.isVisible()]
    assert any(c.text().startswith("+") for c in shown)
    for chip in shown + cell.dday_chips():
        assert chip.mapTo(cell, QPoint(0, chip.height())).y() <= cell.height()


def test_cell_without_dday_has_nothing(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    other = win._day_cells[_iso(12)] if _iso(12) in win._day_cells else win._day_cells[_iso(10)]
    assert not other.dday_pill.isVisible()
    assert not other.dday_mini_pill.isVisible()
    assert other.dday_chips() == []


def _span_week_day() -> date:
    """내년 3월의 화~목 하루(앞뒤 하루가 같은 주에 들도록)."""
    day = date(date.today().year + 1, 3, 10)
    while day.weekday() not in (1, 2, 3):  # 월=0 … 일=6
        day += timedelta(days=1)
    return day


def _rect(overlay, widget):
    from PySide6.QtCore import QRectF
    top_left = overlay._local(widget, QPoint(0, 0))
    return QRectF(top_left.x(), top_left.y(), widget.width(), widget.height())


@pytest.mark.parametrize("scale", ["medium", "large"])
@pytest.mark.parametrize("dday_offset", [0, 1])  # 0: 막대 첫날, 1: 막대 가운데 날
def test_span_bar_never_covers_dday_or_schedule_chips(qtbot, scale, dday_offset):
    from schedule_rules import ScheduleOptions
    middle = _span_week_day()
    start, end = middle - timedelta(days=1), middle + timedelta(days=1)
    dday = start + timedelta(days=dday_offset)
    db.create_dday_widget("마감", dday.isoformat(), x=100, y=100, color="#C4D5FF")
    db.add_schedule(start.isoformat(), "출장", "#4CC9F0",
                    options=ScheduleOptions(end_date=end.isoformat()))
    db.add_schedule(end.isoformat(), "회의", "#FFD166")  # 막대 마지막 날의 홑 일정
    win = _window(qtbot, scale, dday.isoformat())
    overlay = win._span_overlay
    bars = overlay.bar_rects()
    assert bars, "막대가 보여야 한다"
    row = next(r for r in win._grid_cells if any(c.target_date == dday.isoformat() for c in r))
    blockers = []
    for cell in row:
        blockers += [_rect(overlay, chip) for chip in cell.dday_chips()]
        blockers += [_rect(overlay, chip) for chip in cell.chips_container.findChildren(QLabel)
                     if chip.isVisible()]
    for _bar, bar_rect in bars:
        for rect in blockers:
            assert not bar_rect.intersects(rect), (bar_rect, rect)


def test_refresh_path_matches_rebuild_path(qtbot):
    day = _iso(11)
    for index in range(6):
        db.add_schedule(day, f"일정 {index}", "#FFD166")
    win = _window(qtbot, "medium", day)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")

    def visible_chips():
        cell = win._day_cells[day]
        return [c.text() for c in cell.chips_container.findChildren(QLabel) if c.isVisible()]

    win._refresh_dday_display()
    QApplication.processEvents()
    after_refresh = visible_chips()
    win._refresh_calendar()
    QApplication.processEvents()
    assert after_refresh == visible_chips()
