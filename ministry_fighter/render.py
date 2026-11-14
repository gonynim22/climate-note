"""대전 장면을 224×126 도트 그림으로 그린다. 글자는 따로 목록으로 내어 창이 키운 뒤 시스템 글꼴로 그린다.

상태 표시(얼굴 칸·체력 줄·시간·이름판·팀 표·기력)는 Qt 없는 hud.py가 낸 목록을 칠한다(A안 '층진 금속 틀',
2026-11-13 사용자 결정. 브라우저 확인판도 같은 목록을 칠한다). 배경은 연도판의 무대 그림(320×126 도트 한 장,
2026-11-14 사용자가 만든 청사 앞마당)을 카메라만큼 밀어 그린다. 무대 그림이 없거나 읽지 못하면 임시 무대(하늘·언덕·바닥)다.
실제 청사 건물·정부 상징은 그리지 않는다.

메뉴 화면은 Qt 없는 screens.py가 낸 층을 GamePainter가 k배 화면에 바로 칠한다(상자·그림은 k배 정수 확대).
"""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from ministry_fighter import hud, screens
from ministry_fighter.content import Edition, Sheet
from ministry_fighter.hud import TEXT_AGAIN, TEXT_DRAW, TEXT_LOSE, TEXT_TIME, TEXT_WIN, Text  # noqa: F401 (창이 쓴다)
from ministry_fighter.view_math import GROUND_Y, STAGE_W, SUB, VIEW_H, VIEW_W, camera_x

LINE = HUD_INK = hud.INK
SKY, SKY_MID, SKY_LOW, CLOUD, HILL = "#6fb7ee", "#9bd0f5", "#cfeafc", "#ffffff", "#8cc7a1"
FLOOR, FLOOR_MARK = "#cfc6b8", "#a89e90"
SHADOW = QColor(40, 32, 40, 110)                 # 반투명: 어느 바닥 그림 위에서도 발밑이 어둡게 보인다
DIM = QColor(20, 28, 56, 110)                    # 필살기 순간 배경을 가라앉힌다(번쩍이지 않는다)
EFFECT_FRAME_TICKS = 4
MENU_CAMERA = (STAGE_W - VIEW_W) // 2           # 메뉴 화면 바닥은 무대 가운데
_ON_STAGE = ("fight", "paused", "movelist")     # 판(장면과 상태 표시) 위에 그리는 화면
_CLOUDS = ((40, 30), (150, 35), (262, 29))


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
    """도트 좌표의 글자를 k배 키운 그림 위에 시스템 글꼴로 그린다. outline이 있으면 둘레를 그 색으로 두른다."""
    painter.setFont(text_font(text, k))
    metrics = painter.fontMetrics()
    width = metrics.horizontalAdvance(text.text)
    left = text.x * k - {"left": 0, "center": width // 2, "right": width}[text.align]
    top = text.y * k + metrics.ascent()
    if text.outline:
        painter.setPen(QColor(text.outline))
        step = max(1, k // 2)
        for dx, dy in ((-step, 0), (step, 0), (0, -step), (0, step), (step, step)):
            painter.drawText(left + dx, top + dy, text.text)
    painter.setPen(QColor(text.color))
    painter.drawText(left, top, text.text)


def paint_backdrop(painter: QPainter, camera: int, stage: QImage | None = None) -> None:
    """무대: stage(무대 폭 그림)를 카메라만큼 왼쪽으로 밀어 그린다. 없으면 임시 무대(하늘·구름·언덕·바닥)."""
    if stage is not None:
        painter.drawImage(-camera, 0, stage)
        return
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


def silhouette(frame: QImage, color: str) -> QImage:
    """그림의 칠한 자리만 한 색으로(빈 자리 그림자)."""
    out = QImage(frame.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    try:
        painter.drawImage(0, 0, frame)
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.fillRect(out.rect(), QColor(color))
    finally:
        painter.end()
    return out


EYE_ROW = 10        # 얼굴 칸 위 끝 + 2에서 눈 윗줄까지(기후부에서 예전 식 '발 기준 37칸 위'와 같은 자리가 나오는 값)


def _portrait_at(face, atlas) -> tuple:
    """얼굴 칸에 넣을 서 있는 첫 장의 왼쪽 위(도트). 시트 목록의 얼굴 기준점(기준 x + 2, 눈 윗줄)을 칸 가운데·
    위 끝 + 2 + EYE_ROW에 맞춘다. 키가 달라도 눈이 같은 줄에 온다(큰 캐릭터는 머리 꼭대기가 잘릴 수 있다,
    몸 다양화 설계 5.1)."""
    face_x, face_y = atlas.sheet.face
    if face.facing < 0:
        face_x = atlas.sheet.cell[0] - 1 - face_x
    return face.x + face.w // 2 - face_x, face.y + 2 + EYE_ROW - face_y


def paint_layers(painter: QPainter, layers, k: int, atlases: dict) -> None:
    """screens·hud의 층을 k배 화면에 차례로 칠한다: 층마다 상자 → 몸 그림 → 얼굴 칸 → 글자.

    상자·몸 그림·얼굴 칸은 도트 하나를 k×k로(보간 없이) 키워 칠하고, 글자는 k배 화면 글꼴로 그린다.
    """
    for layout in layers:
        for box in layout.boxes:
            color = QColor(box.color)
            color.setAlpha(box.alpha)
            painter.fillRect(box.x * k, box.y * k, box.w * k, box.h * k, color)
        for figure in layout.figures:
            atlas = atlases[figure.character_id]
            origin_x, origin_y = atlas.origin(figure.facing)
            painter.drawImage((figure.x - origin_x) * k, (figure.y - origin_y) * k,
                              atlas.scaled(figure.anim, figure.frame, figure.facing, k))
        for face in layout.portraits:
            atlas = atlases[face.character_id]
            x, y = _portrait_at(face, atlas)
            painter.save()
            painter.setClipRect(QRect(face.x * k, face.y * k, face.w * k, face.h * k))
            painter.drawImage(x * k, y * k, atlas.scaled("idle", 0, face.facing, k, face.shade))
            painter.restore()
        for text in layout.texts:
            draw_text(painter, text, k)


class Atlas:
    """구운 시트에서 장을 꺼낸다. 왼쪽을 보는 장은 뒤집어 만들어 둔다.

    키운 장(scaled)은 마지막 배율 하나만 기억한다: 배율이 바뀌면(창 크기를 바꾸면) 앞 배율의 장을 버린다. 판을 그리는
    쪽(ScenePainter)이 새 판에서 그 판에 없는 캐릭터의 키운 장을 버린다(forget_scaled). 대회를 오래 치러도 쌓이지 않게
    하려는 것이다(3단계 검토가 미룬 지적, 4단계 2묶음 과제 4).
    """

    def __init__(self, sheet: Sheet):
        self.sheet = sheet
        self._image = QImage(str(sheet.path)).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        self._frames: dict = {}
        self._scaled: dict = {}
        self._zoom: int | None = None            # 키운 장의 배율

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

    def scaled(self, anim: str, index: int, facing: int, k: int, shade: str | None = None) -> QImage:
        """k배로 키운 장(보간 없음). shade면 그 한 색의 그림자. 배율이 바뀌면 앞 배율의 장을 버린다."""
        if k != self._zoom:
            self._scaled.clear()
            self._zoom = k
        key = (anim, index, facing >= 0, k, shade)
        found = self._scaled.get(key)
        if found is None:
            frame = self.frame(anim, index, facing)
            found = upscale(silhouette(frame, shade) if shade else frame, k)
            self._scaled[key] = found
        return found

    def forget_scaled(self) -> None:
        """키운 장을 모두 버린다(다시 그릴 때 만든다)."""
        self._scaled.clear()


def _load_stage(edition: Edition) -> QImage | None:
    """연도판 첫 무대 그림. 자료 검사를 지났어도 Qt가 읽지 못하면(깨진 PNG) None으로 임시 무대를 그린다."""
    if not edition.stages:
        return None
    image = QImage(str(edition.stages[0]))
    if image.isNull():
        return None
    return image.convertToFormat(QImage.Format_RGB32)


class ScenePainter:
    def __init__(self, edition: Edition):
        self.edition = edition
        self.atlases = {identity: Atlas(character.sheet) for identity, character in edition.characters.items()}
        self.effects = Atlas(edition.effects)
        self.hud = hud.Hud()                     # 붉은 꼬리(깎인 체력) 상태를 판마다 기억한다
        self.stage = _load_stage(edition)        # 무대 그림(없거나 읽지 못하면 None → 임시 무대)
        self._match = None                       # 지난번에 그린 판

    # ── 그림 ──
    def paint(self, match, *, marks: tuple | None = None, again: bool = True) -> QImage:
        """marks·again은 상태 표시에 그대로 넘긴다(3대3 팀 표, 'Z: 다시 겨루기').

        새 판이면 그 판의 두 캐릭터가 아닌 아틀라스의 키운 장(메뉴 화면이 만든 것)을 버린다.
        """
        if match is not self._match:
            self._match = match
            playing = {fighter.character.id for fighter in match.fighters}
            for identity, atlas in self.atlases.items():
                if identity not in playing:
                    atlas.forget_scaled()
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
            self._hud(painter, match, marks, again)
        finally:
            painter.end()
        return image

    def _backdrop(self, painter: QPainter, camera: int) -> None:
        paint_backdrop(painter, camera, self.stage)

    def _shadow(self, painter: QPainter, fighter, camera: int) -> None:
        width = max(10, 22 - fighter.y // SUB // 4)                  # 높이 뜰수록 그림자가 작다
        painter.fillRect(fighter.x // SUB - camera - width // 2, GROUND_Y + 2, width, 3, SHADOW)

    def _fighter(self, painter: QPainter, fighter, camera: int) -> None:
        atlas = self.atlases[fighter.character.id]
        origin_x, origin_y = atlas.origin(fighter.facing)
        painter.drawImage(fighter.x // SUB - camera - origin_x, GROUND_Y - fighter.y // SUB - origin_y,
                          atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing))

    def _effect(self, painter: QPainter, name: str, index: int, x: int, y: int, facing: int) -> None:
        origin_x, origin_y = self.effects.origin(facing)
        painter.drawImage(x - origin_x, y - origin_y, self.effects.frame(name, index, facing))

    def _hud(self, painter: QPainter, match, marks: tuple | None, again: bool) -> None:
        layout = self.hud.layout(match, marks=marks, again=again)
        for box in layout.boxes:
            painter.fillRect(box.x, box.y, box.w, box.h, QColor(box.color))
        for face in layout.portraits:
            atlas = self.atlases[face.character_id]
            x, y = _portrait_at(face, atlas)
            painter.save()
            painter.setClipRect(QRect(face.x, face.y, face.w, face.h))
            painter.drawImage(x, y, atlas.frame("idle", 0, face.facing))
            painter.restore()

    # ── 글자 ──
    def texts(self, match, *, marks: tuple | None = None, again: bool = True) -> list:
        """상태 표시와 판 결과의 글자(같은 틱에 다시 불러도 상태가 바뀌지 않는다)."""
        return list(self.hud.layout(match, marks=marks, again=again).texts)


class GamePainter:
    """flow.Game의 지금 화면을 k배 그림으로(앱 창과 녹화 도구가 같이 쓴다).

    판이 있는 화면(겨루기·멈춤·기술표)은 장면과 상태 표시를 키운 뒤 그 글자를, 나머지는 메뉴 바닥(무대 가운데)을
    키운 뒤, 그 위에 screens.layers의 층을 칠한다. 자료를 읽지 못했으면(edition None) 안내 화면만 그린다.
    """

    def __init__(self, edition: Edition | None):
        self.edition = edition
        self.scene = ScenePainter(edition) if edition is not None else None

    @property
    def atlases(self) -> dict:
        return self.scene.atlases if self.scene is not None else {}

    def frame(self, game, k: int) -> QImage:
        match = game.match
        if self.scene is not None and match is not None and game.mode in _ON_STAGE:
            options = screens.scene_options(game)
            image = upscale(self.scene.paint(match, **options), k)
            texts = self.scene.texts(match, **options)
        else:
            small = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
            backdrop = QPainter(small)
            try:
                paint_backdrop(backdrop, MENU_CAMERA, self.scene.stage if self.scene is not None else None)
            finally:
                backdrop.end()
            image, texts = upscale(small, k), []
        painter = QPainter(image)
        try:
            for text in texts:
                draw_text(painter, text, k)
            paint_layers(painter, screens.layers(game), k, self.atlases)
        finally:
            painter.end()
        return image
