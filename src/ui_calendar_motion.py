# ui_calendar_motion.py - 달력 위 짧은 움직임 층(달 넘기기·고른 날 이동·오늘 물결·새 일정 깜빡임)
"""달력 칸 위에 잠깐만 보이는 그림 층. 표시 전용이며 칸 위젯·저장값은 그대로 둔다.

칸 위젯은 바로 새 상태로 바뀌고, 이 층이 그 위를 잠깐 덮어 움직임만 보여 준 뒤 숨는다.
마우스는 아래 칸으로 그대로 흘려 보낸다. 움직임을 끄면(ui_motion) 아무것도 그리지 않는다.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

import ui_motion

SLIDE_MS = 260
SLIDE_SHIFT = 18           # 날짜판이 밀리는 거리(px)
GLIDE_MS = 170
RIPPLE_MS = 520
FLASH_MS = 420
SECTION_BACKGROUND = QColor("#FFFFFF")  # #calendarSection 바탕(불투명)
SELECTION_FILL = QColor(1, 41, 95, 20)   # CalendarDayButton 고른 날 채움과 같은 값


class CalendarMotionLayer(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("calendarMotionLayer")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.hide()
        self._slide = None    # (옛 그림, 새 그림 또는 None, 영역, 방향)
        self._glide = None    # (출발 영역, 도착 영역, 모서리, 끝나면 부를 함수)
        self._ripple = None   # (가운데, 반지름, 색)
        self._flash = None    # (영역, 색, 모서리)
        self._new_rect = QRectF()
        self._dirty = QRectF()  # 앞 장면에서 그린 영역(지울 곳)
        self._slide_tween = ui_motion.Tween(self, SLIDE_MS, self._redraw, self._end_slide)
        self._glide_tween = ui_motion.Tween(self, GLIDE_MS, self._redraw, self._end_glide)
        self._ripple_tween = ui_motion.Tween(self, RIPPLE_MS, self._redraw, self._end_ripple)
        self._flash_tween = ui_motion.Tween(self, FLASH_MS, self._redraw, self._end_flash)

    # ── 바깥에서 부르는 것 ──
    def busy(self) -> bool:
        return any(t.running for t in self._tweens()) or self._slide is not None

    def sliding(self) -> bool:
        """날짜판을 덮거나 밀고 있는 중(그 위에 다른 움직임을 겹치지 않는다)."""
        return self._slide is not None

    def cover(self, old_pixmap, rect: QRectF, cover_rect: QRectF | None = None) -> None:
        """새 화면 그림을 뜨기 전까지 옛 화면 그림으로 덮어 둔다(새 칸이 먼저 비치지 않게).

        rect는 옛 그림 자리, cover_rect는 덮을 영역(새 격자가 더 크면 그만큼 넓힌다).
        """
        self._slide_tween.stop()
        self._slide = (old_pixmap, None, QRectF(rect), 1)
        self._new_rect = QRectF(cover_rect) if cover_rect is not None else QRectF(rect)
        self._show_on_top()
        self.update()

    def slide(self, new_pixmap, direction: int, new_rect: QRectF | None = None) -> bool:
        """cover로 덮어 둔 옛 그림을 밀어내고 새 그림을 direction(+1 다음, -1 이전) 쪽에서 들인다.

        new_rect는 새 그림의 자리(주 수가 달라 격자 높이가 바뀌면 옛 자리와 다르다).
        """
        if self._slide is None:
            return False
        old, _new, rect, _dir = self._slide
        self._slide = (old, new_pixmap, rect, 1 if direction >= 0 else -1)
        self._new_rect = QRectF(new_rect) if new_rect is not None else QRectF(rect)
        return self._slide_tween.start()

    def finish_glide(self) -> None:
        """고른 날 이동만 끝 상태로 보낸다(새로 고르기 전에 앞 이동의 채움을 입힌다)."""
        self._glide_tween.finish()

    def cancel_cover(self) -> None:
        self._slide_tween.stop()
        self._end_slide()

    def glide(self, from_rect: QRectF, to_rect: QRectF, radius: float, on_done) -> bool:
        """고른 날 채움이 옛 칸에서 새 칸으로 미끄러진다. 끝나면 on_done(새 칸에 채움을 입힘)."""
        self._glide_tween.finish()
        self._glide = (QRectF(from_rect), QRectF(to_rect), radius, on_done)
        self._show_on_top()
        return self._glide_tween.start()

    def ripple(self, center: QPointF, radius: float, color: QColor) -> bool:
        self._ripple_tween.finish()
        self._ripple = (QPointF(center), radius, QColor(color))
        self._show_on_top()
        return self._ripple_tween.start()

    def flash(self, rect: QRectF, color: QColor, radius: float) -> bool:
        self._flash_tween.finish()
        self._flash = (QRectF(rect), QColor(color), radius)
        self._show_on_top()
        return self._flash_tween.start()

    def finish_all(self) -> None:
        """진행 중인 움직임을 모두 끝 상태로 보낸다(고른 날 채움도 입힌다)."""
        for tween in self._tweens():
            tween.finish()
        if self._slide is not None:
            self.cancel_cover()

    # ── 안쪽 ──
    def _tweens(self):
        return (self._slide_tween, self._glide_tween, self._ripple_tween, self._flash_tween)

    def _show_on_top(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def _redraw(self, _t) -> None:
        # 움직이는 곳(앞 장면과 이번 장면)만 다시 그린다. 칸 전체를 매 장면 다시 그리지 않는다.
        now = self._effect_rect()
        dirty = now.united(self._dirty) if not self._dirty.isNull() else now
        self._dirty = now
        if dirty.isNull():
            self.update()
        else:
            self.update(dirty.toAlignedRect().adjusted(-2, -2, 2, 2))

    def _effect_rect(self) -> QRectF:
        rect = QRectF()

        def add(other: QRectF) -> None:
            nonlocal rect
            rect = other if rect.isNull() else rect.united(other)

        if self._slide is not None:
            add(self._slide[2].united(self._new_rect).adjusted(-SLIDE_SHIFT, 0, SLIDE_SHIFT, 0))
        if self._glide is not None:
            add(self._glide[0].united(self._glide[1]))
        if self._ripple is not None:
            center, radius, _color = self._ripple
            reach = radius * 2.2 + 3
            add(QRectF(center.x() - reach, center.y() - reach, 2 * reach, 2 * reach))
        if self._flash is not None:
            add(self._flash[0].adjusted(-4, -4, 4, 4))
        return rect

    def _maybe_hide(self) -> None:
        if not self.busy():
            self.hide()

    def _end_slide(self) -> None:
        self._slide = None
        self._redraw(1.0)
        self._maybe_hide()

    def _end_glide(self) -> None:
        glide, self._glide = self._glide, None
        if glide is not None and glide[3] is not None:
            glide[3]()
        self._redraw(1.0)
        self._maybe_hide()

    def _end_ripple(self) -> None:
        self._ripple = None
        self._redraw(1.0)
        self._maybe_hide()

    def _end_flash(self) -> None:
        self._flash = None
        self._redraw(1.0)
        self._maybe_hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if self._slide is not None:
            self._paint_slide(painter)
        if self._flash is not None and self._flash_tween.running:
            self._paint_flash(painter)
        if self._glide is not None and self._glide_tween.running:
            self._paint_glide(painter)
        if self._ripple is not None and self._ripple_tween.running:
            self._paint_ripple(painter)
        painter.end()

    def _paint_slide(self, painter: QPainter) -> None:
        old, new, rect, direction = self._slide
        area = rect.united(self._new_rect)
        painter.save()
        painter.setClipRect(area)
        painter.fillRect(area, SECTION_BACKGROUND)
        if new is None or not self._slide_tween.running:
            painter.drawPixmap(rect.topLeft(), old)
            painter.restore()
            return
        t = self._slide_tween.value
        out_k = ui_motion.ease_in_cubic(ui_motion.phase(t, 0.0, 0.3))
        if out_k < 1.0:
            painter.setOpacity(1.0 - out_k)
            painter.drawPixmap(rect.topLeft() + QPointF(-direction * SLIDE_SHIFT * out_k, 0), old)
        in_k = ui_motion.ease_out_cubic(ui_motion.phase(t, 0.3, 1.0))
        if in_k > 0.0:
            painter.setOpacity(in_k)
            painter.drawPixmap(self._new_rect.topLeft() + QPointF(direction * SLIDE_SHIFT * (1 - in_k), 0),
                               new)
        painter.restore()

    def _paint_glide(self, painter: QPainter) -> None:
        start, end, radius, _done = self._glide
        k = ui_motion.ease_out_cubic(self._glide_tween.value)
        rect = QRectF(
            ui_motion.lerp(start.left(), end.left(), k), ui_motion.lerp(start.top(), end.top(), k),
            ui_motion.lerp(start.width(), end.width(), k), ui_motion.lerp(start.height(), end.height(), k),
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(SELECTION_FILL)
        painter.drawRoundedRect(rect, radius, radius)

    def _paint_ripple(self, painter: QPainter) -> None:
        center, radius, color = self._ripple
        t = self._ripple_tween.value
        k = ui_motion.ease_out_cubic(t)
        ring = QColor(color)
        ring.setAlphaF(0.6 * (1.0 - t))
        pen = QPen(ring)
        pen.setWidthF(2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        r = radius * (0.9 + 1.2 * k)
        painter.drawEllipse(center, r, r)

    def _paint_flash(self, painter: QPainter) -> None:
        rect, color, radius = self._flash
        t = self._flash_tween.value
        fill = QColor(color)
        fill.setAlphaF(0.45 * (1.0 - ui_motion.ease_in_cubic(t)))
        grow = 3.0 * ui_motion.ease_out_cubic(t)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(rect.adjusted(-grow, -grow, grow, grow), radius, radius)
