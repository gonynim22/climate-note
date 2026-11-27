"""미니게임 「정부대전 2026」 창. 화면 흐름은 Qt 없는 flow.Game이, 그림은 render.GamePainter가 맡고 여기서는
키·시간·그리기·수명·저장 파일 쓰기만 다룬다.

- 게임 화면은 224×126 도트를 기기 픽셀 정수배(dot_scale)로 키운다. 글자는 키운 뒤 시스템 글꼴로 그린다.
- 규칙은 flow.Game.tick_rate(겨루는 화면 초당 48틱, 나머지 60틱, 2026-11-18 빠르기 설계)로 흐른다. 타이머가 늦게 와도
  한 번에 MAX_CATCH_UP 틱까지만 따라잡는다.
- 타이머는 창이 보이고 활성이고 움직이는 화면(멈춤·기술표·안내가 아닌 화면)일 때만 돈다. 비활성·숨김이면 누른
  키를 잊고, 겨루는 중이면 멈춤 메뉴로 간다.
- 한글 입력 상태에서도 글자 키가 되도록 게임 화면은 입력기를 끄고, 키 값이 다르면 가상 키 코드로 본다.
- 저장은 <앱 데이터>/ministry_fighter/의 저장 파일(savefile)뿐이다. 창을 만들 때 한 번 읽고, 흐름이 저장 시점에
  부른다. 숨김·잠금·종료(cancel_work) 때도 바뀐 것이 있으면 쓴다. 닫은(shutdown) 뒤에는 쓰지 않는다.
  일정 DB·설정에 손대지 않는다.
- 음악(음악 설계 7·8절): 화면이 바뀔 때마다 sound.Music.follow(cues가 고른 곡, 저장의 music, 보이고 활성인가, 멈춤 메뉴인가 —
  멈춤 메뉴·기술표는 일시정지).
  초점을 잃으면 일시정지, 숨김·잠금·트레이·닫기는 장치를 닫고(다시 보이면 처음부터), shutdown·discard는 음악을 끝낸다.
  M 키(한글 입력 상태의 가상 키 0x4D도)는 어느 화면에서나 켬·끔이다.
- 배포 창은 오프닝부터 시작한다(start="opening", 오프닝 설계 7절): 창이 보일 때 flow.Game.show, 숨을 때
  flow.Game.hidden을 부르고, 게임 화면 클릭은 건너뛰기다(활성화 직후 ACTIVATE_GRACE초 안의 누름은 활성화 클릭이라
  넘기지 않는다). start="title"(오프닝 없이 제목)·"match"(1대1)·"ending"(captain의 엔딩을 다시 보기로)은 개발 미리보기·시험
  전용이다.
- 근무시간 잠금(2026-11-20 설계): 등록부가 넘긴 work_hours(지금 playtime.PlayStatus를 돌려주는 함수)가 있으면, 보이는
  동안 늦어도 WORK_POLL_MS마다(다음 알림·닫힘이 더 가까우면 그때) 본다. 닫히기 5분 전이면 화면 위 띠를 한 번
  띄우고 아래 띠에 닫힐 시각을 남기며, 닫힐 시각이면 숨김 경로(멈춤·저장)로 닫는다. 개발 도구·시험이 직접 만든 창은
  work_hours가 없어 막히지 않는다.
"""
from collections.abc import Callable
import ctypes
import logging
import math
from pathlib import Path
import sys
import time

from PySide6.QtCore import QEvent, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QKeyEvent, QPainter
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ministry_fighter import content as game_content
from ministry_fighter import ending as game_ending
from ministry_fighter import opening as game_opening
from ministry_fighter import prologue as game_prologue
from ministry_fighter import cues, inputs, keymap, labels, playtime, render, savefile, sound, view_math
from ministry_fighter import progress as progress_store
from ministry_fighter.content import ContentError
from ministry_fighter.flow import AGAIN_DELAY, Game  # noqa: F401 (AGAIN_DELAY: 시험이 창 이름으로 본다)
from ministry_fighter.progress import Progress, ProgressError
import security
from app_paths import resource_root
from ui_mini_app_frame import FRAME_SURFACE, MiniAppTitleBar

_logger = logging.getLogger("app_error")

TITLE = "정부대전 2026"
BAR_HEIGHT, SHADOW_MARGIN = 34, 24
FRAME_MS, TICKS_PER_SECOND, MAX_CATCH_UP = 16, 60, 5
MUSIC_POLL_MS = 50             # 곡을 굽는 동안 다 됐는지 보는 간격(밀리초)
WORK_POLL_MS = 30_000          # 근무시간을 다시 보는 간격(밀리초). 다음 알림·닫힘이 더 가까우면 그때 본다
WORK_MIN_MS = 250              # 타이머가 조금 일찍 와도 너무 잦게 돌지 않게
BANNER_MS = 5000               # 닫히기 5분 전 화면 위 띠가 머무는 시간(밀리초)
BANNER_TOP = 0.22              # 그 띠의 위치(게임 화면 높이에 대한 비율, 위 HUD 바로 아래)
ACTIVATE_GRACE = 0.25          # 창이 활성화된 뒤 이만큼(초) 안의 게임 화면 누름은 활성화 클릭이다(건너뛰지 않는다)
MENU_TITLE, MENU_RESUME, MENU_MOVES, MENU_RESTART = (labels.MENU_TITLE, labels.MENU_RESUME, labels.MENU_MOVES,
                                                     labels.MENU_RESTART)
MENU_LEVEL = labels.MENU_LEVEL
MENU_HINT, MOVES_HINT, NOTICE_CONTENT = labels.MENU_HINT, labels.MOVES_HINT, labels.NOTICE_CONTENT
_ARROWS = {1: "↙", 2: "↓", 3: "↘", 4: "←", 6: "→", 7: "↖", 8: "↑", 9: "↗"}
_BACKDROP = "#eef3f8"

# 기본 배치(2026-11-13 사용자 결정): 방향키로 움직이고 윗줄 A·S가 몸 약·강, 아랫줄 Z·X가 장비 약·강이다. 2026-11-27부터
# 설정의 조작키 화면에서 여덟 동작의 키를 바꾼다(keymap, 저장 progress.keys). Esc·Enter·M은 고정.
# 키는 Windows 가상 키 코드로 가른다: 한글 입력 상태에서는 글자 키가 다른 키 값으로 오지만 가상 키 코드는 그대로다.
# 가상 키가 없는 이벤트(시험·다른 플랫폼)는 Qt 키 값을 가상 키로 바꾼다(글자·숫자·스페이스는 같은 수).
def _qt(key) -> int:
    return int(key.value if hasattr(key, "value") else key)


_QT_TO_VK = {_qt(Qt.Key_Up): keymap.UP, _qt(Qt.Key_Down): keymap.DOWN, _qt(Qt.Key_Left): keymap.LEFT,
             _qt(Qt.Key_Right): keymap.RIGHT, _qt(Qt.Key_Return): keymap.ENTER, _qt(Qt.Key_Enter): keymap.ENTER,
             _qt(Qt.Key_Escape): keymap.ESC}

STYLE = f"""
    QWidget#ministryFighterSurface {{ background:{FRAME_SURFACE}; border-radius:16px; }}
    QWidget#ministryFighterBar {{ background:#f3f5f9; border-top:1px solid #d8dde6;
        border-bottom-left-radius:16px; border-bottom-right-radius:16px; }}
    QLabel#ministryFighterKeys {{ color:#2b3a55; font-size:12px; background:transparent; }}
    QLabel#ministryFighterStatus {{ color:#1d4ed8; font-size:12px; background:transparent; }}
    QLabel#ministryFighterWorkBanner {{ background:rgba(23, 43, 77, 220); color:#ffffff; font-size:13px;
        font-weight:bold; border-radius:8px; padding:6px 14px; }}
"""


def _key_id(event: QKeyEvent) -> int:
    """물리 키를 가르는 값(누름과 뗌이 같은 값으로 온다)."""
    return event.nativeScanCode() or event.nativeVirtualKey() or int(event.key())


def event_key(event: QKeyEvent) -> int:
    """이벤트의 Windows 가상 키 코드(없으면 Qt 키 값에서)."""
    native = event.nativeVirtualKey()
    if native:
        return native
    code = int(event.key())
    return _QT_TO_VK.get(code, code)


def key_action(event: QKeyEvent, bindings=keymap.DEFAULT, keys_screen: bool = False) -> str | None:
    """키 → 동작: 고정 키(Esc·Enter·M) → 조작키 화면이면 방향키 → 지금 배치(bindings)."""
    return keymap.resolve(event_key(event), bindings, keys_screen)


def motion_allowed() -> bool:
    """Windows '애니메이션 효과'(SystemParametersInfoW 0x1042)가 켜져 있으면 True. 읽지 못하거나 Windows가 아니면 True.

    무대의 꾸밈 움직임(물결·흐르는 구름·숫자)을 멈출지 정한다(무대 설계 8절). 기후노트 ui_holiday_decor.motion_allowed와
    같은 방식이지만 게임 폴더는 앱 모듈을 import하지 않으므로 따로 둔다.
    """
    if sys.platform != "win32":
        return True
    try:
        flag = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(flag), 0)
    except (AttributeError, OSError):
        return True
    return bool(flag.value) if ok else True


class _View(QWidget):
    """게임 화면. 키 입력은 무시해 창으로 넘긴다."""

    def __init__(self, owner):
        super().__init__(owner)
        self._owner = owner
        self.setAttribute(Qt.WA_InputMethodEnabled, False)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.StrongFocus)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._owner.click()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        owner = self._owner
        if abs(self.devicePixelRatioF() - owner.fit_dpr) > 0.01:
            owner.schedule_refit()              # 다른 배율의 화면으로 옮겨졌다: 맞춘 배율로 그리고 곧 다시 맞춘다
        image = owner.frame_image()
        image.setDevicePixelRatio(owner.fit_dpr)
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), QColor(_BACKDROP))
            painter.drawImage(0, 0, image)
        finally:
            painter.end()


def _work_wait_ms(state: playtime.PlayStatus) -> int:
    """다음 근무시간 확인까지(밀리초): 늦어도 WORK_POLL_MS, 알림 시각이나 닫힐 시각이 더 가까우면 그때."""
    wait = WORK_POLL_MS
    if state.closes_at is not None:
        target = state.closes_at if state.warning_due else state.closes_at - playtime.WARN_BEFORE
        wait = min(wait, int((target - state.now).total_seconds() * 1000))
    return max(WORK_MIN_MS, wait)


class MinistryFighterWindow(QWidget):
    def __init__(self, parent=None, *, content_folder: Path | None = None, save_folder: Path | None = None,
                 start: str = "opening", player: str = "climate", rival: str = "climate", opponent: str = "stand",
                 level: str = "normal", show_input: bool = False, arena: str | None = None,
                 captain: str = "climate", hd: bool = True,
                 work_hours: Callable[[], playtime.PlayStatus] | None = None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("ministryFighter")
        self.setWindowTitle(f"{TITLE} · 기후노트")
        self.setAccessibleName(TITLE)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.content_folder = Path(content_folder) if content_folder is not None else game_content.data_folder()
        self.save_folder = (Path(save_folder) if save_folder is not None
                            else Path(security.APP_DIR) / savefile.SUBFOLDER)
        self.show_input = show_input                # 개발 미리보기 전용: 최근 입력과 인식된 기술을 아래 띠에 보인다
        self._hd = hd                               # 대전 캐릭터를 새 그림 시트로(기본, 2026-11-18). 거짓이면 옛 도트(미리보기 --dots)
        self._down: dict = {}                    # 동작 → 지금 눌린 물리 키(방향키와 숫자판 화살표처럼 둘일 수 있다)
        self._pressed_as: dict = {}           # 물리 키 → 누를 때의 동작(뗄 때 그 동작으로)
        self.dot_scale = 3
        self.fit_dpr = 1.0                          # dot_scale을 정할 때 쓴 화면 배율(그릴 때도 이 값을 쓴다)
        self._trail: list[str] = []
        self._seen_move = None
        self._move_name = ""
        self._last_direction = 5
        self._save_failed = False
        self._refit_pending = False
        self._screen_signal = None
        self._active = False
        self._activated_at = 0.0                 # 마지막 WindowActivate 시각(time.perf_counter)
        self._closed = False
        self._placed = False
        self._drag_origin = None
        self._last_time: float | None = None
        self._carry = 0.0
        self._work_hours = work_hours               # 근무시간 잠금(등록부만 넘긴다). None이면 보지 않는다
        self._work_closing = None                   # 5분 안에 닫히는 시각(아래 띠에 남긴다)
        self._warned_for = None                     # 화면 위 띠를 이미 띄운 닫힘 시각(한 번만)
        self._work_timer = QTimer(self)
        self._work_timer.setSingleShot(True)
        self._work_timer.timeout.connect(self._check_work_hours)
        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.setInterval(BANNER_MS)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._on_timer)
        # 음악(음악 설계 7·8절): 화면이 바뀔 때마다 follow, 굽는 동안은 짧은 타이머가 거둔다
        self.music = sound.Music(self.content_folder / "music")
        self._music_timer = QTimer(self)
        self._music_timer.setInterval(MUSIC_POLL_MS)
        self._music_timer.timeout.connect(self._poll_music)
        self.music.startup_check()
        self.effects = sound.Effects()           # 효과음(효과음 설계 4.5절): 만들 때 굽고 화면 갱신마다 판의 소리를 넘긴다
        self.effects.start()
        self._build()
        self._motion = motion_allowed()            # Windows '애니메이션 효과'(무대의 꾸밈 움직임). 다시 보일 때 다시 읽는다
        self._load(start, player, rival, opponent, level, arena, captain)

    # ── 화면 구성 ──
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN)
        self.surface = QWidget(self)
        self.surface.setObjectName("ministryFighterSurface")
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
        self.title_bar = MiniAppTitleBar(TITLE, resource_root() / "ministry_fighter" / "icon.png", self.close,
                                         self.surface)                     # 주머니와 같은 아이콘(사용자 선택)
        self.title_bar.close_button.setToolTip("닫기")  # Esc는 멈춤 메뉴다
        self.title_bar.close_button.setFocusPolicy(Qt.NoFocus)  # Tab으로 닫기 버튼에 가면 방향키·Space가 먹힌다
        self.title_bar.installEventFilter(self)
        self.title_bar.title_label.installEventFilter(self)
        layout.addWidget(self.title_bar)
        self.view = _View(self)
        layout.addWidget(self.view, 0, Qt.AlignHCenter)
        self.work_banner = QLabel("", self.view)            # 닫히기 5분 전 알림(게임 화면 위, 근무시간 잠금)
        self.work_banner.setObjectName("ministryFighterWorkBanner")
        self.work_banner.setAlignment(Qt.AlignCenter)
        self.work_banner.hide()
        self._banner_timer.timeout.connect(self.work_banner.hide)
        bar = QWidget(self.surface)
        bar.setObjectName("ministryFighterBar")
        bar.setAttribute(Qt.WA_StyledBackground)
        bar.setFixedHeight(BAR_HEIGHT)
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(14, 0, 14, 0)
        keys = QLabel(keymap.fill(labels.KEYS_HINT, keymap.DEFAULT), bar)     # 게임을 읽은 뒤 _show_status가 지금 키로
        self._keys_label = keys
        keys.setObjectName("ministryFighterKeys")
        self.status_label = QLabel("", bar)
        self.status_label.setObjectName("ministryFighterStatus")
        bar_layout.addWidget(keys)
        bar_layout.addStretch()
        bar_layout.addWidget(self.status_label)
        layout.addWidget(bar)
        self.setFocusProxy(self.view)
        self._apply_view_size()

    def _apply_view_size(self):
        k, dpr = self.dot_scale, self.fit_dpr
        self.view.setFixedSize(math.ceil(view_math.VIEW_W * k / dpr), math.ceil(view_math.VIEW_H * k / dpr))
        # 바깥 레이아웃은 surface의 옛 크기를 기억한다. 안쪽부터 다시 계산해 sizeHint가 새 크기를 내게 한다.
        self.surface.layout().invalidate()
        self.surface.layout().activate()
        self.surface.updateGeometry()
        self.layout().invalidate()
        self.layout().activate()

    # ── 자료·저장·흐름 ──
    def _load(self, start: str, player: str, rival: str, opponent: str, level: str, arena: str | None = None,
              captain: str = "climate"):
        try:
            edition = game_content.load_edition(self.content_folder)
        except ContentError as error:
            _logger.error("정부대전 자료 오류: %s건", len(error.problems))
            self.game, self._painter = Game(None, notice=labels.NOTICE_CONTENT), render.GamePainter(None)
            return
        self._opening = self._read_opening(edition)
        self._ending = self._read_ending(edition, self._opening)
        self._prologue = self._read_prologue(self._opening)
        self._plays_opening = start == "opening"
        self._painter = render.GamePainter(edition, self._opening, self._ending, prologue=self._prologue, hd=self._hd)
        self.game = self._open_save(edition)
        if start == "match":
            self.game.free_match(player, rival, opponent, level, arena=arena)
        elif start == "ending":
            self.game.preview_ending(captain)

    def _read_opening(self, edition):
        """오프닝 자료. 읽지 못하면 오류 로그 한 줄을 남기고 None(오프닝 없이 제목으로, 게임은 그대로 열린다)."""
        try:
            return game_opening.load_opening(self.content_folder, edition)
        except ContentError as error:
            _logger.error("정부대전 오프닝 자료 오류: %s건", len(error.problems))
            return None

    def _read_ending(self, edition, opening):
        """엔딩 자료(이름·대표색은 오프닝 출전 순서에서). 오프닝이 없으면 None, 읽지 못하면 오류 로그 한 줄을 남기고
        None(우승하면 바로 우승 화면, 게임은 그대로 열린다)."""
        if opening is None:
            return None
        try:
            return game_ending.load_ending(self.content_folder, edition, opening.roll_call)
        except ContentError as error:
            _logger.error("정부대전 엔딩 자료 오류: %s건", len(error.problems))
            return None

    def _read_prologue(self, opening):
        """첫판 이야기 자료(이름·대표색은 오프닝 출전 순서에서, 4판 대회·첫판 이야기 설계 6.5). 오프닝이 없으면 None, 읽지
        못하면 오류 로그 한 줄을 남기고 None(새 대회는 바로 1회전 대진 소개, 게임은 그대로 열린다)."""
        if opening is None:
            return None
        try:
            return game_prologue.load_prologue(self.content_folder, opening.roll_call)
        except ContentError as error:
            _logger.error("정부대전 첫판 이야기 자료 오류: %s건", len(error.problems))
            return None

    def _new_game(self, edition, progress=None, **options) -> Game:
        return Game(edition, progress, opening=self._opening, play_opening=self._plays_opening, ending=self._ending,
                    prologue=self._prologue, **options)

    def _open_save(self, edition) -> Game:
        """저장을 한 번 읽는다. 더 새로운 판이면 안내만(아무것도 쓰지 않는다), 읽지 못하면 안내 + 새로 시작."""
        loaded = savefile.read(self.save_folder)
        if loaded.status == "newer":
            return self._new_game(edition, notice=labels.NOTICE_NEWER)
        if loaded.status == "unreadable":
            return self._unreadable(edition)
        if loaded.status == "locked":           # 다른 프로그램이 잡고 있다: 옮기지도 쓰지도 않고 이번에는 저장 없이 논다
            return self._new_game(edition, notice=labels.NOTICE_LOCKED, on_fresh=lambda: True)
        progress = Progress()
        if loaded.status in ("ok", "recovered"):
            try:
                progress, dropped = progress_store.from_dict(loaded.data, tuple(edition.characters), edition.year,
                                                             tuple(edition.bosses))
            except ProgressError:
                return self._unreadable(edition)
            if dropped:
                _logger.error("정부대전 저장한 대회를 이 판에서 이어 갈 수 없어 버렸습니다")
        return self._new_game(edition, progress, save=self._write)

    def _unreadable(self, edition) -> Game:
        return self._new_game(edition, notice=labels.NOTICE_UNREADABLE, save=self._write, on_fresh=self._set_aside)

    def _set_aside(self) -> bool:
        """읽지 못한 저장을 지우지 않고 이름만 바꿔 남긴다. 옮기지 못하면 거짓."""
        try:
            savefile.quarantine(self.save_folder)
        except OSError as error:
            _logger.error("정부대전 읽지 못한 저장을 옮기지 못했습니다: %s", type(error).__name__)
            return False
        return True

    def _write(self, data: dict) -> bool:
        if self._closed:
            return False
        try:
            savefile.write(self.save_folder, data)
        except OSError as error:
            _logger.error("정부대전 저장 실패: %s", type(error).__name__)
            self._save_failed = True
            self._show_status()
            return False
        self._save_failed = False
        self._show_status()
        return True

    # ── 흐름에 넘기는 얇은 대리(창과 시험이 쓰던 이름) ──
    @property
    def mode(self) -> str:
        return self.game.mode

    @property
    def match(self):
        return self.game.match

    @property
    def keys(self) -> inputs.KeyState:
        return self.game.keys

    def menu_labels(self) -> list:
        return self.game.menu_labels()

    def menu_label(self) -> str:
        lines = self.menu_labels()
        return lines[self.game.menu_index] if lines else ""

    def restart(self) -> None:
        """1대1(개발 미리보기)을 등장 장면부터 다시."""
        if self._closed:
            return
        self.game.restart()
        self._trail, self._seen_move, self._move_name = [], None, ""
        self._refresh()

    # ── 선택형 미니앱 수명 규약(ui_main 공용 연결이 부른다) ──
    def show_near(self, anchor: QRect, available: QRect) -> None:
        if not self._placed:
            self.move(anchor.right() + 12, anchor.top())
            self._placed = True
        self.fit_to_screen(available)
        self.show()
        self.raise_()
        self.activateWindow()
        self.view.setFocus()

    def hide_owned_popups(self, *, restore: bool = False) -> None:
        """띄운 팝업이 없다. 규약을 맞추려고 둔다."""

    def cancel_work(self) -> None:
        """누른 키를 잊고 멈추고, 바뀐 것이 있으면 저장한다(숨김·잠금·트레이·종료 전)."""
        self._down.clear()
        self.game.lose_focus()
        self.game.save_now()
        self.timer.stop()
        self.view.update()

    def fit_to_screen(self, available: QRect | None = None) -> None:
        if available is None:
            screen = (QApplication.screenAt(self.frameGeometry().center()) or self.screen()
                      or QApplication.primaryScreen())
            if screen is None:
                return
            available = screen.availableGeometry()
        target = QApplication.screenAt(available.center()) or self.screen() or QApplication.primaryScreen()
        dpr = (target.devicePixelRatio() if target is not None else self.devicePixelRatioF()) or 1.0
        self.fit(available, dpr)

    def fit(self, available: QRect, dpr: float) -> None:
        """가용 화면과 배율에 맞춰 도트 배율·창 크기·자리를 정한다."""
        self.fit_dpr = dpr
        self._refit_pending = False
        chrome = self.title_bar.height() + BAR_HEIGHT
        natural_w, natural_h = view_math.VIEW_W * 3, chrome + view_math.VIEW_H * 3
        margin = min(SHADOW_MARGIN, max(0, (available.width() - natural_w) // 2),
                     max(0, (available.height() - natural_h) // 2))
        self.layout().setContentsMargins(margin, margin, margin, margin)
        shadow = self.surface.graphicsEffect()
        shadow.setBlurRadius(max(0, margin - 4))
        shadow.setOffset(0, min(4, margin))
        shadow.setEnabled(margin > 0)
        self.dot_scale = view_math.dot_scale(dpr, int((available.width() - 2 * margin) * dpr),
                                             int((available.height() - 2 * margin - chrome) * dpr))
        self._apply_view_size()
        hint = self.sizeHint()
        self.resize(min(hint.width(), available.width()), min(hint.height(), available.height()))
        self.move(max(available.left(), min(self.x(), available.right() + 1 - self.width())),
                  max(available.top(), min(self.y(), available.bottom() + 1 - self.height())))
        self.view.update()

    def schedule_refit(self) -> None:
        """화면(배율)이 바뀐 뒤 한 번 다시 맞춘다."""
        if not self._refit_pending and not self._closed:
            self._refit_pending = True
            QTimer.singleShot(0, self._refit)

    def _refit(self):
        if self._refit_pending and self.isVisible() and not self._closed:
            self.fit_to_screen()
        self._refit_pending = False

    def shutdown(self) -> None:
        if self._closed:
            return
        self.cancel_work()
        self._closed = True
        self.timer.stop()
        self._work_timer.stop()
        self._end_music()

    def discard(self) -> None:
        """데이터 초기화 성공: 저장하지 않고 폐기한다(그 뒤 게임 저장을 지운다, 설계 9절). 다시 쓰지 않는다."""
        self._closed = True
        self._down.clear()
        self.timer.stop()
        self._work_timer.stop()
        self._end_music()

    def closeEvent(self, event):
        if not self._closed:
            self.cancel_work()
        self.music.stop()                       # 닫은 창은 다시 열 수 있다: 숨김처럼 멈추기만(끝은 shutdown·discard)
        self.effects.stop()
        super().closeEvent(event)

    # ── 입력 ──
    def press(self, action: str) -> None:
        if self._closed:
            return
        self.game.key_down(action)
        self._refresh()

    def click(self) -> None:
        """게임 화면을 눌렀다(오프닝 건너뛰기). 활성화 직후의 누름은 활성화 클릭이라 넘기지 않는다."""
        if self._closed or time.perf_counter() - self._activated_at < ACTIVATE_GRACE:
            return
        self.game.click()
        self._refresh()

    def release(self, action: str) -> None:
        if not self._closed:
            self.game.key_up(action)

    def _key_action(self, event) -> str | None:
        game = self.game
        return key_action(event, game.progress.keys, getattr(game, "keys_open", False))

    def keyPressEvent(self, event):
        if not self._closed and getattr(self.game, "binding", None) is not None:   # 조작키 화면이 새 키를 기다린다
            event.accept()
            if not event.isAutoRepeat():
                self.game.capture_key(event_key(event))
                self._refresh()                     # 멈춤 화면은 타이머가 서 있다: 바꾼 키·안내를 바로 그린다
            return
        action = self._key_action(event)
        if action is None:
            super().keyPressEvent(event)
            return
        event.accept()
        if not event.isAutoRepeat():                # 누르고 있을 때 오는 자동 반복은 새 입력이 아니다
            self._down.setdefault(action, set()).add(_key_id(event))
            self._pressed_as[_key_id(event)] = action
            self.press(action)

    def keyReleaseEvent(self, event):
        # 누를 때의 동작으로 뗀다(그새 조작키를 바꿨거나 조작키 화면을 열고 닫아도 단추가 눌린 채 남지 않게)
        action = self._pressed_as.pop(_key_id(event), None) if not event.isAutoRepeat() else None
        action = action or self._key_action(event)
        if action is None:
            super().keyReleaseEvent(event)
            return
        event.accept()
        if not event.isAutoRepeat():
            held = self._down.get(action, set())
            held.discard(_key_id(event))
            if not held:                            # 같은 동작의 다른 키를 아직 누르고 있으면 떼지 않는다
                self.release(action)

    def _lose_focus(self) -> None:
        """뗌 이벤트가 오지 않으니 누른 키를 모두 잊는다(겨루는 중이면 멈춤 메뉴)."""
        self._down.clear()
        self._pressed_as.clear()
        if not self._closed:
            self.game.lose_focus()
        self.timer.stop()
        self.view.update()

    # ── 시간 ──
    def advance(self, ticks: int = 1) -> None:
        """흐름을 ticks만큼 진행한다(타이머와 시험이 부른다)."""
        if self._closed:
            return
        for _ in range(ticks):
            self.game.tick()
            if self.show_input and self.game.mode == "fight" and self.game.match is not None:
                self._note_input(self.game.last_frame, self.game.match.fighters[0])
        self._refresh()

    def catch_up(self, elapsed: float) -> int:
        """지난 시간(초)만큼 지금 화면의 빠르기(game.tick_rate)로 틱을 진행하고 그 수를 돌려준다. 오래 멈췄다 와도
        MAX_CATCH_UP 틱까지만."""
        rate = self.game.tick_rate
        self._carry += elapsed
        ticks = int(self._carry * rate + 1e-9)
        if ticks > MAX_CATCH_UP:
            ticks, self._carry = MAX_CATCH_UP, 0.0
        else:
            self._carry -= ticks / rate
        if ticks:
            self.advance(ticks)
        return ticks

    def _on_timer(self):
        now = time.perf_counter()
        if self._last_time is not None:
            self.catch_up(now - self._last_time)
        self._last_time = now

    def _refresh(self) -> None:
        self._show_status()
        self.view.update()
        self._update_timer()
        self._follow_music()
        self._play_effects()

    # ── 음악 ──
    def _follow_music(self) -> None:
        """지금 화면의 곡을 튼다(켬·들림·멈춤 메뉴 줄임). 들림은 창이 보이고 활성이고 엔딩 Esc 확인 창이 없을 때만."""
        if self._closed:
            return
        game = self.game
        self.music.follow(cues.track_for(game), enabled=game.progress.music,
                          audible=self._active and self.isVisible() and not cues.on_hold(game),
                          ducked=cues.ducked(game),
                          upcoming=cues.upcoming_for(game), cover=cues.cover_for(game))
        if self.music.busy and not self._music_timer.isActive():
            self._music_timer.start()

    def _poll_music(self) -> None:
        self.music.update()
        if not self.music.busy:
            self._music_timer.stop()

    def _play_effects(self) -> None:
        """판이 적은 효과음을 튼다(설정의 효과음 켬, 창이 보이고 활성일 때만). 틀지 않아도 꺼내서 버린다."""
        if self._closed:
            return
        self.effects.play(self.game.take_sounds(), enabled=self.game.progress.sfx,
                          audible=self._active and self.isVisible())

    def _end_music(self) -> None:
        self._music_timer.stop()
        self.music.close()
        self.effects.close()

    def _update_timer(self):
        running = not self._closed and self._active and self.isVisible() and self.game.animating
        if running and not self.timer.isActive():
            self._last_time, self._carry = None, 0.0
            self.timer.start()
        elif not running and self.timer.isActive():
            self.timer.stop()

    # ── 아래 띠: 저장 실패, 입력 표시(개발 미리보기 전용) ──
    def _note_input(self, frame, me) -> None:
        if frame.direction != self._last_direction:
            self._last_direction = frame.direction
            if frame.direction in _ARROWS:
                self._trail.append(_ARROWS[frame.direction])
        self._trail += [labels.short_label(me.character.stance, button)
                        for button in inputs.BUTTONS if button in frame.pressed]
        del self._trail[:-10]
        if me.move is not None and me.move is not self._seen_move and me.state != "intro":
            self._move_name = labels.display_name(me.character, me.move.name)
        self._seen_move = me.move

    def _show_status(self) -> None:
        text = ""
        if self._save_failed:
            text = labels.STATUS_SAVE_FAILED
        elif self._work_closing is not None:
            text = playtime.STATUS_TEXT.format(time=f"{self._work_closing:%H:%M}")
        elif self.show_input and (self._trail or self._move_name):
            text = " ".join(self._trail) + (f"  →  {self._move_name}" if self._move_name else "")
        if self.status_label.text() != text:
            self.status_label.setText(text)
        keys = keymap.fill(labels.KEYS_HINT, self.game.progress.keys)   # 조작키를 바꾸면 아래 조작 안내도 따라간다
        if self._keys_label.text() != keys:
            self._keys_label.setText(keys)

    # ── 근무시간 잠금 ──
    def _check_work_hours(self) -> None:
        """닫힐 시각이면 숨긴다(숨김 경로가 멈춤·저장·음악 끄기). 5분 안이면 한 번 알리고 아래 띠에 남긴다."""
        if self._work_hours is None or self._closed or not self.isVisible():
            return
        state = self._work_hours()
        if not state.open:
            self._work_closing = None
            self.hide()
            return
        self._work_closing = state.closes_at if state.warning_due else None
        if state.warning_due and self._warned_for != state.closes_at:
            self._warned_for = state.closes_at
            self._show_work_banner(state.closes_at)
        self._show_status()
        self._work_timer.start(_work_wait_ms(state))

    def _show_work_banner(self, closes_at) -> None:
        banner, inset = self.work_banner, 8
        banner.setText(playtime.WARNING_TEXT.format(time=f"{closes_at:%H:%M}"))
        banner.adjustSize()
        banner.resize(min(banner.width(), self.view.width() - 2 * inset), banner.height())
        # 위 HUD(체력 줄·시간·이름 띠, 화면 높이의 약 0.19까지) 바로 아래 하늘 자리: 겨루는 중 체력·두 캐릭터를 가리지 않는다
        banner.move((self.view.width() - banner.width()) // 2, round(self.view.height() * BANNER_TOP))
        banner.raise_()
        banner.show()
        self._banner_timer.start()

    # ── 창 이벤트 ──
    def event(self, event):
        kind = event.type()
        if kind == QEvent.WindowActivate:
            self._active = True
            self._activated_at = time.perf_counter()
            self._update_timer()
            self._follow_music()
        elif kind == QEvent.WindowDeactivate:
            self._active = False
            self._lose_focus()
            self._follow_music()            # 다른 창으로 갔다: 음악 일시정지
        return super().event(event)

    def eventFilter(self, watched, event):
        if watched in (self.title_bar, self.title_bar.title_label):
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag_origin = (event.globalPosition().toPoint(), self.pos())
                return True
            if event.type() == QEvent.MouseMove and self._drag_origin and event.buttons() & Qt.LeftButton:
                origin, position = self._drag_origin
                self.move(position + event.globalPosition().toPoint() - origin)
                return True
            if event.type() == QEvent.MouseButtonRelease and self._drag_origin is not None:
                self._drag_origin = None
                self.fit_to_screen()            # 다른 화면에 내려놓았으면 그 화면의 배율·크기에 맞춘다
                return True
        return super().eventFilter(watched, event)

    def showEvent(self, event):
        super().showEvent(event)
        self._motion = motion_allowed()
        if not self._closed:
            self.game.show(self._motion)
        handle = self.windowHandle()
        if handle is not None and self._screen_signal is not handle:
            handle.screenChanged.connect(lambda screen: self.schedule_refit())
            self._screen_signal = handle
        if self._work_hours is not None and not self._closed:
            self._work_timer.start(0)               # 보이자마자 근무시간을 본다(보이는 중에 숨기지 않으려 한 박자 뒤)
        if self._closed:
            self._update_timer()
        else:
            self._refresh()

    def hideEvent(self, event):
        self._work_timer.stop()
        self._banner_timer.stop()
        self.work_banner.hide()
        self._warned_for = None                     # 5분 안에 다시 열면 띠를 다시 띄운다(최종 검토 4)
        if not self._closed:
            self.cancel_work()
            self.game.hidden()
            self._painter.forget_opening()      # 오프닝 도중에 숨겨도 그림(약 57MB)을 들고 있지 않는다(로고 둘·제목 바탕·띠만)
        self.music.stop()                       # 숨김·잠금·트레이: 장치를 닫는다(다시 보이면 지금 곡을 처음부터)
        self.effects.stop()
        super().hideEvent(event)

    # ── 그리기 ──
    def frame_image(self) -> QImage:
        """지금 화면을 기기 픽셀 그림으로(도트는 dot_scale배, 글자는 그 위에 시스템 글꼴로)."""
        return self._painter.frame(self.game, self.dot_scale, motion=self._motion)
