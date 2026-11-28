"""쪽 그림과 가림 상자를 그리고 마우스·키보드 동작을 신호로 낸다.

캔버스는 상자 기록(MarkSet)을 고치지 않는다. 신호만 내고, 창이 기록을 고친 뒤 set_page로 다시 그리게 한다.
상자 자리는 쪽 기준 0~1 비율이고 캔버스 크기는 쪽 그림 × 배율이다(QScrollArea 안에 둔다).
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QScrollArea, QToolTip, QWidget

from redaction import pages
from redaction.detect import KIND_LABELS
from redaction.marks import MANUAL

SURE_COLOR = "#D92D20"        # 확실: 빨간 실선
MAYBE_COLOR = "#C2710C"       # 확인 필요: 주황 점선
HANDLE = 8                    # 손잡이 한 변(화소)
DRAG_START = 4                # 이보다 많이 움직여야 끌기다(그 안은 누르기)
ZOOM_RANGE = (0.1, 4.0)          # 아래 끝: 긴 변 4,096px 사진도 폭 맞춤이 창 폭에 들어온다
LABELS = {**KIND_LABELS, MANUAL: "직접 가림"}
# 손잡이: (가로 자리, 세로 자리). 0 = 왼쪽·위, 1 = 가운데, 2 = 오른쪽·아래
_HANDLES = [(0, 0), (1, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)]


def kind_label(mark) -> str:
    label = LABELS.get(mark.kind, mark.kind)
    return label if mark.sure else f"{label}(확인 필요)"


class PageCanvas(QWidget):
    toggled = Signal(int)                 # 상자를 누름(끌지 않음), 또는 Space·Enter
    moved = Signal(int, tuple)            # 옮기거나 크기를 바꾼 뒤의 자리(0~1)
    drawn = Signal(tuple)                 # 직접 그린 자리(0~1)
    removed = Signal(int)                 # Delete
    selection_changed = Signal(object)    # 고른 상자 id 또는 None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image = None
        self._pixmap = QPixmap()
        self._marks = []
        self._zoom = 1.0
        self._draw_mode = False
        self._selected = None
        self._press = None            # (눌린 자리, 종류, 상자 id, 손잡이, 처음 자리)
        self._live = None             # 끄는 동안의 자리(0~1)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("쪽 그림과 가림 상자")

    # ── 바깥에서 부르는 것 ──
    def set_page(self, image, marks) -> None:
        self._image = image if image is not None and not image.isNull() else None
        self._pixmap = QPixmap.fromImage(self._image) if self._image is not None else QPixmap()
        self._marks = list(marks)
        if self._selected is not None and all(mark.id != self._selected for mark in self._marks):
            self._selected = None
            self.selection_changed.emit(None)
        self._press = self._live = None
        self._resize()
        self._describe()
        self.update()

    def zoom(self) -> float:
        return self._zoom

    def set_zoom(self, factor: float) -> None:
        self._zoom = min(ZOOM_RANGE[1], max(ZOOM_RANGE[0], float(factor)))
        self._resize()
        self.update()

    def fit_width(self, width: int) -> None:
        if self._image is not None and width > 0:
            self.set_zoom(width / self._image.width())

    def set_draw_mode(self, on: bool) -> None:
        self._draw_mode = bool(on)
        self.setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)

    def select(self, mark_id) -> None:
        if mark_id is not None and all(mark.id != mark_id for mark in self._marks):
            mark_id = None
        if mark_id != self._selected:
            self._selected = mark_id
            self.selection_changed.emit(mark_id)
            self._describe()
            self.update()

    def selected(self):
        return self._selected

    def center_on(self, mark_id: int) -> None:
        mark = self._mark(mark_id)
        area = self.parent()
        while area is not None and not isinstance(area, QScrollArea):     # 캔버스 → 안쪽 → viewport → 스크롤 영역
            area = area.parent()
        if mark is not None and area is not None and area.widget() is not None:
            center = self.mapTo(area.widget(), self._to_widget(mark.rect).center().toPoint())   # 스크롤 내용의 좌표로
            area.ensureVisible(center.x(), center.y(), area.viewport().width() // 3, area.viewport().height() // 3)

    # ── 자리 계산 ──
    def _resize(self):
        if self._image is None:
            self.setFixedSize(1, 1)
        else:
            self.setFixedSize(max(1, round(self._image.width() * self._zoom)), max(1, round(self._image.height() * self._zoom)))

    def _mark(self, mark_id):
        return next((mark for mark in self._marks if mark.id == mark_id), None)

    def _to_widget(self, rect) -> QRectF:
        return QRectF(rect[0] * self.width(), rect[1] * self.height(),
                      (rect[2] - rect[0]) * self.width(), (rect[3] - rect[1]) * self.height())

    def _to_page(self, point) -> tuple:
        return point.x() / self.width(), point.y() / self.height()

    def _handle_rects(self, rect):
        area = self._to_widget(rect)
        xs = (area.left(), area.center().x(), area.right())
        ys = (area.top(), area.center().y(), area.bottom())
        return [(handle, QRectF(xs[handle[0]] - HANDLE / 2, ys[handle[1]] - HANDLE / 2, HANDLE, HANDLE)) for handle in _HANDLES]

    def _hit(self, point):
        """그 자리의 (상자, 손잡이). 고른 상자의 손잡이가 먼저, 다음은 위에 그려진(나중에 만든) 상자."""
        chosen = self._mark(self._selected)
        if chosen is not None:
            for handle, area in self._handle_rects(chosen.rect):
                if area.adjusted(-2, -2, 2, 2).contains(point):
                    return chosen, handle
        for mark in reversed(self._marks):
            if self._to_widget(mark.rect).contains(point):
                return mark, None
        return None, None

    @staticmethod
    def _moved_rect(rect, dx, dy):
        """크기를 지킨 채 쪽 안에서 옮긴다."""
        width, height = rect[2] - rect[0], rect[3] - rect[1]
        x0 = min(1.0 - width, max(0.0, rect[0] + dx))
        y0 = min(1.0 - height, max(0.0, rect[1] + dy))
        return x0, y0, x0 + width, y0 + height

    @staticmethod
    def _resized_rect(rect, handle, x, y):
        x0, y0, x1, y1 = rect
        x, y = min(1.0, max(0.0, x)), min(1.0, max(0.0, y))
        if handle[0] == 0:
            x0 = x
        elif handle[0] == 2:
            x1 = x
        if handle[1] == 0:
            y0 = y
        elif handle[1] == 2:
            y1 = y
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

    # ── 그리기 ──
    def paintEvent(self, _event):
        if self._image is None:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.SmoothPixmapTransform, self._zoom < 1.0)
            painter.drawPixmap(self.rect(), self._pixmap)
            # 내보낼 때와 같은 순서: 모자이크 → 검은 상자 → 아직 가리지 않은 테두리(검은 가림 위에 모자이크가 덮이지 않게)
            for mark in sorted(self._marks, key=lambda m: (not m.masked, m.style != "mosaic")):
                rect = self._live[1] if self._live is not None and self._live[0] == mark.id else mark.rect
                area = self._to_widget(rect)
                if mark.masked:
                    self._paint_masked(painter, mark, rect, area)
                else:
                    pen = QPen(QColor(SURE_COLOR if mark.sure else MAYBE_COLOR), 2, Qt.SolidLine if mark.sure else Qt.DashLine)
                    painter.setPen(pen)
                    painter.setBrush(Qt.NoBrush)
                    painter.drawRect(area)
                if mark.id == self._selected:
                    painter.setPen(QPen(QColor("#2563EB"), 1))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawRect(area.adjusted(-2, -2, 2, 2))
                    painter.setBrush(QColor("#FFFFFF"))
                    for _, handle in self._handle_rects(rect):
                        painter.drawRect(handle)
            if self._live is not None and self._live[0] is None:          # 그리는 중인 새 상자
                painter.setPen(QPen(QColor("#111111"), 1, Qt.DashLine))
                painter.setBrush(QColor(0, 0, 0, 90))
                painter.drawRect(self._to_widget(self._live[1]))
        finally:
            painter.end()

    def _paint_masked(self, painter, mark, rect, area):
        if mark.style == "mosaic":
            source = pages.pixel_rect(rect, self._image.width(), self._image.height())
            if source.width() > 0 and source.height() > 0:
                painter.drawImage(area, pages.mosaic(self._image, source))     # 내보낼 때와 같은 칸 크기
                return
        painter.fillRect(area, QColor(0, 0, 0))

    def _describe(self):
        mark = self._mark(self._selected)
        self.setAccessibleDescription("" if mark is None else f"{kind_label(mark)} 상자, {'가림' if mark.masked else '안 가림'}")

    # ── 마우스 ──
    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self._image is None:
            return
        self.setFocus()
        point = event.position()
        mark, handle = self._hit(point)
        if mark is not None:
            self._press = (point, "resize" if handle is not None else "move", mark.id, handle, mark.rect)
        elif self._draw_mode:
            self._press = (point, "draw", None, None, None)
        else:
            self._press = None
            self.select(None)

    def mouseMoveEvent(self, event):
        point = event.position()
        if self._press is None:
            self._hover(point, event.globalPosition().toPoint())
            return
        start, kind, mark_id, handle, rect = self._press
        if self._live is None and (point - start).manhattanLength() <= DRAG_START:
            return
        if kind == "move":
            self._live = (mark_id, self._moved_rect(rect, (point.x() - start.x()) / self.width(), (point.y() - start.y()) / self.height()))
        elif kind == "resize":
            self._live = (mark_id, self._resized_rect(rect, handle, *self._to_page(point)))
        else:
            x0, y0 = self._to_page(start)
            x1, y1 = self._to_page(point)
            self._live = (None, (min(1.0, max(0.0, min(x0, x1))), min(1.0, max(0.0, min(y0, y1))),
                                 min(1.0, max(0.0, max(x0, x1))), min(1.0, max(0.0, max(y0, y1)))))
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._press is None:
            return
        self.mouseMoveEvent(event)             # 놓은 자리까지 반영한다
        (_, kind, mark_id, _, _), live = self._press, self._live
        self._press = self._live = None
        self.update()
        if live is None:                       # 끌지 않았다: 누르기
            if mark_id is not None:
                self.select(mark_id)
                self.toggled.emit(mark_id)
            return
        rect = tuple(live[1])
        if kind == "draw":
            if (rect[2] - rect[0]) * self._image.width() >= DRAG_START and (rect[3] - rect[1]) * self._image.height() >= DRAG_START:
                self.drawn.emit(rect)
        else:
            self.select(mark_id)
            self.moved.emit(mark_id, rect)

    def _hover(self, point, global_point):
        mark, _ = self._hit(point)
        if mark is None:
            QToolTip.hideText()
        else:
            QToolTip.showText(global_point, kind_label(mark), self)

    # ── 키보드 ──
    def focusNextPrevChild(self, forward):
        """Tab으로 상자 사이를 옮긴다. 끝을 지나면 다음 위젯으로 넘어간다."""
        ids = [mark.id for mark in self._marks]
        if ids:
            at = ids.index(self._selected) if self._selected in ids else (-1 if forward else len(ids))
            at += 1 if forward else -1
            if 0 <= at < len(ids):
                self.select(ids[at])
                self.center_on(ids[at])
                return True
            self.select(None)
        return super().focusNextPrevChild(forward)

    def keyPressEvent(self, event):
        if self._selected is not None and event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.toggled.emit(self._selected)
        elif self._selected is not None and event.key() == Qt.Key_Delete:
            self.removed.emit(self._selected)
        else:
            super().keyPressEvent(event)
