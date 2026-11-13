"""대전 장면을 224×126 도트 그림으로 그린다. 글자는 따로 목록으로 내어 창이 키운 뒤 시스템 글꼴로 그린다.

배치는 승인된 시안(battle-screen-size.html의 '가')을 따른다: 얼굴 칸 22×22, 체력 줄 72×7, 가운데 남은 시간,
약칭, 팀 3칸, 아래 기력 줄 50×5. 배경은 임시다(무대 그림은 뒤 단계). 실제 청사 건물은 그리지 않는다.
"""
from dataclasses import dataclass

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from ministry_fighter.content import Edition, Sheet
from ministry_fighter.view_math import GROUND_Y, SUB, VIEW_H, VIEW_W, camera_x

LINE, HUD_INK = "#1b1b2a", "#1b1b2a"
SKY, SKY_MID, SKY_LOW, CLOUD, HILL = "#6fb7ee", "#9bd0f5", "#cfeafc", "#ffffff", "#8cc7a1"
FLOOR, FLOOR_MARK, SHADOW = "#cfc6b8", "#a89e90", "#a89e90"
PORTRAIT = "#f4f1ea"
BAR_FILL, BAR_LOST = "#f2c230", "#59607a"
GAUGE, GAUGE_HALF, GAUGE_FULL = "#3aa0e8", "#5ad17a", "#ffd84a"      # 기력: 절반 아래·절반 이상·가득
DIM = QColor(20, 28, 56, 110)                    # 필살기 순간 배경을 가라앉힌다(번쩍이지 않는다)
TEXT_WIN, TEXT_LOSE, TEXT_DRAW, TEXT_TIME = "이겼다!", "졌다…", "무승부", "시간 끝"
TEXT_AGAIN = "Z: 다시 겨루기"
BAR_X, BAR_Y, BAR_W, BAR_H = 26, 5, 72, 7
FACE = 22
GAUGE_W, GAUGE_H = 50, 5
EFFECT_FRAME_TICKS = 4
_CLOUDS = ((40, 30), (150, 35), (262, 29))


@dataclass(frozen=True)
class Text:
    """도트 좌표의 글자. px는 글자 높이(도트)이고 창이 배율을 곱해 그린다."""
    x: int
    y: int
    text: str
    px: int
    align: str = "left"                          # left·center·right
    color: str = HUD_INK
    bold: bool = True


def screen_x(match, x: int) -> int:
    """무대 x(1/16 도트) → 화면 x(도트)."""
    a, b = match.fighters
    return x // SUB - camera_x(a.x, b.x)


def upscale(image: QImage, k: int) -> QImage:
    """도트 하나를 k×k 기기 픽셀로(보간 없음)."""
    return image.scaled(image.width() * k, image.height() * k, Qt.IgnoreAspectRatio, Qt.FastTransformation)


def text_font(text: Text, k: int) -> QFont:
    """k배 화면에서 이 글자를 그리는 글꼴."""
    font = QFont()
    font.setFamilies(["Malgun Gothic", "Segoe UI Symbol"])
    font.setStyleStrategy(QFont.NoSubpixelAntialias)          # 그림 위에 그리므로 색 번짐(ClearType) 없이 그린다
    font.setPixelSize(max(8, text.px * k))
    font.setBold(text.bold)
    return font


def draw_text(painter: QPainter, text: Text, k: int) -> None:
    """도트 좌표의 글자를 k배 키운 그림 위에 시스템 글꼴로 그린다."""
    painter.setFont(text_font(text, k))
    painter.setPen(QColor(text.color))
    metrics = painter.fontMetrics()
    width = metrics.horizontalAdvance(text.text)
    left = text.x * k - {"left": 0, "center": width // 2, "right": width}[text.align]
    painter.drawText(left, text.y * k + metrics.ascent(), text.text)


class Atlas:
    """구운 시트에서 장을 꺼낸다. 왼쪽을 보는 장은 뒤집어 만들어 둔다."""

    def __init__(self, sheet: Sheet):
        self.sheet = sheet
        self._image = QImage(str(sheet.path)).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        self._frames: dict = {}

    def origin(self, facing: int = 1) -> tuple:
        x, y = self.sheet.origin
        return (x if facing >= 0 else self.sheet.cell[0] - 1 - x), y

    def frame(self, anim: str, index: int, facing: int = 1) -> QImage:
        key = (anim, index, facing >= 0)
        found = self._frames.get(key)
        if found is None:
            cells = self.sheet.animations[anim]
            cell = cells[min(index, len(cells) - 1)]
            width, height = self.sheet.cell
            found = self._image.copy((cell % self.sheet.columns) * width, (cell // self.sheet.columns) * height,
                                     width, height)
            if facing < 0:
                found = found.flipped(Qt.Horizontal)
            self._frames[key] = found
        return found


class ScenePainter:
    def __init__(self, edition: Edition):
        self.edition = edition
        self.atlases = {identity: Atlas(character.sheet) for identity, character in edition.characters.items()}
        self.effects = Atlas(edition.effects)

    # ── 그림 ──
    def paint(self, match) -> QImage:
        image = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
        a, b = match.fighters
        camera = camera_x(a.x, b.x)
        painter = QPainter(image)
        try:
            self._backdrop(painter, camera)
            if match.flash > 0:
                painter.fillRect(0, 0, VIEW_W, GROUND_Y, DIM)
            for fighter in match.fighters:
                self._shadow(painter, fighter, camera)
            order = (b, a) if a.state == "attack" and b.state != "attack" else (a, b)   # 공격하는 쪽을 앞에
            for fighter in order:
                self._fighter(painter, fighter, camera)
            for shot in match.projectiles:
                frames = self.effects.sheet.animations[shot.spec.effect]
                self._effect(painter, shot.spec.effect, shot.age // EFFECT_FRAME_TICKS % len(frames),
                             shot.x // SUB - camera, GROUND_Y - shot.y // SUB, shot.direction)
            for effect in match.effects:
                self._effect(painter, effect.name, effect.age // EFFECT_FRAME_TICKS,
                             effect.x - camera, GROUND_Y - effect.y, 1)
            self._hud(painter, match)
        finally:
            painter.end()
        return image

    def _backdrop(self, painter: QPainter, camera: int) -> None:
        painter.fillRect(0, 0, VIEW_W, VIEW_H, QColor(SKY))
        painter.fillRect(0, 30, VIEW_W, 30, QColor(SKY_MID))
        painter.fillRect(0, 50, VIEW_W, VIEW_H - 50, QColor(SKY_LOW))
        for x, y in _CLOUDS:                                         # 먼 것일수록 화면을 덜 따라 움직인다
            left = x - camera * 3 // 10
            painter.fillRect(left, y, 18, 4, QColor(CLOUD))
            painter.fillRect(left + 4, y - 3, 9, 3, QColor(CLOUD))
        shift = camera * 6 // 10 % 46
        for left in range(-10 - shift, VIEW_W, 46):
            painter.fillRect(left, GROUND_Y - 30, 40, 30, QColor(HILL))
            painter.fillRect(left + 8, GROUND_Y - 35, 24, 5, QColor(HILL))
        painter.fillRect(0, GROUND_Y, VIEW_W, 1, QColor(LINE))
        painter.fillRect(0, GROUND_Y + 1, VIEW_W, VIEW_H - GROUND_Y - 1, QColor(FLOOR))
        for left in range(6 - camera % 16 - 16, VIEW_W, 16):
            painter.fillRect(left, GROUND_Y + 6, 9, 1, QColor(FLOOR_MARK))
            painter.fillRect(left - 6, GROUND_Y + 13, 9, 1, QColor(FLOOR_MARK))

    def _shadow(self, painter: QPainter, fighter, camera: int) -> None:
        width = max(10, 22 - fighter.y // SUB // 4)                  # 높이 뜰수록 그림자가 작다
        painter.fillRect(fighter.x // SUB - camera - width // 2, GROUND_Y + 2, width, 3, QColor(SHADOW))

    def _fighter(self, painter: QPainter, fighter, camera: int) -> None:
        atlas = self.atlases[fighter.character.id]
        origin_x, origin_y = atlas.origin(fighter.facing)
        painter.drawImage(fighter.x // SUB - camera - origin_x, GROUND_Y - fighter.y // SUB - origin_y,
                          atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing))

    def _effect(self, painter: QPainter, name: str, index: int, x: int, y: int, facing: int) -> None:
        origin_x, origin_y = self.effects.origin(facing)
        painter.drawImage(x - origin_x, y - origin_y, self.effects.frame(name, index, facing))

    def _hud(self, painter: QPainter, match) -> None:
        half = VIEW_W // 2
        for side, fighter in enumerate(match.fighters):
            right = side == 1
            # 얼굴 칸
            face_x = VIEW_W - FACE - 2 if right else 2
            painter.fillRect(face_x, 2, FACE, FACE, QColor(LINE))
            painter.fillRect(face_x + 1, 3, FACE - 2, FACE - 2, QColor(PORTRAIT))
            atlas = self.atlases[fighter.character.id]
            facing = -1 if right else 1
            origin_x, origin_y = atlas.origin(facing)
            painter.save()
            painter.setClipRect(QRect(face_x + 1, 3, FACE - 2, FACE - 2))
            painter.drawImage(face_x + 11 - origin_x - 2 * facing, 4 - (origin_y - 37), atlas.frame("idle", 0, facing))
            painter.restore()
            # 체력 줄: 오른쪽 사람의 줄은 가운데 쪽부터 줄어든다
            bar_x = half + 14 if right else BAR_X
            inner = BAR_W - 2
            filled = (inner * max(0, fighter.health) + fighter.stats.health // 2) // fighter.stats.health
            painter.fillRect(bar_x, BAR_Y, BAR_W, BAR_H, QColor(LINE))
            painter.fillRect(bar_x + 1, BAR_Y + 1, inner, BAR_H - 2, QColor(BAR_LOST))
            painter.fillRect(bar_x + 1 + (inner - filled if right else 0), BAR_Y + 1, filled, BAR_H - 2,
                             QColor(BAR_FILL))
            # 팀 3칸(지금은 한 명만 겨룬다)
            for slot in range(3):
                x = bar_x + BAR_W - 45 - slot * 7 if right else bar_x + 40 + slot * 7
                painter.fillRect(x, 17, 5, 5, QColor(LINE))
                painter.fillRect(x + 1, 18, 3, 3, QColor(BAR_FILL if slot == 0 else BAR_LOST))
            # 기력 줄
            gauge_x = VIEW_W - GAUGE_W - 4 if right else 4
            inner = GAUGE_W - 2
            filled = inner * fighter.meter // 100
            painter.fillRect(gauge_x, VIEW_H - 8, GAUGE_W, GAUGE_H, QColor(LINE))
            painter.fillRect(gauge_x + 1, VIEW_H - 7, inner, GAUGE_H - 2, QColor(PORTRAIT))
            painter.fillRect(gauge_x + 1 + (inner - filled if right else 0), VIEW_H - 7, filled, GAUGE_H - 2,
                             QColor(GAUGE_FULL if fighter.meter >= 100 else GAUGE_HALF if fighter.meter >= 50
                                    else GAUGE))
            painter.fillRect(gauge_x + 1 + (inner // 2 - 1 if right else inner // 2), VIEW_H - 7, 1, 1,
                             QColor(LINE))                         # 절반 눈금(강화판을 쓸 수 있는 자리)

    # ── 글자 ──
    def texts(self, match) -> list:
        half = VIEW_W // 2
        left, right = match.fighters
        result = [
            Text(half, 2, str(match.seconds_left()), 11, "center"),
            Text(BAR_X, 13, left.character.short_name, 7, "left"),
            Text(half + 14 + BAR_W, 13, right.character.short_name, 7, "right"),
        ]
        if match.phase == "over":
            headline = {"left": TEXT_WIN, "right": TEXT_LOSE}.get(match.result, TEXT_DRAW)
            if match.reason == "time":                   # 결과 글은 캐릭터 머리 위(화면 y 66)보다 높이 둔다
                result.append(Text(half, 25, TEXT_TIME, 7, "center"))
            result.append(Text(half, 33, headline, 15, "center"))
            result.append(Text(half, 54, TEXT_AGAIN, 7, "center", bold=False))
        return result
