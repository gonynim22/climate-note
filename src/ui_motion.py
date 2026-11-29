# ui_motion.py - 짧은 화면 움직임(마이크로 인터랙션) 공용 도우미
"""0.1~0.3초 한 번만 움직이는 표시 전용 도우미.

- 저장값·저장 시점을 바꾸지 않는다. 움직임이 끝난 화면은 움직임이 없을 때와 같다.
- Windows '애니메이션 효과'를 끄면 움직이지 않고 바로 끝 상태가 된다(`motion_allowed`).
- 다른 모듈은 `import ui_motion` 뒤 `ui_motion.motion_allowed()`로 부른다. 시험은 conftest가
  이 이름을 바꿔 기본으로 끈다(움직임 시험만 켠다).
"""
import math

from PySide6.QtCore import QEasingCurve, QPoint, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath
from shiboken6 import isValid

import ui_holiday_decor


def motion_allowed() -> bool:
    """Windows '애니메이션 효과'가 켜져 있으면 True(공휴일 장식과 같은 판단)."""
    return ui_holiday_decor.motion_allowed()


# ── 순수 계산 ──────────────────────────────────────────────────────

def clamp01(t: float) -> float:
    return 0.0 if t <= 0.0 else 1.0 if t >= 1.0 else t


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    t = clamp01(t)
    return t * t * t


def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    t = clamp01(t) - 1.0
    return 1.0 + (overshoot + 1.0) * t ** 3 + overshoot * t ** 2


def phase(t: float, start: float, end: float) -> float:
    """전체 진행 t(0~1) 가운데 start~end 구간의 진행(0~1)."""
    if end <= start:
        return 1.0 if t >= end else 0.0
    return clamp01((t - start) / (end - start))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix_color(a: QColor, b: QColor, t: float) -> QColor:
    t = clamp01(t)
    return QColor(
        round(lerp(a.red(), b.red(), t)), round(lerp(a.green(), b.green(), t)),
        round(lerp(a.blue(), b.blue(), t)), round(lerp(a.alpha(), b.alpha(), t)),
    )


def shake_offset(t: float, amplitude: float) -> float:
    """좌우로 짧게 흔들리다 멈추는 x 변위(t=0·1에서 0)."""
    t = clamp01(t)
    return amplitude * math.sin(t * math.pi * 5) * (1.0 - t)


def wiggle_angle(t: float, degrees: float) -> float:
    """종이 한 번 흔들리는 각도(t=0·1에서 0)."""
    t = clamp01(t)
    return degrees * math.sin(t * math.pi * 4) * (1.0 - t) ** 1.5


def squash_scale(t: float) -> tuple[float, float]:
    """통통 한 번(가로, 세로 배율). t=0·1에서 (1, 1)."""
    t = clamp01(t)
    if t < 0.3:
        k = ease_out_cubic(t / 0.3)
        return lerp(1.0, 1.12, k), lerp(1.0, 0.86, k)
    if t < 0.65:
        k = ease_out_cubic((t - 0.3) / 0.35)
        return lerp(1.12, 0.96, k), lerp(0.86, 1.05, k)
    k = ease_out_cubic((t - 0.65) / 0.35)
    return lerp(0.96, 1.0, k), lerp(1.05, 1.0, k)


# ── 진행값 ─────────────────────────────────────────────────────────

class Tween:
    """0→1 진행값 하나를 정해진 시간 동안 움직인다.

    on_step(value)는 매 장면, on_finish()는 끝에 한 번 불린다. 움직임이 꺼져 있으면
    start()가 바로 on_step(1.0)과 on_finish()를 부른다. finish()는 진행 중이면 바로 끝 상태로
    보내고, stop()은 아무 것도 부르지 않고 멈춘다(주인이 정리할 때).
    """

    def __init__(self, owner, duration: int, on_step, on_finish=None,
                 curve: QEasingCurve.Type = QEasingCurve.Linear):
        self.value = 1.0
        self._on_step = on_step
        self._on_finish = on_finish
        self._anim = QVariantAnimation(owner)
        self._anim.setDuration(duration)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(curve)
        self._anim.valueChanged.connect(self._step)
        self._anim.finished.connect(self._done)

    @property
    def running(self) -> bool:
        return isValid(self._anim) and self._anim.state() == QVariantAnimation.Running

    def start(self) -> bool:
        """움직이기 시작하면 True, 움직임이 꺼져 있어 바로 끝냈으면 False."""
        if isValid(self._anim):
            self._anim.stop()
        if not motion_allowed() or not isValid(self._anim):
            self._done()
            return False
        self.value = 0.0
        self._on_step(0.0)
        self._anim.start()
        return True

    def finish(self) -> None:
        if self.running:
            self._anim.stop()
            self._done()

    def stop(self) -> None:
        if isValid(self._anim):
            self._anim.stop()
        self.value = 1.0

    def dispose(self) -> None:
        """한 번 쓰고 버리는 움직임: 멈추고 Qt 객체를 지운다(주인 밑에 쌓이지 않게)."""
        if isValid(self._anim):
            self._anim.stop()
            self._anim.deleteLater()

    def _step(self, value) -> None:
        self.value = float(value)
        self._on_step(self.value)

    def _done(self) -> None:
        self.value = 1.0
        self._on_step(1.0)
        if self._on_finish is not None:
            self._on_finish()


# ── 위젯·창 움직임 ─────────────────────────────────────────────────

def shake(widget, amplitude: float = 7.0, duration: int = 320) -> None:
    """위젯을 좌우로 짧게 흔든다. 끝나면 처음 자리로 돌아온다(레이아웃 자리 그대로)."""
    previous = getattr(widget, "_motion_shake", None)
    if previous is not None:
        previous.finish()
    base = QPoint(widget.pos())

    def step(t: float) -> None:
        if isValid(widget):
            widget.move(base.x() + round(shake_offset(t, amplitude)), base.y())

    def done() -> None:
        if isValid(widget):
            widget.move(base)
            widget._motion_shake = None
        tween.dispose()

    tween = Tween(widget, duration, step, done)
    widget._motion_shake = tween
    tween.start()


def slide_window(window, offset: QPoint, *, entering: bool, duration: int, on_finish=None,
                 opacity: float = 1.0) -> Tween:
    """창을 offset만큼 떨어진 곳에서 미끄러져 들어오게(entering) 또는 나가게 한다.

    들어올 때는 지금 자리가 도착점, 나갈 때는 지금 자리가 출발점이다. 투명도는 0↔opacity.
    끝나면 들어온 창은 원래 자리·투명도에 있다.
    """
    if getattr(window, "_motion_slide", None) is not None:
        cancel_window_slide(window)
        window.setWindowOpacity(opacity)
    base = QPoint(window.pos())
    window._motion_slide_base = base

    def step(t: float) -> None:
        if not isValid(window):
            return
        if entering:
            k = ease_out_cubic(t)
            window.move(base + QPoint(round(offset.x() * (1 - k)), round(offset.y() * (1 - k))))
            window.setWindowOpacity(opacity * k)
        else:
            k = ease_in_cubic(t)
            window.move(base + QPoint(round(offset.x() * k), round(offset.y() * k)))
            window.setWindowOpacity(opacity * (1 - k))

    def done() -> None:
        if isValid(window):
            window._motion_slide = None
            window._motion_slide_base = None
            if entering:
                window.move(base)
                window.setWindowOpacity(opacity)
        tween.dispose()
        if on_finish is not None:
            on_finish()

    tween = Tween(window, duration, step, done)
    window._motion_slide = tween
    tween.start()
    return tween


def cancel_window_slide(window) -> None:
    """진행 중인 창 움직임을 멈추고 창을 움직이기 전 자리로 돌린다(끝 콜백은 부르지 않는다)."""
    tween = getattr(window, "_motion_slide", None)
    base = getattr(window, "_motion_slide_base", None)
    window._motion_slide = None
    window._motion_slide_base = None
    if tween is not None:
        tween.dispose()
    if base is not None and isValid(window):
        window.move(base)


# ── 글자 굴리기(연월·D-Day) ────────────────────────────────────────

ROLL_MS = 260
SHINE_MS = 900


class RollingTextMixin:
    """QLabel 계열에 '바뀐 글자만 위로 굴러가는' 그리기를 더한다.

    `class X(RollingTextMixin, QLabel)`처럼 앞에 둔다. roll_text(text, direction)를 부르면
    글자는 바로 바뀌고(text()가 곧 새 값), 그리기만 잠깐 옛 글자가 빠지고 새 글자가 들어온다.
    """

    def _roll_tween(self) -> Tween:
        tween = getattr(self, "_text_roll", None)
        if tween is None:
            tween = Tween(self, ROLL_MS, lambda _v: self.update(), self.update)
            self._text_roll = tween
            self._roll_old = ""
            self._roll_dir = 1
        return tween

    def _shine_tween(self) -> Tween:
        tween = getattr(self, "_text_shine", None)
        if tween is None:
            tween = Tween(self, SHINE_MS, lambda _v: self.update(), self.update)
            self._text_shine = tween
        return tween

    def roll_text(self, text: str, direction: int = 1) -> bool:
        """글자를 바꾸고, 보이는 중이며 실제로 달라졌으면 굴린다. 굴렸으면 True."""
        old = self.text()
        self.setText(text)
        return self.roll_from(old, direction)

    def roll_from(self, old: str, direction: int = 1) -> bool:
        """이미 바꾼 글자(text())를 old에서 굴러 온 것처럼 그린다. 굴렸으면 True."""
        text = self.text()
        if not old or old == text or not self.isVisible():
            tween = getattr(self, "_text_roll", None)
            if tween is not None:
                tween.stop()
            return False
        tween = self._roll_tween()
        self._roll_old = old
        self._roll_dir = 1 if direction >= 0 else -1
        return tween.start()

    def shine_text(self) -> bool:
        """글자 위로 빛이 한 번 스친다(반복하지 않는다)."""
        if not self.isVisible():
            return False
        return self._shine_tween().start()

    def stop_text_motion(self) -> None:
        for name in ("_text_roll", "_text_shine"):
            tween = getattr(self, name, None)
            if tween is not None:
                tween.stop()
        self.update()

    def text_rolling(self) -> bool:
        tween = getattr(self, "_text_roll", None)
        return tween is not None and tween.running

    def _text_origin(self, text: str, metrics: QFontMetricsF) -> tuple[float, float]:
        rect = QRectF(self.contentsRect())
        align = self.alignment()
        width = metrics.horizontalAdvance(text)
        if align & Qt.AlignRight:
            x = rect.right() - width
        elif align & Qt.AlignHCenter:
            x = rect.left() + (rect.width() - width) / 2
        else:
            x = rect.left()
        if align & Qt.AlignTop:
            y = rect.top() + metrics.ascent()
        elif align & Qt.AlignBottom:
            y = rect.bottom() - metrics.descent()
        else:
            y = rect.top() + (rect.height() - metrics.height()) / 2 + metrics.ascent()
        return x, y

    def paintEvent(self, event):
        roll = getattr(self, "_text_roll", None)
        if roll is not None and roll.running:
            self._paint_roll(roll.value)
        else:
            super().paintEvent(event)
        shine = getattr(self, "_text_shine", None)
        if shine is not None and shine.running:
            self._paint_shine(shine.value)

    def _paint_roll(self, t: float) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setClipRect(self.contentsRect())
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        metrics = QFontMetricsF(self.font())
        old, new = self._roll_old, self.text()
        shift = self.contentsRect().height() * 0.7 * self._roll_dir
        out_k = ease_out_cubic(phase(t, 0.0, 0.85))
        in_k = ease_out_cubic(t)
        ox, oy = self._text_origin(old, metrics)
        nx, ny = self._text_origin(new, metrics)
        pairs = (list(zip(old, new, range(len(new)))) if len(old) == len(new)
                 else [(old, new, None)])
        for old_part, new_part, index in pairs:
            if index is None:
                o_x, n_x = ox, nx
            else:
                o_x = ox + metrics.horizontalAdvance(old[:index])
                n_x = nx + metrics.horizontalAdvance(new[:index])
            if old_part == new_part:
                painter.setOpacity(1.0)
                painter.drawText(QRectF(n_x, ny - metrics.ascent(), 1000, metrics.height()),
                                 Qt.AlignLeft | Qt.AlignTop, new_part)
                continue
            painter.setOpacity(1.0 - out_k)
            painter.drawText(QRectF(o_x, oy - metrics.ascent() - shift * out_k, 1000,
                                    metrics.height()), Qt.AlignLeft | Qt.AlignTop, old_part)
            painter.setOpacity(in_k)
            painter.drawText(QRectF(n_x, ny - metrics.ascent() + shift * (1 - in_k), 1000,
                                    metrics.height()), Qt.AlignLeft | Qt.AlignTop, new_part)
        painter.end()

    def _paint_shine(self, t: float) -> None:
        text = self.text()
        if not text:
            return
        metrics = QFontMetricsF(self.font())
        x, y = self._text_origin(text, metrics)
        path = QPainterPath()
        path.addText(x, y, self.font(), text)
        bounds = path.boundingRect()
        band = max(18.0, bounds.width() * 0.35)
        center = bounds.left() - band + (bounds.width() + 2 * band) * ease_out_cubic(t)
        gradient = QLinearGradient(center - band / 2, 0, center + band / 2, 0)
        gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
        gradient.setColorAt(0.5, QColor(255, 255, 255, 150))
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setClipPath(path)
        painter.fillRect(bounds, gradient)
        painter.end()
