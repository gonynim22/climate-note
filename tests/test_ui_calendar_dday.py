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


def test_compact_shows_corner_only(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    cell = win._day_cells[day]
    assert cell.dday_corner.isVisible()
    assert cell.dday_corner.geometry().topLeft() == QPoint(0, 0)
    assert not cell.dday_pill.isVisible()
    assert cell.dday_chips() == []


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
    assert not other.dday_corner.isVisible()
    assert other.dday_chips() == []
