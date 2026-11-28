"""개인정보 가림 전체 경로: 합성 문서를 화면처럼 그려 실제 엔진으로 읽고, 확실 단계의 네모가 개인정보 자리를 덮는지 본다.

틀마다 한 쪽씩 8쪽(맑은 고딕 15px). 64쪽 전체와 실제 문서 측정은 작업 기록(docs/work/2026-11-28-redaction-miniapp.md)에 있다.
"""
import numpy as np
import pytest
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QTransform

import redaction_corpus
from redaction import detect, pages, textmap

FONT_PIXELS = 15
PAGE_WIDTH = 1100


def render(doc):
    """문서를 그려 (그림, [(정답 네모 QRectF, 종류, 글)])을 돌려준다. 실험(eval_image.render)과 같은 배치다."""
    font = QFont("Malgun Gothic")
    font.setPixelSize(FONT_PIXELS)
    metrics = QFontMetricsF(font)
    line_height = round(FONT_PIXELS * 1.75)
    texts, truth, grids, y = [], [], [], 16.0

    def place(x, top, segments):
        baseline = top + metrics.ascent()
        for segment, label in segments:
            if label:
                truth.append((metrics.tightBoundingRect(segment).translated(x, baseline), label, segment))
            texts.append((x, baseline, segment))
            x += metrics.horizontalAdvance(segment)

    for kind, items in doc["blocks"]:
        if kind == "text":
            for line in items:
                place(20.0, y, line)
                y += line_height
        else:
            widths = [max(metrics.horizontalAdvance("".join(s for s, _ in row[c])) for row in items) + 2 * FONT_PIXELS
                      for c in range(len(items[0]))]
            row_height, rows = round(FONT_PIXELS * 2.1), []
            for row in items:
                x = 20.0
                for column, cell in enumerate(row):
                    place(x + FONT_PIXELS, y + (row_height - FONT_PIXELS * 1.3) / 2, cell)
                    x += widths[column]
                rows.append(y)
                y += row_height
            rows.append(y)
            grids.append((20.0, widths, rows))
            y += line_height // 2
    image = QImage(PAGE_WIDTH, int(y + 16), QImage.Format_RGB32)
    image.fill(Qt.white)
    painter = QPainter(image)
    painter.setFont(font)
    painter.setPen(QPen(QColor(150, 150, 150), 1))
    for left, widths, rows in grids:
        for row in rows:
            painter.drawLine(QPointF(left, row), QPointF(left + sum(widths), row))
        x = left
        for width in [0.0] + widths:
            x += width
            painter.drawLine(QPointF(x, rows[0]), QPointF(x, rows[-1]))
    painter.setPen(QColor(30, 30, 30))
    for x, baseline, segment in texts:
        painter.drawText(QPointF(x, baseline), segment)
    painter.end()
    return image, truth


def sure_rects(engine, model, image, skews=None):
    """제품 경로: 쪽 그림 → 글자 읽기 → 글자표 → 찾기 → 확실 단계의 네모(화소). skews에 엔진이 돌린 각도를 적는다."""
    width, height = image.width(), image.height()
    recognized = engine.recognize(pages.to_rgb(image))
    if skews is not None:
        skews.append(recognized.skew)
    page = textmap.assemble(recognized, (width, height))
    rects = []
    for span in detect.find_spans(page.text, model):
        if span.sure:
            rects += [QRectF(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height)
                      for x0, y0, x1, y1 in textmap.span_rects(page, span.start, span.end)]
    return rects


def covered(target, rects):
    """정답 네모가 가림 네모들에 덮인 몫(화소 격자)."""
    left, top = int(target.left()), int(target.top())
    grid = np.zeros((max(1, int(np.ceil(target.bottom())) - top), max(1, int(np.ceil(target.right())) - left)), bool)
    for rect in rects:
        part = rect.intersected(target)
        if not part.isEmpty():
            grid[int(part.top()) - top:int(np.ceil(part.bottom())) - top, int(part.left()) - left:int(np.ceil(part.right())) - left] = True
    return grid.mean()


@pytest.fixture(scope="module")
def engine():
    from screen_text.engine import OcrEngine
    return OcrEngine()


@pytest.fixture(scope="module")
def model():
    return detect.NameModel(detect.verify_models())


@pytest.fixture(scope="module")
def documents(qapp):
    return [render(doc) for doc in redaction_corpus.make()[:8]]      # 틀 여덟 가지를 한 쪽씩


def test_sure_tier_covers_rendered_documents(engine, model, documents):
    total = caught = false = 0
    for image, truth in documents:
        rects = sure_rects(engine, model, image)
        total += len(truth)
        caught += sum(covered(target, rects) >= 0.7 for target, _, _ in truth)
        for rect in rects:
            overlap = sum(rect.intersected(target).width() * rect.intersected(target).height() for target, _, _ in truth
                          if not rect.intersected(target).isEmpty())
            false += overlap / (rect.width() * rect.height()) < 0.3
    assert total >= 30
    assert caught / total >= 0.97 and false == 0


def test_skewed_scan_still_covers(engine, model, documents):
    """2도 기운 스캔본: 엔진이 세워 읽은 좌표를 원본 좌표로 되돌린 네모가 기운 그림 위의 개인정보를 덮는다."""
    total = caught = 0
    skews = []
    for image, truth in documents[:4]:
        turn = QTransform().rotate(-2.0)
        rotated = image.transformed(turn, Qt.SmoothTransformation)
        scan = QImage(rotated.size(), QImage.Format_RGB32)
        scan.fill(Qt.white)
        painter = QPainter(scan)
        painter.drawImage(0, 0, rotated)
        painter.end()
        mapping = QImage.trueMatrix(turn, image.width(), image.height())     # transformed()가 실제로 쓴 변환(자리 옮김 포함)
        rects = sure_rects(engine, model, scan, skews)
        for target, _, _ in truth:
            total += 1
            caught += covered(mapping.mapRect(target), rects) >= 0.7
    assert sum(abs(skew) > 0.5 for skew in skews) >= 3            # 엔진이 실제로 세워 읽었다(되돌림 경로를 지난다)
    assert total >= 15 and caught / total >= 0.90
