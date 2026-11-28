# ui_sticky_panel.py - '크게' 모드 우측 컬럼의 편집 가능한 미니 스티키 패널
import logging
import sqlite3

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QLabel, QScrollArea, QVBoxLayout, QWidget
from qfluentwidgets import Dialog

import database as db
from ui_holiday_decor import STICKER_PAD, make_sticker_label, motion_allowed, sticker_pixmap
from ui_sticky import _TodoTextEdit

_logger = logging.getLogger("app_error")

# 원 X(마우스를 올린 노트에만 나타난다)
CLOSE_SIZE = 20
CLOSE_INSET = 6
_CLOSE_INK = "#3D4A5C"
_CLOSE_FILL_ALPHA = (26, 56, 76)  # 평소·마우스 올림·누름

# 노트 사이 높이 손잡이
GRIP_HEIGHT = 12
_GRIP_PILL = (28, 44)             # 평소·끄는 중 막대 폭
_GRIP_IDLE = "#A3ABB6"
_GRIP_ACTIVE = "#335C8A"

# 공휴일 테마: 띠 대신 노트 오른쪽 아래 구석 스티커(떠 있는 스티키와 같은 그림, 더 작게)
MINI_STICKER_BOX = 40
MINI_STICKER_INSET = 4


class _Reveal:
    """0(숨김)~1(보임) 사이를 짧게 움직이는 진행값. Windows 애니메이션을 끄면 바로 바꾼다."""

    def __init__(self, owner: QWidget, duration: int, on_change):
        self.value = 0.0
        self._target = 0.0
        self._on_change = on_change
        self._anim = QVariantAnimation(owner)
        self._anim.setDuration(duration)
        self._anim.valueChanged.connect(self._step)
        self._anim.finished.connect(self._done)

    def _step(self, value) -> None:
        self.value = float(value)
        self._on_change(False)

    def _done(self) -> None:
        self.value = self._target
        self._on_change(True)

    def go(self, target: float, curve: QEasingCurve.Type) -> None:
        if target == self._target and (self._anim.state() == QVariantAnimation.Running
                                       or self.value == target):
            return
        self._target = target
        self._anim.stop()
        if not motion_allowed():
            self._done()
            return
        self._anim.setEasingCurve(curve)
        self._anim.setStartValue(self.value)
        self._anim.setEndValue(target)
        self._anim.start()

    def stop(self) -> None:
        self._anim.stop()


class _CircleCloseButton(QAbstractButton):
    """노트 오른쪽 위 원 모양 X. 노트 위에 마우스가 있을 때만 살짝 커지며 나타난다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("miniCloseButton")
        self.setFixedSize(CLOSE_SIZE, CLOSE_SIZE)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("휴지통으로")
        self.setAccessibleName("휴지통으로")
        self._reveal = _Reveal(self, 160, self._on_reveal)
        self.hide()

    @property
    def reveal_value(self) -> float:
        return self._reveal.value

    def reveal(self, on: bool) -> None:
        if on:
            self.show()
            self.raise_()
            self._reveal.go(1.0, QEasingCurve.OutBack)
        else:
            self._reveal.go(0.0, QEasingCurve.InQuad)

    def _on_reveal(self, finished: bool) -> None:
        if finished and self._reveal.value <= 0.0:
            self.hide()
        self.update()

    def stop(self) -> None:
        self._reveal.stop()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        t = self._reveal.value
        if t <= 0.0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(max(0.0, min(1.0, t)))
        center = QPointF(self.width() / 2, self.height() / 2)
        painter.translate(center)
        scale = 0.6 + 0.4 * t  # OutBack이 1을 조금 넘어 '톡' 커졌다 돌아온다
        painter.scale(scale, scale)
        state = 2 if self.isDown() else (1 if self.underMouse() else 0)
        fill = QColor(_CLOSE_INK)
        fill.setAlpha(_CLOSE_FILL_ALPHA[state])
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        r = CLOSE_SIZE / 2
        painter.drawEllipse(QRectF(-r, -r, CLOSE_SIZE, CLOSE_SIZE))
        pen = QPen(QColor(_CLOSE_INK), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        arm = 3.2
        painter.drawLine(QPointF(-arm, -arm), QPointF(arm, arm))
        painter.drawLine(QPointF(arm, -arm), QPointF(-arm, arm))
        painter.end()


class _HeightGrip(QWidget):
    """노트 아래 틈. 마우스를 올리면 막대가 보이고, 끌면 바로 위 노트의 높이가 바뀐다."""
    dragged = Signal(object)          # 끄는 동안(자신) — 패널이 보이는 곳으로 굴린다
    resized = Signal(int, int)        # 놓았을 때(노트 id, 새 높이)

    def __init__(self, card: "StickyMiniCard", parent=None):
        super().__init__(parent)
        self.setObjectName("miniHeightGrip")
        self.card = card
        self.setFixedHeight(GRIP_HEIGHT)
        self.setCursor(Qt.SizeVerCursor)
        self.setToolTip("끌어서 높이 조절")
        self._drag_start = None  # (누른 화면 y, 누를 때 높이)
        self._reveal = _Reveal(self, 120, lambda _finished: self.update())

    @property
    def dragging(self) -> bool:
        return self._drag_start is not None

    @property
    def reveal_value(self) -> float:
        return self._reveal.value

    def stop(self) -> None:
        self._reveal.stop()
        self._drag_start = None

    def enterEvent(self, event):
        super().enterEvent(event)
        self._reveal.go(1.0, QEasingCurve.OutQuad)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if not self.dragging:
            self._reveal.go(0.0, QEasingCurve.InQuad)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        self._drag_start = (event.globalPosition().y(), self.card.height())
        self._reveal.go(1.0, QEasingCurve.OutQuad)
        self.update()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_start is None:
            super().mouseMoveEvent(event)
            return
        start_y, start_h = self._drag_start
        self.card.set_panel_height(round(start_h + event.globalPosition().y() - start_y))
        self.dragged.emit(self)
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag_start is None or event.button() != Qt.LeftButton:
            super().mouseReleaseEvent(event)
            return
        self._finish_drag()
        event.accept()

    def hideEvent(self, event):
        # 끄는 도중 잠금·트레이·크기 전환으로 숨으면 손 뗀 신호가 오지 않으므로 여기서 마무리한다.
        if self._drag_start is not None:
            self._finish_drag()
        super().hideEvent(event)

    def _finish_drag(self) -> None:
        start_h = self._drag_start[1]
        self._drag_start = None
        if not self.underMouse():
            self._reveal.go(0.0, QEasingCurve.InQuad)
        self.update()
        if self.card.height() != start_h:
            self.resized.emit(self.card.note_id, self.card.height())

    def paintEvent(self, event):
        t = 1.0 if self.dragging else self._reveal.value
        if t <= 0.0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(max(0.0, min(1.0, t)))
        width = _GRIP_PILL[1] if self.dragging else _GRIP_PILL[0]
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(_GRIP_ACTIVE if self.dragging else _GRIP_IDLE))
        rect = QRectF((self.width() - width) / 2, (self.height() - 4) / 2, width, 4)
        painter.drawRoundedRect(rect, 2, 2)
        painter.end()


class _PanelTodoEdit(_TodoTextEdit):
    focused = Signal()

    def focusInEvent(self, event):
        self.focused.emit()
        super().focusInEvent(event)


class StickyMiniCard(QWidget):
    """우측 패널용 편집 가능한 미니 스티키 카드."""
    focused = Signal(object)
    delete_requested = Signal(int)

    def __init__(
            self, note_id: int, content: str, color: str, parent=None,
            *, decryption_failed: bool = False,
            panel_height: int = db.STICKY_PANEL_HEIGHT_DEFAULT,
    ):
        super().__init__(parent)
        self.note_id = note_id
        self._color = color
        self._holiday_theme = None  # 공휴일 테마(표시 전용). 노트 색과 따로 쥔다
        self._decryption_failed = decryption_failed
        self.setObjectName("stickyMiniCard")
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.text_edit = _PanelTodoEdit(self)
        self.text_edit.focused.connect(lambda: self.focused.emit(self))
        if content.strip().startswith("<"):
            self.text_edit.setHtml(content)
        else:
            self.text_edit.setPlainText(content)
        self.text_edit.setStyleSheet(
            "QTextEdit{background:transparent;border:none;font-size:13px;padding:6px;}"
        )
        if self._decryption_failed:
            self.text_edit.setReadOnly(True)
        layout.addWidget(self.text_edit)

        # 공휴일 스티커(테마가 있을 때만 보인다. 마우스는 통과)
        self._sticker = make_sticker_label(self, MINI_STICKER_BOX)
        self._sticker_drawn = None  # 스티커를 마지막으로 그린 (테마 키, 장치 배율)

        # 위 띠 없이, 마우스를 올린 동안만 나타나는 원 X
        self.delete_btn = _CircleCloseButton(self)
        self.delete_btn.clicked.connect(self._on_delete)
        self.set_panel_height(panel_height)  # X·스티커를 만든 뒤(크기 변화 때 둘을 다시 놓는다)
        self._place_close_button()

        self._apply_color_style(color)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._auto_save)
        self.text_edit.textChanged.connect(lambda: self._save_timer.start(2000))

    def set_panel_height(self, height: int) -> int:
        """화면 높이만 바꾼다(저장은 손잡이를 놓을 때 패널이 한 번 한다)."""
        height = max(db.STICKY_PANEL_HEIGHT_MIN, min(db.STICKY_PANEL_HEIGHT_MAX, int(height)))
        self.setFixedHeight(height)
        self._place_sticker()  # 숨긴 카드는 resizeEvent가 보일 때까지 미뤄지므로 바로 놓는다
        return height

    def _place_close_button(self) -> None:
        self.delete_btn.move(self.width() - CLOSE_SIZE - CLOSE_INSET, CLOSE_INSET)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.delete_btn.reveal(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.delete_btn.reveal(False)

    def stop_motion(self) -> None:
        """카드를 버리기 전에 X 움직임을 멈춘다."""
        self.delete_btn.stop()

    def set_holiday_theme(self, theme) -> None:
        """공휴일 테마(HolidayTheme 또는 None)를 구석 스티커로만 보인다. DB에는 쓰지 않는다.

        노트 바탕·테두리·본문·X는 테마와 상관없이 그대로다(v5.0, 띠를 없애며 사용자가 고른 가안).
        """
        self._holiday_theme = theme
        self._place_sticker()

    def _place_sticker(self) -> None:
        """스티커를 오른쪽 아래 안쪽에 놓고 그린다. 테마가 없으면 숨긴다."""
        theme = self._holiday_theme
        if theme is None:
            self._sticker.hide()
            return
        drawn = (theme.key, self.devicePixelRatioF())
        if self._sticker_drawn != drawn:  # 테마·배율이 달라졌을 때만 다시 그린다
            self._sticker.setPixmap(sticker_pixmap(theme.key, drawn[1], MINI_STICKER_BOX))
            self._sticker_drawn = drawn
        offset = MINI_STICKER_INSET + MINI_STICKER_BOX + 2 * STICKER_PAD
        self._sticker.move(self.width() - offset, self.height() - offset)
        self._sticker.show()
        self._sticker.raise_()
        if not self.delete_btn.isHidden():
            self.delete_btn.raise_()  # 낮은 노트에서 겹쳐도 X가 위

    def _apply_color_style(self, hex_color: str):
        self._color = hex_color
        c = QColor(hex_color)
        r, g, b = c.red(), c.green(), c.blue()
        br, bg, bb = max(0, r - 30), max(0, g - 30), max(0, b - 30)
        self.setStyleSheet(
            f"#stickyMiniCard{{background:rgba({r},{g},{b},255);"
            f"border:1px solid rgba({br},{bg},{bb},180);border-radius:10px;}}"
        )

    def apply_color(self, hex_color: str):
        """배경색 변경 + DB 저장 + 카드 외형 갱신."""
        self._color = hex_color
        self._apply_color_style(hex_color)
        try:
            db.update_sticky_note(self.note_id, color=hex_color)
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 색상 저장 실패 (id=%s): %s", self.note_id, e)

    def _auto_save(self) -> bool:
        if self._decryption_failed:
            return False
        try:
            db.update_sticky_note(self.note_id, content=self.text_edit.toHtml())
            self.text_edit.document().setModified(False)
            return True
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 저장 실패 (id=%s): %s", self.note_id, e)
            self.text_edit.document().setModified(True)
            self._save_timer.start(2000)
            return False

    def flush_pending_save(self) -> bool:
        """디바운스 중인 편집만 즉시 저장한다."""
        if not self._save_timer.isActive() and not self.text_edit.document().isModified():
            return True
        self._save_timer.stop()
        if self._auto_save():
            return True
        self._save_timer.start(2000)
        return False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_close_button()
        self._place_sticker()

    def showEvent(self, event):
        super().showEvent(event)
        self._place_sticker()  # 화면 배율이 확정된 뒤 다시 그린다

    def _confirm_delete(self) -> bool:
        dlg = Dialog(
            "노트 정리",
            "이 노트를 휴지통으로 이동하시겠습니까?\n휴지통에서 다시 복구할 수 있습니다.",
            self,
        )
        dlg.yesButton.setText("휴지통으로")
        dlg.cancelButton.setText("취소")
        accepted = bool(dlg.exec())
        dlg.deleteLater()
        return accepted

    def _on_delete(self):
        if not self._confirm_delete():
            return
        self.delete_requested.emit(self.note_id)

    def save(self) -> bool:
        """디바운스 무시 즉시 저장."""
        if self._decryption_failed:
            return False
        self._save_timer.stop()
        if self._auto_save():
            return True
        self._save_timer.start(2000)
        return False


class StickySidePanel(QWidget):
    """'크게' 모드 우측 컬럼의 스티키 노트 미니 패널."""
    note_trashed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("stickySidePanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # 우측 컬럼 맨 아래에 놓여 앱의 우하단 모서리를 이루므로, 우하단만
        # 라운드한다. 나머지 모서리를 각지게 둬야 위(일정 패널)·왼쪽(달력)과
        # 맞붙어 사이로 배경이 새지 않는다.
        self.setStyleSheet(
            "#stickySidePanel{background:#FFFFFF;"
            "border:1px solid rgba(206,210,216,180);"
            "border-top:none;"
            "border-bottom-right-radius:12px;}"
        )
        self._cards = []
        self._grips = []  # 카드마다 바로 아래 높이 손잡이
        self._active_card = None
        self._holiday_theme = None  # reload()로 만드는 카드에도 입히려고 기억한다

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(8)

        title = QLabel("스티키 노트", self)
        title.setStyleSheet("font-size:13px;font-weight:700;color:#212121;")
        outer.addWidget(title)

        from ui_sticky import StickyFormatToolbar
        self._toolbar = StickyFormatToolbar(self)
        self._toolbar.bold_toggled.connect(self._on_bold)
        self._toolbar.todo_requested.connect(self._on_todo)
        self._toolbar.link_requested.connect(self._on_link)
        self._toolbar.text_color_picked.connect(self._on_text_color)
        self._toolbar.bg_color_picked.connect(self._on_bg_color)
        self._toolbar.setEnabled(False)
        outer.addWidget(self._toolbar)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.NoFrame)
        self._scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        outer.addWidget(self._scroll, 1)

        self._list = QWidget()
        # 선택자 없는 'background:transparent;'는 자식 QTextEdit의 우클릭 컨텍스트
        # 메뉴(QMenu)까지 전파돼 메뉴가 투명해지는(글자가 비쳐 흐릿한) 회귀를
        # 만든다. objectName으로 스코프해 _list 자신에만 적용한다.
        self._list.setObjectName("stickyMiniList")
        self._list.setStyleSheet("#stickyMiniList{background:transparent;}")
        self._list_layout = QVBoxLayout(self._list)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(0)  # 노트 사이 틈은 높이 손잡이(GRIP_HEIGHT)가 맡는다
        self._list_layout.addStretch()
        self._scroll.setWidget(self._list)

        self._empty_label = QLabel("표시할 스티키 노트가 없습니다.", self._list)
        self._empty_label.setStyleSheet("color:#888888;font-size:12px;")
        self._list_layout.insertWidget(0, self._empty_label)

    def _flush_pending_cards(self) -> bool:
        """카드 교체 전에 편집 대기 중인 본문을 모두 보존한다."""
        saved = True
        for card in list(self._cards):
            if not card.flush_pending_save():
                saved = False
        return saved

    def set_holiday_theme(self, theme) -> None:
        """공휴일 테마(HolidayTheme 또는 None)를 기억하고 지금 있는 카드에 입힌다. 화면 전용."""
        self._holiday_theme = theme
        for card in self._cards:
            card.set_holiday_theme(theme)

    def reload(self, *, flush_pending: bool = True) -> bool:
        """열린 스티키 노트로 카드 목록을 재구성한다."""
        if flush_pending and not self._flush_pending_cards():
            return False

        try:
            notes = db.get_open_sticky_notes()
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 목록 조회 실패: %s", e)
            return False

        if self._active_card is not None:
            try:
                self._active_card.text_edit.cursorPositionChanged.disconnect(self._sync_toolbar)
            except (TypeError, RuntimeError) as e:
                _logger.debug("미니 스티키 툴바 연결 해제 생략: %s", e)
        self._active_card = None
        self._toolbar.setEnabled(False)

        try:
            heights = db.get_sticky_panel_heights()
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 높이 조회 실패(기본 높이로 표시): %s", e)
            heights = {}

        for card in self._cards:
            card.text_edit.cancel_file_links()
            card.stop_motion()
            card.hide()
            self._list_layout.removeWidget(card)
            card.deleteLater()
        for grip in self._grips:
            grip.stop()
            grip.hide()
            self._list_layout.removeWidget(grip)
            grip.deleteLater()
        self._cards = []
        self._grips = []

        for note in notes:
            card = StickyMiniCard(
                note["id"], note["content"], note["color"], self._list,
                decryption_failed=note.get("_decryption_failed", False),
                panel_height=heights.get(note["id"], db.STICKY_PANEL_HEIGHT_DEFAULT),
            )
            card.set_holiday_theme(self._holiday_theme)
            card.focused.connect(self._set_active_card)
            card.delete_requested.connect(self._on_card_delete)
            grip = _HeightGrip(card, self._list)
            grip.dragged.connect(self._follow_grip)
            grip.resized.connect(self._save_card_height)
            self._cards.append(card)
            self._grips.append(grip)
            self._list_layout.insertWidget(self._list_layout.count() - 1, card)
            self._list_layout.insertWidget(self._list_layout.count() - 1, grip)

        self._empty_label.setVisible(not self._cards)
        return True

    def _follow_grip(self, grip) -> None:
        """끄는 동안 손잡이가 패널 밖으로 나가지 않게 목록을 굴린다."""
        self._scroll.ensureWidgetVisible(grip, 0, GRIP_HEIGHT)

    def _save_card_height(self, note_id: int, height: int) -> None:
        """손잡이를 놓을 때 한 번 저장한다. 실패해도 이번 실행의 화면 높이는 그대로 둔다."""
        try:
            db.save_sticky_panel_height(note_id, height)
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 높이 저장 실패 (id=%s): %s", note_id, e)

    def save_all(self) -> bool:
        """모든 카드를 즉시 저장하고 전체 성공 여부를 반환한다."""
        all_saved = True
        for card in list(self._cards):
            try:
                saved = card.save()
            except (RuntimeError, sqlite3.Error, OSError, ValueError) as e:
                saved = False
                _logger.error(
                    "미니 스티키 종료 저장 실패 (id=%s): %s",
                    getattr(card, "note_id", "?"),
                    e,
                )
            if not saved:
                all_saved = False
        return all_saved

    def _set_active_card(self, card):
        if self._active_card is card:
            return
        prev = self._active_card
        if prev is not None:
            try:
                prev.text_edit.cursorPositionChanged.disconnect(self._sync_toolbar)
            except (TypeError, RuntimeError) as e:
                _logger.debug("미니 스티키 툴바 연결 해제 생략: %s", e)
        self._active_card = card
        self._toolbar.setEnabled(True)
        self._toolbar.set_bg_swatch(card._color)
        card.text_edit.cursorPositionChanged.connect(self._sync_toolbar)
        self._sync_toolbar()

    def _sync_toolbar(self):
        if self._active_card is None:
            return
        from ui_sticky import bold_state
        self._toolbar.set_bold_state(bold_state(self._active_card.text_edit))

    def _on_bold(self, on):
        if self._active_card is None:
            return
        from ui_sticky import toggle_bold
        toggle_bold(self._active_card.text_edit, on)

    def _on_link(self):
        if self._active_card is not None:
            self._active_card.text_edit.choose_file_link()

    def _on_todo(self):
        if self._active_card is None:
            return
        from ui_sticky import insert_todo
        insert_todo(self._active_card.text_edit)

    def _on_text_color(self, hex_color):
        if self._active_card is None:
            return
        from ui_sticky import apply_text_color
        apply_text_color(self._active_card.text_edit, hex_color)

    def _on_bg_color(self, hex_color):
        if self._active_card is None:
            return
        self._active_card.apply_color(hex_color)
        self._toolbar.set_bg_swatch(hex_color)

    def _on_card_delete(self, note_id: int):
        # 삭제 대상과 나머지 카드 모두 최근 편집을 먼저 보존한다.
        if not self._flush_pending_cards():
            return
        try:
            db.trash_sticky_note(note_id)
        except (sqlite3.Error, OSError, ValueError) as e:
            _logger.error("미니 스티키 휴지통 이동 실패 (id=%s): %s", note_id, e)
            return
        self.note_trashed.emit(note_id)
        self.reload(flush_pending=False)
