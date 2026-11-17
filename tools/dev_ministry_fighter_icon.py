"""「정부대전 2026」 미니앱 아이콘(ministry_fighter/icon.png)을 대표 일러스트로 다시 만든다(개발 도구, EXE에 넣지 않음).

사용자 결정(2026-11-17): 아이콘은 기획예산처 대표 일러스트의 얼굴. 둥근 사각(48 기준 rx 12.5) 남색 그라데이션 바탕에
일러스트의 머리·어깨를 잘라 넣고 안쪽에 흰 테두리(불투명도 0.22)를 두른 256px PNG다. 미니앱 아이콘 규칙(SVG 선
그림)의 예외다. 일러스트를 다시 그리면 이 도구로 아이콘도 다시 만든다.

    D:\\04_Project\\GC\\MyDesktopCalendar\\.venv\\Scripts\\python.exe tools\\dev_ministry_fighter_icon.py
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "ministry_fighter" / "data" / "2026" / "art" / "budget.png"
OUT = ROOT / "ministry_fighter" / "icon.png"
SIZE = 256
TOP, BOTTOM = "#4C6EF5", "#2B2F77"          # 바탕 그라데이션(왼쪽 위 → 오른쪽 아래)
HEAD_SHARE = 0.42                          # 자르는 정사각형 한 변 = 일러스트(불투명 부분) 높이 × 이 값
HEADROOM = 0.06                            # 머리 위 여백(변의 몫)
SOLID = 40                                 # 이보다 불투명하면 그림이 있는 칸


def crop_box(art) -> tuple:
    """(왼쪽, 위, 변): 정사각형 가운데는 머리 띠(위 끝부터 변의 절반) 불투명 칸의 가로 무게 중심."""
    rows = [y for y in range(art.height()) if any(art.pixelColor(x, y).alpha() > SOLID for x in range(0, art.width(), 2))]
    first, last = rows[0], rows[-1]
    side = round((last - first) * HEAD_SHARE)
    xs = [x for y in range(first, first + side // 2) for x in range(0, art.width(), 2)
          if art.pixelColor(x, y).alpha() > SOLID]
    middle = sum(xs) / len(xs)
    return middle - side / 2, first - side * HEADROOM, side


def build(art_path: Path = ART, out: Path = OUT) -> Path:
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen

    art = QImage(str(art_path))
    left, top, side = crop_box(art)
    k = SIZE / 48
    icon = QImage(SIZE, SIZE, QImage.Format_ARGB32_Premultiplied)
    icon.fill(Qt.transparent)
    painter = QPainter(icon)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, SIZE, SIZE), 12.5 * k, 12.5 * k)
    gradient = QLinearGradient(QPointF(10 * k, 2 * k), QPointF(38 * k, 46 * k))
    gradient.setColorAt(0, QColor(TOP))
    gradient.setColorAt(1, QColor(BOTTOM))
    painter.fillPath(shape, QBrush(gradient))
    painter.setClipPath(shape)
    painter.drawImage(QRectF(0, 0, SIZE, SIZE), art, QRectF(left, top, side, side))
    painter.setClipping(False)
    pen = QPen(QColor(255, 255, 255, round(255 * 0.22)))
    pen.setWidthF(k)
    painter.setPen(pen)
    painter.drawRoundedRect(QRectF(0.5 * k, 0.5 * k, SIZE - k, SIZE - k), 12 * k, 12 * k)
    painter.end()
    if not icon.save(str(out)):
        raise OSError(f"아이콘을 쓰지 못했습니다: {out}")
    return out


def main() -> int:
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication(sys.argv[:1])
    print(build())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
