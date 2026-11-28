"""개인정보 가림: 쪽 캔버스. 상자 누르기·옮기기·크기·그리기·지우기를 신호로 낸다(캔버스는 기록을 고치지 않는다)."""
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from redaction.canvas import PageCanvas
from redaction.marks import Mark


def page_image():
    image = QImage(400, 300, QImage.Format_RGB32)
    image.fill(QColor(250, 250, 250))
    return image


def marks():
    return [Mark(1, 0, (0.1, 0.1, 0.3, 0.2), "PHONE", True, "010-2345-6789"),      # 화소 (40, 30)~(120, 60)
            Mark(2, 0, (0.5, 0.6, 0.7, 0.8), "NAME", False, "한솔")]               # 화소 (200, 180)~(280, 240)


class Seen:
    def __init__(self, canvas):
        self.toggled, self.moved, self.drawn, self.removed = [], [], [], []
        canvas.toggled.connect(self.toggled.append)
        canvas.moved.connect(lambda mark_id, rect: self.moved.append((mark_id, rect)))
        canvas.drawn.connect(self.drawn.append)
        canvas.removed.connect(self.removed.append)


@pytest.fixture
def canvas(qtbot):
    widget = PageCanvas()
    qtbot.addWidget(widget)
    widget.set_page(page_image(), marks())
    widget.set_zoom(1.0)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


def mouse(widget, kind, point, button=Qt.LeftButton, buttons=Qt.LeftButton):
    position = QPointF(*point)
    event = QMouseEvent(kind, position, widget.mapToGlobal(position), button, buttons, Qt.NoModifier)
    QApplication.sendEvent(widget, event)


def drag(widget, start, end):
    mouse(widget, QEvent.MouseButtonPress, start)
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    mouse(widget, QEvent.MouseMove, middle, Qt.NoButton)
    mouse(widget, QEvent.MouseMove, end, Qt.NoButton)
    mouse(widget, QEvent.MouseButtonRelease, end, Qt.LeftButton, Qt.NoButton)


def approx(rect):
    return pytest.approx(rect, abs=0.004)


def test_canvas_is_page_sized_at_zoom_one(canvas):
    assert (canvas.width(), canvas.height()) == (400, 300)


def test_click_emits_toggled_not_moved(canvas):
    seen = Seen(canvas)
    drag(canvas, (80, 45), (81, 46))                       # 4px 안의 떨림은 누르기다
    assert seen.toggled == [1] and seen.moved == []


def test_click_on_empty_page_emits_nothing(canvas):
    seen = Seen(canvas)
    drag(canvas, (350, 20), (350, 20))
    assert (seen.toggled, seen.moved, seen.drawn) == ([], [], [])


def test_drag_emits_moved_with_normalised_rect(canvas):
    seen = Seen(canvas)
    drag(canvas, (80, 45), (120, 75))                      # (+40, +30) 화소 = (+0.1, +0.1)
    assert seen.toggled == [] and len(seen.moved) == 1
    assert seen.moved[0][0] == 1 and seen.moved[0][1] == approx((0.2, 0.2, 0.4, 0.3))


def test_handle_drag_resizes(canvas):
    seen = Seen(canvas)
    canvas.select(1)
    drag(canvas, (120, 60), (160, 90))                     # 오른쪽 아래 손잡이
    assert seen.moved[0][0] == 1 and seen.moved[0][1] == approx((0.1, 0.1, 0.4, 0.3))


def test_drag_past_edge_is_clamped(canvas):               # Review Focus 5
    seen = Seen(canvas)
    drag(canvas, (80, 45), (-200, 45))
    rect = seen.moved[0][1]
    assert rect[0] == 0.0 and rect == approx((0.0, 0.1, 0.2, 0.2))      # 쪽 안에 머물고 크기는 그대로


def test_draw_mode_emits_drawn_and_ignores_tiny(canvas):
    seen = Seen(canvas)
    canvas.set_draw_mode(True)
    drag(canvas, (300, 30), (302, 31))
    assert seen.drawn == []
    drag(canvas, (360, 90), (300, 30))                     # 거꾸로 끌어도 바른 네모
    assert len(seen.drawn) == 1 and seen.drawn[0] == approx((0.75, 0.1, 0.9, 0.3))
    assert seen.toggled == [] and seen.moved == []


def test_draw_mode_still_toggles_existing_mark(canvas):
    seen = Seen(canvas)
    canvas.set_draw_mode(True)
    drag(canvas, (80, 45), (80, 45))
    assert seen.toggled == [1] and seen.drawn == []


def test_delete_key_emits_removed(canvas):
    seen = Seen(canvas)
    canvas.select(2)
    canvas.setFocus()
    QTest.keyClick(canvas, Qt.Key_Delete)
    assert seen.removed == [2]


def test_space_toggles_focused_mark(canvas):
    seen = Seen(canvas)
    canvas.setFocus()
    QTest.keyClick(canvas, Qt.Key_Tab)                     # 첫 상자
    QTest.keyClick(canvas, Qt.Key_Space)
    QTest.keyClick(canvas, Qt.Key_Tab)                     # 다음 상자
    QTest.keyClick(canvas, Qt.Key_Return)
    assert seen.toggled == [1, 2]
    assert "이름" in canvas.accessibleDescription() and "안 가림" in canvas.accessibleDescription()


def test_masked_mark_pixels_are_black(canvas):
    shown = marks()
    shown[0].masked = True
    canvas.set_page(page_image(), shown)
    color = canvas.grab().toImage().pixelColor(80, 45)
    assert (color.red(), color.green(), color.blue()) == (0, 0, 0)
    outside = canvas.grab().toImage().pixelColor(350, 20)
    assert outside.red() > 240


def test_zoom_keeps_mark_under_same_image_point(canvas):
    seen = Seen(canvas)
    canvas.set_zoom(2.0)
    assert (canvas.width(), canvas.height()) == (800, 600)
    drag(canvas, (160, 90), (160, 90))                     # 그림의 (80, 45)
    assert seen.toggled == [1]
    canvas.set_zoom(9.0)
    assert canvas.zoom() == 4.0                            # 0.25~4.0으로 자른다


def test_fit_width_sets_zoom(canvas):
    canvas.fit_width(200)
    assert canvas.zoom() == pytest.approx(0.5) and canvas.width() == 200


def test_select_emits_selection_and_none_clears(canvas):
    picked = []
    canvas.selection_changed.connect(picked.append)
    canvas.select(2)
    canvas.select(None)
    assert picked == [2, None]


def test_empty_canvas_does_not_crash(qtbot):
    widget = PageCanvas()
    qtbot.addWidget(widget)
    widget.set_page(None, [])
    widget.show()
    qtbot.waitExposed(widget)
    drag(widget, (10, 10), (50, 50))
    QTest.keyClick(widget, Qt.Key_Delete)
