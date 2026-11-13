"""미니게임 「정부대전 2026」 창. 규칙은 match·fighter·inputs에 있고 여기서는 입력·시간·그리기·수명만 다룬다.

- 게임 화면은 224×126 도트를 기기 픽셀 정수배(dot_scale)로 키운다. 글자는 키운 뒤 시스템 글꼴로 그린다.
- 규칙은 초당 60틱으로 흐른다. 타이머가 늦게 와도 한 번에 MAX_CATCH_UP 틱까지만 따라잡는다.
- 타이머는 창이 보이고 활성이고 겨루는 화면일 때만 돈다. 비활성·숨김이면 누른 키를 잊고 멈춤 메뉴로 간다.
- 한글 입력 상태에서도 글자 키가 되도록 게임 화면은 입력기를 끄고, 키 값이 다르면 가상 키 코드로 본다.
- 이 단계는 파일을 쓰지 않는다(저장은 뒤 단계). 일정 DB·설정에 손대지 않는다.
"""
import logging
import math
from pathlib import Path
import time

from PySide6.QtCore import QEvent, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QKeyEvent, QPainter
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ministry_fighter import content as game_content
from ministry_fighter import inputs, render, view_math
from ministry_fighter.content import ContentError
from ministry_fighter.controllers import Dummy
from ministry_fighter.match import Match
from ministry_fighter.render import Text
from ui_mini_app_frame import FRAME_SURFACE, MiniAppTitleBar, mini_app_icon_path

_logger = logging.getLogger("app_error")

TITLE = "정부대전 2026"
PLAYER = "climate"                      # 이 단계에는 기후부 한 명뿐이다
BAR_HEIGHT, SHADOW_MARGIN = 34, 24
FRAME_MS, TICKS_PER_SECOND, MAX_CATCH_UP = 16, 60, 5
AGAIN_DELAY = 45                        # 판이 끝난 뒤 이만큼(틱) 지나야 단추로 다시 시작한다
KEYS_HINT = "방향키·WASD 이동 · Z/J 가볍게 · X/K 세게 · Esc 멈춤"
MENU_TITLE, MENU_RESUME, MENU_MOVES, MENU_RESTART = "멈춤", "계속하기", "기술표", "다시 겨루기"
MENU_HINT = "↑↓ 고르기 · Z 확인 · Esc 계속"
MOVES_HINT = "Z · X · Esc 돌아가기"
NOTICE_CONTENT = "게임 자료를 읽지 못했습니다."
MOTION_GLYPHS = {"qcf": "↓↘→", "qcb": "↓↙←", "charge_up": "↓ 모았다 ↑", "super": "↓↘→ ↓↘→"}
NORMAL_NAMES = {"stand_main_light": "가볍게", "stand_main_heavy": "세게", "crouch_main_heavy": "앉아 치기",
                "jump_main_heavy": "점프 치기", "throw": "잡기", "throw_toss": "잡기"}
VERSION_NAMES = {"light": "가볍게", "heavy": "세게", "ex": "강화"}
_ARROWS = {1: "↙", 2: "↓", 3: "↘", 4: "←", 6: "→", 7: "↖", 8: "↑", 9: "↗"}
_DIM = QColor(20, 28, 56, 215)
_WHITE, _PICK, _BACKDROP = "#ffffff", "#ffd84a", "#eef3f8"

_KEYS = {
    Qt.Key_Up: "up", Qt.Key_W: "up", Qt.Key_Down: "down", Qt.Key_S: "down",
    Qt.Key_Left: "left", Qt.Key_A: "left", Qt.Key_Right: "right", Qt.Key_D: "right",
    Qt.Key_Z: "main_light", Qt.Key_J: "main_light", Qt.Key_X: "main_heavy", Qt.Key_K: "main_heavy",
    Qt.Key_C: "sub_light", Qt.Key_U: "sub_light", Qt.Key_V: "sub_heavy", Qt.Key_I: "sub_heavy",
    Qt.Key_Escape: "menu", Qt.Key_Return: "confirm", Qt.Key_Enter: "confirm",
}
_KEYS = {int(key.value if hasattr(key, "value") else key): action for key, action in _KEYS.items()}
# 한글 입력 상태에서는 글자 키가 다른 키 값으로 온다. Windows 가상 키 코드로 한 번 더 본다.
_NATIVE = {0x5A: "main_light", 0x4A: "main_light", 0x58: "main_heavy", 0x4B: "main_heavy",
           0x43: "sub_light", 0x55: "sub_light", 0x56: "sub_heavy", 0x49: "sub_heavy",
           0x57: "up", 0x41: "left", 0x53: "down", 0x44: "right"}

STYLE = f"""
    QWidget#ministryFighterSurface {{ background:{FRAME_SURFACE}; border-radius:16px; }}
    QWidget#ministryFighterBar {{ background:#f3f5f9; border-top:1px solid #d8dde6;
        border-bottom-left-radius:16px; border-bottom-right-radius:16px; }}
    QLabel#ministryFighterKeys {{ color:#2b3a55; font-size:12px; background:transparent; }}
    QLabel#ministryFighterStatus {{ color:#1d4ed8; font-size:12px; background:transparent; }}
"""


_DIRECTIONS = ("up", "down", "left", "right")


def _key_id(event: QKeyEvent) -> int:
    """물리 키를 가르는 값(누름과 뗌이 같은 값으로 온다)."""
    return event.nativeScanCode() or event.nativeVirtualKey() or int(event.key())


def key_action(event: QKeyEvent) -> str | None:
    action = _KEYS.get(int(event.key()))
    if action is None:
        action = _NATIVE.get(event.nativeVirtualKey())
    return action


class _View(QWidget):
    """게임 화면. 키 입력은 무시해 창으로 넘긴다."""

    def __init__(self, owner):
        super().__init__(owner)
        self._owner = owner
        self.setAttribute(Qt.WA_InputMethodEnabled, False)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.StrongFocus)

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


class MinistryFighterWindow(QWidget):
    def __init__(self, parent=None, *, content_folder: Path | None = None, opponent: str = "stand",
                 show_input: bool = False):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("ministryFighter")
        self.setWindowTitle(f"{TITLE} · 기후노트")
        self.setAccessibleName(TITLE)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.content_folder = Path(content_folder) if content_folder is not None else game_content.data_folder()
        self.show_input = show_input                # 개발 미리보기 전용: 최근 입력과 인식된 기술을 아래 띠에 보인다
        self.mode = "notice"                        # fight · paused · movelist · notice
        self.match: Match | None = None
        self.keys = inputs.KeyState()
        self._down: dict = {}                    # 동작 → 지금 눌린 물리 키(같은 동작의 키가 둘이다)
        self.dot_scale = 3
        self.fit_dpr = 1.0                          # dot_scale을 정할 때 쓴 화면 배율(그릴 때도 이 값을 쓴다)
        self._edition = None
        self._painter = None
        self._dummy = Dummy(opponent)
        self._menu_index = 0
        self._over_ticks = 0
        self._trail: list[str] = []
        self._seen_move = None
        self._move_name = ""
        self._last_direction = 5
        self._refit_pending = False
        self._screen_signal = None
        self._active = False
        self._closed = False
        self._placed = False
        self._drag_origin = None
        self._last_time: float | None = None
        self._carry = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._on_timer)
        self._build()
        self._load()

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
        self.title_bar = MiniAppTitleBar(TITLE, mini_app_icon_path("upcoming"), self.close, self.surface)
        self.title_bar.close_button.setToolTip("닫기")  # Esc는 멈춤 메뉴다
        self.title_bar.close_button.setFocusPolicy(Qt.NoFocus)  # Tab으로 닫기 버튼에 가면 방향키·Space가 먹힌다
        self.title_bar.installEventFilter(self)
        self.title_bar.title_label.installEventFilter(self)
        layout.addWidget(self.title_bar)
        self.view = _View(self)
        layout.addWidget(self.view, 0, Qt.AlignHCenter)
        bar = QWidget(self.surface)
        bar.setObjectName("ministryFighterBar")
        bar.setAttribute(Qt.WA_StyledBackground)
        bar.setFixedHeight(BAR_HEIGHT)
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(14, 0, 14, 0)
        keys = QLabel(KEYS_HINT, bar)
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

    # ── 자료와 판 ──
    def _load(self):
        try:
            self._edition = game_content.load_edition(self.content_folder)
            self._painter = render.ScenePainter(self._edition)
        except ContentError as error:
            _logger.error("정부대전 자료 오류: %s건", len(error.problems))
            self.mode, self.match = "notice", None
            return
        self.restart()

    def restart(self) -> None:
        """새 판을 등장 장면부터 시작한다."""
        if self._closed or self._edition is None:
            return
        player = self._edition.characters[PLAYER]
        self.match = Match(player, player)
        self._forget_keys()
        self.mode = "fight"
        self._menu_index = self._over_ticks = 0
        self._trail, self._seen_move, self._move_name = [], None, ""
        self._show_status()
        self.view.update()
        self._update_timer()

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
        """누른 키를 잊고 멈춘다(숨김·잠금·트레이·종료 전)."""
        self._pause()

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

    def closeEvent(self, event):
        self.cancel_work()
        super().closeEvent(event)

    # ── 입력 ──
    def press(self, action: str) -> None:
        if self._closed or self.match is None:
            return
        if self.mode == "fight":
            if action == "menu":
                self._open_menu()
            elif self.match.phase == "over":
                if action in ("main_light", "confirm") and self._over_ticks >= AGAIN_DELAY:
                    self.restart()
            elif action in inputs.KEYS:
                self.keys.press(action)
        elif self.mode == "paused":
            if action in ("up", "down"):
                self._menu_index = (self._menu_index + (1 if action == "down" else -1)) % len(self.menu_labels())
            elif action in ("main_light", "confirm"):
                self._choose(self.menu_label())
            elif action in ("main_heavy", "menu"):
                self._resume()
        elif self.mode == "movelist":
            if action in ("main_light", "confirm", "main_heavy", "menu"):
                self.mode = "paused"
        self.view.update()
        self._update_timer()

    def release(self, action: str) -> None:
        if action in inputs.KEYS:
            self.keys.release(action)

    def keyPressEvent(self, event):
        action = key_action(event)
        if action is None:
            super().keyPressEvent(event)
            return
        event.accept()
        held = self._down.setdefault(action, set())
        if not event.isAutoRepeat():
            held.add(_key_id(event))
            self.press(action)
        elif action in _DIRECTIONS and self.mode == "fight" and not held:
            # 누르고 있을 때 오는 자동 반복은 새 입력이 아니다. 다만 멈춤에서 돌아온 뒤(누른 키를 잊었다)
            # 계속 누르고 있던 방향키는 다시 누른 것으로 받는다. 단추의 자동 반복은 받지 않는다.
            held.add(_key_id(event))
            self.press(action)

    def keyReleaseEvent(self, event):
        action = key_action(event)
        if action is None:
            super().keyReleaseEvent(event)
            return
        event.accept()
        if not event.isAutoRepeat():
            held = self._down.get(action, set())
            held.discard(_key_id(event))
            if not held:                            # 같은 동작의 다른 키를 아직 누르고 있으면 떼지 않는다
                self.release(action)

    def _forget_keys(self) -> None:
        self.keys.clear()
        self._down.clear()

    # ── 멈춤 메뉴 ──
    def menu_labels(self) -> list:
        return [MENU_RESUME, MENU_MOVES, MENU_RESTART]

    def menu_label(self) -> str:
        return self.menu_labels()[self._menu_index]

    def _open_menu(self) -> None:
        self._forget_keys()
        self.mode, self._menu_index = "paused", 0

    def _pause(self) -> None:
        """누른 키를 잊는다. 겨루는 중이면 멈춤 메뉴로 간다."""
        self._forget_keys()
        if self.mode == "fight" and self.match is not None and self.match.phase != "over":
            self._open_menu()
        self.timer.stop()
        self.view.update()

    def _resume(self) -> None:
        self._forget_keys()
        self.mode = "fight"

    def _choose(self, label: str) -> None:
        if label == MENU_RESUME:
            self._resume()
        elif label == MENU_MOVES:
            self.mode = "movelist"
        elif label == MENU_RESTART:
            self.restart()

    def move_list_lines(self) -> list:
        """기술표의 줄. 방향은 오른쪽을 볼 때 기준이다."""
        character = self._edition.characters[PLAYER]
        lines = ["가볍게 — Z 또는 J", "세게 — X 또는 K", "앉아 치기 — ↓ + 단추", "점프 치기 — 공중에서 단추",
                 "잡기 — 붙어서 → + 세게", "막기 — 상대 반대쪽(← 또는 ↙)"]
        for motion in ("qcf", "qcb", "charge_up", "super"):
            if motion in character.commands:
                note = " (기력 가득)" if motion == "super" else ""
                lines.append(f"{character.command_names[motion]} — {MOTION_GLYPHS[motion]} + 단추{note}")
        return lines

    # ── 시간 ──
    def advance(self, ticks: int = 1) -> None:
        """규칙을 ticks만큼 진행한다(타이머와 시험이 부른다)."""
        if self._closed or self.match is None or self.mode != "fight":
            return
        me = self.match.fighters[0]
        for _ in range(ticks):
            frame = self.keys.frame(me.facing)
            self.match.step(frame, self._dummy.frame(self.match, 1))
            if self.match.phase == "over":
                self._over_ticks += 1
            if self.show_input:
                self._note_input(frame, me)
        self._show_status()
        self.view.update()
        self._update_timer()

    def catch_up(self, elapsed: float) -> int:
        """지난 시간(초)만큼 틱을 진행하고 그 수를 돌려준다. 오래 멈췄다 와도 MAX_CATCH_UP 틱까지만."""
        self._carry += elapsed
        ticks = int(self._carry * TICKS_PER_SECOND + 1e-9)
        if ticks > MAX_CATCH_UP:
            ticks, self._carry = MAX_CATCH_UP, 0.0
        else:
            self._carry -= ticks / TICKS_PER_SECOND
        if ticks:
            self.advance(ticks)
        return ticks

    def _on_timer(self):
        now = time.perf_counter()
        if self._last_time is not None:
            self.catch_up(now - self._last_time)
        self._last_time = now

    def _update_timer(self):
        running = (not self._closed and self._active and self.isVisible() and self.mode == "fight"
                   and self.match is not None)
        if running and not self.timer.isActive():
            self._last_time, self._carry = None, 0.0
            self.timer.start()
        elif not running and self.timer.isActive():
            self.timer.stop()

    # ── 입력 표시(개발 미리보기 전용) ──
    def _note_input(self, frame, me) -> None:
        if frame.direction != self._last_direction:
            self._last_direction = frame.direction
            if frame.direction in _ARROWS:
                self._trail.append(_ARROWS[frame.direction])
        if "main_light" in frame.pressed:
            self._trail.append("가")
        if "main_heavy" in frame.pressed:
            self._trail.append("세")
        del self._trail[:-10]
        if me.move is not None and me.move is not self._seen_move and me.state != "intro":
            self._move_name = self._display_name(me.character, me.move.name)
        self._seen_move = me.move

    @staticmethod
    def _display_name(character, move_name: str) -> str:
        for motion, buttons in character.commands.items():
            for button, target in buttons.items():
                if target == move_name:
                    strength = "" if motion == "super" else f"({VERSION_NAMES[button]})"
                    return f"{character.command_names[motion]}{strength}"
        return NORMAL_NAMES.get(move_name, move_name)

    def _show_status(self) -> None:
        text = ""
        if self.show_input and (self._trail or self._move_name):
            text = " ".join(self._trail) + (f"  →  {self._move_name}" if self._move_name else "")
        if self.status_label.text() != text:
            self.status_label.setText(text)

    # ── 창 이벤트 ──
    def event(self, event):
        kind = event.type()
        if kind == QEvent.WindowActivate:
            self._active = True
            self._update_timer()
        elif kind == QEvent.WindowDeactivate:
            self._active = False
            self._pause()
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
        handle = self.windowHandle()
        if handle is not None and self._screen_signal is not handle:
            handle.screenChanged.connect(lambda screen: self.schedule_refit())
            self._screen_signal = handle
        self._update_timer()

    def hideEvent(self, event):
        self._pause()
        super().hideEvent(event)

    # ── 그리기 ──
    def frame_image(self) -> QImage:
        """지금 화면을 기기 픽셀 그림으로(도트는 dot_scale배, 글자는 그 위에 시스템 글꼴로)."""
        k = self.dot_scale
        if self.match is None or self._painter is None:
            image = QImage(view_math.VIEW_W * k, view_math.VIEW_H * k, QImage.Format_RGB32)
            image.fill(QColor(_BACKDROP))
            texts, dim = [Text(view_math.VIEW_W // 2, 56, NOTICE_CONTENT, 8, "center")], False
        else:
            image = render.upscale(self._painter.paint(self.match), k)
            texts, dim = self._painter.texts(self.match), self.mode in ("paused", "movelist")
        painter = QPainter(image)
        try:
            for text in texts:
                render.draw_text(painter, text, k)
            if dim:
                painter.fillRect(image.rect(), _DIM)
                for text in (self._menu_texts() if self.mode == "paused" else self._move_list_texts()):
                    render.draw_text(painter, text, k)
        finally:
            painter.end()
        return image

    def _menu_texts(self) -> list:
        middle = view_math.VIEW_W // 2
        texts = [Text(middle, 26, MENU_TITLE, 12, "center", _WHITE)]
        for index, label in enumerate(self.menu_labels()):
            picked = index == self._menu_index
            texts.append(Text(middle, 48 + index * 14, f"▶ {label}" if picked else label, 9, "center",
                              _PICK if picked else _WHITE))
        texts.append(Text(middle, 104, MENU_HINT, 6, "center", _WHITE, bold=False))
        return texts

    def _move_list_texts(self) -> list:
        name = self._edition.characters[PLAYER].short_name
        texts = [Text(view_math.VIEW_W // 2, 5, f"{MENU_MOVES} · {name} (오른쪽을 볼 때)", 8, "center", _PICK)]
        for index, line in enumerate(self.move_list_lines()):
            texts.append(Text(30, 19 + index * 9, line, 7, "left", _WHITE, bold=False))
        texts.append(Text(view_math.VIEW_W // 2, 114, MOVES_HINT, 6, "center", _WHITE, bold=False))
        return texts
