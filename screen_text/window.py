"""화면 글자 따기 도구 창. 결과·미리보기는 실행 중 메모리 전용이다.

계약은 docs/SCREEN_TEXT.md를 따른다. 인식 엔진(numpy·onnxruntime)은 처음
인식할 때 작업 스레드에서 불러오고, 사용자가 창을 닫으면 내린다.
"""
import logging
import threading
import time

from PySide6.QtCore import QEvent, QMimeData, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QGraphicsDropShadowEffect, QHBoxLayout,
    QLabel, QPlainTextEdit, QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)

from app_paths import resource_root
from screen_text.capture import ScreenCapture, grab_screens
from screen_text.guide import UsageGuide
from screen_text.layout import Cell, Table, TextLine, build_blocks, has_table, plain_with_spans, rows_of, to_html, to_tsv
from ui_mini_app_frame import MiniAppTitleBar

_logger = logging.getLogger("app_error")
CONTENT_WIDTH, CONTENT_HEIGHT, SHADOW_MARGIN = 460, 560, 24
CAPTURE_DELAY_MS = 200
PREVIEW_HEIGHT = 90
UNSURE_BACKGROUND = QColor("#FFE58A")
INTRO_TEXT = "복사할 수 없는 이미지나 스캔 문서의 글자를 읽습니다.\n[영역 고르기]를 누른 뒤 화면에서 끌어서 고르세요."
OFFLINE_TEXT = "인터넷 없이 이 PC에서만 처리합니다. 결과는 저장하지 않습니다."
FIRST_LOAD_TEXT = "처음 한 번은 모델을 불러오느라 조금 더 걸립니다."
TIPS_TEXT = "· 필요한 영역만 고르면 더 빠르고 정확합니다\n· 노란 칸은 인식이 불확실한 곳이니 꼭 확인하세요"
MESSAGES = {
    "blocked": "보안 프로그램이 화면 캡처를 막아 글자를 딸 수 없습니다.",
    "empty": "고른 영역에서 글자를 찾지 못했습니다.",
    "model": "인식 모델을 확인하지 못했습니다.",
    "failed": "글자를 읽지 못했습니다. 다시 시도해 주세요.",
    "limit": "한 번에 읽기에는 영역이 너무 크거나 가늘고 깁니다. 영역을 나누어 다시 골라 주세요.",
    "enhance": "향상된 읽기를 하지 못했습니다. 처음 결과를 그대로 둡니다.",
}
# 향상된 읽기: 넓게 고른 작은 글씨(engine.recognize의 can_enhance)의 결과 위에 띄우는 창 안 팝업
ENHANCE_TITLE = "글자가 작아 틀린 곳이 있을 수 있습니다."
ENHANCE_BODY = "향상된 읽기를 시도할까요? 몇 초 더 걸립니다."
ENHANCE_POPUP_WIDTH = 340
# 팝업이 뜬 직후 이만큼은 팝업의 입력을 받지 않는다. '읽는 중'의 [취소]와 [향상된 읽기 시도]가 같은 자리라, 취소를 두 번 누르거나
# 읽기가 끝나는 순간 누른 클릭이 시도로 넘어간다
ENHANCE_GRACE_MS = 400
SWAP_TO_FIRST, SWAP_TO_ENHANCED = "처음 결과로", "향상된 결과로"
STYLE = """
    QWidget { color:#253447; }
    QWidget#screenTextSurface { background:#FDFDFB; border-radius:16px; }
    QLabel#screenTextTitle { color:#172B4D; font-size:15px; font-weight:bold; }
    QLabel[muted="true"] { color:#677180; font-size:11px; }
    QLabel#screenTextMessage, QLabel#screenTextResultMessage { background:#FFF4E5; color:#8A4B08; border-radius:8px; padding:8px 10px; }
    QLabel#screenTextPreview { background:#F5F7FA; border:1px solid #E1E6ED; border-radius:6px; }
    QLabel#screenTextStatus { background:#FFE58A; color:#5C4200; border-radius:10px; padding:2px 10px; font-size:11px; }
    QLabel#screenTextStatus[done="true"] { background:#EAF2FE; color:#1D4ED8; }
    QPushButton { background:#FFFFFF; border:1px solid #CDD5E0; border-radius:6px; padding:6px 12px; font-size:13px; }
    QPushButton:hover { background:#EDF3FB; border-color:#91AACA; }
    QPushButton:focus { border:1px solid #315C98; }
    QPushButton:disabled { color:#959CA6; background:#F3F4F6; }
    QPushButton[primary="true"] { background:#2563EB; border-color:#2563EB; color:#FFFFFF; font-weight:bold; }
    QPushButton[primary="true"]:disabled { background:#A9C1F2; border-color:#A9C1F2; }
    QPushButton[tab="true"] { background:transparent; border:0; color:#677180; padding:6px 14px; }
    QPushButton[tab="true"]:checked { background:#EAF2FE; color:#1D4ED8; font-weight:bold; }
    QPlainTextEdit, QTableWidget { border:1px solid #DCE1E8; border-radius:6px; font-size:13px; }
    QWidget#screenTextEnhanceScrim { background:rgba(253, 253, 251, 185); }
    QWidget#screenTextEnhancePopup { background:#FFFFFF; border:1px solid #CDD5E0; border-radius:12px; }
    QLabel#screenTextEnhanceTitle { color:#172B4D; font-size:14px; font-weight:bold; }
"""


class _Bridge(QObject):
    """작업 스레드 결과를 GUI 스레드로 넘긴다(스레드 간 신호는 큐로 전달된다)."""

    finished = Signal(int, object)
    failed = Signal(int, str)


def _default_engine():
    from screen_text.engine import OcrEngine
    return OcrEngine()


def _image_buffer(image):
    image = image.convertToFormat(QImage.Format_RGB888)
    return image.width(), image.height(), image.bytesPerLine(), bytes(image.constBits())


def _emit(signal, *args):
    """창이 이미 폐기된 뒤 작업 스레드가 끝나면 신호 대상이 없다. 결과를 버린다."""
    try:
        signal.emit(*args)
    except RuntimeError:
        _logger.debug("화면 글자 따기 창이 폐기된 뒤 결과를 버렸습니다")


def _set_property(widget, name, value):
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


class ScreenTextWindow(QWidget):
    def __init__(self, parent=None, engine_factory=_default_engine, grab=grab_screens):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("screenText")
        self.setWindowTitle("화면 글자 따기 · 기후노트")
        self.setAccessibleName("화면 글자 따기")
        self.setAttribute(Qt.WA_TranslucentBackground)
        font = QFont(self.font())
        font.setPixelSize(13)
        self.setFont(font)
        self.setStyleSheet(STYLE)
        self._engine_factory = engine_factory
        self._engine = None
        self._engine_lock = threading.Lock()
        self._read_lock = threading.Lock()   # 한 엔진의 recognize는 한 번에 하나만 돈다(_work)
        self._generation = 0
        self._cancel_event = None
        self._blocks = []
        self._result_preview = QPixmap()  # 현재 결과를 만든 영역 그림(다시 고르기를 취소하면 되돌린다)
        self._pending_preview = QPixmap()  # 읽는 중인 영역 그림
        self._pending_buffer = None  # 읽는 중인 영역의 화소(_image_buffer). 결과가 오면 아래로 옮기거나 버린다
        self._enhance_buffer = None  # 향상된 읽기를 권할 수 있는 결과의 화소. 팝업에 답하거나 창을 닫으면 버린다(메모리 전용)
        self._enhancing = False      # 향상된 읽기가 돌고 있다
        self._other_result = None    # 향상된 읽기가 성공한 뒤, 지금 보이지 않는 쪽 결과(_result_state). 고친 내용을 지닌다
        self._showing_enhanced = False
        self._table_rows = []
        self._text_spans = []  # (글자 탭에서 확인 필요 칸을 따라가는 QTextCursor, 칸 글자)
        self._text_unsure_left = 0
        self._had_unsure = False
        self._text_dirty = False
        self._filling = False
        self._model_broken = False
        self._tab = "text"
        self._placed = False
        self._drag_origin = None
        self._bridge = _Bridge(self)
        self._bridge.finished.connect(self._on_finished)
        self._bridge.failed.connect(self._on_failed)
        self._capture = ScreenCapture(self, grab=grab)
        self._capture.captured.connect(self._on_captured)
        self._capture.cancelled.connect(self._reappear)
        self._capture.blocked.connect(self._on_blocked)
        self._capture_timer = QTimer(self)
        self._capture_timer.setSingleShot(True)
        self._capture_timer.setInterval(CAPTURE_DELAY_MS)
        self._capture_timer.timeout.connect(self._begin_capture)
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.setInterval(1500)
        self._status_timer.timeout.connect(self._update_status)
        self._build()
        self._show_intro(None)
        self.fit_to_screen()

    # ── 화면 구성 ──
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN)
        self.surface = QWidget(self)
        self.surface.setObjectName("screenTextSurface")
        self.surface.setAttribute(Qt.WA_StyledBackground)
        outer.addWidget(self.surface)
        shadow = QGraphicsDropShadowEffect(self.surface)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(24, 46, 76, 80))
        self.surface.setGraphicsEffect(shadow)
        surface_layout = QVBoxLayout(self.surface)
        surface_layout.setContentsMargins(0, 0, 0, 0)
        surface_layout.setSpacing(0)
        # 미니앱 공용 어두운 제목줄. header는 끌기 처리에 쓰는 기존 이름이다.
        self.title_bar = MiniAppTitleBar("화면 글자 따기", resource_root() / "screen_text" / "icon.svg",
                                         self.close, self.surface)
        self.header = self.title_bar
        self.title_label = self.title_bar.title_label
        self.close_button = self.title_bar.close_button
        self.close_button.installEventFilter(self)
        self.title_bar.installEventFilter(self)
        surface_layout.addWidget(self.title_bar)
        content = QWidget(self.surface)
        surface_layout.addWidget(content, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 10, 18, 16)
        layout.setSpacing(10)

        self.stack = QStackedWidget(self.surface)
        layout.addWidget(self.stack, 1)

        self.intro_page = QWidget()
        intro = QVBoxLayout(self.intro_page)
        intro.setContentsMargins(0, 0, 0, 0)
        intro.setSpacing(12)
        guide = QLabel(INTRO_TEXT)
        guide.setWordWrap(True)
        intro.addWidget(guide)
        self.message_label = QLabel()
        self.message_label.setObjectName("screenTextMessage")
        self.message_label.setWordWrap(True)
        intro.addWidget(self.message_label)
        self.capture_button = QPushButton("영역 고르기")
        self.capture_button.setProperty("primary", True)
        self.capture_button.setFixedHeight(40)
        self.capture_button.clicked.connect(self.start_capture)
        intro.addWidget(self.capture_button)
        self.offline_label = QLabel(OFFLINE_TEXT)
        self.offline_label.setProperty("muted", True)
        self.offline_label.setWordWrap(True)
        intro.addWidget(self.offline_label)
        self.intro_guide = UsageGuide()
        intro.addWidget(self.intro_guide)
        self.tips_label = QLabel(TIPS_TEXT)
        self.tips_label.setProperty("muted", True)
        self.tips_label.setWordWrap(True)
        intro.addWidget(self.tips_label)
        intro.addStretch()
        self.stack.addWidget(self.intro_page)

        self.busy_page = QWidget()
        busy = QVBoxLayout(self.busy_page)
        busy.setContentsMargins(0, 0, 0, 0)
        busy.addStretch()
        reading = QLabel("읽는 중…")
        reading.setAlignment(Qt.AlignCenter)
        reading.setStyleSheet("font-size:15px; font-weight:bold;")
        busy.addWidget(reading)
        self.first_load_label = QLabel(FIRST_LOAD_TEXT)
        self.first_load_label.setProperty("muted", True)
        self.first_load_label.setAlignment(Qt.AlignCenter)
        busy.addWidget(self.first_load_label)
        self.cancel_button = QPushButton("취소")
        self.cancel_button.clicked.connect(self.cancel_work)
        busy.addWidget(self.cancel_button, 0, Qt.AlignCenter)
        busy.addStretch()
        self.stack.addWidget(self.busy_page)

        self.result_page = QWidget()
        result = QVBoxLayout(self.result_page)
        result.setContentsMargins(0, 0, 0, 0)
        result.setSpacing(8)
        self.result_message_label = QLabel()  # 이전 결과가 있을 때 다시 고르기가 막히거나 비거나 실패한 안내
        self.result_message_label.setObjectName("screenTextResultMessage")
        self.result_message_label.setWordWrap(True)
        self.result_message_label.hide()
        result.addWidget(self.result_message_label)
        self.preview = QLabel()
        self.preview.setObjectName("screenTextPreview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedHeight(PREVIEW_HEIGHT + 8)
        result.addWidget(self.preview)
        tabs = QHBoxLayout()
        self.text_tab = QPushButton("글자")
        self.table_tab = QPushButton("표 모양")
        group = QButtonGroup(self)
        for button, name in ((self.text_tab, "text"), (self.table_tab, "table")):
            button.setProperty("tab", True)
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, tab=name: self._set_tab(tab))
            group.addButton(button)
            tabs.addWidget(button)
        tabs.addStretch()
        self.status_label = QLabel()
        self.status_label.setObjectName("screenTextStatus")
        tabs.addWidget(self.status_label)
        result.addLayout(tabs)
        self.result_stack = QStackedWidget()
        self.text_edit = QPlainTextEdit()
        self.text_edit.textChanged.connect(self._on_text_changed)
        self.table = QTableWidget()
        self.table.horizontalHeader().setVisible(False)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._on_table_item_changed)
        self.result_stack.addWidget(self.text_edit)
        self.result_stack.addWidget(self.table)
        result.addWidget(self.result_stack, 1)
        actions = QHBoxLayout()
        self.copy_button = QPushButton("복사")
        self.copy_button.setProperty("primary", True)
        self.copy_button.clicked.connect(self.copy_result)
        self.again_button = QPushButton("다시 고르기")
        self.again_button.clicked.connect(self.start_capture)
        self.swap_button = QPushButton(SWAP_TO_FIRST)  # 향상된 읽기가 성공한 뒤에만 보인다. 처음 결과와 향상된 결과를 오간다
        self.swap_button.setAccessibleName("처음 결과와 향상된 결과 바꿔 보기")
        self.swap_button.clicked.connect(self._swap_result)
        self.swap_button.hide()
        actions.addWidget(self.copy_button)
        actions.addWidget(self.again_button)
        actions.addWidget(self.swap_button)
        actions.addStretch()
        self.help_button = QPushButton("사용법")
        self.help_button.setToolTip("사용 방법 보기")
        self.help_button.setAccessibleName("화면 글자 따기 사용법 보기")
        self.help_button.clicked.connect(self._show_guide)
        actions.addWidget(self.help_button)
        result.addLayout(actions)
        note = QLabel(OFFLINE_TEXT)
        note.setProperty("muted", True)
        result.addWidget(note)
        self.stack.addWidget(self.result_page)

        self.guide_page = QWidget()  # 결과 화면에서 [사용법]으로 여는 사용 방법. 결과는 건드리지 않는다
        guide_layout = QVBoxLayout(self.guide_page)
        guide_layout.setContentsMargins(0, 0, 0, 0)
        guide_layout.setSpacing(12)
        self.guide_title_label = QLabel("사용 방법")
        self.guide_title_label.setObjectName("screenTextTitle")
        guide_layout.addWidget(self.guide_title_label)
        self.help_guide = UsageGuide()
        guide_layout.addWidget(self.help_guide)
        self.guide_tips_label = QLabel(TIPS_TEXT)
        self.guide_tips_label.setProperty("muted", True)
        self.guide_tips_label.setWordWrap(True)
        guide_layout.addWidget(self.guide_tips_label)
        self.back_button = QPushButton("돌아가기")
        self.back_button.setProperty("primary", True)
        self.back_button.setFixedHeight(40)
        self.back_button.clicked.connect(self._close_guide)
        guide_layout.addWidget(self.back_button)
        guide_layout.addStretch()
        self.stack.addWidget(self.guide_page)

        # 향상된 읽기 팝업. 별도 창이 아니라 쪽 묶음 위에 얹는 자식이라 창과 함께 숨고 닫힌다. 쪽에 넣지 않아 결과 화면을 꺼도 살아 있다
        self.enhance_scrim = QWidget(self.stack)
        self.enhance_scrim.setObjectName("screenTextEnhanceScrim")
        self.enhance_scrim.setAttribute(Qt.WA_StyledBackground)
        scrim = QVBoxLayout(self.enhance_scrim)
        scrim.setContentsMargins(0, 0, 0, 0)
        self.enhance_popup = QWidget(self.enhance_scrim)
        self.enhance_popup.setObjectName("screenTextEnhancePopup")
        self.enhance_popup.setAttribute(Qt.WA_StyledBackground)
        self.enhance_popup.setFixedWidth(ENHANCE_POPUP_WIDTH)
        popup = QVBoxLayout(self.enhance_popup)
        popup.setContentsMargins(18, 16, 18, 16)
        popup.setSpacing(8)
        title = QLabel(ENHANCE_TITLE)
        title.setObjectName("screenTextEnhanceTitle")
        title.setWordWrap(True)
        popup.addWidget(title)
        body = QLabel(ENHANCE_BODY)
        body.setWordWrap(True)
        popup.addWidget(body)
        choices = QHBoxLayout()
        choices.setContentsMargins(0, 6, 0, 0)
        self.enhance_try_button = QPushButton("향상된 읽기 시도")
        self.enhance_try_button.setProperty("primary", True)
        self.enhance_try_button.clicked.connect(self._start_enhanced)
        self.enhance_skip_button = QPushButton("그대로 보기")
        self.enhance_skip_button.clicked.connect(self._skip_enhanced)
        choices.addStretch()
        choices.addWidget(self.enhance_try_button)
        choices.addWidget(self.enhance_skip_button)
        popup.addLayout(choices)
        scrim.addStretch()
        scrim.addWidget(self.enhance_popup, 0, Qt.AlignHCenter)
        scrim.addStretch()
        self.enhance_scrim.hide()
        self._popup_since = 0.0
        self.stack.installEventFilter(self)
        # 쪽이 바뀌면 새 쪽이 맨 위로 올라온다. 쪽을 바꾸는 곳마다 맞추는 약속에 기대지 않고 여기서 팝업을 맞춘다
        self.stack.currentChanged.connect(lambda _index: self._sync_enhance_popup())
        for button in self.findChildren(QPushButton):
            button.installEventFilter(self)

    # ── 수명 규약 (ui_main 공용 연결부가 호출) ──
    def show_near(self, anchor, available):
        if not self._placed:
            self.move(anchor.right() + 12, anchor.top())
            self._placed = True
        self.fit_to_screen(available)
        self._reappear()

    def hide_owned_popups(self, *, restore=False):
        """예약된 캡처와 화면 오버레이를 닫는다. 찍은 화면은 버린다.

        restore(화면 변경)이면 영역 고르기 때문에 숨겨 둔 창을 취소처럼 다시 보인다.
        숨김·잠금 경로는 이 뒤에 창을 숨기므로 restore를 쓰지 않는다.
        """
        interrupted = self._capture_timer.isActive() or self._capture.is_active()
        self._capture_timer.stop()
        self._capture.cancel(notify=False)
        if restore and interrupted and self.isEnabled():
            self.fit_to_screen()  # 바뀐 화면에 맞춘 뒤 보인다(옛 자리에 잠깐 뜨지 않게)
            self._reappear()

    def cancel_work(self):
        """진행 중인 인식을 취소한다. 늦게 도착한 결과는 실행 번호로 버린다."""
        busy = self.stack.currentWidget() is self.busy_page
        if self._cancel_event is not None:
            self._cancel_event.set()
        self._cancel_event = None
        self._generation += 1
        # 향상된 읽기를 취소하면(사용자·잠금·숨김) 그 결과의 화소는 두어, 결과 화면이 다시 보일 때 팝업으로 다시 묻는다
        self._enhancing = False
        self._pending_buffer = None
        self._restore_preview()
        if busy:
            if self._blocks:
                self._show_result()
            else:
                self._show_intro(None)

    def fit_to_screen(self, available=None):
        if available is None:
            screen = QApplication.screenAt(self.frameGeometry().center()) or self.screen() or QApplication.primaryScreen()
            if screen is None:
                return
            available = screen.availableGeometry()
        margin = min(SHADOW_MARGIN, max(0, (available.width() - CONTENT_WIDTH) // 2),
                     max(0, (available.height() - CONTENT_HEIGHT) // 2))
        self.layout().setContentsMargins(margin, margin, margin, margin)
        shadow = self.surface.graphicsEffect()
        shadow.setBlurRadius(max(0, margin - 4))
        shadow.setOffset(0, min(4, margin))
        shadow.setEnabled(margin > 0)
        self.resize(min(CONTENT_WIDTH + 2 * margin, available.width()),
                    min(CONTENT_HEIGHT + 2 * margin, available.height()))
        self.move(max(available.left(), min(self.x(), available.right() + 1 - self.width())),
                  max(available.top(), min(self.y(), available.bottom() + 1 - self.height())))

    def release_model(self):
        with self._engine_lock:
            self._engine = None

    def shutdown(self):
        self.hide_owned_popups()
        self._enhance_buffer = None
        self.cancel_work()
        self._drop_pair()
        self._blocks, self._table_rows, self._text_spans = [], [], []
        self._had_unsure = False
        self._result_preview = QPixmap()
        self._restore_preview()
        self.result_message_label.hide()
        self._filling = True
        self.text_edit.clear()
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self._filling = False
        self.release_model()
        self._show_intro(None)

    # ── 사용자 동작 ──
    def start_capture(self):
        if not self.isEnabled() or self.stack.currentWidget() is self.busy_page or self._enhance_pending():
            return   # 팝업에 답하기 전에는 뒤의 [다시 고르기]가 막혀 있다
        self.result_message_label.hide()  # 지난 시도의 안내는 새 시도와 함께 지운다
        self.hide()
        self._capture_timer.start()

    def _show_guide(self):
        """사용 방법 화면. 결과 글자·표·탭·상태는 그대로 두고 화면만 바꾼다."""
        self.stack.setCurrentWidget(self.guide_page)
        self.back_button.setFocus(Qt.OtherFocusReason)

    def _close_guide(self):
        """결과 화면으로 되돌린다. 결과를 다시 채우지 않으므로 고친 내용·탭·상태가 그대로다."""
        if not self._blocks:
            self._show_intro(None)
            return
        self._sync_capture_buttons()
        self.stack.setCurrentWidget(self.result_page)
        self.help_button.setFocus(Qt.OtherFocusReason)  # 눌렀던 단추로 돌아간다
        self._sync_enhance_popup()

    # ── 향상된 읽기 ──
    def _enhance_pending(self):
        """팝업으로 물어야 하는가: 향상된 읽기를 권할 결과의 화소를 쥐고 있고 아직 돌리지 않았다."""
        return self._enhance_buffer is not None and not self._enhancing

    def _sync_enhance_popup(self):
        """팝업은 결과 화면이 보이고 물을 것이 남았을 때만 뜬다. 떠 있는 동안 뒤의 결과 화면은 막는다."""
        show = self._enhance_pending() and self.stack.currentWidget() is self.result_page
        self.result_page.setEnabled(not show)
        if not show:
            self.enhance_scrim.hide()
            return
        if self.enhance_scrim.isHidden():
            self._popup_since = time.monotonic()
        self.enhance_scrim.setGeometry(self.stack.rect())
        self.enhance_scrim.show()
        self.enhance_scrim.raise_()
        self.enhance_try_button.setFocus(Qt.OtherFocusReason)

    def _start_enhanced(self):
        """[향상된 읽기 시도]: 같은 영역을 2배로 다시 읽는다. 처음 결과는 새 결과가 올 때까지 그대로 둔다."""
        if not self._enhance_pending() or not self.isEnabled() or self._popup_fresh():
            return
        self._enhancing = True
        self.result_message_label.hide()
        self._generation += 1
        generation, event = self._generation, threading.Event()
        self._cancel_event = event
        self.first_load_label.setVisible(self._engine is None)
        self.stack.setCurrentWidget(self.busy_page)
        self._sync_enhance_popup()
        threading.Thread(target=self._work, args=(generation, self._enhance_buffer, event, True),
                         name="screen-text-ocr", daemon=True).start()
        self.cancel_button.setFocus(Qt.OtherFocusReason)

    def _skip_enhanced(self):
        """[그대로 보기]·Esc: 화소를 버리고 이 결과에서는 다시 묻지 않는다."""
        if self._popup_fresh():
            return
        self._enhance_buffer = None
        self._sync_enhance_popup()
        if self.stack.currentWidget() is self.result_page:
            self.copy_button.setFocus(Qt.OtherFocusReason)

    def _popup_fresh(self):
        """팝업이 방금 떴다(ENHANCE_GRACE_MS). 그 전에 누르던 입력이 팝업에 떨어진 것으로 보고 받지 않는다."""
        return (time.monotonic() - self._popup_since) * 1000 < ENHANCE_GRACE_MS

    def _finish_enhanced(self, blocks, kind):
        """향상된 읽기가 끝났다. blocks가 비면 실패(kind)라 처음 결과를 그대로 두고 안내한다."""
        self._enhancing = False
        self._enhance_buffer = None
        self._cancel_event = None
        self._restore_preview()
        if blocks:
            self._accept_enhanced(blocks)
        else:
            self._show_problem(kind)
        self.copy_button.setFocus(Qt.OtherFocusReason)

    def _accept_enhanced(self, blocks):
        """향상된 결과를 보이고, 처음 결과는 고친 내용째 떠 두어 [처음 결과로]로 돌아갈 수 있게 한다."""
        self.result_message_label.hide()
        self._other_result = self._result_state()
        self._showing_enhanced = True
        self._sync_swap_button()
        self._load_blocks(blocks)

    def _result_state(self):
        """지금 보이는 결과를 떠 둔다. 표의 고친 내용은 블록이, 글자 탭은 글과 확인 필요 칸의 자리가 지닌다."""
        # 커서의 앞뒤 순서(anchor·position)까지 떠 둔다. 고친 뒤에는 position이 anchor보다 앞설 수 있고, 순서가 바뀌면 그 뒤 편집에서
        # 노란 표시가 따라가는 방식이 달라진다
        spans = [(cursor.anchor(), cursor.position(), token) for cursor, token in self._text_spans]
        return {"blocks": self._blocks, "text": self.text_edit.toPlainText(), "spans": spans, "dirty": self._text_dirty,
                "had_unsure": self._had_unsure, "tab": self._tab}

    def _swap_result(self):
        """[처음 결과로]·[향상된 결과로]: 보이는 결과와 떠 둔 결과를 맞바꾼다."""
        if self._other_result is None or self.stack.currentWidget() is not self.result_page:
            return
        state, self._other_result = self._other_result, self._result_state()
        # 같은 자리를 견주려고 오간다. 두 결과는 같은 영역이라 보던 높이를 그대로 옮긴다
        scrolls = [(view, view.verticalScrollBar().value()) for view in (self.text_edit, self.table)]
        self._showing_enhanced = not self._showing_enhanced
        self._blocks, self._had_unsure, self._tab = state["blocks"], state["had_unsure"], state["tab"]
        self._fill_table()
        self._filling = True
        self.text_edit.setPlainText(state["text"])
        self._filling = False
        self._text_dirty = state["dirty"]
        document = self.text_edit.document()
        self._text_spans = []
        for anchor, position, token in state["spans"]:   # 고쳐진 칸은 글이 달라져 _highlight_text가 표시하지 않는다
            cursor = QTextCursor(document)
            cursor.setPosition(anchor)
            cursor.setPosition(position, QTextCursor.KeepAnchor)
            cursor.setKeepPositionOnInsert(True)
            self._text_spans.append((cursor, token))
        self._highlight_text()
        self._sync_swap_button()
        self._show_result()
        for view, value in scrolls:
            view.verticalScrollBar().setValue(value)

    def _sync_swap_button(self):
        self.swap_button.setVisible(self._other_result is not None)
        self.swap_button.setText(SWAP_TO_FIRST if self._showing_enhanced else SWAP_TO_ENHANCED)

    def _drop_pair(self):
        """새 결과·초기화: 떠 둔 쪽 결과를 버린다."""
        self._other_result, self._showing_enhanced = None, False
        self._sync_swap_button()

    def copy_result(self):
        mime = QMimeData()
        if self._tab == "table":
            mime.setText(to_tsv(self._blocks))
            mime.setHtml(to_html(self._blocks))
        else:
            mime.setText(self.text_edit.toPlainText())
        QGuiApplication.clipboard().setMimeData(mime)
        self.status_label.setText("복사했습니다")
        _set_property(self.status_label, "done", True)
        self._status_timer.start()

    # ── 캡처와 인식 ──
    def _begin_capture(self):
        if self.isEnabled():
            self._capture.start()

    def _reappear(self):
        self.show()
        self.raise_()
        self.activateWindow()
        page = self.stack.currentWidget()
        target = (self.copy_button if page is self.result_page
                  else self.back_button if page is self.guide_page else self.capture_button)
        if page is self.result_page and self._enhance_pending():
            self._sync_enhance_popup()   # 숨은 동안 창 크기가 바뀌었으면 가림막을 다시 맞춘다
            target = self.enhance_try_button
        target.setFocus(Qt.OtherFocusReason)

    def _on_blocked(self):
        self._show_problem("blocked")
        self._reappear()

    def _on_captured(self, image):
        if image.isNull():  # 빈 영역을 골랐다: 취소와 같게 창만 되돌리고 아무것도 시작하지 않는다
            self._reappear()
            return
        self.result_message_label.hide()
        pixmap = QPixmap.fromImage(image)
        if pixmap.height() > PREVIEW_HEIGHT:
            pixmap = pixmap.scaledToHeight(PREVIEW_HEIGHT, Qt.SmoothTransformation)
        if pixmap.width() > CONTENT_WIDTH - 40:
            pixmap = pixmap.scaledToWidth(CONTENT_WIDTH - 40, Qt.SmoothTransformation)
        self._pending_preview = pixmap
        self.preview.setPixmap(pixmap)
        self._generation += 1
        generation, event = self._generation, threading.Event()
        self._cancel_event = event
        self._enhancing = False
        self._pending_buffer = _image_buffer(image)
        self.first_load_label.setVisible(self._engine is None)
        self.stack.setCurrentWidget(self.busy_page)
        threading.Thread(target=self._work, args=(generation, self._pending_buffer, event),
                         name="screen-text-ocr", daemon=True).start()
        self._reappear()
        self.cancel_button.setFocus(Qt.OtherFocusReason)

    def _restore_preview(self):
        """읽던 영역 그림을 버리고, 화면에 남은 결과의 그림으로 되돌린다(결과가 없으면 비운다)."""
        self._pending_preview = QPixmap()
        if self._result_preview.isNull():
            self.preview.clear()
        else:
            self.preview.setPixmap(self._result_preview)

    def _engine_for_work(self, event):
        """모델 만들기는 느려서 잠금 밖에서 한다. 잠금을 쥔 채면 창 닫기(모델 내리기)가 멈춘다."""
        from screen_text.engine import RecognitionCancelled
        if event.is_set():
            raise RecognitionCancelled
        with self._engine_lock:
            engine = self._engine
        if engine is not None:
            return engine
        if event.is_set():
            raise RecognitionCancelled
        built = self._engine_factory()
        with self._engine_lock:
            if event.is_set():
                raise RecognitionCancelled  # 그 사이 닫힘: 보관·검출 없이 버린다
            if self._engine is None:
                self._engine = built
            return self._engine

    def _work(self, generation, buffer, event, enhanced=False):
        """작업 스레드. Qt 위젯을 만지지 않고 신호로만 결과를 보낸다. enhanced면 향상된 읽기다."""
        try:
            from screen_text.engine import ModelIntegrityError, RecognitionCancelled, RecognitionLimitError, rgb_from_buffer
        except ImportError as error:  # except 절이 쓸 이름이 없으므로 따로 처리한다
            _logger.error("화면 글자 인식 모듈 불러오기 실패: %s", type(error).__name__)
            _emit(self._bridge.failed, generation, "model")
            return
        try:
            engine = self._engine_for_work(event)
            # 취소해도 돌던 모델 호출은 끝까지 돈다. 바로 다시 시작한 읽기가 같은 엔진에 겹쳐 들어가면 엔진의 중간 상태(기울기용 덩어리
            # 등)가 섞이므로 앞 읽기가 나올 때까지 기다린다. 기다리는 동안 취소되면 읽지 않는다
            with self._read_lock:
                if event.is_set():
                    raise RecognitionCancelled
                rgb = rgb_from_buffer(*buffer)
                # 평소 읽기는 예전처럼 두 인자로만 부른다(enhanced 인자를 모르는 엔진 대역과 같은 호출)
                boxes = engine.recognize(rgb, event.is_set, enhanced=True) if enhanced else engine.recognize(rgb, event.is_set)
        except RecognitionCancelled:
            return
        except RecognitionLimitError:
            _emit(self._bridge.failed, generation, "limit")
            return
        except ModelIntegrityError:
            _emit(self._bridge.failed, generation, "model")
            return
        except ImportError as error:  # onnxruntime 같은 의존 모듈이 없을 때
            _logger.error("화면 글자 인식 모듈 불러오기 실패: %s", type(error).__name__)
            _emit(self._bridge.failed, generation, "model")
            return
        except Exception as error:  # 작업 스레드 경계: 어떤 오류도 창을 '읽는 중'에 멈춰 두지 않는다
            _logger.error("화면 글자 인식 실패: %s", type(error).__name__)
            _emit(self._bridge.failed, generation, "failed")
            return
        _emit(self._bridge.finished, generation, boxes)

    def _on_finished(self, generation, boxes):
        if generation != self._generation:
            return
        if self._enhancing:   # 실제로 2배로 읽지 못했거나(메모리 부족) 글자가 없으면 실패다. 같은 판독을 향상된 결과로 보이지 않는다
            self._finish_enhanced(build_blocks(boxes) if getattr(boxes, "enhanced", False) else [], "enhance")
            return
        self._cancel_event = None
        buffer, self._pending_buffer = self._pending_buffer, None
        blocks = build_blocks(boxes)
        if not blocks:
            self._restore_preview()
            self._show_problem("empty")
            return
        self.result_message_label.hide()
        self._result_preview, self._pending_preview = self._pending_preview, QPixmap()
        # 엔진 대역은 속성 없는 목록을 돌려준다
        self._enhance_buffer = buffer if getattr(boxes, "can_enhance", False) else None
        self._drop_pair()
        self._load_blocks(blocks)

    def _load_blocks(self, blocks):
        """새 결과를 결과 화면에 채워 보인다."""
        self._blocks = blocks
        self._had_unsure = any(cell.flagged for block in blocks for row in rows_of(block) for cell in row)
        self._tab = "table" if has_table(blocks) else "text"
        self._fill_table()
        self._fill_text()
        self._show_result()

    def _on_failed(self, generation, kind):
        if generation != self._generation:
            return
        if self._enhancing:   # 모델 오류는 평소 규칙대로 안내하고 버튼을 막는다
            self._finish_enhanced([], kind if kind == "model" else "enhance")
            return
        self._cancel_event = None
        self._pending_buffer = None
        self._restore_preview()
        self._show_problem(kind)

    # ── 결과 표시와 편집 ──
    def _show_problem(self, kind):
        """다시 고르기가 막히거나 비거나 실패했을 때. 이전 결과가 있으면 그 결과 화면에서 안내한다."""
        if not self._blocks:
            self._show_intro(kind)
            return
        self._model_broken = self._model_broken or kind == "model"
        self.result_message_label.setText(MESSAGES[kind])
        self.result_message_label.show()
        self._show_result()

    def _show_intro(self, kind):
        self._model_broken = self._model_broken or kind == "model"
        self.message_label.setText(MESSAGES.get(kind, ""))
        self.message_label.setVisible(kind is not None)
        self._sync_capture_buttons()
        self.stack.setCurrentWidget(self.intro_page)
        self._sync_enhance_popup()

    def _sync_capture_buttons(self):
        """모델 오류가 나면 두 화면의 다시 읽기 버튼([영역 고르기]·[다시 고르기])을 함께 막는다."""
        self.capture_button.setEnabled(not self._model_broken)
        self.again_button.setEnabled(not self._model_broken)

    def _show_result(self):
        self._sync_capture_buttons()
        self.stack.setCurrentWidget(self.result_page)
        self.table_tab.setVisible(has_table(self._blocks))
        self._set_tab(self._tab)
        self._sync_enhance_popup()

    def _set_tab(self, name):
        self._tab = name
        self.text_tab.setChecked(name == "text")
        self.table_tab.setChecked(name == "table")
        self.result_stack.setCurrentWidget(self.text_edit if name == "text" else self.table)
        self._update_status()

    def _fill_text(self):
        text, spans = plain_with_spans(self._blocks)
        self._filling = True
        self.text_edit.setPlainText(text)
        self._filling = False
        self._text_dirty = False
        # 확인 필요 칸마다 문서 위치를 따라가는 커서를 둔다. 같은 글자가 앞에 있어도 엉뚱한 곳을 표시하지 않는다.
        document = self.text_edit.document()
        self._text_spans = []
        for start, length, token in spans:
            cursor = QTextCursor(document)
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.KeepAnchor)
            # 칸 끝에서 공백·마침표·Enter를 입력해도 선택이 따라 늘지 않게 한다(늘면 확인 안 한 칸이 '확인 완료'가 된다)
            cursor.setKeepPositionOnInsert(True)
            self._text_spans.append((cursor, token))
        self._highlight_text()

    def _fill_table(self):
        self._filling = True
        self._table_rows = []
        columns = max([len(block.rows[0]) for block in self._blocks if isinstance(block, Table)] + [1])
        self.table.clear()
        self.table.clearSpans()
        self.table.setRowCount(0)
        self.table.setColumnCount(columns)
        merged = []  # 행을 다 넣은 뒤에 병합한다. 먼저 병합하면 뒤에 넣는 행이 병합 칸을 늘린다
        for block in self._blocks:
            for row_index, row in enumerate(rows_of(block)):
                position = self.table.rowCount()
                self.table.insertRow(position)
                self._table_rows.append((block, row_index))
                if isinstance(block, TextLine):
                    item = QTableWidgetItem(" ".join(cell.text for cell in row if cell.text))
                    if any(cell.flagged for cell in row):
                        item.setBackground(UNSURE_BACKGROUND)
                    self.table.setItem(position, 0, item)
                    if columns > 1:
                        self.table.setSpan(position, 0, 1, columns)
                    continue
                for column, cell in enumerate(row):
                    item = QTableWidgetItem(cell.text)
                    if cell.covered:  # 병합 칸에 덮인 자리: 고칠 글자가 없다
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if cell.flagged:
                        item.setBackground(UNSURE_BACKGROUND)
                    self.table.setItem(position, column, item)
                    if cell.row_span > 1 or cell.column_span > 1:
                        merged.append((position, column, cell.row_span, cell.column_span))
                for column in range(len(row), columns):  # 더 좁은 표의 비는 칸: 고칠 칸이 없으니 편집할 수 없게 둔다
                    padding = QTableWidgetItem("")
                    padding.setFlags(padding.flags() & ~Qt.ItemIsEditable)
                    self.table.setItem(position, column, padding)
        for span in merged:
            self.table.setSpan(*span)
        self.table.resizeColumnsToContents()
        self._filling = False

    def _on_table_item_changed(self, item):
        if self._filling:
            return
        block, row_index = self._table_rows[item.row()]
        text = item.text()
        if isinstance(block, TextLine):
            if text != " ".join(cell.text for cell in block.cells if cell.text):
                block.cells[:] = [Cell(text)]
        else:
            row = block.rows[row_index]
            if item.column() >= len(row):  # 채움 칸에는 대응하는 글자가 없다
                return
            cell = row[item.column()]
            if text != cell.text:
                cell.text, cell.unsure, cell.unsure_prefix, cell.unsure_chars = text, False, 0, ()
        self._filling = True
        item.setData(Qt.BackgroundRole, None)
        self._filling = False
        if not self._text_dirty:
            self._fill_text()
        self._update_status()

    def _on_text_changed(self):
        if self._filling:
            return
        self._text_dirty = True
        self._highlight_text()
        self._update_status()

    def _highlight_text(self):
        """확인 필요 글자가 아직 그대로 남은 곳만 노랗게 표시한다."""
        selections = []
        for cursor, token in self._text_spans:
            if cursor.selectedText() != token:  # 고쳤거나 지워졌다
                continue
            selection = QTextEdit.ExtraSelection()
            selection.cursor = cursor
            selection.format.setBackground(UNSURE_BACKGROUND)
            selections.append(selection)
        self._text_unsure_left = len(selections)
        self.text_edit.setExtraSelections(selections)

    def _update_status(self):
        if self._tab == "text":
            left = self._text_unsure_left
        else:
            left = sum(cell.flagged for block in self._blocks for row in rows_of(block) for cell in row)
        if left:
            self.status_label.setText(f"확인 필요 {left}곳")
        else:
            self.status_label.setText("확인 완료" if self._had_unsure else "불확실한 곳 없음")
        _set_property(self.status_label, "done", not left)

    # ── 창 조작 ──
    def eventFilter(self, watched, event):
        if event.type() == QEvent.KeyPress and isinstance(watched, QAbstractButton) and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not event.isAutoRepeat():
                watched.click()
            return True
        if event.type() == QEvent.Resize and watched is getattr(self, "stack", None) and not self.enhance_scrim.isHidden():
            self.enhance_scrim.setGeometry(self.stack.rect())
        if watched in (getattr(self, "header", None), getattr(self, "title_label", None)):
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag_origin = (event.globalPosition().toPoint(), self.pos())
                return True
            if event.type() == QEvent.MouseMove and self._drag_origin and event.buttons() & Qt.LeftButton:
                origin, position = self._drag_origin
                self.move(position + event.globalPosition().toPoint() - origin)
                return True
            if event.type() == QEvent.MouseButtonRelease and self._drag_origin:
                self._drag_origin = None
                self.fit_to_screen()
                return True
        return super().eventFilter(watched, event)

    def focusNextPrevChild(self, next):
        """팝업이 떠 있으면 Tab은 팝업의 두 버튼만 돈다(제목 줄의 닫기 버튼은 마우스로 누른다)."""
        if self.enhance_scrim.isVisible():
            # 창이 활성 창이 아니어도 맞게 돌도록 앱 전체가 아니라 이 창의 포커스 위젯을 본다
            target = self.enhance_skip_button if self.focusWidget() is self.enhance_try_button else self.enhance_try_button
            target.setFocus(Qt.TabFocusReason if next else Qt.BacktabFocusReason)
            return True
        return super().focusNextPrevChild(next)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            if self.enhance_scrim.isVisible():   # 팝업의 Esc는 [그대로 보기]다. 창은 닫지 않는다
                self._skip_enhanced()
            else:
                self.close()
            event.accept()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        """사용자가 닫으면 작업을 멈추고 모델을 내린다. 결과는 다음 열기까지 유지한다.

        잘라낸 화면의 화소는 닫은 창에 남기지 않는다. 답하지 않은 향상된 읽기 팝업은 [그대로 보기]로 친다."""
        self._enhance_buffer = None
        self._sync_enhance_popup()
        self.hide_owned_popups()
        self.cancel_work()
        self.release_model()
        super().closeEvent(event)
