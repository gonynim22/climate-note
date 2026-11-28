"""개인정보 가림 창: 파일 넣기 → 확인하고 고치기 → 내보내기.

계약은 docs/REDACTION.md를 따른다. 읽은 쪽 그림·글자·상자는 실행 중 메모리에만 있고 창을 닫으면 버린다.
파일을 풀고 읽는 일은 별도 프로세스(redaction.runner)가 한다. 숨김·잠금 때는 그 프로세스를 끝내고 고친 내용은 남긴다.
쪽 그림은 눌러 담은 채 들고 보는 쪽만 푼다. 뒤에서 다른 쪽이 도착해도 보고 있는 쪽의 캔버스는 건드리지 않는다.
"""
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractSpinBox, QApplication, QFileDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QScrollArea, QSpinBox, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from app_paths import resource_root
from redaction import textmap
from redaction.canvas import LABELS, MAYBE_COLOR, SURE_COLOR, PageCanvas
from redaction.marks import MarkSet
from redaction.runner import RedactionRunner
from ui_mini_app_frame import MiniAppTitleBar

CONTENT_WIDTH, CONTENT_HEIGHT, SHADOW_MARGIN = 960, 680, 24
LIST_WIDTH = 250
ZOOM_STEP = 1.25
FILE_FILTER = "사진·PDF (*.jpg *.jpeg *.png *.webp *.bmp *.pdf)"
DROP_TITLE = "가릴 파일을 여기에 놓으세요"
PRIVACY_TEXT = "파일은 이 PC 안에서만 읽습니다. 인터넷으로 보내지 않습니다."
ONE_FILE_TEXT = "한 번에 파일 하나만 가릴 수 있어요"
WARNING_TEXT = "자동 찾기는 놓칠 수 있습니다. 내보내기 전에 쪽마다 확인하세요."
UNREAD_TEXT = "이 쪽은 자동으로 읽지 못했습니다. 직접 가려 주세요."
READING_TEXT = "읽는 중"
NOTHING_MASKED_TEXT = "가린 곳이 없습니다"
AFTER_READING_TEXT = "모든 쪽을 읽은 뒤에 쓸 수 있습니다"
EXPORT_STOPPED_TEXT = "창이 숨겨져 내보내기를 멈췄습니다. 다시 내보내 주세요."
HIDDEN_TEXT = "이 PDF의 {what}은(는) 화면에 보이지 않고 결과에서도 빠집니다. 주석으로 덮어 둔 곳이 있었다면 드러나 보일 수 있으니 확인하세요."
UNCHECKED_TEXT = "이 PDF에는 입력란·주석이 있는지 확인하지 못한 부분이 있습니다. 화면에 보이는 것만 결과에 들어갑니다."
CLOSE_ASK_TEXT = "창을 닫으면 읽은 쪽과 고친 내용이 모두 사라집니다. 닫을까요?"
EXPORT_ASK_TEXT = "{what}. 그래도 내보낼까요?"
LIST_HINT_TEXT = "줄을 누르면 그 자리로 갑니다. 그림의 상자를 누르거나 줄을 두 번 누르면 가리고 풉니다."
READING_MORE_TEXT = "남은 쪽 읽는 중 ({done} / {total}쪽)"
UNSEEN_TEXT = "아직 보지 않은 쪽 {count}개"
UNSEEN_LISTED = 5                     # 내보내기 전 알림에 쪽 번호를 이만큼까지 적는다
STYLE = """
    QWidget { color:#292C33; }
    QWidget#redactionSurface { background:#FDFDFB; border-radius:16px; }
    QFrame#redactionDrop { background:#F4F5F8; border:2px dashed #9AA6B5; border-radius:14px; }
    QLabel#redactionDropTitle { font-size:17px; font-weight:bold; }
    QLabel[muted="true"] { color:#687080; font-size:12px; }
    QLabel#redactionNotice, QLabel#redactionReviewMessage, QLabel#redactionPageNotice, QLabel#redactionHidden {
        background:#FFF4E5; color:#8A4B08; border-radius:8px; padding:6px 10px; }
    QFrame#redactionAsk { background:#FFF4E5; border-bottom:1px solid #F1D3A8; }
    QLabel#redactionAskText { color:#8A4B08; }
    QSpinBox#redactionPageBox { background:#FFFFFF; border:1px solid #CDD5E0; border-radius:8px; padding:3px 4px; font-size:12px; }
    QSpinBox#redactionPageBox:focus { border:2px solid #2563EB; }
    QLabel#redactionDoneTitle { font-size:17px; font-weight:bold; }
    QLabel#redactionSummary { background:#F4F5F8; border-radius:8px; padding:6px 10px; }
    QScrollArea#redactionStage { background:#5B606B; border:0; }
    QWidget#redactionStageInner { background:#5B606B; }
    QWidget#redactionSide { background:#FFFFFF; border-left:1px solid #DDE1E9; }
    QWidget#redactionTools { background:#FFFFFF; border-top:1px solid #DDE1E9; }
    QTreeWidget#redactionFound { border:0; font-size:12px; }
    QPushButton { background:#FFFFFF; border:1px solid #CDD5E0; border-radius:8px; padding:5px 10px; font-size:12px; }
    QPushButton:hover { background:#EFF4FE; }
    QPushButton:focus { border:2px solid #2563EB; }
    QPushButton:checked { background:#EFF4FE; border:2px solid #2563EB; color:#1D4ED8; }
    QPushButton:disabled { color:#9299A4; background:#F4F5F8; }
    QPushButton[primary="true"] { background:#2563EB; color:#FFFFFF; border:0; font-size:14px; font-weight:bold; padding:8px 18px; }
    QPushButton[primary="true"]:disabled { background:#A9C1F2; }
    QProgressBar { border:0; background:#EEF1F5; border-radius:4px; max-height:8px; }
    QProgressBar::chunk { background:#2563EB; border-radius:4px; }
"""


def _muted(text, parent):
    label = QLabel(text, parent)
    label.setProperty("muted", True)
    label.setWordWrap(True)
    return label


class RedactionWindow(QWidget):
    def __init__(self, parent=None, runner_factory=RedactionRunner):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("redaction")
        self.setWindowTitle("개인정보 가림 · 기후노트")
        self.setAccessibleName("개인정보 가림")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        font = QFont(self.font())
        font.setPixelSize(13)
        self.setFont(font)
        self.setStyleSheet(STYLE)
        self._runner = runner_factory(self)
        self._runner.opened.connect(self._on_opened)
        self._runner.page_ready.connect(self._on_page)
        self._runner.read_finished.connect(self._on_read_finished)
        self._runner.export_progress.connect(self._on_export_progress)
        self._runner.exported.connect(self._on_exported)
        self._runner.failed.connect(self._on_failed)
        self.marks = MarkSet()
        self.current_page = 0
        self.output_directory = None
        self._path = None
        self._page_count = 0
        self._pages = {}              # 쪽 → {"picture": 눌러 담은 쪽 그림, "status", "text"}
        self._shown = (None, None)    # (쪽, 풀어 둔 그림): 보는 쪽 하나만 풀어 둔다
        self._hidden = ()
        self._read_done = False
        self._reading = False         # worker가 읽는 중(멈추면 거짓)
        self._exporting = False
        self._message = ""            # 확인 화면에 띄울 알림(실패 등)
        self._filling = False
        self._dialog = None
        self._saved_folder = None
        self._saved_path = None
        self._seen = set()            # 화면에 띄워 본 쪽
        self._ask_yes = self._ask_no = None
        self._closing = False         # 알림 줄에서 '닫기'를 골라 닫는 중
        self._syncing = False         # 목록 줄과 그림의 고른 상자를 맞추는 중(서로 다시 부르지 않게)
        self._placed = False
        self._drag_origin = None
        self._build()
        self._show_drop("")
        self.fit_to_screen()

    # ── 화면 구성 ──
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN)
        self.surface = QWidget(self)
        self.surface.setObjectName("redactionSurface")
        self.surface.setAttribute(Qt.WA_StyledBackground)
        outer.addWidget(self.surface)
        shadow = QGraphicsDropShadowEffect(self.surface)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(24, 46, 76, 80))
        self.surface.setGraphicsEffect(shadow)
        layout = QVBoxLayout(self.surface)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title_bar = MiniAppTitleBar("개인정보 가림", resource_root() / "redaction" / "icon.svg", self._request_close, self.surface)
        self.title_bar.installEventFilter(self)
        layout.addWidget(self.title_bar)
        self._build_ask(layout)
        self.stack = QStackedWidget(self.surface)
        layout.addWidget(self.stack, 1)
        self._build_drop()
        self._build_busy()
        self._build_review()
        self._build_done()
        for button in self.findChildren(QPushButton):
            button.installEventFilter(self)

    def _build_ask(self, layout):
        """닫기·내보내기 전에 한 번 묻는 창 안 알림 줄. 팝업이 아니라 숨김·잠금 때 따로 정리할 창이 늘지 않는다."""
        self.ask_bar = QFrame(self.surface)
        self.ask_bar.setObjectName("redactionAsk")
        row = QHBoxLayout(self.ask_bar)
        row.setContentsMargins(16, 8, 12, 8)
        row.setSpacing(8)
        self.ask_label = QLabel("", self.ask_bar)
        self.ask_label.setObjectName("redactionAskText")
        self.ask_label.setWordWrap(True)
        row.addWidget(self.ask_label, 1)
        self.ask_no_button = QPushButton("", self.ask_bar)
        self.ask_no_button.clicked.connect(lambda: self._answer(False))
        row.addWidget(self.ask_no_button)
        self.ask_yes_button = QPushButton("", self.ask_bar)
        self.ask_yes_button.clicked.connect(lambda: self._answer(True))
        row.addWidget(self.ask_yes_button)
        self.ask_bar.hide()
        layout.addWidget(self.ask_bar)

    def _build_drop(self):
        self.drop_page = QWidget()
        page = QVBoxLayout(self.drop_page)
        page.setContentsMargins(26, 22, 26, 20)
        page.setSpacing(12)
        self.drop_notice = QLabel("", self.drop_page)
        self.drop_notice.setObjectName("redactionNotice")
        self.drop_notice.setWordWrap(True)
        page.addWidget(self.drop_notice)
        self.drop_area = QFrame(self.drop_page)
        self.drop_area.setObjectName("redactionDrop")
        area = QVBoxLayout(self.drop_area)
        area.setSpacing(10)
        area.addStretch()
        self.drop_title = QLabel(DROP_TITLE, self.drop_area)
        self.drop_title.setObjectName("redactionDropTitle")
        area.addWidget(self.drop_title, 0, Qt.AlignHCenter)
        area.addWidget(_muted("또는", self.drop_area), 0, Qt.AlignHCenter)
        self.choose_button = QPushButton("파일 고르기", self.drop_area)
        self.choose_button.setProperty("primary", True)
        self.choose_button.clicked.connect(lambda: self._open_dialog(folder=False))
        area.addWidget(self.choose_button, 0, Qt.AlignHCenter)
        formats = _muted("사진 JPG · PNG · WEBP · BMP,  PDF(100쪽까지)", self.drop_area)
        formats.setWordWrap(False)             # 가운데 정렬한 줄바꿈 글은 좁게 잡혀 잘린다
        area.addWidget(formats, 0, Qt.AlignHCenter)
        area.addStretch()
        page.addWidget(self.drop_area, 1)
        self.privacy_label = _muted(PRIVACY_TEXT, self.drop_page)
        page.addWidget(self.privacy_label)
        self.stack.addWidget(self.drop_page)

    def _build_busy(self):
        self.busy_page = QWidget()
        page = QVBoxLayout(self.busy_page)
        page.setContentsMargins(120, 0, 120, 0)
        page.setSpacing(12)
        page.addStretch()
        self.busy_label = QLabel("", self.busy_page)
        self.busy_label.setAlignment(Qt.AlignCenter)
        page.addWidget(self.busy_label)
        self.progress = QProgressBar(self.busy_page)
        self.progress.setTextVisible(False)
        page.addWidget(self.progress)
        self.cancel_button = QPushButton("취소", self.busy_page)
        self.cancel_button.clicked.connect(self._cancel_busy)
        page.addWidget(self.cancel_button, 0, Qt.AlignHCenter)
        page.addStretch()
        self.stack.addWidget(self.busy_page)

    def _build_review(self):
        self.review_page = QWidget()
        page = QVBoxLayout(self.review_page)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        body = QHBoxLayout()
        body.setSpacing(0)
        page.addLayout(body, 1)

        left = QVBoxLayout()
        left.setSpacing(0)
        body.addLayout(left, 1)
        self.hidden_label = QLabel("", self.review_page)
        self.hidden_label.setObjectName("redactionHidden")
        self.hidden_label.setWordWrap(True)
        left.addWidget(self.hidden_label)
        self.page_notice = QLabel("", self.review_page)
        self.page_notice.setObjectName("redactionPageNotice")
        left.addWidget(self.page_notice)
        self.scroll = QScrollArea(self.review_page)
        self.scroll.setObjectName("redactionStage")
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        inner = QWidget()
        inner.setObjectName("redactionStageInner")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(12, 12, 12, 12)
        self.canvas = PageCanvas(inner)
        inner_layout.addWidget(self.canvas, 0, Qt.AlignHCenter | Qt.AlignTop)
        self.scroll.setWidget(inner)
        self.scroll.setWidgetResizable(True)
        self.scroll.viewport().installEventFilter(self)
        left.addWidget(self.scroll, 1)
        self.canvas.toggled.connect(self._toggle)
        self.canvas.moved.connect(self._move)
        self.canvas.drawn.connect(self._draw)
        self.canvas.removed.connect(self._remove)
        self.canvas.selection_changed.connect(self._on_selection)

        side = QWidget(self.review_page)
        side.setObjectName("redactionSide")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(LIST_WIDTH)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(10, 10, 10, 10)
        side_layout.setSpacing(8)
        self.count_label = QLabel("", side)
        count_font = QFont(self.font())
        count_font.setBold(True)
        self.count_label.setFont(count_font)
        side_layout.addWidget(self.count_label)
        self.progress_label = _muted("", side)        # 뒤에서 읽는 쪽 수, 다 읽은 뒤에는 안 본 쪽 수
        side_layout.addWidget(self.progress_label)
        self.found_tree = QTreeWidget(side)
        self.found_tree.setObjectName("redactionFound")
        self.found_tree.setHeaderHidden(True)
        self.found_tree.setRootIsDecorated(False)
        self.found_tree.setIndentation(14)
        self.found_tree.setAccessibleName("찾은 곳 목록")
        self.found_tree.installEventFilter(self)
        self.found_tree.itemClicked.connect(self._on_item_clicked)
        self.found_tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.found_tree.itemChanged.connect(self._on_item_changed)
        self.found_tree.currentItemChanged.connect(self._on_current_item)
        side_layout.addWidget(self.found_tree, 1)
        self.list_hint = _muted(LIST_HINT_TEXT, side)
        side_layout.addWidget(self.list_hint)
        # 얼굴을 고르면 보이는 가림 방식. 아래 줄이 아니라 여기 둬서 좁은 화면에서도 아래 줄이 넘치지 않게 한다
        self.style_box = QWidget(side)
        style_layout = QHBoxLayout(self.style_box)
        style_layout.setContentsMargins(0, 0, 0, 0)
        style_layout.setSpacing(4)
        style_layout.addWidget(QLabel("얼굴", self.style_box))
        self.style_mosaic_button = QPushButton("모자이크", self.style_box)
        self.style_black_button = QPushButton("검은 상자", self.style_box)
        for button, style in ((self.style_mosaic_button, "mosaic"), (self.style_black_button, "black")):
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, chosen=style: self._set_style(chosen))
            style_layout.addWidget(button, 1)
        side_layout.addWidget(self.style_box)
        self.same_text_button = QPushButton("같은 글자 모두 가리기", side)
        self.same_text_button.clicked.connect(self._mask_same_text)
        side_layout.addWidget(self.same_text_button)
        self.mask_all_button = QPushButton("확실한 것 모두 가리기", side)
        self.mask_all_button.clicked.connect(self._mask_all)
        side_layout.addWidget(self.mask_all_button)
        self.undo_button = QPushButton("되돌리기", side)
        self.undo_button.clicked.connect(self._undo)
        side_layout.addWidget(self.undo_button)
        body.addWidget(side)

        tools = QWidget(self.review_page)
        tools.setObjectName("redactionTools")
        tools.setAttribute(Qt.WA_StyledBackground)
        tools_layout = QVBoxLayout(tools)
        tools_layout.setContentsMargins(12, 8, 12, 8)
        tools_layout.setSpacing(6)
        self.review_message = QLabel("", tools)
        self.review_message.setObjectName("redactionReviewMessage")
        tools_layout.addWidget(self.review_message)
        row = QHBoxLayout()
        row.setSpacing(6)
        tools_layout.addLayout(row)
        self.prev_button = QPushButton("‹", tools)
        self.prev_button.setAccessibleName("이전 쪽")
        self.prev_button.clicked.connect(lambda: self._show_page(self.current_page - 1))
        self.page_box = QSpinBox(tools)               # 쪽 번호를 적어 옮긴다(Enter·칸을 떠날 때, 휠)
        self.page_box.setObjectName("redactionPageBox")
        self.page_box.setAccessibleName("쪽 번호")
        self.page_box.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.page_box.setKeyboardTracking(False)
        self.page_box.setAlignment(Qt.AlignCenter)
        self.page_box.setFixedWidth(44)
        self.page_box.valueChanged.connect(lambda value: self._show_page(value - 1))
        self.page_label = QLabel("", tools)
        self.next_button = QPushButton("›", tools)
        self.next_button.setAccessibleName("다음 쪽")
        self.next_button.clicked.connect(lambda: self._show_page(self.current_page + 1))
        self.zoom_out_button = QPushButton("−", tools)
        self.zoom_out_button.setAccessibleName("작게 보기")
        self.zoom_out_button.clicked.connect(lambda: self._set_zoom(self.canvas.zoom() / ZOOM_STEP))
        self.zoom_label = QLabel("", tools)
        self.zoom_label.setAccessibleName("보는 배율")
        self.zoom_in_button = QPushButton("＋", tools)
        self.zoom_in_button.setAccessibleName("크게 보기")
        self.zoom_in_button.clicked.connect(lambda: self._set_zoom(self.canvas.zoom() * ZOOM_STEP))
        self.fit_button = QPushButton("폭 맞춤", tools)
        self.fit_button.setToolTip("Ctrl+0")
        self.fit_button.clicked.connect(self._fit_width)
        self.draw_button = QPushButton("직접 그려서 가리기", tools)
        self.draw_button.setCheckable(True)
        self.draw_button.toggled.connect(self.canvas.set_draw_mode)
        for widget in (self.prev_button, self.page_box, self.page_label, self.next_button, self.zoom_out_button,
                       self.zoom_label, self.zoom_in_button, self.fit_button, self.draw_button):
            row.addWidget(widget)
        row.addStretch()
        self.folder_button = QPushButton("저장 위치", tools)
        self.folder_button.clicked.connect(lambda: self._open_dialog(folder=True))
        row.addWidget(self.folder_button)
        self.export_button = QPushButton("내보내기", tools)
        self.export_button.setProperty("primary", True)
        self.export_button.clicked.connect(lambda: self._export())
        row.addWidget(self.export_button)
        for keys, action in ((QKeySequence(Qt.Key_PageDown), lambda: self._page_key(1)),
                             (QKeySequence(Qt.Key_PageUp), lambda: self._page_key(-1)),
                             (QKeySequence("Ctrl+0"), self._fit_width)):
            shortcut = QShortcut(keys, self.review_page)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(action)
        foot = QHBoxLayout()
        foot.setSpacing(12)
        legend = QLabel(f'<span style="color:{SURE_COLOR}">▭</span> 확실 &nbsp; <span style="color:{MAYBE_COLOR}">▭</span> 확인 필요 &nbsp; ■ 가림', tools)
        legend.setProperty("muted", True)
        foot.addWidget(legend)
        self.warning_label = _muted(WARNING_TEXT, tools)
        foot.addWidget(self.warning_label, 1)
        tools_layout.addLayout(foot)
        page.addWidget(tools)
        self.stack.addWidget(self.review_page)

    def _build_done(self):
        self.done_page = QWidget()
        page = QVBoxLayout(self.done_page)
        page.setContentsMargins(40, 30, 40, 30)
        page.setSpacing(12)
        self.done_title = QLabel("가린 파일을 저장했습니다", self.done_page)
        self.done_title.setObjectName("redactionDoneTitle")
        page.addWidget(self.done_title)
        self.summary_label = QLabel("", self.done_page)
        self.summary_label.setObjectName("redactionSummary")
        self.summary_label.setWordWrap(True)
        page.addWidget(self.summary_label)
        self.path_label = _muted("", self.done_page)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        page.addWidget(self.path_label)
        self.unread_label = QLabel("", self.done_page)
        self.unread_label.setObjectName("redactionNotice")
        page.addWidget(self.unread_label)
        leftover = QHBoxLayout()
        self.leftover_label = QLabel("", self.done_page)
        self.leftover_label.setObjectName("redactionNotice")
        self.review_again_button = QPushButton("다시 보기", self.done_page)
        self.review_again_button.clicked.connect(self._show_review)
        leftover.addWidget(self.leftover_label, 1)
        leftover.addWidget(self.review_again_button)
        page.addLayout(leftover)
        buttons = QHBoxLayout()
        self.open_result_button = QPushButton("결과 열기", self.done_page)
        self.open_result_button.clicked.connect(self._open_result)
        self.open_folder_button = QPushButton("폴더 열기", self.done_page)
        self.open_folder_button.clicked.connect(self._open_folder)
        self.another_button = QPushButton("다른 파일 가리기", self.done_page)
        self.another_button.clicked.connect(self.shutdown)
        buttons.addWidget(self.open_result_button)
        buttons.addWidget(self.open_folder_button)
        buttons.addWidget(self.another_button)
        buttons.addStretch()
        page.addLayout(buttons)
        page.addStretch()
        self.stack.addWidget(self.done_page)

    # ── 수명 규약 (ui_main 공용 연결부가 호출) ──
    def show_near(self, anchor, available):
        if not self._placed:
            self.move(anchor.right() + 12, anchor.top())
            self._placed = True
        self.fit_to_screen(available)
        self.show()
        self.raise_()
        self.activateWindow()
        self._resume()

    def hide_owned_popups(self, *, restore=False):
        """파일 고르기·저장 위치 창을 닫는다. 숨김·잠금이면 묻던 알림 줄도 거둔다(화면 변경은 창을 숨기지 않아 남긴다)."""
        if not restore:
            self._hide_ask()
        if self._dialog is not None:
            dialog, self._dialog = self._dialog, None
            dialog.reject()

    def cancel_work(self):
        """숨김·잠금: worker를 끝낸다. 읽은 쪽과 고친 내용, 되돌리기 기록은 남긴다. 내보내는 중이었으면 취소한다."""
        self._runner.stop()
        self._reading = False
        if self._exporting:
            self._exporting = False
            self._message = EXPORT_STOPPED_TEXT
            self._show_review()

    def fit_to_screen(self, available=None):
        if available is None:
            screen = QApplication.screenAt(self.frameGeometry().center()) or self.screen() or QApplication.primaryScreen()
            if screen is None:
                return
            available = screen.availableGeometry()
        margin = min(SHADOW_MARGIN, max(0, (available.width() - CONTENT_WIDTH) // 2),
                     max(0, (available.height() - CONTENT_HEIGHT) // 2))
        self.layout().setContentsMargins(margin, margin, margin, margin)
        self.layout().activate()           # 줄인 여백으로 최소 크기를 다시 잡은 뒤 크기를 정한다
        shadow = self.surface.graphicsEffect()
        shadow.setBlurRadius(max(0, margin - 4))
        shadow.setOffset(0, min(4, margin))
        shadow.setEnabled(margin > 0)
        self.resize(min(CONTENT_WIDTH + 2 * margin, available.width()), min(CONTENT_HEIGHT + 2 * margin, available.height()))
        self.move(max(available.left(), min(self.x(), available.right() + 1 - self.width())),
                  max(available.top(), min(self.y(), available.bottom() + 1 - self.height())))

    def shutdown(self):
        """worker를 끝내고 읽은 것·고친 것을 모두 버린다. 넣기 화면으로 돌아간다."""
        self.hide_owned_popups()
        self._runner.stop()
        self._clear()
        self._show_drop("")

    # ── 파일 넣기 ──
    def add_files(self, paths):
        """파일 고르기와 끌어다 놓기가 함께 들어오는 길."""
        paths = [path for path in paths if path]
        if len(paths) != 1:
            if paths:
                self._show_drop(ONE_FILE_TEXT)
            return
        if self._exporting or (self._path is not None and self.stack.currentWidget() is not self.drop_page
                               and self.stack.currentWidget() is not self.done_page):
            return                     # 보던 문서가 있다: '다른 파일 가리기'나 닫기로 버린 뒤에 넣는다
        self._clear()
        self._path = Path(paths[0])
        self.output_directory = self._path.parent
        self._reading = True
        self._show_busy("파일을 읽는 중입니다", 0, 0)       # runner가 그 자리에서 실패를 알릴 수 있으니 화면을 먼저 바꾼다
        self._runner.open(self._path)
        self._runner.read_from(0)

    def dragEnterEvent(self, event):
        if self.stack.currentWidget() in (self.drop_page, self.done_page) and any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_files([url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()])
        event.acceptProposedAction()

    def _open_dialog(self, folder):
        if self._dialog is not None:
            return
        dialog = QFileDialog(self, "저장할 폴더" if folder else "가릴 파일 고르기")
        dialog.setFileMode(QFileDialog.Directory if folder else QFileDialog.ExistingFile)
        if folder:
            dialog.setOption(QFileDialog.ShowDirsOnly)
            if self.output_directory is not None:
                dialog.setDirectory(str(self.output_directory))
        else:
            dialog.setNameFilter(FILE_FILTER)
        self._dialog = dialog

        def selected(paths):
            if self._dialog is not dialog or not paths:
                return
            if folder:
                self.output_directory = Path(paths[0])
                self._sync_buttons()
            else:
                self.add_files(paths[:1])

        def finished(_result):
            if self._dialog is dialog:
                self._dialog = None
            dialog.deleteLater()

        dialog.filesSelected.connect(selected)
        dialog.finished.connect(finished)
        dialog.open()

    # ── 상태 ──
    def _clear(self):
        self.marks = MarkSet()
        self.current_page = 0
        self._path = None
        self.output_directory = None
        self._page_count = 0
        self._pages = {}
        self._shown = (None, None)
        self._hidden = ()
        self._read_done = self._reading = self._exporting = False
        self._message = ""
        self._seen = set()
        self._saved_path = self._saved_folder = None
        self._hide_ask()
        self.draw_button.setChecked(False)
        self.canvas.set_page(None, [])
        self._fill_tree()

    def _all_pages_arrived(self):
        return self._page_count > 0 and all(index in self._pages for index in range(self._page_count))

    def _resume(self):
        """숨겨졌다 다시 보일 때: 덜 읽은 문서는 남은 쪽부터 이어 읽는다."""
        if self._path is None or self._read_done or self._reading or self._exporting:
            return
        if self._all_pages_arrived():
            self._read_done = True         # 마지막 쪽까지 받고 끝 알림만 못 받은 채 숨겨졌다: 다 읽은 것이다
            self._refresh()
            return
        missing = next(index for index in range(max(1, self._page_count)) if index not in self._pages)
        self._reading = True
        if not self._pages:
            self._show_busy("파일을 읽는 중입니다", 0, self._page_count)
        self._runner.read_from(missing)
        if self._pages and self.stack.currentWidget() is self.review_page:
            self._refresh()

    def _page_image(self, index):
        """그 쪽의 풀어 낸 그림. 보는 쪽 하나만 풀어 둔다. 아직 오지 않은 쪽은 담아 두지 않는다(도착하면 풀어야 한다)."""
        if self._shown[0] != index or self._shown[1] is None:
            page = self._pages.get(index)
            self._shown = (index, None if page is None else page["picture"].image())
        return self._shown[1]

    # ── runner 신호 ──
    def _on_opened(self, info):
        self._page_count = int(info["pages"])
        self._hidden = tuple(info.get("hidden", ()))
        if self.stack.currentWidget() is self.busy_page and not self._exporting:
            self._show_busy("파일을 읽는 중입니다", 0, self._page_count)

    def _on_page(self, index, picture, found, text, status):
        if self._path is None:
            return
        first = not self._pages
        self._pages[index] = {"picture": picture, "status": status, "text": text}
        self._page_count = max(self._page_count, index + 1)
        self.marks.page_sizes[index] = (picture.width, picture.height)
        for item in found:
            self.marks.add_found(index, tuple(item["rect"]), item["kind"], bool(item["sure"]), item.get("text", ""))
        if first:
            self.current_page = index
            self._show_review()
            self._fit_width()
        elif index == self.current_page:
            self._refresh()
        else:
            self._fill_tree()              # 보고 있는 쪽의 캔버스(끌던 동작·고른 상자)는 건드리지 않는다
            self._sync_buttons()

    def _on_read_finished(self):
        self._reading = False
        self._read_done = True
        if self.stack.currentWidget() is self.review_page:
            self._fill_tree()
            self._sync_buttons()

    def _on_export_progress(self, page):
        if self._exporting:
            self._show_busy("가린 파일을 저장하는 중입니다", page + 1, self._page_count)

    def _on_exported(self, path):
        self._exporting = False
        summary = self.marks.summary()
        self.summary_label.setText(" · ".join(f"{LABELS.get(kind, kind)} {count}" for kind, count in summary.items()))
        self._hide_ask()
        self._saved_path = Path(path)
        self._saved_folder = self._saved_path.parent
        self.path_label.setText(f"{path}\n원본은 그대로 두었습니다. 촬영 위치·작성자 같은 숨은 정보도 넣지 않았습니다.")
        leftover = self.marks.unmasked_maybe()
        self.leftover_label.setText(f"가리지 않고 남긴 '확인 필요' {leftover}곳이 있습니다.")
        self.leftover_label.setVisible(leftover > 0)
        unread = [str(index + 1) for index in sorted(self._pages) if self._pages[index]["status"] == "unread"]
        self.unread_label.setText("자동으로 읽지 못한 쪽: " + ", ".join(unread))
        self.unread_label.setVisible(bool(unread))
        self.stack.setCurrentWidget(self.done_page)
        self.another_button.setFocus(Qt.OtherFocusReason)

    def _on_failed(self, message, fatal):
        if fatal:
            self.hide_owned_popups()
            self._clear()
            self._show_drop(message)
            return
        self._exporting = False
        self._message = message
        self._show_review()

    # ── 화면 바꾸기 ──
    def _show_drop(self, notice):
        self._hide_ask()
        self.drop_notice.setText(notice)
        self.drop_notice.setVisible(bool(notice))
        self.stack.setCurrentWidget(self.drop_page)
        self.choose_button.setFocus(Qt.OtherFocusReason)

    def _show_busy(self, text, value, total):
        self.busy_label.setText(text if not total else f"{text} ({value} / {total}쪽)")
        self.progress.setRange(0, total)       # total이 0이면 움직이는 막대
        self.progress.setValue(value)
        self.stack.setCurrentWidget(self.busy_page)

    def _show_review(self):
        self.stack.setCurrentWidget(self.review_page)
        self._refresh()

    def _cancel_busy(self):
        if self._exporting:
            self.cancel_work()
        else:
            self.shutdown()

    def _show_page(self, index):
        if 0 <= index < max(1, self._page_count) and index != self.current_page:
            self._hide_ask()               # 내보내기 전 알림의 '안 본 쪽'이 바뀐다
            self.current_page = index
            self.canvas.select(None)
            self._refresh()

    def _page_key(self, step):
        """PageDown·PageUp: 쪽 안을 한 화면씩 옮기고, 끝에 닿았으면 다음·이전 쪽으로 간다."""
        self.page_box.interpretText()      # 적다 만 쪽 번호를 먼저 확정한다(그 쪽에서 출발한다)
        bar = self.scroll.verticalScrollBar()
        if step > 0 and bar.value() < bar.maximum():
            bar.setValue(bar.value() + bar.pageStep())
        elif step < 0 and bar.value() > bar.minimum():
            bar.setValue(bar.value() - bar.pageStep())
        elif 0 <= self.current_page + step < self._page_count:
            self._show_page(self.current_page + step)
            bar.setValue(bar.minimum() if step > 0 else bar.maximum())
            if step < 0:                   # 앞 쪽의 높이가 다르면 스크롤 범위는 배치가 끝난 뒤에 바뀐다
                QTimer.singleShot(0, self, lambda: bar.setValue(bar.maximum()))

    def _set_zoom(self, factor):
        self.canvas.set_zoom(factor)
        self._show_zoom()

    def _fit_width(self):
        self.canvas.fit_width(max(100, self.surface.width() - LIST_WIDTH - 44))
        self._show_zoom()

    def _show_zoom(self):
        self.zoom_label.setText(f"{round(self.canvas.zoom() * 100)}%")

    def _refresh(self):
        """지금 쪽의 그림·상자·목록·단추를 기록에 맞춘다."""
        page = self._pages.get(self.current_page)
        picture = self._page_image(self.current_page)
        if page is not None and picture is not None and not picture.isNull():
            self._seen.add(self.current_page)          # 그림을 실제로 띄운 쪽만 '본 쪽'이다
        self.canvas.set_page(picture, self.marks.visible(self.current_page))
        notice = READING_TEXT if page is None else UNREAD_TEXT if page["status"] == "unread" else ""
        self.page_notice.setText(notice)
        self.page_notice.setVisible(bool(notice))
        named = [item for item in self._hidden if item in ("입력란", "주석")]
        notes = ([HIDDEN_TEXT.format(what="·".join(named))] if named else []) + ([UNCHECKED_TEXT] if "확인 못 한 부분" in self._hidden else [])
        self.hidden_label.setText(" ".join(notes))
        self.hidden_label.setVisible(bool(notes))
        self.page_box.blockSignals(True)
        self.page_box.setRange(1, max(1, self._page_count))
        self.page_box.setValue(self.current_page + 1)
        self.page_box.blockSignals(False)
        self.page_label.setText(f"/ {max(1, self._page_count)}쪽")
        self._show_zoom()
        self._fill_tree()
        self._sync_list_to_canvas()
        self._sync_buttons()

    def _sync_buttons(self):
        masked = sum(self.marks.summary().values())
        total = sum(len(self.marks.visible(index)) for index in self._pages)
        self.count_label.setText(f"가림 {masked} / {total}")
        settled = self._read_done and self._all_pages_arrived()
        self.export_button.setEnabled(settled and masked > 0 and not self._exporting)
        self.export_button.setToolTip("" if settled else AFTER_READING_TEXT)
        if not settled:
            progress = READING_MORE_TEXT.format(done=len(self._pages), total=max(self._page_count, len(self._pages)))
        else:
            unseen = self._unseen_pages()
            progress = UNSEEN_TEXT.format(count=len(unseen)) if unseen else ""
        self.progress_label.setText(progress)
        self.progress_label.setVisible(bool(progress))
        self.folder_button.setToolTip(f"저장할 폴더: {self.output_directory}" if self.output_directory else "")
        self.undo_button.setEnabled(self.marks.can_undo())
        self.prev_button.setEnabled(self.current_page > 0)
        self.next_button.setEnabled(self.current_page < self._page_count - 1)
        self.page_box.setEnabled(self._page_count > 1)
        # 문서 전체에 거는 동작은 다 읽은 뒤에만: 읽는 중에 누르면 아직 오지 않은 쪽이 빠진 채 '다 가렸다'고 믿게 된다
        mark = self._selected_mark()
        self.mask_all_button.setEnabled(settled)
        self.same_text_button.setEnabled(settled and mark is not None and bool(mark.text.strip()))
        for button in (self.mask_all_button, self.same_text_button):
            button.setToolTip("" if settled else AFTER_READING_TEXT)
        chosen = mark
        self.style_box.setVisible(chosen is not None and chosen.kind == "FACE")
        if chosen is not None:
            self.style_mosaic_button.setChecked(chosen.style == "mosaic")
            self.style_black_button.setChecked(chosen.style == "black")
        message = self._message or (NOTHING_MASKED_TEXT if settled and masked == 0 else "")
        self.review_message.setText(message)
        self.review_message.setVisible(bool(message))

    # ── 목록 ──
    def _groups(self):
        """목록 구성: [((종류, 확실), 제목, 켜짐, [상자…])]. 처음 나온 순서. 꺼 둔 묶음은 머리만 남는다."""
        members = {}
        for mark in self.marks.all():
            if mark.page in self._pages:
                members.setdefault((mark.kind, mark.sure), []).append(mark)
        groups = []
        for (kind, sure), marks in sorted(members.items(), key=lambda item: item[1][0].id):
            label = LABELS.get(kind, kind)
            enabled = self.marks.group_enabled(kind, sure)
            groups.append(((kind, sure), f"{label if sure else '확인 필요 · ' + label} {len(marks)}", enabled, marks if enabled else []))
        return groups

    def _item_text(self, mark):
        text = mark.text.strip() or ("얼굴" if mark.kind == "FACE" else "직접 그린 곳")
        return f"{mark.page + 1}쪽 · {text}" if self._page_count > 1 else text

    def _fill_tree(self):
        """목록을 기록에 맞춘다. 있던 줄은 그대로 두고 덧붙이기만 해서, 뒤에서 쪽이 도착해도 고른 줄이 풀리지 않는다."""
        tree = self.found_tree
        groups = self._groups()
        self._filling = True
        try:
            keys = [key for key, *_ in groups]
            for index in reversed(range(tree.topLevelItemCount())):         # 없어진 묶음을 지운다
                if tree.topLevelItem(index).data(0, Qt.UserRole) not in keys:
                    tree.takeTopLevelItem(index)
            existing = {tree.topLevelItem(index).data(0, Qt.UserRole): tree.topLevelItem(index) for index in range(tree.topLevelItemCount())}
            for position, (key, title, enabled, marks) in enumerate(groups):
                group = existing.get(key)
                if group is None:
                    group = QTreeWidgetItem()
                    group.setData(0, Qt.UserRole, key)
                    group.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                    bold = QFont(self.font())
                    bold.setBold(True)
                    group.setFont(0, bold)
                    tree.insertTopLevelItem(position, group)
                group.setText(0, title)
                group.setCheckState(0, Qt.Checked if enabled else Qt.Unchecked)
                wanted = [mark.id for mark in marks]
                current = [group.child(n).data(0, Qt.UserRole) for n in range(group.childCount())]
                if current != wanted[:len(current)]:
                    group.takeChildren()                                    # 지워지거나 순서가 바뀐 경우에만 새로 만든다
                    current = []
                for mark in marks[len(current):]:
                    child = QTreeWidgetItem(group)
                    child.setData(0, Qt.UserRole, mark.id)
                for n, mark in enumerate(marks):
                    child = group.child(n)
                    child.setText(0, self._item_text(mark))
                    font = QFont(self.font())
                    font.setPixelSize(12)
                    font.setStrikeOut(mark.masked)
                    child.setFont(0, font)
                    child.setForeground(0, QColor("#9299A4" if mark.masked else "#292C33"))
                group.setExpanded(True)
        finally:
            self._filling = False

    def _selected_mark(self):
        """고른 상자. 그림에서 누르든 목록에서 고르든 하나로 맞춘다."""
        chosen = self.canvas.selected()
        return None if chosen is None else self.marks.get(chosen)

    def _row_mark(self, item):
        if item is None or item.parent() is None:
            return None
        return self.marks.get(item.data(0, Qt.UserRole))

    def _row_of(self, mark_id):
        tree = self.found_tree
        for index in range(tree.topLevelItemCount()):
            group = tree.topLevelItem(index)
            for n in range(group.childCount()):
                if group.child(n).data(0, Qt.UserRole) == mark_id:
                    return group.child(n)
        return None

    def _sync_list_to_canvas(self):
        """목록의 현재 줄을 그림에서 고른 상자에 맞춘다(고른 것이 없으면 현재 줄을 비운다)."""
        if self._syncing:
            return
        chosen = self.canvas.selected()
        row = None if chosen is None else self._row_of(chosen)
        if row is self.found_tree.currentItem():
            return
        self._syncing = True
        try:
            if row is None:
                self.found_tree.setCurrentIndex(QModelIndex())
            else:
                self.found_tree.setCurrentItem(row)
        finally:
            self._syncing = False

    def _select_from_list(self, item):
        """목록 줄을 고르면 그 쪽으로 가서 상자를 고르고 보여 준다. 가림은 바꾸지 않는다."""
        if self._syncing:
            return
        mark = self._row_mark(item)
        if mark is None:
            if item is not None and self.canvas.selected() is not None:
                self._syncing = True           # 묶음 머리로 옮겼다: 고른 상자를 풀어 단추가 엉뚱한 상자에 걸리지 않게
                try:
                    self.canvas.select(None)
                finally:
                    self._syncing = False
            return
        self._syncing = True
        try:
            if mark.page != self.current_page:
                self._hide_ask()
                self.current_page = mark.page
                self._refresh()
            self.canvas.select(mark.id)
            self.canvas.center_on(mark.id)
        finally:
            self._syncing = False
        self._sync_list_to_canvas()                # 쪽을 옮기며 목록을 새로 만들었으면 현재 줄을 다시 잡는다
        self._sync_buttons()

    def _on_item_clicked(self, item, _column):
        self._select_from_list(item)

    def _on_current_item(self, current, _previous):
        if not self._filling:
            self._select_from_list(current)        # 화살표로 줄을 옮겨도 그 자리를 보여 준다
        self._sync_buttons()

    def _on_item_double_clicked(self, item, _column):
        mark = self._row_mark(item)
        if mark is not None:
            self._toggle(mark.id)

    def _on_item_changed(self, item, _column):
        if self._filling or item.parent() is not None:
            return
        kind, sure = item.data(0, Qt.UserRole)
        self.marks.set_group_enabled(kind, sure, item.checkState(0) == Qt.Checked)
        self._changed()

    # ── 고치기 ──
    def _changed(self):
        self._message = ""
        self._hide_ask()                   # 내보내기 전 알림의 수가 바뀐다
        self._refresh()

    def _toggle(self, mark_id):
        mark = self.marks.get(mark_id)
        if mark is None:
            return
        self.marks.toggle(mark_id)
        if mark.page != self.current_page:
            self.current_page = mark.page
        self._changed()
        self.canvas.select(mark_id)
        self.canvas.center_on(mark_id)

    def _move(self, mark_id, rect):
        self.marks.set_rect(mark_id, rect)
        self._changed()

    def _draw(self, rect):
        self.marks.draw(self.current_page, rect)
        self._changed()

    def _remove(self, mark_id):
        self.marks.remove(mark_id)
        self._changed()

    def _mask_all(self):
        self.marks.mask_all_sure()
        self._changed()

    def _undo(self):
        if self.marks.undo():
            self._changed()

    def _set_style(self, style):
        chosen = self.canvas.selected()
        if chosen is not None:
            self.marks.set_style(chosen, style)
            self._changed()
            self.canvas.select(chosen)

    def _on_selection(self, _mark_id):
        self._sync_list_to_canvas()
        self._sync_buttons()

    def _mask_same_text(self):
        """고른 상자와 같은 글자를 읽은 글 전체에서 찾아 가린다(모델이 놓친 자리, 다른 쪽, 띄어 쓴 것까지)."""
        mark = self._selected_mark()
        if mark is None or not mark.text.strip():
            return
        rects_by_page = {mark.page: [mark.rect]}
        for index, page in self._pages.items():
            if page["text"] is None:
                continue
            for start, end in textmap.find_all(page["text"], mark.text):
                rects_by_page.setdefault(index, []).extend(textmap.span_rects(page["text"], start, end))
        self.marks.mask_many(rects_by_page, mark.kind, mark.text)
        self._changed()

    # ── 내보내기 ──
    def _unseen_pages(self):
        return [index for index in range(self._page_count) if index not in self._seen]

    def _export(self, confirmed=False):
        if not self.export_button.isEnabled():
            return
        marks = [mark for _, found in sorted(self.marks.masked_by_page().items()) for mark in found]
        if not marks or self._path is None or self._exporting:
            return
        unseen, leftover = self._unseen_pages(), self.marks.unmasked_maybe()
        if not confirmed and (unseen or leftover):
            parts = []
            if unseen:
                listed = ", ".join(str(index + 1) for index in unseen[:UNSEEN_LISTED])
                more = f" 외 {len(unseen) - UNSEEN_LISTED}쪽" if len(unseen) > UNSEEN_LISTED else ""
                parts.append(f"아직 보지 않은 쪽: {listed}{more}")
            if leftover:
                parts.append(f"가리지 않은 '확인 필요' {leftover}곳")
            back = ("안 본 쪽 보기", lambda: self._show_page(unseen[0])) if unseen else ("돌아가기", None)
            self._ask(EXPORT_ASK_TEXT.format(what=" · ".join(parts)), "그래도 내보내기", back[0],
                      lambda: self._export(confirmed=True), back[1])
            return
        self._hide_ask()
        self._exporting = True
        self._message = ""
        # runner가 그 자리에서 실패를 알릴 수 있다(쓸 수 없는 폴더). 화면을 먼저 바꿔야 실패 뒤의 확인 화면이 덮이지 않는다
        self._show_busy("가린 파일을 저장하는 중입니다", 0, self._page_count)
        self._runner.export(marks, self.output_directory or self._path.parent)

    def _open_folder(self):
        if self._saved_folder is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._saved_folder)))

    def _open_result(self):
        """가린 결과 파일을 기본 프로그램으로 연다(원본이 아니다)."""
        if self._saved_path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._saved_path)))

    # ── 알림 줄 ──
    def _ask(self, text, yes_text, no_text, on_yes, on_no=None):
        # 적다 만 쪽 번호를 먼저 확정한다: 알림 단추로 포커스가 옮겨 가며 확정되면 쪽이 바뀌어 방금 띄운 알림을 거둔다
        self.page_box.interpretText()
        self.ask_label.setText(text)
        self.ask_yes_button.setText(yes_text)
        self.ask_no_button.setText(no_text)
        self._ask_yes, self._ask_no = on_yes, on_no
        self.ask_bar.show()
        self.ask_no_button.setFocus(Qt.OtherFocusReason)       # 기본은 되돌아가는 쪽

    def _answer(self, yes):
        action = self._ask_yes if yes else self._ask_no
        self._hide_ask()
        if action is not None:
            action()

    def _hide_ask(self):
        self._ask_yes = self._ask_no = None
        self.ask_bar.hide()

    # ── 닫기 ──
    def _needs_close_ask(self):
        """읽은 문서를 보고 고치는 중(또는 내보내는 중)이면 닫기 전에 묻는다. 저장을 마친 끝 화면은 묻지 않는다."""
        return self._path is not None and (self._exporting or self.stack.currentWidget() is self.review_page)

    def _request_close(self):
        """제목 줄의 닫기 단추."""
        if self._needs_close_ask():
            self._ask_close()
        else:
            self.close()

    def _ask_close(self):
        # 내보내는 중에 '닫지 않기'를 고르면 저장은 그대로 이어 간다(그 뒤 끝 화면이 나온다)
        self._ask(CLOSE_ASK_TEXT, "닫기", "계속 저장하기" if self._exporting else "계속 고치기", self._close_now)

    def _close_now(self):
        self._closing = True
        try:
            self.close()
        finally:
            self._closing = False

    # ── 창 동작 ──
    def eventFilter(self, watched, event):
        if event.type() == QEvent.KeyPress and isinstance(watched, QAbstractButton) and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not event.isAutoRepeat():
                watched.click()
            return True
        if watched is self.found_tree and event.type() in (QEvent.KeyPress, QEvent.ShortcutOverride) and event.matches(QKeySequence.Copy):
            event.accept()             # 목록의 판독 글자(가린 줄 포함)를 클립보드에 넣지 않는다
            return True
        if (watched is self.found_tree and event.type() == QEvent.KeyPress
                and event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter)):
            mark = self._row_mark(self.found_tree.currentItem())
            if mark is not None:       # 상자 줄: 가리고 풀기(묶음 머리의 Space는 그대로 켜고 끄기)
                if not event.isAutoRepeat():
                    self._toggle(mark.id)
                return True
        if watched is self.scroll.viewport() and event.type() == QEvent.Wheel and event.modifiers() & Qt.ControlModifier:
            self._set_zoom(self.canvas.zoom() * (ZOOM_STEP if event.angleDelta().y() > 0 else 1 / ZOOM_STEP))
            return True
        if watched is self.title_bar:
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

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Undo) and self.stack.currentWidget() is self.review_page:
            self._undo()
            event.accept()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        """사용자가 닫으면 worker를 끝내고 읽은 것·고친 것을 버린다.
        Alt+F4처럼 OS가 보낸 닫기는 보고 고치던 문서가 있으면 먼저 묻는다. 코드가 부른 닫기는 묻지 않는다."""
        if event.spontaneous() and not self._closing and self._needs_close_ask():
            event.ignore()
            self._ask_close()
            return
        self.shutdown()
        super().closeEvent(event)
