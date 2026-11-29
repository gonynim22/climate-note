"""마이크로 인터랙션(짧은 움직임) 시험.

conftest가 움직임을 기본으로 끄므로, 여기서는 ui_motion.motion_allowed를 다시 켜고 본다.
지켜야 할 것: 표시 전용(문서·저장값 그대로), 끝나면 움직임 없을 때와 같은 화면, 끔이면 바로 끝 상태.
"""
from datetime import date, datetime, timedelta

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from shiboken6 import isValid

import database as db
import ui_main
import ui_motion
from schedule_rules import AlarmItem
from show_desktop_guard import ShowDesktopKeeper
from ui_dday import DDayWidgetWindow
from ui_focus import AMBIENT_SIZE, GLANCE_SIZE, FocusWidgetWindow
from ui_main import MainCalendarWindow
from ui_schedule_alarm import ScheduleAlarmCard
from ui_schedule_emoji import SmoothCircleButton
from ui_sticky import StickyNoteWindow


@pytest.fixture
def motion_on(monkeypatch):
    monkeypatch.setattr(ui_motion, "motion_allowed", lambda: True)


@pytest.fixture
def quiet_main(app_dir, monkeypatch, qapp):
    monkeypatch.setattr(ShowDesktopKeeper, "_install_foreground_hook", lambda self: None)
    monkeypatch.setattr(ShowDesktopKeeper, "_apply_topmost", lambda *a, **kw: None)
    monkeypatch.setattr(ShowDesktopKeeper, "_pin_to_desktop_layer", lambda self: False)
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: None)


def _main(qtbot, scale="compact", day="2026-10-12"):
    db.save_setting(db.SETTING_CALENDAR_SCALE, scale)
    win = MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    win._current_year, win._current_month = 2026, 10
    win._refresh_calendar()
    win._on_date_selected(day)
    QApplication.processEvents()
    assert QTest.qWaitForWindowExposed(win)
    return win


def _settle(qtbot, layer):
    qtbot.waitUntil(lambda: not layer.busy() and layer.isHidden(), timeout=3000)


# ── 순수 계산 ──────────────────────────────────────────────────────

def test_curves_start_and_end_at_rest():
    assert ui_motion.shake_offset(0.0, 7) == 0
    assert abs(ui_motion.shake_offset(1.0, 7)) < 1e-9
    assert abs(ui_motion.wiggle_angle(0.0, 14)) < 1e-9
    assert abs(ui_motion.wiggle_angle(1.0, 14)) < 1e-9
    assert ui_motion.squash_scale(0.0) == (1.0, 1.0)
    assert ui_motion.squash_scale(1.0) == pytest.approx((1.0, 1.0))
    assert ui_motion.phase(0.5, 0.25, 0.75) == pytest.approx(0.5)
    assert ui_motion.phase(0.9, 0.25, 0.75) == 1.0
    assert ui_motion.ease_out_back(1.0) == pytest.approx(1.0)


def test_tween_finishes_at_once_when_motion_is_off(qtbot, qapp):
    owner = QLabel()
    qtbot.addWidget(owner)
    seen, done = [], []
    tween = ui_motion.Tween(owner, 200, seen.append, lambda: done.append(True))
    assert tween.start() is False
    assert seen == [1.0] and done == [True] and not tween.running


def test_tween_finish_jumps_to_end(qtbot, qapp, motion_on):
    owner = QLabel()
    qtbot.addWidget(owner)
    seen, done = [], []
    tween = ui_motion.Tween(owner, 5000, seen.append, lambda: done.append(True))
    assert tween.start() is True and tween.running
    tween.finish()
    assert not tween.running and seen[-1] == 1.0 and done == [True]


class _RollLabel(ui_motion.RollingTextMixin, QLabel):
    pass


def test_rolling_label_changes_text_at_once_and_rolls_only_when_visible(qtbot, qapp, motion_on):
    label = _RollLabel("D-3")
    qtbot.addWidget(label)
    assert label.roll_text("D-2") is False  # 안 보이면 굴리지 않는다
    label.show()
    qtbot.waitExposed(label)
    assert label.roll_text("D-1") is True
    assert label.text() == "D-1" and label.text_rolling()
    label.grab()  # 굴리는 그리기가 예외 없이 돈다
    qtbot.waitUntil(lambda: not label.text_rolling(), timeout=2000)
    assert label.shine_text() is True
    label.grab()


# ── 스티키 할 일 체크 ──────────────────────────────────────────────

@pytest.fixture
def shown_sticky(qtbot, app_dir, qapp):
    note_id = db.create_sticky_note(note_type="memo", x=100, y=100)
    win = StickyNoteWindow(note_id, {"content": "", "x_pos": 100, "y_pos": 100, "width": 300,
                                     "height": 400, "color": db.DEFAULT_STICKY_COLOR})
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def _layout_strikes(edit):
    block = edit.document().begin()
    return [r.format.fontStrikeOut() for r in block.layout().formats()
            if r.format.hasProperty(r.format.Property.FontStrikeOut)]


def test_todo_check_motion_is_display_only(qtbot, shown_sticky, motion_on):
    edit = shown_sticky.text_edit
    edit.setPlainText(" 회의 자료 읽기")
    formats_before = len(edit.document().begin().layout().formats())
    edit._toggle_at(0, "")
    html = edit.toHtml()
    revision = edit.document().revision()
    # 문서 서식은 바로 체크·취소선이고, 움직이는 동안만 레이아웃에서 취소선을 덮는다.
    assert edit.document().characterAt(0) == ""
    cursor = edit.textCursor()
    cursor.setPosition(4)
    assert cursor.charFormat().fontStrikeOut() is True
    assert edit._todo_tween.running
    assert False in _layout_strikes(edit)
    edit.viewport().grab()
    qtbot.waitUntil(lambda: not edit._todo_tween.running, timeout=2000)
    assert _layout_strikes(edit) == []
    assert len(edit.document().begin().layout().formats()) == formats_before
    assert edit.toHtml() == html
    assert edit.document().revision() == revision


def test_todo_motion_ends_when_text_changes(qtbot, shown_sticky, motion_on):
    edit = shown_sticky.text_edit
    edit.setPlainText(" 우유 사기")
    edit._toggle_at(0, "")
    assert edit._todo_tween.running
    cursor = edit.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    cursor.insertText("!")
    assert not edit._todo_tween.running and edit._todo_motion is None
    assert _layout_strikes(edit) == []


def test_uncheck_motion_restores_layout(qtbot, shown_sticky, motion_on):
    edit = shown_sticky.text_edit
    edit.setPlainText(" 우유 사기")
    edit._toggle_at(0, "")
    edit._toggle_at(0, "")  # 움직이는 중에 다시 눌러도 앞 움직임을 끝내고 새로 시작
    assert edit.document().characterAt(0) == ""
    edit.viewport().grab()
    qtbot.waitUntil(lambda: not edit._todo_tween.running, timeout=2000)
    assert _layout_strikes(edit) == []


def test_color_circle_fills_with_new_color(qtbot, qapp, motion_on):
    button = SmoothCircleButton()
    button.setFixedSize(20, 20)
    qtbot.addWidget(button)
    button.set_color("#FFD166")
    button.show()
    qtbot.waitExposed(button)
    button.set_color("#4CC9F0", animate=True)
    assert button._color_tween.running and button._old_color == QColor("#FFD166")
    button.grab()
    qtbot.waitUntil(lambda: not button._color_tween.running, timeout=2000)
    assert button._old_color is None and button._bg_color == QColor("#4CC9F0")


# ── 달력·일정·잠금 ─────────────────────────────────────────────────

def test_month_slide_changes_cells_at_once_and_hides_layer(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    layer = win._calendar_motion
    win._on_next_month()
    assert win.month_label.text() == "26년 11월"
    assert "2026-11-15" in win._day_cells
    assert layer.busy() and layer.isVisible()
    _settle(qtbot, layer)
    assert not win.month_label.text_rolling()


def test_rapid_month_clicks_do_not_stick(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    for _ in range(3):
        win._on_next_month()
    win._on_prev_month()
    assert (win._current_year, win._current_month) == (2026, 12)
    _settle(qtbot, win._calendar_motion)
    assert win.month_label.text() == "26년 12월"


def test_selection_glides_then_lands(qtbot, quiet_main, motion_on):
    win = _main(qtbot, day="2026-10-12")
    old, new = win._day_cells["2026-10-12"], win._day_cells["2026-10-14"]
    win._on_date_selected("2026-10-14")
    assert win._selected_date == "2026-10-14"
    assert not old._selected and not new._selected  # 채움은 도착할 때 입힌다
    _settle(qtbot, win._calendar_motion)
    assert new._selected and not old._selected


def test_quick_second_selection_wins(qtbot, quiet_main, motion_on):
    win = _main(qtbot, day="2026-10-12")
    win._on_date_selected("2026-10-14")
    win._on_date_selected("2026-10-20")
    _settle(qtbot, win._calendar_motion)
    selected = [d for d, cell in win._day_cells.items() if cell._selected]
    assert selected == ["2026-10-20"]


def test_today_button_returns_and_ripples(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win._current_year, win._current_month = 2020, 1
    win._refresh_calendar()
    win._on_today_clicked()
    today = date.today()
    assert (win._current_year, win._current_month) == (today.year, today.month)
    qtbot.waitUntil(lambda: win._calendar_motion._ripple is not None, timeout=2000)
    _settle(qtbot, win._calendar_motion)
    assert win._day_cells[today.isoformat()]._selected or win._day_cells[today.isoformat()]._is_today


def test_motion_off_month_change_draws_nothing(qtbot, quiet_main):
    win = _main(qtbot)
    win._on_next_month()
    assert not win._calendar_motion.busy() and win._calendar_motion.isHidden()
    win._on_date_selected("2026-11-03")
    assert win._day_cells["2026-11-03"]._selected


def test_new_schedule_row_unfolds_and_fades(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win.schedule_input.setText("새 일정")
    win._on_add_schedule()
    row = win.schedule_list.itemWidget(win.schedule_list.item(0))
    assert row.objectName() == "scheduleRowNew" and "#EFF6FF" in row.styleSheet()
    assert win._calendar_motion._flash is not None
    qtbot.waitUntil(lambda: row.styleSheet() == "", timeout=3000)
    item = win.schedule_list.item(0)
    assert item.sizeHint().height() == row.sizeHint().height()


def test_wrong_pin_shakes_back_and_right_pin_lifts_overlay(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win._lock()
    overlay = win.lock_overlay
    QApplication.processEvents()
    base = overlay.pin_input.pos()
    overlay.pin_input.setText("1111")
    overlay._check_pin()
    assert overlay.pin_input.isError()
    qtbot.waitUntil(lambda: getattr(overlay.pin_input, "_motion_shake", None) is None, timeout=2000)
    assert overlay.pin_input.pos() == base
    qtbot.waitUntil(lambda: not overlay.pin_input.isError(), timeout=2000)
    overlay_pos = overlay.pos()
    overlay.pin_input.setText("0000")
    overlay._check_pin()
    assert not win._is_locked and overlay.isVisible()  # 걷히는 중
    qtbot.waitUntil(lambda: overlay.isHidden(), timeout=2000)
    assert overlay.graphicsEffect() is None and overlay.pos() == overlay_pos


def test_relock_while_overlay_lifts_restores_it(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win._lock()
    overlay = win.lock_overlay
    QApplication.processEvents()
    overlay_pos = overlay.pos()
    overlay.pin_input.setText("0000")
    overlay._check_pin()
    win._lock()
    assert overlay.isVisible() and overlay.graphicsEffect() is None and overlay.pos() == overlay_pos
    QTest.qWait(400)
    assert overlay.isVisible()


# ── 알림 카드 ─────────────────────────────────────────────────────

def _alarm(sid=1):
    return AlarmItem(sid, "2026-10-15", datetime(2026, 10, 15, 14, 50) + timedelta(seconds=sid),
                     "보고서 마무리", "#4CC9F0", "14:00", False)


def test_alarm_card_slides_in_and_out(qtbot, quiet_main, motion_on, monkeypatch):
    monkeypatch.setattr(QApplication, "beep", lambda: None)
    card = ScheduleAlarmCard()  # 닫으면 스스로 지워지므로 qtbot에 맡기지 않는다
    card.add_items([_alarm()], missed=False, locked=False)
    card.show_at(QApplication.primaryScreen())
    assert card.windowOpacity() < 1.0
    qtbot.waitUntil(lambda: getattr(card, "_motion_slide", None) is None, timeout=2000)
    anchored = card.pos()
    card._anchor()
    assert card.pos() == anchored and card.windowOpacity() == pytest.approx(1.0)
    qtbot.waitUntil(lambda: card._bell_tween.running, timeout=2000)
    card.grab()
    card.ok_button.click()
    assert card._dismissing and card.isVisible()
    qtbot.waitUntil(lambda: not isValid(card) or not card.isVisible(), timeout=2000)


def test_alarm_card_closes_at_once_when_motion_off(qtbot, quiet_main):
    card = ScheduleAlarmCard()  # 닫으면 스스로 지워지므로 qtbot에 맡기지 않는다
    card.add_items([_alarm()], missed=False, locked=False)
    card.show_at(QApplication.primaryScreen())
    assert card.windowOpacity() == pytest.approx(1.0)
    card.ok_button.click()
    assert not card.isVisible()


# ── 집중 모드 ─────────────────────────────────────────────────────

def _focus(qtbot):
    wid = db.create_focus_widget("보고서 마무리", "25/5")
    data = next(w for w in db.get_open_focus_widgets() if w["id"] == wid)
    win = FocusWidgetWindow(wid, data)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_focus_glance_unfolds_with_mask_then_clears(qtbot, app_dir, qapp, motion_on):
    win = _focus(qtbot)
    win._set_display_mode("glance")
    assert win.size().toTuple() == GLANCE_SIZE
    assert not win.mask().isEmpty()
    assert win.mask().boundingRect().height() < GLANCE_SIZE[1]
    qtbot.waitUntil(lambda: win.mask().isEmpty(), timeout=2000)
    assert win.glance_panel.graphicsEffect() is None
    win._set_display_mode("ambient")
    assert win.size().toTuple() == AMBIENT_SIZE and win.mask().isEmpty()


def test_focus_completion_bounces_and_restores_tomato(qtbot, app_dir, qapp, motion_on, monkeypatch):
    win = _focus(qtbot)
    monkeypatch.setattr(win, "_ask_break", lambda: False)
    win._start_session()
    original = win.tomato_mini_label.pixmap().size()
    win.timer_model._run_started_at = datetime.now() - timedelta(minutes=30)  # 다 채운 세션
    win._complete_focus_session()
    assert win.ring._fill_tween.running or win.ring.shown_progress() == pytest.approx(1.0)
    qtbot.waitUntil(lambda: win._bounce_tween.running, timeout=2000)
    win.grab()
    qtbot.waitUntil(lambda: not win._bounce_tween.running and win._bounce is None, timeout=2000)
    assert win.tomato_mini_label.pixmap().size() == original


def test_focus_bubble_pops(qtbot, app_dir, qapp, motion_on):
    win = _focus(qtbot)
    win._set_display_mode("glance")
    qtbot.waitUntil(lambda: win.mask().isEmpty(), timeout=2000)
    win._show_encouragement_bubble()
    bubble = win.encouragement_bubble
    assert bubble.isVisible()
    qtbot.waitUntil(lambda: getattr(bubble, "_motion_slide", None) is None, timeout=2000)
    assert bubble.windowOpacity() == pytest.approx(1.0)
    win._hide_encouragement_bubble()


# ── D-Day ─────────────────────────────────────────────────────────

def test_dday_rolls_on_change_and_shines_on_the_day(qtbot, app_dir, qapp, motion_on):
    target = date.today() + timedelta(days=1)
    wid = db.create_dday_widget("발표", target.isoformat())
    data = next(w for w in db.get_open_dday_widgets() if w["id"] == wid)
    win = DDayWidgetWindow(wid, data)
    qtbot.addWidget(win)
    assert win.count_label.text() == "D-1"
    win.show()
    qtbot.waitExposed(win)
    win._target_date = date.today().isoformat()
    win._update_countdown()
    assert win.count_label.text() == "D-Day" and win.count_label.text_rolling()
    qtbot.waitUntil(lambda: getattr(win.count_label, "_text_shine", None) is not None
                    and win.count_label._text_shine.running, timeout=2000)
    win.grab()
    win._update_countdown()  # 같은 글자면 다시 굴리지 않는다
    assert not win.count_label.text_rolling()


def test_new_alarm_during_dismiss_keeps_card(qtbot, quiet_main, motion_on, monkeypatch):
    card = ScheduleAlarmCard()
    card.add_items([_alarm(1)], missed=False, locked=False)
    card.show_at(QApplication.primaryScreen())
    qtbot.waitUntil(lambda: getattr(card, "_motion_slide", None) is None, timeout=2000)
    card.ok_button.click()
    assert card._dismissing
    card.snooze_button.click()  # 나가는 중에는 다시 누르지 않는다
    card.add_items([_alarm(2)], missed=False, locked=False)
    card.show_at(QApplication.primaryScreen())
    assert not card._dismissing and card.windowOpacity() == pytest.approx(1.0)
    QTest.qWait(400)
    assert isValid(card) and card.isVisible() and len(card.items()) == 2
    anchored = card.pos()
    card._anchor()
    assert card.pos() == anchored  # 새 크기에 맞춘 자리에 있다
    card.close()


def test_todo_motion_undo_and_hide_do_not_leave_cover(qtbot, shown_sticky, motion_on):
    edit = shown_sticky.text_edit
    edit.setPlainText(" 우유 사기")
    changed = []
    edit.textChanged.connect(lambda: changed.append(True))
    edit._toggle_at(0, "")
    after_toggle = len(changed)
    QTest.qWait(60)
    assert len(changed) == after_toggle  # 움직이는 동안 저장 신호가 더 나지 않는다
    edit.undo()  # 같은 길이 되돌리기도 움직임을 끝낸다
    assert not edit._todo_tween.running and _layout_strikes(edit) == []
    edit._toggle_at(0, "")
    shown_sticky.hide()
    assert not edit._todo_tween.running and _layout_strikes(edit) == []


def test_date_click_during_month_slide_is_ignored(qtbot, quiet_main, motion_on):
    win = _main(qtbot, day="2026-10-12")
    win._on_next_month()
    assert win._calendar_motion.sliding()
    win._day_cells["2026-11-19"].mousePressEvent(
        _left_press())
    assert win._selected_date != "2026-11-19"  # 화면엔 아직 10월이 보이므로 받지 않는다
    _settle(qtbot, win._calendar_motion)
    win._day_cells["2026-11-19"].mousePressEvent(_left_press())
    assert win._selected_date == "2026-11-19"


def _left_press():
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    return QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), QPointF(5, 5),
                       Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)


def test_right_pin_twice_does_not_count_failure(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win._lock()
    overlay = win.lock_overlay
    overlay.pin_input.setText("0000")
    overlay._check_pin()
    overlay._check_pin()  # 걷히는 중 Enter 한 번 더
    assert overlay._pin_failures == 0 and overlay.error_lbl.text() == ""
    qtbot.waitUntil(overlay.isHidden, timeout=2000)


def test_flash_color_failure_is_not_a_save_error(qtbot, quiet_main, motion_on, monkeypatch):
    win = _main(qtbot)
    errors = []
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: errors.append(kw))

    def broken(*_a, **_kw):
        raise OSError("palette")

    monkeypatch.setattr(win, "_flash_day_cell",
                        lambda *a: ui_main.MainCalendarWindow._flash_day_cell(win, *a))
    monkeypatch.setattr(db, "schedule_display_color", broken)
    win.schedule_input.setText("저장은 됨")
    monkeypatch.setattr(win, "_after_schedule_change", lambda **kw: None)
    win._on_add_schedule()
    assert errors == [] and win.schedule_input.text() == ""


def test_edit_right_after_add_keeps_editor_height(qtbot, quiet_main, motion_on):
    win = _main(qtbot)
    win.schedule_input.setText("곧 고칠 일정")
    win._on_add_schedule()
    item = win.schedule_list.item(0)
    win._on_edit_schedule(item)
    edited = item.sizeHint().height()
    QTest.qWait(300)
    assert item.sizeHint().height() == edited
    win._finish_current_edit(False)
