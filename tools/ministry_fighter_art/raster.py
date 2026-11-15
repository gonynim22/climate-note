"""도형으로 그린 부위를 도트로 찍는다(시안 character-motion.html의 render()).

1. 부위마다 6배 크기로 그린다.
2. 도트 한 칸의 한가운데 색만 뽑아(알파 128 이상) 팔레트의 가장 가까운 색으로 맞춘다. 흐린 가장자리가 없다.
3. 부위 둘레에 그 부위의 어두운 색으로 1칸 테두리를 두르고 뒤에서 앞으로 쌓는다.
4. 캐릭터 전체 윤곽에 닿는 테두리만 가장 어두운 색(line)으로 바꾼다.
5. 얼굴은 도형이 아니라 칸 수를 정해 직접 찍는다.
"""
from dataclasses import dataclass
import math
from typing import Callable

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QTransform

from tools.ministry_fighter_art import face as faces
from tools.ministry_fighter_art.rig import js_round

SS = 6                                   # 한 칸을 그리는 배율
BOUNDS = (52, 9, 166, 110)               # 그림 칸의 기준점 x·y와 폭·높이(키 100 단위)


def hex_rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


# ── 경로 만들기(시안의 caps·ell·poly와 같은 모양·같은 방향) ──
def new_path() -> QPainterPath:
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)     # 캔버스의 fill()은 nonzero다
    return path


def arc(path: QPainterPath, cx: float, cy: float, r: float, start: float, end: float) -> None:
    """캔버스 arc(): 화면에서 시계 방향, 지금 점에서 호의 시작까지 선을 잇는다."""
    path.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), -math.degrees(start), -math.degrees(end - start))


def caps(path: QPainterPath, x1: float, y1: float, x2: float, y2: float, width: float) -> None:
    """두 점을 잇는 둥근 막대."""
    r, a = width / 2, math.atan2(y2 - y1, x2 - x1)
    path.moveTo(x2 + r * math.cos(a - math.pi / 2), y2 + r * math.sin(a - math.pi / 2))
    arc(path, x2, y2, r, a - math.pi / 2, a + math.pi / 2)
    arc(path, x1, y1, r, a + math.pi / 2, a + math.pi * 1.5)
    path.closeSubpath()


def ell(path: QPainterPath, cx: float, cy: float, rx: float, ry: float) -> None:
    path.addEllipse(QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry))


def poly(path: QPainterPath, points) -> None:
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.closeSubpath()


class Canvas:
    """부위 그리기 함수가 쓰는 붓. 색은 팔레트 이름으로 받는다."""

    def __init__(self, painter: QPainter, palette: dict):
        self.painter = painter
        self.palette = palette

    def _color(self, name: str) -> QColor:
        return QColor(self.palette[name])

    def fill(self, build: Callable[[QPainterPath], None], color: str) -> None:
        path = new_path()
        build(path)
        self.painter.fillPath(path, self._color(color))

    def shade(self, build: Callable[[QPainterPath], None], base: str, dark: str, dx: float, dy: float) -> None:
        """어두운 색으로 칠한 모양 안에, 같은 모양을 조금 옮겨 기본색으로 한 번 더 칠한다(두 가지 명암)."""
        path = new_path()
        build(path)
        painter = self.painter
        painter.save()
        painter.fillPath(path, self._color(dark))
        painter.setClipPath(path, Qt.IntersectClip)
        painter.translate(dx, dy)
        painter.fillPath(path, self._color(base))
        painter.restore()

    def stroke_arc(self, r: float, start: float, end: float, width: float, color: str) -> None:
        """지금 원점을 중심으로 한 둥근 끝의 호."""
        path = QPainterPath()
        rect = QRectF(-r, -r, 2 * r, 2 * r)
        path.arcMoveTo(rect, -math.degrees(start))
        path.arcTo(rect, -math.degrees(start), -math.degrees(end - start))
        pen = QPen(self._color(color), width)
        pen.setCapStyle(Qt.RoundCap)
        self.painter.strokePath(path, pen)

    def moved(self, dx: float, dy: float, rotation: float = 0.0):
        """with canvas.moved(...): 안에서만 원점을 옮기고 돌린다(라디안, 화면에서 시계 방향)."""
        return _Moved(self.painter, dx, dy, rotation)

    def widened(self, cx: float, factor: float):
        """with canvas.widened(cx, f): 안에서만 x를 cx를 가운데로 f배 넓힌다(덩치, 몸 다양화 설계 5.2)."""
        return _Widened(self.painter, cx, factor)


class _Widened:
    def __init__(self, painter, cx, factor):
        self.painter, self.cx, self.factor = painter, cx, factor

    def __enter__(self):
        self.painter.save()
        self.painter.translate(self.cx, 0)
        self.painter.scale(self.factor, 1)
        self.painter.translate(-self.cx, 0)

    def __exit__(self, *exc):
        self.painter.restore()
        return False


class _Moved:
    def __init__(self, painter, dx, dy, rotation):
        self.painter, self.dx, self.dy, self.rotation = painter, dx, dy, rotation

    def __enter__(self):
        self.painter.save()
        self.painter.translate(self.dx, self.dy)
        if self.rotation:
            self.painter.rotate(math.degrees(self.rotation))

    def __exit__(self, *exc):
        self.painter.restore()
        return False


@dataclass(frozen=True)
class Part:
    tint: str                            # 이 부위 테두리 색(팔레트 이름)
    draw: Callable                       # draw(canvas, skeleton)
    face: bool = False                   # 이 부위 위에 얼굴을 찍는다


@dataclass(frozen=True)
class Look:
    palette: dict
    parts: tuple
    face: Callable | None = None         # face(put, s, x, y, mood): put(x, y, w, h, 색 이름)으로 칸을 찍는다
    aura: str | None = None              # 몸 윤곽 바깥에 띄엄띄엄 찍는 옅은 점의 팔레트 이름(최종 보스, 진화 보스 설계 6.2)
    aura_points: Callable | None = None  # aura_points(skeleton) -> [(x, y), ...]: 둘레에 떠 있는 알갱이(키 100 단위)


@dataclass(frozen=True)
class Frame:
    image: QImage                        # RGBA8888, 알파는 0 또는 255
    origin_x: int                        # 캐릭터 기준 x(두 발 사이)의 칸
    feet_y: int                          # 땅 줄의 칸
    shadow_x: int                        # 그림자 가운데가 기준 x에서 벗어난 칸
    face_y: int = 0                      # 이 장에서 눈 윗줄의 칸(얼굴을 찍는 자리, 몸 다양화 설계 5.1의 얼굴 기준점)
    face_x: int = 0                      # 이 장에서 얼굴 기준점의 가로 칸(기준 x + 2에 머리가 옮겨 간 만큼)


def _sample(image: QImage, width: int, height: int) -> np.ndarray:
    """6배 그림에서 칸 한가운데의 RGBA."""
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    pixels = rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)
    return pixels[SS // 2::SS, SS // 2::SS][:height, :width].astype(np.int32)


def _nearest(colors: np.ndarray, palette: np.ndarray) -> np.ndarray:
    distance = ((colors[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
    return palette[distance.argmin(axis=1)]


def _touches(mask: np.ndarray) -> np.ndarray:
    """상하좌우 가운데 하나라도 mask인 칸."""
    near = np.zeros_like(mask)
    near[:, 1:] |= mask[:, :-1]
    near[:, :-1] |= mask[:, 1:]
    near[1:, :] |= mask[:-1, :]
    near[:-1, :] |= mask[1:, :]
    return near


def _aura(look: Look, skeleton, out: np.ndarray, solid: np.ndarray, s: float, ox: int, oy: int) -> None:
    """윤곽 바로 바깥 한 칸 띠에서 세 칸에 하나((x + 2y) % 3 == 0)와 떠 있는 알갱이를 테 없이 아우라 색으로 찍는다.

    칸 끝 한 줄은 비워 둔다(장이 칸 밖으로 잘린 것처럼 보이지 않게). 불꽃 모양은 그리지 않는다(사용자 2026-11-15).
    """
    height, width = solid.shape
    ys, xs = np.mgrid[0:height, 0:width]
    inside = (xs > 0) & (xs < width - 1) & (ys > 0) & (ys < height - 1)
    ring = _touches(solid) & ~solid & ((xs + 2 * ys) % 3 == 0) & inside
    for x, y in (look.aura_points(skeleton) if look.aura_points is not None else ()):
        px, py = js_round(x * s) + ox, js_round(y * s) + oy
        if 0 < px < width - 1 and 0 < py < height - 1 and not solid[py, px]:
            ring[py, px] = True
    out[ring] = hex_rgb(look.palette[look.aura])
    solid |= ring


def _tilted_shift(skeleton, s: float) -> tuple[int, int]:
    """온몸을 기울였을 때 얼굴 가운데가 옮겨 가는 칸 수(얼굴 칸은 돌리지 않고 자리만 옮긴다)."""
    if not skeleton.tilt:
        return 0, 0
    cx, cy = skeleton.hx + 7.5, skeleton.hy + 30
    rx, ry = cx - skeleton.pivot[0], cy - skeleton.pivot[1]
    cos, sin = math.cos(skeleton.tilt), math.sin(skeleton.tilt)
    return (js_round((rx * cos - ry * sin + skeleton.pivot[0] - cx) * s),
            js_round((rx * sin + ry * cos + skeleton.pivot[1] - cy) * s))


def render(look: Look, skeleton, n: int = 36, bounds: tuple = BOUNDS) -> Frame:
    s = n / 100
    origin_ux, origin_uy, span_w, span_h = bounds
    width, height = math.ceil(span_w * s) + 2, math.ceil(span_h * s) + 2
    ox, oy = js_round(origin_ux * s) + 1, js_round(origin_uy * s) + 1
    palette = np.array([hex_rgb(color) for color in look.palette.values()], np.int32)
    big = QImage(width * SS, height * SS, QImage.Format_ARGB32_Premultiplied)
    out = np.zeros((height, width, 3), np.uint8)
    solid = np.zeros((height, width), bool)
    outline = np.zeros((height, width), bool)

    for part in look.parts:
        big.fill(0)
        painter = QPainter(big)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setTransform(QTransform(s * SS, 0, 0, s * SS, ox * SS, oy * SS))
            if skeleton.tilt:
                painter.translate(*skeleton.pivot)
                painter.rotate(math.degrees(skeleton.tilt))
                painter.translate(-skeleton.pivot[0], -skeleton.pivot[1])
            part.draw(Canvas(painter, look.palette), skeleton)
        finally:
            painter.end()
        sampled = _sample(big, width, height)
        mask = sampled[:, :, 3] >= 128
        if not mask.any():
            continue
        layer = np.zeros((height, width, 3), np.uint8)
        layer[mask] = _nearest(sampled[mask][:, :3], palette)
        if part.face and look.face is not None:
            def put(x, y, w, h, color, _layer=layer, _mask=mask):
                x0, y0 = max(0, x), max(0, y)
                x1, y1 = min(width, x + w), min(height, y + h)
                if x1 > x0 and y1 > y0:
                    _layer[y0:y1, x0:x1] = hex_rgb(look.palette[color])
                    _mask[y0:y1, x0:x1] = True
            dx, dy = _tilted_shift(skeleton, s)
            look.face(put, s, ox + skeleton.hx_px + dx, oy + skeleton.hy_px + dy, skeleton.face)
        rim = _touches(mask) & ~mask
        out[mask] = layer[mask]
        out[rim] = hex_rgb(look.palette[part.tint])
        solid |= mask | rim
        outline = (outline & ~mask) | rim

    # 캐릭터 전체 윤곽에 닿는 테두리만 가장 어두운 색으로
    empty = ~solid
    border = np.zeros_like(solid)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    out[outline & (border | _touches(empty))] = hex_rgb(look.palette["line"])
    if look.aura is not None:
        _aura(look, skeleton, out, solid, s, ox, oy)

    rgba = np.zeros((height, width, 4), np.uint8)
    rgba[:, :, :3] = out
    rgba[:, :, 3] = np.where(solid, 255, 0)
    image = QImage(rgba.tobytes(), width, height, width * 4, QImage.Format_RGBA8888).copy()
    dx, dy = _tilted_shift(skeleton, s)
    face_y = oy + getattr(skeleton, "hy_px", 0) + dy + js_round(faces.EYE_Y * s)    # 효과 그림은 머리가 없다
    face_x = ox + 2 + getattr(skeleton, "hx_px", 0) + dx
    return Frame(image, ox, oy + js_round(99.5 * s) + 1, js_round(skeleton.shadow_x * s), face_y, face_x)
