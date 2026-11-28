"""개인정보 가림: 글자 구간 → 쪽 그림의 네모. 기운 스캔본은 엔진이 세운 좌표를 원본 좌표로 되돌린다."""
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QTransform

from redaction import textmap
from screen_text.deskew import straighten
from screen_text.layout import RecognizedBoxes


def box(x, y, w, h, text):
    return SimpleNamespace(x=x, y=y, w=w, h=h, text=text)


def test_recognized_boxes_default_is_unrotated():
    boxes = RecognizedBoxes()
    assert boxes.skew == 0.0 and boxes.turned is None
    assert boxes.to_source(12, 34) == (12.0, 34.0)


def test_to_source_inverts_straighten():
    image = np.full((300, 400, 3), 255, np.uint8)
    image[50:56, 320:326] = 0                                   # 원본의 검은 점
    straight = straighten(image, 2.0)
    ys, xs = np.nonzero(straight[:, :, 0] < 128)
    boxes = RecognizedBoxes(turned=(2.0, 400, 300, straight.shape[1], straight.shape[0], 1.0, 0, 0))
    x, y = boxes.to_source(xs.mean(), ys.mean())
    assert (x, y) == pytest.approx((322.5, 52.5), abs=1.0)
    assert boxes.skew == 2.0


def test_to_source_undoes_scale_and_trim():
    # 엔진이 0.5배로 줄여 세웠고(세운 캔버스 204×156) 왼쪽 3·위 2 화소를 잘라 낸 경우: 세운 그림 가운데 → 원본 가운데
    boxes = RecognizedBoxes(turned=(2.0, 200, 150, 204, 156, 0.5, 3, 2))
    assert boxes.to_source((204 - 1) / 2 / 0.5 + 3, (156 - 1) / 2 / 0.5 + 2) == pytest.approx(((200 - 1) / 2 / 0.5 + 3, (150 - 1) / 2 / 0.5 + 2))


def test_assemble_groups_lines_and_weights_characters():
    page = textmap.assemble(RecognizedBoxes([box(10, 10, 100, 20, "성명 김민준"), box(10, 50, 60, 20, "010-1")]), (200, 100))
    assert page.text == "성명 김민준\n010-1\n"
    (rect,) = textmap.span_rects(page, 3, 6, side=0.0)
    # "김민준": 폭 가중치 한글 1.0·공백 0.3 → x (10 + 100×2.3/5.3)/200 … 110/200, 위아래로 높이의 10%씩
    assert rect == pytest.approx((0.267, 0.08, 0.55, 0.32), abs=0.005)


def test_boxes_on_one_line_are_joined_with_two_spaces():
    page = textmap.assemble(RecognizedBoxes([box(120, 12, 50, 20, "B"), box(10, 10, 50, 20, "A")]), (200, 100))
    assert page.text == "A  B\n"
    assert textmap.span_rects(page, 2, 3) == []                 # 상자 사이 공백은 어느 상자도 아니다


def test_span_over_two_boxes_gives_two_rects():
    page = textmap.assemble(RecognizedBoxes([box(10, 10, 40, 20, "가나"), box(100, 10, 40, 20, "다라")]), (200, 100))
    rects = textmap.span_rects(page, 1, 5, pad=0.0, side=0.0)             # "나  다"
    assert rects == pytest.approx([(0.15, 0.1, 0.25, 0.3), (0.5, 0.1, 0.6, 0.3)])


def test_span_rects_are_clamped_to_page():
    page = textmap.assemble(RecognizedBoxes([box(0, 0, 200, 20, "가나다라")]), (200, 100))
    (rect,) = textmap.span_rects(page, 0, 4, pad=0.5, side=0.0)
    assert rect == pytest.approx((0.0, 0.0, 1.0, 0.3))


def test_span_rects_unrotates_skewed_page():
    straight_w, straight_h = straighten(np.zeros((300, 400, 3), np.uint8), 2.0).shape[1::-1]
    turned = (2.0, 400, 300, straight_w, straight_h, 1.0, 0, 0)
    middle = box((straight_w - 40) // 2, (straight_h - 20) // 2, 40, 20, "가나")
    corner = box(20, 20, 40, 20, "다라")
    recognized = RecognizedBoxes([corner, middle], turned=turned)
    page = textmap.assemble(recognized, (400, 300))
    corner_rect, middle_rect = textmap.span_rects(page, 0, 2, pad=0.0, side=0.0) + textmap.span_rects(page, 3, 5, pad=0.0, side=0.0)
    # 가운데 상자는 원본 가운데로 돌아온다(기운 네모를 감싸므로 조금 넓다)
    assert ((middle_rect[0] + middle_rect[2]) / 2, (middle_rect[1] + middle_rect[3]) / 2) == pytest.approx((0.5, 0.5), abs=0.01)
    assert (middle_rect[2] - middle_rect[0]) * 400 == pytest.approx(40 + 20 * 0.035, abs=1.5)
    # 구석 상자는 엔진의 역변환이 가리키는 자리를 감싼다
    corners = [recognized.to_source(x, y) for x, y in ((20, 20), (60, 20), (60, 40), (20, 40))]
    expected = (min(p[0] for p in corners) / 400, min(p[1] for p in corners) / 300,
                max(p[0] for p in corners) / 400, max(p[1] for p in corners) / 300)
    assert corner_rect == pytest.approx(expected, abs=1e-6)
    assert abs(corner_rect[0] - 20 / 400) > 0.005 or abs(corner_rect[1] - 20 / 300) > 0.005   # 되돌림이 실제로 자리를 옮겼다


def test_find_all_ignores_spaces():
    page = textmap.assemble(RecognizedBoxes([box(0, 0, 300, 20, "김 민 준 과장, 김민준 주무관")]), (300, 20))
    assert textmap.find_all(page, "김민준") == [(0, 5), (10, 13)]
    assert textmap.find_all(page, " 김 민준 ") == [(0, 5), (10, 13)]
    assert textmap.find_all(page, "  ") == []


def test_page_text_round_trips_through_dict():
    page = textmap.assemble(RecognizedBoxes([box(10, 10, 100, 20, "성명 김민준")]), (200, 100))
    again = textmap.PageText.from_dict(page.to_dict())
    assert again == page and textmap.span_rects(again, 3, 6) == textmap.span_rects(page, 3, 6)


def test_span_rects_widen_sideways_by_half_a_line_height():
    """글자 자리는 폭 어림이라 한 글자쯤 어긋난다. 번호 끝자리가 상자 밖에 남지 않게 좌우로 줄 높이의 반만큼 넓힌다
    (2026-11-28 실제 화면: 044-201-1234의 끝 '4'가 보였다)."""
    page = textmap.assemble(RecognizedBoxes([box(10, 10, 100, 20, "성명 김민준")]), (200, 100))
    (rect,) = textmap.span_rects(page, 3, 6)
    assert rect == pytest.approx(((10 + 100 * 2.3 / 5.3 - 10) / 200, 0.08, (110 + 10) / 200, 0.32), abs=0.002)
    (edge,) = textmap.span_rects(page, 0, 2)
    assert edge[0] == 0.0                                         # 쪽 밖으로는 나가지 않는다


def test_engine_reports_skew_and_boxes_map_back_onto_text(qapp):
    from screen_text.engine import OcrEngine
    image = QImage(900, 420, QImage.Format_RGB888)
    image.fill(Qt.white)
    painter = QPainter(image)
    painter.setFont(QFont("Malgun Gothic", 14))
    painter.setPen(QColor(20, 20, 20))
    for row in range(8):
        painter.drawText(40, 50 + row * 44, f"{row + 1}. 민원 처리 결과를 다음과 같이 알려 드립니다 담당자 연락처 044-201-12{row}4")
    painter.end()
    turned = image.transformed(QTransform().rotate(-2.0), Qt.SmoothTransformation)     # 귀퉁이는 투명
    filled = QImage(turned.size(), QImage.Format_RGB888)
    filled.fill(Qt.white)
    painter = QPainter(filled)
    painter.drawImage(0, 0, turned)
    painter.end()
    width, height = filled.width(), filled.height()
    rgb = np.frombuffer(filled.constBits(), np.uint8).reshape(height, filled.bytesPerLine())[:, :width * 3].reshape(height, width, 3).copy()
    recognized = OcrEngine().recognize(rgb)
    assert abs(recognized.skew) > 0.5 and len(recognized) >= 8
    page = textmap.assemble(recognized, (width, height))
    dark = rgb[:, :, 0] < 128

    def ink(rect, shift=0):
        x0, y0, x1, y1 = rect
        return dark[int(y0 * height) + shift:int(np.ceil(y1 * height)) + shift, int(x0 * width):int(np.ceil(x1 * width))].mean()

    # 상자마다 끝의 세 글자 자리(짧은 구간): 되돌린 자리에는 획이 있고, 반 줄(22px) 아래는 줄 사이라 거의 비어야 한다.
    # 되돌림 부호가 틀리면 쪽 끝에서 한 줄 가까이(900×sin 2° ≈ 31px) 어긋나 이 시험이 실패한다.
    good = total = 0
    for index in range(len(page.quads)):
        ends = [i for i, where in enumerate(page.where) if where is not None and where[0] == index][-3:]
        (rect,) = textmap.span_rects(page, ends[0], ends[-1] + 1, pad=0.0, side=0.0)
        total += 1
        good += ink(rect) > 0.08 and ink(rect) > 2.5 * ink(rect, 22)
    assert total >= 8 and good / total >= 0.9
