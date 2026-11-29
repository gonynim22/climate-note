# ui_dday_marks.py - D-Day 달력 표시 위젯(표시 전용)
"""달력 칸과 일정 목록 위에 D-Day를 보이는 작은 위젯들.

모두 보기 전용이다. DB를 읽거나 쓰지 않고, 편집은 D-Day 위젯에서만 한다.
색은 호출하는 쪽이 DDayMark.cover로 넘긴다(저장색 해석·공휴일 테마 반영 끝난 값).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget,
)

from dday_marks import DDayMark
from ui_dday import _dday_font

PAST_OPACITY = 0.55  # 지난 D-Day(D+N)는 위젯처럼 흐리게
PILL_GAP = 6         # 날짜 숫자와 알약 사이
ROW_HINT_TEXT = "D-Day 위젯에서 고칠 수 있어요."


def dday_ink(cover: str) -> str:
    """흰 바탕 위 D-Day 글자색: 커버색을 조금 어둡게."""
    return QColor(cover).darker(130).name()


def _rgba(color: str, alpha: int) -> str:
    rgb = QColor(color)
    return f"rgba({rgb.red()},{rgb.green()},{rgb.blue()},{alpha})"


def set_past_dim(widget: QWidget, past: bool) -> None:
    """지난 D-Day면 불투명도 0.55, 아니면 효과를 뗀다."""
    if past:
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(PAST_OPACITY)
        widget.setGraphicsEffect(effect)
    else:
        widget.setGraphicsEffect(None)


class DDayPill(QLabel):
    """커버색 바탕에 흰 굵은 글자로 남은 날(D-11 / D-Day / D+3)을 보이는 알약."""

    # 크기별 (높이, 글자 px, 좌우 여백)
    SIZES = {"large": (18, 12, 7), "medium": (15, 10, 5), "row": (20, 13, 9)}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ddayPill")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAlignment(Qt.AlignCenter)
        self.setTextFormat(Qt.PlainText)
        self.hide()

    def set_mark(self, mark: DDayMark, scale: str) -> None:
        height, font_px, pad = self.SIZES[scale]
        self.setFont(_dday_font(font_px, QFont.Weight.ExtraBold))
        self.setText(mark.label)
        self.setStyleSheet(
            f"#ddayPill{{background:{mark.cover};color:#FFFFFF;"
            f"border-radius:{height // 2}px;padding:0px;}}"
        )
        self.setFixedSize(self.fontMetrics().horizontalAdvance(mark.label) + 2 * pad, height)
        set_past_dim(self, mark.past)


class DDayNameChip(QLabel):
    """흰 바탕·커버색 테두리의 D-Day 이름 칩. mark가 None이면 흐린 넘침 칩(+N D-Day)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ddayNameChip")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setTextFormat(Qt.PlainText)  # 이름의 <…>를 서식으로 해석하지 않는다
        # 말줄임된 문자열이 열 최소 폭에 반영되면 좁은 요일이 회복되지 않는다(일정 칩과 같은 이유).
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self._full_text = ""

    def set_text_mark(self, text: str, mark: DDayMark | None, height: int,
                      font_px: int, border_px: int) -> None:
        self._full_text = text
        self.setFixedHeight(height)
        if mark is None:
            font = self.font()
            font.setPixelSize(font_px)
            font.setBold(True)
            self.setFont(font)
            self.setStyleSheet(
                "#ddayNameChip{background:rgba(0,0,0,16);color:#757575;"
                "border-radius:4px;padding-left:4px;}"
            )
            set_past_dim(self, False)
        else:
            self.setFont(_dday_font(font_px, QFont.Weight.DemiBold))
            self.setStyleSheet(
                f"#ddayNameChip{{background:#FFFFFF;color:{dday_ink(mark.cover)};"
                f"border:{border_px}px solid {mark.cover};border-radius:4px;padding-left:3px;}}"
            )
            set_past_dim(self, mark.past)
        self.setToolTip(text)
        self._elide()

    def _elide(self) -> None:
        avail = max(10, self.width() - 10)
        self.setText(self.fontMetrics().elidedText(self._full_text, Qt.ElideRight, avail))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class DDayMiniPill(QLabel):
    """기본 크기 칸 아래 줄('+N' 옆)의 작은 D-값 알약(2026-11-29 A안, 접힌 모서리를 대신함).

    앞으로: 커버색 바탕·흰 글자. 지남: 커버색 14% 바탕·진한 커버색 80% 글자
    (불투명도 효과 대신 색으로 흐린다). 오늘 칸의 D-Day: 흰 바탕·오늘 색 글자.
    """

    HEIGHT = 12
    FONT_PX = 9
    PAD = 4
    PAST_TINT_ALPHA = 36   # 약 14%
    PAST_TEXT_ALPHA = 204  # 80%

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ddayMiniPill")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAlignment(Qt.AlignCenter)
        self.setTextFormat(Qt.PlainText)
        self.setFont(_dday_font(self.FONT_PX, QFont.Weight.ExtraBold))
        self._cover = None
        self.hide()

    @property
    def cover(self) -> str | None:
        return self._cover

    def set_mark(self, mark: DDayMark, today_color: str | None = None) -> None:
        """today_color: 이 칸이 오늘이면 오늘 칸 바탕색(글자색으로 쓴다), 아니면 None."""
        self._cover = mark.cover
        if today_color is not None:
            background, ink = "#FFFFFF", today_color
        elif mark.past:
            background = _rgba(mark.cover, self.PAST_TINT_ALPHA)
            ink = _rgba(dday_ink(mark.cover), self.PAST_TEXT_ALPHA)
        else:
            background, ink = mark.cover, "#FFFFFF"
        self.setText(mark.label)
        self.setStyleSheet(
            f"#ddayMiniPill{{background:{background};color:{ink};"
            f"border-radius:{self.HEIGHT // 2}px;padding:0px;}}"
        )
        self.setFixedSize(self.fontMetrics().horizontalAdvance(mark.label) + 2 * self.PAD, self.HEIGHT)


class _DDayRow(QFrame):
    """일정 목록 위 D-Day 한 줄: 흰 바탕·커버색 테두리, 왼쪽 이름·오른쪽 알약. 보기 전용."""

    def __init__(self, mark: DDayMark, parent=None):
        super().__init__(parent)
        self.setObjectName("ddayRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            f"#ddayRow{{background:#FFFFFF;border:2px solid {mark.cover};border-radius:8px;}}"
        )
        self.setToolTip(ROW_HINT_TEXT)  # 안쪽 라벨은 툴팁이 없어 이 줄의 툴팁이 보인다
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 8, 5)
        layout.setSpacing(8)
        name = QLabel(mark.name, self)
        name.setTextFormat(Qt.PlainText)
        name.setFont(_dday_font(14, QFont.Weight.DemiBold))
        name.setStyleSheet(f"color:{dday_ink(mark.cover)};background:transparent;border:none;")
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # 긴 이름이 패널 폭을 늘리지 않게
        layout.addWidget(name, 1)
        pill = DDayPill(self)
        pill.set_mark(mark, "row")
        pill.show()
        layout.addWidget(pill, 0, Qt.AlignVCenter)


class DDayRowsBox(QWidget):
    """고른 날의 D-Day 줄 묶음. 일정 목록(QListWidget) 바깥에 있어 개수·편집·우클릭에 끼지 않는다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ddayRowsBox")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 2, 0, 4)
        self._layout.setSpacing(4)
        self._rows: list[QWidget] = []
        self._divider = QFrame(self)
        self._divider.setFixedHeight(1)
        self._divider.setStyleSheet("background:#E8EBF0;border:none;")
        self._layout.addSpacing(2)
        self._layout.addWidget(self._divider)
        self.hide()

    def rows(self) -> list:
        return list(self._rows)

    def set_marks(self, marks: list) -> None:
        for row in self._rows:
            self._layout.removeWidget(row)
            row.hide()
            row.deleteLater()
        self._rows = []
        for index, mark in enumerate(marks):
            row = _DDayRow(mark, self)
            self._layout.insertWidget(index, row)
            self._rows.append(row)
        self.setVisible(bool(marks))
