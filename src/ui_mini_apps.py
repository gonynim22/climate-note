"""개발자 제공 미니앱의 실행 주머니(A안 앱 런처). 사용자 데이터나 DB에 접근하지 않는다."""
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel, QLayout, QScrollArea, QStyle,
    QStyleOptionToolButton, QStylePainter, QToolButton, QVBoxLayout, QWidget,
)

from app_paths import resource_root
from fluent_icons import fluent_icon

TILE_WIDTH, TILE_HEIGHT = 104, 100
POCKET_WIDTH, POCKET_HEIGHT = 252, 280
SHADOW_MARGIN = 24
TILE_SLOTS = 4
MAX_VISIBLE_ROWS = 4          # 타일 일곱·여덟 개까지 스크롤 없이 보인다(2026-11-28 개인정보 가림 추가)
CLOSED_NOTICE_MS = 3000        # 닫힌 시간에 타일을 누르면 뜨는 안내 말풍선이 머무는 시간(밀리초)


@dataclass(frozen=True)
class MiniAppSpec:
    """걷어낼 수 있는 선택형 미니앱 정보. 창은 show_near·hide_owned_popups·cancel_work·
    fit_to_screen·shutdown을 제공한다 (optional_mini_apps.py 참고). 저장하는 앱의 창은 discard()도 둔다:
    데이터 초기화가 성공하면 저장하지 않고 폐기한다(없으면 shutdown). clear_data는 그 뒤 앱 자기 데이터를
    지운다(그 실행에서 창을 연 적이 없어도 부른다. 실패는 앱이 기록하고 초기화를 실패로 보이지 않는다).
    reset_note는 초기화 확인 문구에 '… 기록도 함께 지워집니다'로 넣을 이름이다.
    closed_notice는 지금 열 수 없으면 안내 글(여러 줄 가능)을, 열 수 있으면 None을 돌려준다(정부대전 근무시간 잠금).
    닫힌 시간이면 주머니가 아이콘을 회색으로 그리고 누를 때 안내만 띄우며, 메인 창도 창을 만들지 않는다."""
    app_id: str
    title: str
    accessible_name: str
    description: str
    icon_path: Path
    create_window: Callable
    clear_data: Callable | None = None
    reset_note: str = ""
    closed_notice: Callable[[], str | None] | None = None


def grayscale_icon(path: Path) -> QIcon:
    """닫힌 시간의 타일 아이콘: 밝기만 남기고 투명도는 그대로 둔다(SVG·PNG 모두 256px로 그려서)."""
    source = QIcon(str(path)).pixmap(QSize(256, 256)).toImage().convertToFormat(QImage.Format_ARGB32)
    gray = source.convertToFormat(QImage.Format_Grayscale8).convertToFormat(QImage.Format_ARGB32)
    painter = QPainter(gray)
    try:
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)   # 원래 그림의 투명도를 씌운다
        painter.drawImage(0, 0, source)
    finally:
        painter.end()
    return QIcon(QPixmap.fromImage(gray))


def pocket_body_height(app_count: int) -> int:
    """머리 48 + 위 6 + 줄×100 + 사이×10 + 아래 14 + 테두리 2. 2줄 280, 3줄 390, 4줄 500."""
    rows = min(MAX_VISIBLE_ROWS, max(2, math.ceil(app_count / 2)))
    return 60 + 110 * rows


def mini_app_icon(name: str) -> QIcon:
    """번들 `resources/icons/mini_apps/<name>.svg`. 경로는 resource_root()만 기준으로 만든다."""
    return QIcon(str(resource_root() / "resources" / "icons" / "mini_apps" / f"{name}.svg"))


def pocket_position(anchor: QRect, size: QSize, available: QRect, *, shadow_margin: int = 0) -> QPoint:
    """버튼 오른쪽 우선, 공간 부족 시 왼쪽, 마지막으로 작업 영역에 보정."""
    gap = 12 if shadow_margin else 8
    x = anchor.right() + 1 + gap - shadow_margin
    if x + size.width() > available.right() + 1:
        x = anchor.left() - size.width() - gap + shadow_margin
    return QPoint(
        max(available.left(), min(x, available.right() + 1 - size.width())),
        max(available.top(), min(anchor.top() - shadow_margin, available.bottom() + 1 - size.height())),
    )


class MiniAppsButton(QToolButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("miniAppsButton")
        self.setText("미니앱")
        self.setAccessibleName("미니앱 주머니")
        self.setToolTip("미니앱 주머니 열기/닫기")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setIcon(mini_app_icon("launcher"))
        self.setIconSize(QSize(20, 20))
        self.setFixedSize(64, 48)
        self.setCheckable(True)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            "QToolButton{background:#FFFFFF;border:1px solid #D9E1EC;"
            "border-radius:10px;color:#253447;font-size:11px;font-weight:bold;}"
            "QToolButton:hover{background:#F5F8FC;}"
            "QToolButton:checked{background:#EAF2FE;border-color:#8DB4F0;color:#1D4ED8;}"
            "QToolButton:focus{border:2px solid #2563EB;}"
        )

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not event.isAutoRepeat():
                self.click()
            event.accept()
        else:
            super().keyPressEvent(event)


class MiniAppTile(QToolButton):
    """주머니 타일. 아이콘은 위쪽 고정, 이름은 그 바로 아래 위쪽 정렬로 그린다(디자인 점검 19번).

    Qt 기본 '아이콘 아래 글자'는 글자를 남은 높이 가운데에 두어 한 줄 이름만 아래로 내려간다.
    바탕·테두리(hover·focus·disabled)는 QSS 그대로 스타일이 그린다.
    """
    ICON_TOP = 8
    TEXT_GAP = 6

    def paintEvent(self, event):
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.text = ""
        option.icon = QIcon()
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.CC_ToolButton, option)
        size = self.iconSize()
        icon_rect = QRect((self.width() - size.width()) // 2, self.ICON_TOP, size.width(), size.height())
        self.icon().paint(painter, icon_rect, Qt.AlignCenter, QIcon.Normal if self.isEnabled() else QIcon.Disabled)
        painter.setPen(QColor("#253447" if self.isEnabled() else "#9AA6B5"))
        painter.setFont(self.font())
        text_rect = QRect(4, icon_rect.bottom() + 1 + self.TEXT_GAP, self.width() - 8, self.height())
        painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, self.text())

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not event.isAutoRepeat():
                self.click()
            event.accept()
        else:
            super().keyPressEvent(event)


class MiniAppsPocket(QWidget):
    dismissed = Signal(bool)
    unit_converter_requested = Signal()
    date_time_calculator_requested = Signal()
    money_notation_requested = Signal()
    document_converter_requested = Signal()
    optional_app_requested = Signal(str)
    shadow_margin = SHADOW_MARGIN

    def __init__(self, parent=None, optional_apps=()):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("miniAppsPocket")
        self.setAccessibleName("미니앱 주머니")
        self.setWindowOpacity(1.0)
        self.setAttribute(Qt.WA_TranslucentBackground)
        # 바깥의 원래 버튼 클릭이 재전달되어 곧바로 다시 열리는 것을 막는다.
        self.setAttribute(Qt.WA_NoMouseReplay)
        self._return_focus = False
        self.pending_cards = []
        self._app_count = 0
        self.optional_cards = {}
        self.resize(POCKET_WIDTH + 2 * SHADOW_MARGIN,
                    pocket_body_height(TILE_SLOTS + len(optional_apps)) + 2 * SHADOW_MARGIN)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN)
        self.card = QFrame(self)
        self.card.setObjectName("miniAppsCard")
        self.card.setStyleSheet(
            "QFrame#miniAppsCard{background:#FFFFFF;border:1px solid #D9E1EC;border-radius:16px;}"
        )
        outer.addWidget(self.card)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(24, 46, 76, 80))
        self.card.setGraphicsEffect(shadow)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header_widget = QFrame(self.card)
        header_widget.setObjectName("miniAppsHeader")
        header_widget.setFixedHeight(48)
        header_widget.setStyleSheet("QFrame#miniAppsHeader{background:transparent;border:0;}")
        header = QHBoxLayout(header_widget)
        header.setContentsMargins(18, 0, 10, 0)
        header.setSpacing(6)
        title = QLabel("미니앱", header_widget)
        title.setObjectName("miniAppsTitle")
        title.setStyleSheet("color:#172B4D;font-size:15px;font-weight:bold;")
        header.addWidget(title)
        self.count_label = QLabel(header_widget)
        self.count_label.setObjectName("miniAppsCount")
        self.count_label.setStyleSheet("color:#7A8699;font-size:11px;padding-top:3px;")
        header.addWidget(self.count_label)
        header.addStretch()
        self.close_button = QToolButton(header_widget)
        self.close_button.setText("×")
        self.close_button.setFixedSize(28, 28)
        self.close_button.setAccessibleName("미니앱 주머니 닫기")
        self.close_button.setToolTip("닫기 (Esc)")
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setStyleSheet(
            "QToolButton{background:transparent;border:0;border-radius:8px;color:#7A8699;font-size:19px;}"
            "QToolButton:hover,QToolButton:focus{background:#F1F4F8;color:#253447;}"
        )
        self.close_button.clicked.connect(self.dismiss)
        header.addWidget(self.close_button)
        layout.addWidget(header_widget)
        tiles = QWidget(self.card)
        tiles_layout = QVBoxLayout(tiles)
        # 오른쪽 8px 뒤의 6px은 앱이 5개 이상일 때의 스크롤바 자리다.
        # 높이 계산은 pocket_body_height()를 따른다(2줄 280, 3줄 390, 4줄 500).
        tiles_layout.setContentsMargins(16, 6, 8, 14)
        self.apps_scroll = QScrollArea(tiles)
        self.apps_scroll.setWidgetResizable(True)
        self.apps_scroll.setFrameShape(QFrame.NoFrame)
        self.apps_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.apps_scroll.setStyleSheet(
            "QScrollArea,QScrollArea > QWidget > QWidget{background:transparent;}"
            "QScrollBar:vertical{width:6px;background:transparent;}"
            "QScrollBar::handle:vertical{background:#CBD5E1;border-radius:3px;min-height:24px;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}"
        )
        content = QWidget()
        self.apps_grid = QGridLayout(content)
        self.apps_grid.setContentsMargins(0, 0, 0, 0)
        self.apps_grid.setHorizontalSpacing(12)
        self.apps_grid.setVerticalSpacing(10)
        self.apps_grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.apps_grid.setSizeConstraint(QLayout.SetMinAndMaxSize)
        self.apps_scroll.setWidget(content)
        tiles_layout.addWidget(self.apps_scroll)
        layout.addWidget(tiles, 1)
        self.converter_card = self.add_app(
            "단위 환산기", "unit_converter", "길이·무게·온도·환경 단위 환산",
            self.unit_converter_requested.emit, icon=mini_app_icon("unit_converter"),
        )
        self.converter_card.setObjectName("unitConverterCard")
        self.date_time_card = self.add_app(
            "날짜·시간\n계산기", "date_time", "날짜·근무일·시간 차이·시간 합산",
            self.date_time_calculator_requested.emit, icon=mini_app_icon("date_time"),
        )
        self.date_time_card.setObjectName("dateTimeCalculatorCard")
        self.date_time_card.setAccessibleName("날짜·시간 계산기 실행")
        self.money_card = self.add_app(
            "금액·숫자\n표기", "money_notation", "공문서 금액·억·만 읽기·금액 단위 환산",
            self.money_notation_requested.emit, icon=mini_app_icon("money_notation"),
        )
        self.money_card.setObjectName("moneyNotationCard")
        self.money_card.setAccessibleName("금액·숫자 표기 도우미 실행")
        self.document_card = self.add_app(
            "파일\n변환", "document_converter", "사진·PDF·한글·표와 글을 새 파일로 변환",
            self.document_converter_requested.emit, icon=mini_app_icon("document_converter"),
        )
        self.document_card.setObjectName("documentConverterCard")
        self.document_card.setAccessibleName("파일 변환 실행")
        for spec in optional_apps:
            card = self.add_app(
                spec.title, spec.app_id, spec.description,
                lambda checked=False, spec=spec: self._optional_clicked(spec),
                icon=QIcon(str(spec.icon_path)),
            )
            card.setObjectName(f"optionalMiniApp_{spec.app_id}")
            self.optional_cards[spec.app_id] = card
            self._show_open_state(spec, self._closed_text(spec))
        self._build_closed_notice()
        for index in range(self._app_count, TILE_SLOTS):
            card = self._make_tile("준비 중", mini_app_icon("upcoming"))
            card.setObjectName(f"upcomingMiniApp{index}")
            card.setAccessibleName("곧 출시 예정")
            card.setEnabled(False)
            card.setFocusPolicy(Qt.NoFocus)
            card.setCursor(Qt.ArrowCursor)
            self.apps_grid.addWidget(card, *divmod(index, 2))
            self.pending_cards.append(card)

    def _build_closed_notice(self):
        """닫힌 시간 안내 말풍선. 카드의 자식이다(새 최상위 창이 아니라 Win11 DWM 테두리가 붙지 않는다)."""
        self.closed_notice_label = QLabel(self.card)
        self.closed_notice_label.setObjectName("miniAppsClosedNotice")
        self.closed_notice_label.setAlignment(Qt.AlignCenter)
        self.closed_notice_label.setStyleSheet(
            "QLabel#miniAppsClosedNotice{background:#EAF2FE;border:1px solid #8DB4F0;border-radius:8px;"
            "color:#1D3A6E;font-size:12px;padding:6px 10px;}"
        )
        self.closed_notice_label.setAttribute(Qt.WA_TransparentForMouseEvents)   # 덮은 타일 누름을 가로채지 않는다
        self.closed_notice_label.hide()
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.setInterval(CLOSED_NOTICE_MS)
        self._notice_timer.timeout.connect(self.closed_notice_label.hide)

    @staticmethod
    def _closed_text(spec) -> str | None:
        return spec.closed_notice() if spec.closed_notice is not None else None

    def _show_open_state(self, spec, text: str | None) -> None:
        """열 수 있으면 원래 아이콘·이름·설명, 닫힌 시간이면 회색 아이콘과 안내를 이름·툴팁에."""
        tile = self.optional_cards[spec.app_id]
        if text is None:
            tile.setIcon(QIcon(str(spec.icon_path)))
            tile.setAccessibleName(spec.accessible_name)
            tile.setToolTip(spec.description)
        else:
            lines = text.splitlines()
            tile.setIcon(grayscale_icon(spec.icon_path))
            tile.setAccessibleName(f"{spec.accessible_name} ({lines[0]})")
            tile.setToolTip(" · ".join(lines))

    def _optional_clicked(self, spec) -> None:
        """누를 때 다시 묻는다(11:59에 연 주머니를 12:00에 누르는 경우)."""
        text = self._closed_text(spec)
        self._show_open_state(spec, text)
        if text is None:
            self.closed_notice_label.hide()
            self.optional_app_requested.emit(spec.app_id)
        else:
            self._show_closed_notice(self.optional_cards[spec.app_id], text)

    def _show_closed_notice(self, tile, text: str) -> None:
        """타일 바로 아래(카드 안에 자리가 없으면 바로 위)에 안내를 잠깐 띄운다."""
        label, inset = self.closed_notice_label, 8
        label.setText(text)
        label.adjustSize()
        label.resize(min(label.width(), self.card.width() - 2 * inset), label.height())
        origin = tile.mapTo(self.card, QPoint(0, 0))
        x = max(inset, min(origin.x() + (tile.width() - label.width()) // 2, self.card.width() - inset - label.width()))
        y = origin.y() + tile.height() + 4
        if y + label.height() > self.card.height() - inset:
            y = origin.y() - 4 - label.height()
        label.move(x, max(inset, y))
        label.raise_()
        label.show()
        self._notice_timer.start()

    def _make_tile(self, title, icon):
        card = MiniAppTile(self.apps_scroll.widget())
        card.setText(title)
        card.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        card.setIcon(icon)
        card.setIconSize(QSize(48, 48))
        card.setFixedSize(TILE_WIDTH, TILE_HEIGHT)
        card.setFocusPolicy(Qt.StrongFocus)
        card.setCursor(Qt.PointingHandCursor)
        card.setStyleSheet(
            "QToolButton{background:transparent;border:2px solid transparent;border-radius:12px;"
            "color:#253447;font-size:12px;padding:4px 2px 2px 2px;}"
            "QToolButton:hover{background:#F2F6FC;}"
            "QToolButton:pressed{background:#E7EEF9;}"
            "QToolButton:focus{border-color:#2563EB;}"
            "QToolButton:disabled{background:transparent;color:#9AA6B5;}"
        )
        return card

    def add_app(self, title, icon_name, description, callback, *, icon=None):
        """예정 자리를 순서대로 대체하고 이후 앱은 2열로 추가한다."""
        if self.pending_cards:
            pending = self.pending_cards.pop(0)
            self.apps_grid.removeWidget(pending)
            pending.hide()
            pending.deleteLater()
        card = self._make_tile(title, icon if icon is not None else fluent_icon(icon_name, "#46679C", 104))
        card.setAccessibleName(f"{title} 실행")
        card.setToolTip(description)
        card.clicked.connect(callback)
        row, column = divmod(self._app_count, 2)
        self._app_count += 1
        self.count_label.setText(f"{self._app_count}개")
        self.apps_grid.addWidget(card, row, column)
        card.show()
        return card

    def mousePressEvent(self, event):
        if not self.card.geometry().contains(event.position().toPoint()):
            self.dismiss()
            event.accept()
        else:
            self._notice_timer.stop()               # 카드 안 다른 곳을 누르면 닫힌 시간 안내를 거둔다
            self.closed_notice_label.hide()
            super().mousePressEvent(event)

    def dismiss(self):
        self._return_focus = True
        self.close()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.dismiss()
            event.accept()
        else:
            super().keyPressEvent(event)

    def hideEvent(self, event):
        self._notice_timer.stop()
        super().hideEvent(event)
        self.dismissed.emit(self._return_focus)
