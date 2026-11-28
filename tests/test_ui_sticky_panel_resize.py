# tests/test_ui_sticky_panel_resize.py - 크게 패널 리디자인(v5.0): 띠 없음·원 X·노트별 높이

import sqlite3

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

import database as db
import ui_sticky_panel
from ui_sticky_panel import (
    CLOSE_INSET, CLOSE_SIZE, GRIP_HEIGHT, StickyMiniCard, StickySidePanel,
)


@pytest.fixture
def no_motion(monkeypatch):
    """나타나기 움직임 없이 바로 끝 상태가 되게 한다(Windows 애니메이션 끔과 같다)."""
    monkeypatch.setattr(ui_sticky_panel, "motion_allowed", lambda: False)


def _enter(widget):
    QApplication.sendEvent(widget, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))


def _leave(widget):
    QApplication.sendEvent(widget, QEvent(QEvent.Leave))


def _card(qtbot):
    nid = db.create_sticky_note("memo")
    card = StickyMiniCard(nid, "", db.DEFAULT_STICKY_COLOR)
    qtbot.addWidget(card)
    return card


def _shown_panel(qtbot, notes=1):
    for _ in range(notes):
        db.create_sticky_note("memo")
    panel = StickySidePanel()
    qtbot.addWidget(panel)
    panel.resize(300, 700)
    panel.reload()
    panel.show()
    qtbot.waitExposed(panel)
    return panel


def _drag(grip, dy):
    start = QPoint(grip.width() // 2, grip.height() // 2)
    QTest.mousePress(grip, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(grip, start + QPoint(0, dy // 2))
    QTest.mouseMove(grip, start + QPoint(0, dy))
    QTest.mouseRelease(grip, Qt.LeftButton, Qt.NoModifier, start + QPoint(0, dy))


def test_mini_card_has_no_top_strip(app_dir, qtbot):
    card = _card(qtbot)
    assert card.findChild(QWidget, "miniStrip") is None
    assert card.text_edit.geometry().top() == 0  # 본문이 맨 위부터 시작한다


def test_close_button_appears_only_while_hovering_card(app_dir, qtbot, no_motion):
    card = _card(qtbot)
    card.resize(276, 200)
    card.show()
    qtbot.waitExposed(card)
    btn = card.delete_btn
    assert btn.isHidden() and btn.reveal_value == 0.0
    assert btn.width() == CLOSE_SIZE == btn.height()
    assert btn.geometry().right() == card.width() - CLOSE_INSET - 1
    assert btn.geometry().top() == CLOSE_INSET
    assert btn.focusPolicy() == Qt.NoFocus and btn.toolTip() == "휴지통으로"

    _enter(card)
    assert not btn.isHidden() and btn.reveal_value == 1.0
    _leave(card)
    assert btn.isHidden() and btn.reveal_value == 0.0


def test_close_reveal_animates_when_motion_allowed(app_dir, qtbot, monkeypatch):
    monkeypatch.setattr(ui_sticky_panel, "motion_allowed", lambda: True)
    card = _card(qtbot)
    card.show()
    _enter(card)
    assert not card.delete_btn.isHidden()
    qtbot.waitUntil(lambda: card.delete_btn.reveal_value == 1.0, timeout=2000)
    _leave(card)
    qtbot.waitUntil(lambda: card.delete_btn.isHidden(), timeout=2000)


def test_close_button_still_asks_before_trash(app_dir, qtbot, monkeypatch, no_motion):
    card = _card(qtbot)
    card.show()
    _enter(card)
    requested = []
    card.delete_requested.connect(requested.append)
    monkeypatch.setattr(card, "_confirm_delete", lambda: False)
    card.delete_btn.click()
    assert requested == []
    monkeypatch.setattr(card, "_confirm_delete", lambda: True)
    card.delete_btn.click()
    assert requested == [card.note_id]


def test_cards_use_default_height_then_saved_height(app_dir, qtbot):
    a = db.create_sticky_note("memo")
    b = db.create_sticky_note("memo")
    panel = StickySidePanel()
    qtbot.addWidget(panel)
    panel.reload()
    assert [c.height() for c in panel._cards] == [db.STICKY_PANEL_HEIGHT_DEFAULT] * 2
    assert [g.card for g in panel._grips] == panel._cards
    order = [panel._list_layout.itemAt(i).widget() for i in range(1, 5)]  # 0은 빈 목록 안내
    assert order == [panel._cards[0], panel._grips[0], panel._cards[1], panel._grips[1]]

    db.save_sticky_panel_height(b, 120)
    panel.reload()
    assert {c.note_id: c.height() for c in panel._cards} == {
        a: db.STICKY_PANEL_HEIGHT_DEFAULT, b: 120}
    assert len(panel._grips) == 2  # 다시 만들어도 손잡이가 쌓이지 않는다
    assert panel._list_layout.count() == 2 * 2 + 2  # 빈 목록 안내 + 끝 여백


def test_height_read_failure_shows_default_height(app_dir, qtbot, monkeypatch):
    db.create_sticky_note("memo")
    panel = StickySidePanel()
    qtbot.addWidget(panel)

    def broken():
        raise sqlite3.OperationalError("locked")

    monkeypatch.setattr(db, "get_sticky_panel_heights", broken)
    assert panel.reload() is True
    assert panel._cards[0].height() == db.STICKY_PANEL_HEIGHT_DEFAULT


def test_dragging_grip_resizes_only_card_above_and_saves_once(
        app_dir, qtbot, monkeypatch, no_motion):
    panel = _shown_panel(qtbot, notes=2)
    saved = []
    real_save = db.save_sticky_panel_height
    monkeypatch.setattr(db, "save_sticky_panel_height",
                        lambda nid, h: saved.append((nid, h)) or real_save(nid, h))

    first, second = panel._cards
    _drag(panel._grips[0], -60)
    assert first.height() == db.STICKY_PANEL_HEIGHT_DEFAULT - 60
    assert second.height() == db.STICKY_PANEL_HEIGHT_DEFAULT
    assert saved == [(first.note_id, db.STICKY_PANEL_HEIGHT_DEFAULT - 60)]  # 놓을 때 한 번
    assert not panel._grips[0].dragging

    panel.reload()  # 다시 읽어도 그대로
    assert panel._cards[0].height() == db.STICKY_PANEL_HEIGHT_DEFAULT - 60
    assert panel._cards[1].height() == db.STICKY_PANEL_HEIGHT_DEFAULT


def test_drag_clamps_and_click_without_move_saves_nothing(app_dir, qtbot, monkeypatch, no_motion):
    panel = _shown_panel(qtbot)
    saved = []
    monkeypatch.setattr(db, "save_sticky_panel_height", lambda nid, h: saved.append(h))

    _drag(panel._grips[0], 0)
    assert saved == []
    _drag(panel._grips[0], -500)
    assert panel._cards[0].height() == db.STICKY_PANEL_HEIGHT_MIN
    assert saved == [db.STICKY_PANEL_HEIGHT_MIN]


def test_height_save_failure_keeps_screen_height(app_dir, qtbot, monkeypatch, no_motion):
    panel = _shown_panel(qtbot)

    def broken(nid, h):
        raise sqlite3.OperationalError("locked")

    monkeypatch.setattr(db, "save_sticky_panel_height", broken)
    _drag(panel._grips[0], 40)
    assert panel._cards[0].height() == db.STICKY_PANEL_HEIGHT_DEFAULT + 40


def test_resizing_does_not_save_note_content(app_dir, qtbot, monkeypatch, no_motion):
    panel = _shown_panel(qtbot)
    writes = []
    monkeypatch.setattr(db, "update_sticky_note", lambda *a, **k: writes.append((a, k)))
    _drag(panel._grips[0], 30)
    assert writes == []
    assert not panel._cards[0].text_edit.document().isModified()


def test_hiding_mid_drag_finishes_and_saves_once(app_dir, qtbot, monkeypatch, no_motion):
    panel = _shown_panel(qtbot)
    saved = []
    monkeypatch.setattr(db, "save_sticky_panel_height", lambda nid, h: saved.append(h))
    grip = panel._grips[0]
    start = QPoint(grip.width() // 2, grip.height() // 2)
    QTest.mousePress(grip, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(grip, start + QPoint(0, 30))
    panel.hide()  # 잠금 등으로 손 떼기 전에 숨음
    assert not grip.dragging
    assert saved == [db.STICKY_PANEL_HEIGHT_DEFAULT + 30]


def test_grip_bar_shows_on_hover_and_while_dragging(app_dir, qtbot, no_motion):
    panel = _shown_panel(qtbot)
    grip = panel._grips[0]
    assert grip.height() == GRIP_HEIGHT
    assert grip.cursor().shape() == Qt.SizeVerCursor
    assert grip.reveal_value == 0.0
    _enter(grip)
    assert grip.reveal_value == 1.0
    QTest.mousePress(grip, Qt.LeftButton, Qt.NoModifier, QPoint(10, 6))
    _leave(grip)  # 끄는 중에는 막대가 사라지지 않는다
    assert grip.dragging and grip.reveal_value == 1.0
    QTest.mouseRelease(grip, Qt.LeftButton, Qt.NoModifier, QPoint(10, 6))
    assert not grip.dragging
