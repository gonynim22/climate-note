"""동작을 한눈에 보는 모음 그림: 동작마다 한 줄, 장을 왼쪽부터 늘어놓고 이름을 붙인다."""
from PySide6.QtGui import QColor, QFont, QImage, QPainter

BACKDROP, GROUND, INK = "#eef8fd", "#d2c9bb", "#1a1c2c"
LABEL_W = 130


def contact_sheet(frames: dict, feet_y: int, zoom: int = 4) -> QImage:
    """frames: 동작 이름 → [raster.Frame, ...]. 장을 zoom배로 키워 줄마다 놓는다."""
    first = next(iter(frames.values()))[0].image
    cell_w, cell_h = first.width() * zoom, first.height() * zoom
    longest = max(len(items) for items in frames.values())
    image = QImage(LABEL_W + cell_w * longest, cell_h * len(frames), QImage.Format_RGB32)
    image.fill(QColor(BACKDROP))
    painter = QPainter(image)
    try:
        font = QFont("Malgun Gothic")
        font.setPixelSize(13)
        painter.setFont(font)
        for row, (name, items) in enumerate(frames.items()):
            top = row * cell_h
            painter.fillRect(0, top + feet_y * zoom, image.width(), cell_h - feet_y * zoom, QColor(GROUND))
            painter.fillRect(0, top + feet_y * zoom, image.width(), 1, QColor(INK))
            painter.setPen(QColor(INK))
            painter.drawText(8, top + 20, f"{name} ({len(items)})")
            for column, frame in enumerate(items):
                painter.drawImage(LABEL_W + column * cell_w, top,
                                  frame.image.scaled(cell_w, cell_h))      # 보간 없이 키운다(FastTransformation)
    finally:
        painter.end()
    return image
