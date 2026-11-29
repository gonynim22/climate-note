"""일정 목록 위 D-Day 줄(보기 전용): 목록 항목이 아니고, 개수·편집에 끼지 않는다."""
from datetime import date, timedelta

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QLabel

import database as db
from ui_main import MainCalendarWindow

TOOLTIP_TEXT = "D-Day 위젯에서 고칠 수 있어요."


@pytest.fixture(autouse=True)
def quiet_desktop(app_dir):
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")


def _iso(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _window(qtbot, scale: str, select_day: str):
    db.save_setting(db.SETTING_CALENDAR_SCALE, scale)
    win = MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    shown = date.fromisoformat(select_day)
    win._current_year, win._current_month = shown.year, shown.month
    win._refresh_calendar()
    win._on_date_selected(select_day)
    QApplication.processEvents()
    return win


def _texts(row) -> list[str]:
    return [label.text() for label in row.findChildren(QLabel)]


def test_selected_dday_date_shows_row_outside_list(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    db.add_schedule(day, "보고서 제출", "#FFD166")
    db.add_schedule(day, "팀 회식", "#F2A7B3")
    win = _window(qtbot, "compact", day)
    box = win._dday_rows_box
    assert box.isVisible()
    rows = box.rows()
    assert len(rows) == 1
    assert "연말 보고" in _texts(rows[0]) and "D-11" in _texts(rows[0])
    assert win.schedule_list.count() == 2
    assert win.count_label.text() == "총 2개"


def test_row_tooltip(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    assert win._dday_rows_box.rows()[0].toolTip() == TOOLTIP_TEXT


def test_row_double_click_does_nothing(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    before = db.get_open_dday_widgets()
    qtbot.mouseDClick(win._dday_rows_box.rows()[0], Qt.LeftButton)
    QApplication.processEvents()
    assert win._editing_item is None
    assert db.get_open_dday_widgets() == before


def test_date_without_dday_hides_box(qtbot):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    win._on_date_selected(_iso(12))
    QApplication.processEvents()
    assert win._dday_rows_box.isHidden()


@pytest.mark.parametrize("scale", ["compact", "medium", "large"])
def test_rows_box_sits_above_list(qtbot, scale):
    day = _iso(11)
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, scale, day)
    box = win._dday_rows_box
    assert box.isVisible()
    bottom = box.mapTo(win, QPoint(0, box.height())).y()
    assert bottom <= win.schedule_list.mapTo(win, QPoint(0, 0)).y()


def test_legacy_unpadded_selected_date_still_shows_row(qtbot):
    """옛 자료의 '2026-7-1' 같은 날짜를 골라도 멈추지 않고 그날 D-Day 줄을 보인다."""
    target = date(date.today().year + 1, 1, 5)  # 월·일이 한 자리여야 옛 형식이 된다
    day = target.isoformat()
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", _iso(12))
    win._on_date_selected(f"{target.year}-{target.month}-{target.day}")
    QApplication.processEvents()
    assert win._dday_rows_box.isVisible()
    assert len(win._dday_rows_box.rows()) == 1
