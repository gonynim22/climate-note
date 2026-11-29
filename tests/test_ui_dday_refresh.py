"""D-Day가 바뀌는 경로마다 달력 표시가 따라 바뀌고, 표시는 DB에 쓰지 않는다."""
import sqlite3
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QDialog, QLabel

import database as db
from ui_main import MainCalendarWindow


@pytest.fixture(autouse=True)
def quiet_desktop(app_dir):
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")


class _FakeDialog:
    """편집 대화상자 대역: 곧바로 '확인'을 누른 것처럼 정해 둔 값을 돌려준다."""

    result = ("", "")

    def __init__(self, *args, **kwargs):
        pass

    def exec(self):
        return QDialog.DialogCode.Accepted

    def get_result(self):
        return _FakeDialog.result

    def deleteLater(self):
        pass


@pytest.fixture
def fake_dialog(monkeypatch):
    monkeypatch.setattr("ui_dday.DDayCreateDialog", _FakeDialog)
    return _FakeDialog


def _days_same_month() -> tuple[str, str]:
    """같은 달 안의 서로 다른 두 날(오늘+11일과 그 하루 전·후)."""
    first = date.today() + timedelta(days=11)
    second = first - timedelta(days=1) if first.day > 1 else first + timedelta(days=1)
    return first.isoformat(), second.isoformat()


def _window(qtbot, scale: str, day: str):
    db.save_setting(db.SETTING_CALENDAR_SCALE, scale)
    win = MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    shown = date.fromisoformat(day)
    win._current_year, win._current_month = shown.year, shown.month
    win._refresh_calendar()
    win._on_date_selected(day)
    QApplication.processEvents()
    return win


def test_create_shows_mark(qtbot, fake_dialog):
    day, _ = _days_same_month()
    win = _window(qtbot, "large", day)
    assert not win._day_cells[day].dday_pill.isVisible()
    fake_dialog.result = ("시험", day)
    win._on_new_dday_widget()
    QApplication.processEvents()
    assert win._day_cells[day].dday_pill.isVisible()
    assert len(win._dday_rows_box.rows()) == 1


def test_floating_rename_and_color_refresh(qtbot, fake_dialog):
    day, other = _days_same_month()
    widget_id = db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "compact", day)
    floating = win._dday_windows[widget_id]
    fake_dialog.result = ("새 이름", other)
    event = QMouseEvent(QEvent.MouseButtonDblClick, QPointF(5, 5), QPointF(5, 5),
                        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    floating.mouseDoubleClickEvent(event)
    QApplication.processEvents()
    assert not win._day_cells[day].dday_mini_pill.isVisible()
    assert win._day_cells[other].dday_mini_pill.isVisible()
    floating._apply_color("#B25C8B", save=True)
    QApplication.processEvents()
    assert win._day_cells[other].dday_mini_pill.cover == "#B25C8B"


def test_panel_edit_and_delete_refresh_calendar(qtbot, fake_dialog):
    day, _ = _days_same_month()
    widget_id = db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    fake_dialog.result = ("바뀐 이름", day)
    win._on_panel_dday_edit(widget_id)
    QApplication.processEvents()
    assert [c.text() for c in win._day_cells[day].dday_chips()] == ["바뀐 이름"]
    db.delete_dday_widget(widget_id)
    win._on_dday_widget_closed(widget_id)
    QApplication.processEvents()
    assert not win._day_cells[day].dday_pill.isVisible()
    assert win._dday_rows_box.isHidden()


def test_holiday_theme_cover_used(qtbot, monkeypatch):
    day, _ = _days_same_month()
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    monkeypatch.setattr(win._holiday_theme, "theme", lambda: SimpleNamespace(cover="#9B2D30"))
    win._refresh_dday_display()
    assert "#9B2D30" in win._day_cells[day].dday_pill.styleSheet()


def test_dday_read_failure_keeps_schedules(qtbot, monkeypatch):
    day, _ = _days_same_month()
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    db.add_schedule(day, "보고서 제출", "#FFD166")
    win = _window(qtbot, "large", day)

    def broken():
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(db, "get_open_dday_widgets", broken)
    win._refresh_dday_display()
    QApplication.processEvents()
    cell = win._day_cells[day]
    assert not cell.dday_pill.isVisible()
    texts = [c.text() for c in cell.chips_container.findChildren(QLabel) if c.isVisible()]
    assert "보고서 제출" in texts


def test_no_database_writes(qtbot, monkeypatch):
    day, _ = _days_same_month()
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)

    def forbidden(*args, **kwargs):
        raise AssertionError("D-Day 표시가 DB에 썼습니다")

    for name in ("update_dday_widget", "create_dday_widget", "delete_dday_widget",
                 "add_schedule", "update_schedule", "save_setting"):
        monkeypatch.setattr(db, name, forbidden)
    win._refresh_calendar()
    win._on_date_selected(day)
    win._refresh_dday_display()
    QApplication.processEvents()
    assert win._day_cells[day].dday_pill.isVisible()


def test_midnight_rollover_counts_down(qtbot, monkeypatch):
    import ui_main
    day, _ = _days_same_month()
    db.create_dday_widget("연말 보고", day, x=100, y=100, color="#C4D5FF")
    win = _window(qtbot, "large", day)
    assert win._day_cells[day].dday_pill.text() == "D-11"
    real_date = date

    class _Tomorrow(real_date):
        @classmethod
        def today(cls):
            return real_date.today() + timedelta(days=1)

    monkeypatch.setattr(ui_main, "date", _Tomorrow)
    win._check_day_rollover()
    QApplication.processEvents()
    assert win._day_cells[day].dday_pill.text() == "D-10"


def test_import_complete_shows_imported_dday(qtbot):
    day, _ = _days_same_month()
    win = _window(qtbot, "large", day)
    db.create_dday_widget("가져온 D-Day", day, x=100, y=100, color="#C4D5FF")
    win._on_import_complete()
    QApplication.processEvents()
    shown = date.fromisoformat(day)
    win._current_year, win._current_month = shown.year, shown.month
    win._refresh_month_data()
    QApplication.processEvents()
    assert win._day_cells[day].dday_pill.isVisible()
