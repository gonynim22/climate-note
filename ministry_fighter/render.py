"""대전 장면을 224×126 도트 그림으로 그린다. 글자는 따로 목록으로 내어 창이 키운 뒤 시스템 글꼴로 그린다.

상태 표시(얼굴 칸·체력 줄·시간·이름판·팀 표·기력)는 Qt 없는 hud.py가 낸 목록을 칠한다(A안 '층진 금속 틀',
2026-11-13 사용자 결정. 브라우저 확인판도 같은 목록을 칠한다). 배경은 연도판의 무대(층 그림, Backdrop)이고, 무대가
없거나 그림을 읽지 못하면 임시 배경(하늘·언덕·바닥)이다. 물 무대는 발목까지 잠기고(wade_fighter) 그림자가 없다.

메뉴 화면은 Qt 없는 screens.py가 낸 층을 GamePainter가 k배 화면에 바로 칠한다(상자·그림은 k배 정수 확대).

시작·결과 그림(READY·FIGHT!·K.O.·결과 큰 글자·도장, 손질 1묶음)은 hud가 'banner:<이름>' 그림으로 내고 ScenePainter.overlay가
키운 장면 위에 보간 없이(crisp) 그린 뒤 글자를 얹는다. 그림은 data/banners/<이름>.png(개발 도구가 굽는다)다.

대전 화면 위 얼굴 칸은 대표 일러스트에서 자른 얼굴(data/<연도>/faces/<캐릭터>.png, 손질 3묶음)을 overlay가 키운 화면에
부드럽게 줄여 그린다(오른쪽 칸은 뒤집어 마주 본다). 얼굴 그림이 없으면 도트 얼굴(서 있는 첫 장의 머리)이다.
"""
from concurrent.futures import ThreadPoolExecutor
import logging
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter

from ministry_fighter import content, ending_scenes, evolution, hud, opening_scenes, prologue_scenes, screens
from ministry_fighter.prologue import PREFIX as PROLOGUE_PREFIX
from ministry_fighter.content import Arena, Edition, Sheet, Wade
from ministry_fighter.hud import TEXT_AGAIN, TEXT_DRAW, TEXT_LOSE, TEXT_TIME, TEXT_WIN, Picture, Text  # noqa: F401 (창이 쓴다)
from ministry_fighter.view_math import GLYPH, GROUND_Y, STAGE_W, SUB, VIEW_H, VIEW_W, camera_x, glyph_pixels

_logger = logging.getLogger("app_error")

LINE = HUD_INK = hud.INK
SKY, SKY_MID, SKY_LOW, CLOUD, HILL = "#6fb7ee", "#9bd0f5", "#cfeafc", "#ffffff", "#8cc7a1"
FLOOR, FLOOR_MARK = "#cfc6b8", "#a89e90"
SHADOW = QColor(40, 32, 40, 110)                 # 반투명: 어느 무대 바닥 위에서도 발밑이 어둡게 보인다
SHADOW_ROWS = ((-1, 4), (0, 1), (1, 0), (2, 3))  # (발 줄에서 떨어진 줄, 양쪽 안으로 들인 칸): 발밑에 붙은 둥근 덩어리
DIM = QColor(20, 28, 56, 150)                    # 필살기 순간 배경을 가라앉힌다(번쩍이지 않는다, 컷인 설계로 110→150)
EFFECT_FRAME_TICKS = 4
MENU_CAMERA = (STAGE_W - VIEW_W) // 2           # 메뉴 화면 바닥은 무대 가운데
ART = "art:"                                     # 대표 일러스트 그림 이름의 머리(초필살기 컷인)
_ON_STAGE = ("fight", "paused", "movelist")     # 판(장면과 상태 표시) 위에 그리는 화면
_CLOUDS = ((40, 30), (150, 35), (262, 29))


def screen_x(match, x: int) -> int:
    """무대 x(1/16 도트) → 화면 x(도트)."""
    a, b = match.fighters
    return x // SUB - camera_x(a.x, b.x)


def upscale(image: QImage, k: int) -> QImage:
    """도트 하나를 k×k 기기 픽셀로(보간 없음)."""
    return image.scaled(image.width() * k, image.height() * k, Qt.IgnoreAspectRatio, Qt.FastTransformation)


# 게임 글꼴에 없어 시스템 글꼴로 대신 그리기를 허락한 글자: 기술표·조작 안내의 방향(바꾸면 커맨드 뜻이 흐려진다)과
# 연습 방 시계의 '시간 없음'(∞)
FALLBACK_OK: frozenset = frozenset("←↑→↓↘↙∞")
SYSTEM_FAMILIES = ["Malgun Gothic", "Segoe UI Symbol"]    # 게임 글꼴이 없거나 화면이 아주 작을 때, 없는 글자를 대신 그릴 때
_game_font: dict = {}                                       # "family": 읽은 게임 글꼴 가족(못 읽었으면 None). 비면 아직 안 읽음


def game_family() -> str | None:
    """게임 글꼴(Neo둥근모)의 가족 이름. 처음 부를 때 한 번 읽고, 없거나 못 읽으면 None이며 app_error에 한 줄 남긴다."""
    if "family" not in _game_font:
        path = content.font_file()
        ident = QFontDatabase.addApplicationFont(str(path)) if path.is_file() else -1
        families = QFontDatabase.applicationFontFamilies(ident) if ident >= 0 else []
        _game_font["family"] = families[0] if families else None
        if _game_font["family"] is None:
            _logger.error("정부대전 글꼴을 읽지 못했습니다")
    return _game_font["family"]


def reset_game_family() -> None:
    """시험용: 다음 game_family()가 글꼴을 다시 읽게 한다."""
    _game_font.clear()


def text_font(text: Text, k: int) -> QFont:
    """k배 화면에서 이 글자를 그리는 글꼴. 게임 글꼴은 16화소 배수·안티에일리어싱 없이 또렷하게(굵게 흉내 없음), 그
    크기가 너무 커지는 작은 배율과 글꼴이 없을 때는 시스템 글꼴이다."""
    family = game_family()
    size = glyph_pixels(text.px, k) if family is not None else None
    font = QFont()
    if size is not None:
        font.setFamilies([family, *SYSTEM_FAMILIES])
        font.setPixelSize(size)
        font.setStyleStrategy(QFont.NoAntialias)
        font.setHintingPreference(QFont.PreferNoHinting)
        font.setBold(False)
        return font
    font.setFamilies(SYSTEM_FAMILIES)
    font.setStyleStrategy(QFont.NoSubpixelAntialias)          # 그림 위에 그리므로 색 번짐(ClearType) 없이 그린다
    font.setPixelSize(max(8, text.px * k))
    font.setBold(text.bold)
    return font


def _is_pixel(font: QFont) -> bool:
    return bool(font.styleStrategy() & QFont.NoAntialias)


def _outline_step(font: QFont, k: int) -> int:
    """테두리 칸(화소): 게임 글꼴은 글꼴 한 칸(size // 16), 시스템 글꼴은 배율의 절반."""
    return font.pixelSize() // GLYPH if _is_pixel(font) else max(1, k // 2)


def _whole(text: Text) -> str:
    """그리는 한 줄 전체: lead가 있으면 lead, 한 칸, 글."""
    return f"{text.lead} {text.text}" if text.lead else text.text


def _origin(text: Text, k: int, metrics: QFontMetrics) -> tuple:
    """글자를 그리는 기준점(왼쪽 x, 글줄 y)과 진행 폭(화면 화소). 폭은 lead까지 한 줄 전체다."""
    width = metrics.horizontalAdvance(_whole(text))
    left = text.x * k - {"left": 0, "center": width // 2, "right": width}[text.align]
    return left, text.y * k + metrics.ascent(), width


def text_rect(text: Text, k: int) -> tuple:
    """draw_text가 이 글자를 칠하는 자리(화면 화소 x, y, 폭, 높이): 글줄 상자와 실제 잉크 상자를 합치고 테두리만큼
    넓힌다(대신 그린 글자의 느슨한 글줄 상자는 쓰지 않는다)."""
    font = text_font(text, k)
    metrics = QFontMetrics(font)
    left, base, width = _origin(text, k, metrics)
    shape = metrics.tightBoundingRect(_whole(text))
    x0 = min(left, left + shape.x())
    y0 = min(text.y * k, base + shape.y())
    x1 = max(left + width, left + shape.x() + shape.width())
    y1 = max(text.y * k + metrics.height(), base + shape.y() + shape.height())
    pad = _outline_step(font, k) if text.outline else 0
    return x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad


def draw_text(painter: QPainter, text: Text, k: int) -> None:
    """도트 좌표의 글자를 k배 키운 그림 위에 그린다(text_font). outline이 있으면 둘레를 그 색으로 두른다."""
    font = text_font(text, k)
    painter.setFont(font)
    left, top, _ = _origin(text, k, painter.fontMetrics())
    pixel = _is_pixel(font)
    smooth = painter.testRenderHint(QPainter.TextAntialiasing)
    if pixel:
        painter.setRenderHint(QPainter.TextAntialiasing, False)
    opacity = painter.opacity()
    if text.alpha < 255:
        painter.setOpacity(opacity * text.alpha / 255)
    try:
        if text.outline:
            painter.setPen(QColor(text.outline))
            step = _outline_step(font, k)
            for dx, dy in ((-step, 0), (step, 0), (0, -step), (0, step), (step, step)):
                painter.drawText(left + dx, top + dy, _whole(text))
        if text.lead:
            painter.setPen(QColor(text.lead_color or text.color))
            painter.drawText(left, top, text.lead)
            left += painter.fontMetrics().horizontalAdvance(text.lead + " ")
        painter.setPen(QColor(text.color))
        painter.drawText(left, top, text.text)
    finally:
        painter.setOpacity(opacity)
        if pixel:
            painter.setRenderHint(QPainter.TextAntialiasing, smooth)


def paint_backdrop(painter: QPainter, camera: int) -> None:
    """임시 무대: 하늘·구름·언덕·바닥(도트 좌표). 실제 청사 건물은 그리지 않는다."""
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


OUT_SHADE_ALPHA = 70                     # 팀 얼굴 칸의 진 사람: 흑백 얼굴 위 검정 가라앉힘(0~255)
OUT_CROSS = hud.TRAIL                    # 그 위 빨간 X(체력 줄 붉은 꼬리 색)


def greyed(image: QImage) -> QImage:
    """밝기만 남긴 그림(투명도는 그대로). 팀 얼굴 칸의 진 사람."""
    source = image.convertToFormat(QImage.Format_ARGB32)
    out = source.convertToFormat(QImage.Format_Grayscale8).convertToFormat(QImage.Format_ARGB32)
    painter = QPainter(out)
    try:
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)   # 원래 투명도를 씌운다
        painter.drawImage(0, 0, source)
    finally:
        painter.end()
    return out


def _grey_of(name: str) -> QColor:
    value = QColor(name)
    level = round(0.299 * value.red() + 0.587 * value.green() + 0.114 * value.blue())
    return QColor(level, level, level)


def paint_out_mark(painter: QPainter, x: float, y: float, w: float, h: float, line: int) -> None:
    """진 사람 칸(화면 화소 x, y, w, h)에 가라앉힘과 빨간 X. line은 X 굵기(화소). 맞춘 정수 화소에 그린다(흐리지 않게)."""
    painter.fillRect(QRectF(x, y, w, h), QColor(0, 0, 0, OUT_SHADE_ALPHA))
    steps = int(min(w, h))
    for i in range(steps):
        for dx in range(line):
            painter.fillRect(int(x + i + dx - line // 2), int(y + i), 1, 1, QColor(OUT_CROSS))
            painter.fillRect(int(x + w - 1 - i - dx + line // 2), int(y + i), 1, 1, QColor(OUT_CROSS))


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


GLOW_STEPS = tuple((dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)   # 빛 테두리: 여덟 방향 1도트


def glow_outline(frame: QImage, unit: int) -> QImage:
    """받는 창의 몸 둘레 빛(2026-11-19 시안 A): 그림 실루엣을 빛 색(hud.GLOW)으로 칠해 여덟 방향으로 unit(도트 하나의
    화소)씩 민 합. 크기는 그림보다 양쪽 unit씩 크고, (left − unit, top − unit)에 그린 뒤 캐릭터를 위에 그린다."""
    glow = silhouette(frame, hud.GLOW)
    out = QImage(frame.width() + 2 * unit, frame.height() + 2 * unit, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    try:
        for dx, dy in GLOW_STEPS:
            painter.drawImage(unit + dx * unit, unit + dy * unit, glow)
    finally:
        painter.end()
    return out


def _paint_glow(painter: QPainter, frame: QImage, left: int, top: int, unit: int, wade: Wade | None) -> None:
    """빛 테두리를 캐릭터 밑에 깐다. 물 무대면 수면 줄 위로만(수면 아래 몸 둘레는 그리지 않는다)."""
    painter.save()
    try:
        if wade is not None:
            surface = (GROUND_Y - wade.depth) * unit
            painter.setClipRect(QRect(left - unit, top - unit, frame.width() + 2 * unit, max(0, surface - top + unit)))
        painter.drawImage(left - unit, top - unit, glow_outline(frame, unit))
    finally:
        painter.restore()


GHOST_CACHE = 32    # 달리기 점프 잔상 실루엣을 담아 두는 수(넘치면 비운다. 한 점프에 장 수가 적어 틱마다 새로 칠하지 않는다)
_ghost_tints: dict = {}


def ghost_tint(key: tuple, frame, color: str) -> QImage:
    """달리기 점프 잔상: 그 장의 실루엣을 대표색 한 색으로. 키운 화면의 장은 부를 때마다 새로 만들어지므로 장 이름
    key(캐릭터·동작·장·방향·배율·그림 종류)와 색으로 담아 두고, 없을 때만 frame()으로 장을 꺼내 칠한다(최종 검토 I1)."""
    found = _ghost_tints.get((key, color))
    if found is None:
        if len(_ghost_tints) >= GHOST_CACHE:
            _ghost_tints.clear()
        found = _ghost_tints[(key, color)] = silhouette(frame(), color)
    return found


def _paint_ghosts(painter: QPainter, fighter, place, unit: int, wade: Wade | None, motion: bool) -> None:
    """달리기 점프 잔상(hud.run_jump_ghosts)을 몸 밑에 옅은 것부터 깐다. place(ghost)는 (장 이름, 장 꺼내기, 왼쪽, 위).
    물 무대면 빛 테두리처럼 수면 줄 위로만."""
    ghosts = hud.run_jump_ghosts(fighter, motion)
    if not ghosts:
        return
    color = fighter.shown.accent
    painter.save()
    try:
        for ghost in ghosts:
            key, frame, left, top = place(ghost)
            tint = ghost_tint(key, frame, color)
            if wade is not None:
                surface = (GROUND_Y - wade.depth) * unit
                painter.setClipRect(QRect(left, top, tint.width(), max(0, surface - top)))
            painter.setOpacity(ghost.alpha / 255)
            painter.drawImage(left, top, tint)
    finally:
        painter.restore()


EYE_ROW = 10        # 얼굴 칸 위 끝 + 2에서 눈 윗줄까지(기후부에서 예전 식 '발 기준 37칸 위'와 같은 자리가 나오는 값)


def _portrait_at(face, atlas) -> tuple:
    """얼굴 칸에 넣을 서 있는 첫 장의 왼쪽 위(도트). 시트 목록의 얼굴 기준점(기준 x + 2, 눈 윗줄)을 칸 가운데·
    위 끝 + 2 + EYE_ROW에 맞춘다. 키가 달라도 눈이 같은 줄에 온다(큰 캐릭터는 머리 꼭대기가 잘릴 수 있다,
    몸 다양화 설계 5.1)."""
    face_x, face_y = atlas.sheet.face
    if face.facing < 0:
        face_x = atlas.sheet.cell[0] - 1 - face_x
    return face.x + face.w // 2 - face_x, face.y + 2 + EYE_ROW - face_y


SHADE_KEY = "#shade:"                 # 그림자 그림의 이름 꼬리(GamePainter.picture, 원본 그림과 같은 곳에 둔다)


def paint_picture(painter: QPainter, item: Picture, k: int, image: QImage) -> None:
    """그림 한 장을 k배 화면의 상자(item.x·k …)에 늘려 그린다: 자르기(source) → 뒤집기 → 돌리기(상자 가운데) → 투명도."""
    left, top, width, height = item.source if item.source is not None else (0, 0, image.width(), image.height())
    painter.save()
    try:
        if item.clip is not None:
            x, y, w, h = item.clip
            painter.setClipRect(QRectF(x * k, y * k, w * k, h * k))
        painter.setRenderHint(QPainter.SmoothPixmapTransform, not item.crisp)   # 도트 그림은 보간 없이
        painter.setOpacity(item.alpha / 255)
        painter.translate((item.x + item.w / 2) * k, (item.y + item.h / 2) * k)
        if item.angle:
            painter.rotate(item.angle)
        if item.flip:
            painter.scale(-1, 1)
        painter.drawImage(QRectF(-item.w * k / 2, -item.h * k / 2, item.w * k, item.h * k), image,
                          QRectF(left, top, width, height))
    finally:
        painter.restore()


PORTRAIT_FACE_Y = 0.55     # 새 그림 얼굴 칸: 얼굴 가운데를 둘 줄(칸 위에서 칸 높이의 몫). 머리카락이 위에 조금 보인다


def paint_layers(painter: QPainter, layers, k: int, atlases: dict, art=None, picture=None,
                 sprites: "MenuSprites | None" = None, battle: "ScenePainter | None" = None) -> None:
    """screens·hud의 층을 k배 화면에 차례로 칠한다: 층마다 상자 → 일러스트 → 그림 → 몸 그림 → 얼굴 칸 → 글자.

    상자·몸 그림·얼굴 칸은 도트 하나를 k×k로(보간 없이) 키워 칠하고, 글자는 k배 화면 글꼴로 그린다. 일러스트는
    art(캐릭터, 폭, 높이)가 상자 크기(화면 화소)에 맞춰 부드럽게 줄인 그림을 상자 아래 가운데에 붙여 그린다
    (art가 없거나 그림을 읽지 못하면 그리지 않는다). 그림(Picture)은 picture(이름)이 준 원본을 paint_picture로
    그린다(없으면 그리지 않는다). sprites가 있으면 몸 그림·얼굴 칸을 새 그림으로(그 캐릭터·동작의 새 그림이 없으면
    옛 도트로) 그린다(2026-11-18).
    """
    for layout in layers:
        for box in layout.boxes:
            color = QColor(box.color)
            color.setAlpha(box.alpha)
            painter.fillRect(box.x * k, box.y * k, box.w * k, box.h * k, color)
        for item in layout.arts:
            fitted = art(item.character_id, item.w * k, item.h * k) if art is not None else None
            if fitted is None:
                continue
            painter.save()
            if item.clip is not None:
                left, top, width, height = item.clip
                painter.setClipRect(QRect(left * k, top * k, width * k, height * k))
            painter.drawImage(item.x * k + (item.w * k - fitted.width()) // 2,
                              (item.y + item.h) * k - fitted.height(), fitted)
            painter.restore()
        for item in layout.pictures:
            if picture is None:
                image = None
            else:
                image = picture(item.name, item.shade) if item.shade is not None else picture(item.name)
            if image is not None:
                paint_picture(painter, item, k, image)
        for figure in layout.figures:
            if figure.battle and battle is not None and _paint_battle_figure(painter, figure, k, battle):
                continue
            fine = sprites.figure(figure.character_id, figure.anim) if sprites is not None else None
            if fine is not None:
                left, top = fine.place(figure.x, figure.y, figure.facing, k)
                painter.drawImage(left, top, fine.frame(figure.anim, figure.frame, figure.facing, k))
                continue
            atlas = atlases[figure.character_id]
            origin_x, origin_y = atlas.origin(figure.facing)
            painter.drawImage((figure.x - origin_x) * k, (figure.y - origin_y) * k,
                              atlas.scaled(figure.anim, figure.frame, figure.facing, k))
        for face in layout.portraits:
            atlas = atlases[face.character_id]
            painter.save()
            painter.setClipRect(QRect(face.x * k, face.y * k, face.w * k, face.h * k))
            fine = sprites.portrait(face, k) if sprites is not None else None
            if fine is not None:
                painter.drawImage(*fine)
            else:
                x, y = _portrait_at(face, atlas)
                painter.drawImage(x * k, y * k, atlas.scaled("idle", 0, face.facing, k, face.shade))
            painter.restore()
        if battle is not None:
            for cell in layout.effects:
                _paint_effect_cell(painter, cell, k, battle.effects)
        for text in layout.texts:
            draw_text(painter, text, k)


def _clipped(painter: QPainter, clip: tuple | None, k: int) -> None:
    """clip(도트 x, y, w, h)이 있으면 그 밖은 칠하지 않는다(부르는 쪽이 save·restore)."""
    if clip is not None:
        left, top, width, height = clip
        painter.setClipRect(QRect(left * k, top * k, width * k, height * k))


def _paint_battle_figure(painter: QPainter, figure, k: int, battle: "ScenePainter") -> bool:
    """기술표 시범의 몸 그림을 대전 새 그림으로(판 화면의 장면과 같은 자리 식, 빛은 몸 밑). 새 그림이 없으면 거짓."""
    fine = battle.usable_hd(figure.character_id)
    if fine is None or figure.anim not in fine.sheet.animations:
        return False
    frame = fine.frame(figure.anim, figure.frame, figure.facing, k)
    left, top = fine.place(figure.x, figure.y, figure.facing, k)
    painter.save()
    try:
        _clipped(painter, figure.clip, k)
        if figure.glow:
            _paint_glow(painter, frame, left, top, k, None)
        painter.drawImage(left, top, frame)
    finally:
        painter.restore()
    return True


def _paint_effect_cell(painter: QPainter, cell, k: int, effects: "Atlas") -> None:
    """효과 시트 한 장(기술표 시범의 탄)을 도트 k배로, clip 안에만."""
    origin_x, origin_y = effects.origin(cell.facing)
    painter.save()
    try:
        _clipped(painter, cell.clip, k)
        painter.drawImage((cell.x - origin_x) * k, (cell.y - origin_y) * k,
                          upscale(effects.frame(cell.effect, cell.frame, cell.facing), k))
    finally:
        painter.restore()


class Atlas:
    """구운 시트에서 장을 꺼낸다. 왼쪽을 보는 장은 뒤집어 만들어 둔다.

    키운 장(scaled)은 마지막 배율 하나만 기억한다: 배율이 바뀌면(창 크기를 바꾸면) 앞 배율의 장을 버린다. 판을 그리는
    쪽(ScenePainter)이 새 판에서 그 판에 없는 캐릭터의 키운 장을 버린다(forget_scaled). 대회를 오래 치러도 쌓이지 않게
    하려는 것이다(3단계 검토가 미룬 지적, 4단계 2묶음 과제 4).

    시트 그림은 장을 처음 꺼낼 때 읽는다(2026-11-18 용량 줄이기): 새 그림이 기본이라 옛 도트 스물두 장을 게임을 열 때
    모두 펼쳐 둘 까닭이 없고, EXE에는 캐릭터의 옛 도트 그림이 없다(묶음 도구가 뺀다). 그림이 없으면 빈 장이 나온다
    (그려도 아무것도 보이지 않는다).
    """

    def __init__(self, sheet: Sheet):
        self.sheet = sheet
        self._sheet_image: QImage | None = None
        self._frames: dict = {}
        self._scaled: dict = {}
        self._zoom: int | None = None            # 키운 장의 배율

    @property
    def _image(self) -> QImage:
        if self._sheet_image is None:
            image = QImage(str(self.sheet.path))
            if image.isNull():
                _note_undecodable(self.sheet.path)
            self._sheet_image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
        return self._sheet_image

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


class HdAtlas:
    """새 그림 시트(sprites_hd, 2026-11-18 기후부 시험 교체)에서 장을 꺼내 키운 화면 크기로 만든다.

    시트의 칸·기준점은 새 그림 화소이고 dot_scale 화소가 대전 도트 1칸이다. 그림은 처음 꺼낼 때 한 번 읽고, 키운 장은
    쌓아 두지 않는다(펼친 시트 한 장이 54~75MB라 장까지 쌓으면 메모리가 크게 는다). 판에서 빠지면 release로 놓는다.
    읽지 못하면(파일 없음·깨짐) load가 거짓이고 ScenePainter가 그 캐릭터를 옛 도트로 그린다.
    """

    def __init__(self, sheet: Sheet):
        self.sheet = sheet
        self._image: QImage | None = None

    @property
    def loaded(self) -> bool:
        return self._image is not None

    def load(self) -> bool:
        """시트 그림을 읽어 둔다(이미 읽었으면 그대로). 읽지 못하면 거짓."""
        if self._image is None:
            image = _decoded(self.sheet.path)
            if image is None:
                return False
            self._image = image
        return True

    def release(self) -> None:
        """펼친 시트를 놓는다(다시 그리면 다시 읽는다)."""
        self._image = None

    def origin(self, facing: int = 1) -> tuple:
        """기준점(왼쪽 위에서 잰 새 그림 화소). 왼쪽을 보면 기준점 도트(dot_scale 화소)의 왼쪽 가장자리를 뒤집는다:
        cell_w − dot_scale − x(1을 빼면 dot_scale > 1에서 도트 (dot_scale − 1)/dot_scale칸 어긋난다)."""
        x, y = self.sheet.origin
        return (x if facing >= 0 else self.sheet.cell[0] - self.sheet.dot_scale - x), y

    def frame(self, anim: str, index: int, facing: int, k: int) -> QImage:
        """칸 하나를 (칸 폭·k/s, 칸 높이·k/s)로 보간 없이 키운 장(왼쪽을 보면 뒤집은 장)."""
        if not self.load():
            raise OSError(f"새 그림 시트를 읽지 못했습니다: {self.sheet.path}")
        cells = self.sheet.animations[anim]
        cell = cells[min(index, len(cells) - 1)]
        width, height = self.sheet.cell
        scale = self.sheet.dot_scale
        found = self._image.copy((cell % self.sheet.columns) * width, (cell // self.sheet.columns) * height,
                                 width, height)
        found = found.scaled(round(width * k / scale), round(height * k / scale), Qt.IgnoreAspectRatio,
                             Qt.FastTransformation)
        return found.flipped(Qt.Horizontal) if facing < 0 else found

    def place(self, x: int, y: int, facing: int, k: int) -> tuple:
        """기준점(발)이 도트 (x, y)에 오도록 한 장의 왼쪽 위(키운 화면 화소)."""
        origin_x, origin_y = self.origin(facing)
        scale = self.sheet.dot_scale
        return round(x * k - origin_x * k / scale), round(y * k - origin_y * k / scale)


RECENT_MENU = 8                          # 메뉴 시트를 펼쳐 두는 캐릭터 수(대진 화면이 한 번에 여섯 명을 세운다)


class MenuSprites:
    """메뉴·오프닝·엔딩 층(screens·opening_scenes·ending_scenes)의 몸 그림과 얼굴 칸을 새 그림으로(2026-11-18).

    몸 그림은 캐릭터마다 작은 메뉴 시트(sprites_hd/menu/<id>, content.MENU_ANIMATIONS 동작만, 한 장 펼치면 2~5MB)를
    최근 RECENT_MENU명만 펼쳐 둔다. 얼굴 칸은 모든 캐릭터의 서 있기 첫 장을 모은 한 장(sprites_hd/menu/portraits)에서
    꺼내 지금 배율로 키운 것을 둔다(선택 화면 얼굴 칸 스무 개가 대전 시트 스무 장을 펼치지 않게). 그 캐릭터·동작의
    새 그림이 없거나 시트를 읽지 못하면 None이고 paint_layers가 옛 도트로 그린다.
    """

    def __init__(self, edition: Edition):
        self.edition = edition
        self._menus: dict = {}               # 캐릭터 → HdAtlas(읽지 못했으면 None). 최근 RECENT_MENU명, 오래된 것부터
        self._portraits = HdAtlas(edition.portraits) if edition.portraits is not None else None
        self._faces: dict = {}               # (캐릭터, 오른쪽을 봄, 그림자 색) → 지금 배율로 키운 얼굴 칸 장
        self._zoom: int | None = None        # _faces의 배율

    def figure(self, ident: str, anim: str) -> HdAtlas | None:
        """그 캐릭터의 메뉴 시트(그 동작이 없거나 시트가 없거나 읽지 못하면 None). 부를 때마다 가장 최근으로 올린다."""
        character = self.edition.fighters.get(ident)
        sheet = character.sheet_menu if character is not None else None
        if sheet is None or anim not in sheet.animations:
            return None
        if ident in self._menus:
            self._menus[ident] = atlas = self._menus.pop(ident)
            return atlas
        atlas = HdAtlas(sheet)
        self._menus[ident] = atlas if atlas.load() else None
        while len(self._menus) > RECENT_MENU:
            dropped = self._menus.pop(next(iter(self._menus)))
            if dropped is not None:
                dropped.release()
        return self._menus[ident]

    def portrait(self, face, k: int) -> tuple | None:
        """얼굴 칸(hud.Portrait) 하나를 그릴 (왼쪽, 위, 장)(키운 화면 화소): 얼굴 모음의 기준점(얼굴 가운데)을 칸 가운데,
        위에서 PORTRAIT_FACE_Y 줄에 둔다. 얼굴 모음이 없거나 읽지 못했거나 그 캐릭터가 없으면 None."""
        if self._portraits is None or face.character_id not in self._portraits.sheet.animations:
            return None
        if not self._portraits.load():
            self._portraits = None
            return None
        if k != self._zoom:
            self._faces.clear()
            self._zoom = k
        key = (face.character_id, face.facing >= 0, face.shade)
        image = self._faces.get(key)
        if image is None:
            image = self._portraits.frame(face.character_id, 0, face.facing, k)
            if face.shade:
                image = silhouette(image, face.shade)
            self._faces[key] = image
        sheet = self._portraits.sheet
        origin_x, origin_y = sheet.origin                            # 얼굴 가운데(화소 사이 점): 뒤집으면 폭에서 뺀다
        if face.facing < 0:
            origin_x = sheet.cell[0] - origin_x
        x, y = face.x + face.w / 2, face.y + face.h * PORTRAIT_FACE_Y
        return round(x * k - origin_x * k / sheet.dot_scale), round(y * k - origin_y * k / sheet.dot_scale), image

    def release(self) -> None:
        """펼친 메뉴 시트를 모두 놓는다(판 화면에서는 쓰지 않는다). 얼굴 모음은 작아서 둔다."""
        for atlas in self._menus.values():
            if atlas is not None:
                atlas.release()
        self._menus.clear()

    def menu_count(self) -> int:
        """펼쳐 둔 메뉴 시트 수(시험용)."""
        return sum(1 for atlas in self._menus.values() if atlas is not None and atlas.loaded)


class Backdrop:
    """무대 하나의 층 그림(무대 설계 8절). 장을 하나라도 읽지 못하면 usable이 거짓이고 그 무대는 임시 배경이다.

    층 왼쪽 끝 = 48 + (camera − 48) × speed // 1000(화면이 무대 가운데면 모든 층이 맞물린다). 장 바꾸기·흐르기는 틱으로
    정하고, 움직임을 끄면(Windows '애니메이션 효과' 끔) 첫 장·흐름 0이다. 무대는 도트 크기 장면에 그린 뒤 장면 전체를
    키우므로 무대마다 키운 그림을 따로 두지 않는다.
    """

    def __init__(self, arena: Arena):
        self.arena = arena
        self.usable = True
        self._layers: list = []
        for layer in arena.layers:
            frames = [_decoded(path) for path in layer.frames]
            if any(image is None for image in frames):
                self.usable = False
                self._layers = []
                return
            self._layers.append((layer, tuple(frames)))

    def paint(self, painter: QPainter, camera: int, tick: int, motion: bool) -> None:
        for layer, frames in self._layers:
            left = MENU_CAMERA + (camera - MENU_CAMERA) * layer.speed // 1000
            index = flow = 0
            if motion and layer.every:
                step = tick // layer.every
                index, flow = step % len(frames), step * layer.drift % STAGE_W
            image = frames[index]
            if layer.drift:                                          # 흐르는 층은 두 번 이어 그린다
                start = (left + flow) % STAGE_W
                painter.drawImage(-start, 0, image)
                painter.drawImage(STAGE_W - start, 0, image)
            else:
                painter.drawImage(-left, 0, image)


def wade_fighter(painter: QPainter, frame: QImage, left: int, top: int, wade: Wade, *, tick: int, motion: bool,
                 unit: int = 1) -> None:
    """몸 그림을 그리고 수면(GROUND_Y − depth)부터 아래 칸을 물 색(알파)으로 덮는다(무대 설계 8절).

    몸이 수면을 걸치면 수면 줄에 물결선을 긋는다: 물에 잠긴 몸 폭 ± 2, 10틱마다 ±1로 넓어졌다 줄어든다(움직임을 끄면
    멈춤). 뛰어올라 몸이 모두 수면 위면 덮개도 물결선도 없다.

    unit은 도트 하나의 화면 화소 수다(키운 화면에 그릴 때 k, frame·left·top도 화면 화소). 잠긴 몸 폭은 잠긴 부분을
    unit분의 1로(보간 없이) 줄여 도트로 잰다. unit=1이면 도트 판에 그리던 그대로다.
    """
    painter.drawImage(left, top, frame)
    surface = (GROUND_Y - wade.depth) * unit
    first = max(0, surface - top)
    if first >= frame.height():
        return
    under = frame.copy(0, first, frame.width(), frame.height() - first).convertToFormat(
        QImage.Format_ARGB32_Premultiplied)
    water = QColor(wade.water)
    water.setAlpha(wade.alpha)
    tint = QPainter(under)
    try:
        tint.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        tint.fillRect(under.rect(), water)
    finally:
        tint.end()
    painter.drawImage(left, top + first, under)
    if top > surface:                                                # 몸이 통째로 수면 아래에서 시작한다
        return
    mask = under if unit == 1 else under.scaled(max(1, round(under.width() / unit)),
                                                max(1, round(under.height() / unit)),
                                                Qt.IgnoreAspectRatio, Qt.FastTransformation)
    xs = [x for x in range(mask.width()) if any(mask.pixelColor(x, y).alpha() for y in range(mask.height()))]
    if not xs:
        return
    pulse = tick // 10 % 3 if motion else 0
    a, b = left + (xs[0] - 2 - pulse) * unit, left + (xs[-1] + 2 + pulse) * unit   # 물결선 첫 도트·끝 도트의 왼쪽
    ripple = QColor(wade.ripple)
    painter.fillRect(a, surface, b - a + unit, unit, ripple)
    painter.fillRect(a - 2 * unit, surface + unit, 3 * unit, unit, ripple)
    painter.fillRect(b, surface + unit, 3 * unit, unit, ripple)


class ScenePainter:
    def __init__(self, edition: Edition, *, hd: bool = False):
        self.edition = edition
        self.hd = hd                             # 새 그림 시트(sprites_hd)로 대전 캐릭터를 그린다(창은 2026-11-18부터 기본 켬)
        self._hd_atlases: dict = {}              # 캐릭터 → HdAtlas 또는 None(hd_atlas가 처음 부를 때 채운다)
        self.atlases = {identity: Atlas(character.sheet) for identity, character in edition.fighters.items()}
        self.effects = Atlas(edition.effects)
        self.hud = hud.Hud()                     # 붉은 꼬리(깎인 체력) 상태를 판마다 기억한다
        self._arts: dict = {}                    # 캐릭터 → 대표 일러스트(초필살기 컷인, 판의 두 명 것만 둔다)
        self._backdrops: dict = {}               # 무대 식별자 → Backdrop(무대마다 한 번 읽는다)
        self._match = None                       # 지난번에 그린 판
        self._playing: frozenset = frozenset()   # 지난번 판의 그릴 캐릭터 모음(제 캐릭터와 앞 연출의 look)
        self._banners: dict = {}                 # 'banner:<이름>' → 시작·결과 그림(열두 장, 한 번 읽고 버리지 않는다)
        self._faces: dict = {}                   # (캐릭터, 뒤집음) → 얼굴 칸 그림(126×126, 스물두 명까지)

    # ── 그림 ──
    def backdrop(self, arena: str | None) -> Backdrop | None:
        """그 무대의 층 그림. 무대가 없거나 그림을 읽지 못하면 None(임시 배경)."""
        if arena is None or arena not in self.edition.arenas:
            return None
        found = self._backdrops.get(arena)
        if found is None:
            found = self._backdrops[arena] = Backdrop(self.edition.arenas[arena])
        return found if found.usable else None

    def paint(self, match, *, marks: tuple | None = None, again: bool = True, final: bool = True,
              outcome: str | None = None, arena: str | None = None, motion: bool = True) -> QImage:
        """marks·again·final은 상태 표시에 그대로 넘긴다(3대3 팀 표, 'Z: 다시 겨루기', 결과 그림). arena는 무대 식별자,
        motion이 거짓이면 무대의 꾸밈 움직임(장 바꾸기·흐르기·물결선)과 도장 움직임을 멈춘다.

        새 판이면 그 판의 두 캐릭터가 아닌 아틀라스의 키운 장(메뉴 화면이 만든 것)을 버린다.
        """
        self._new_match(match)
        image = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
        camera = hud.stage_camera(match, motion)          # 초필살기 마무리 흔들림을 더한 카메라
        painter = QPainter(image)
        backdrop = self.backdrop(arena)
        wade = backdrop.arena.wade if backdrop is not None else None
        try:
            self._paint_ground(painter, match, camera, backdrop, motion)
            for fighter in self._order(match):
                self._fighter(painter, fighter, camera, wade, match.tick, motion)
            self._paint_top(painter, match, camera, marks, again, final, outcome, motion)
        finally:
            painter.end()
        return image

    def paint_scaled(self, match, k: int, *, marks: tuple | None = None, again: bool = True, final: bool = True,
                     outcome: str | None = None, arena: str | None = None, motion: bool = True) -> QImage:
        """k배로 키운 판 장면(상태 표시 글자·일러스트 얼굴은 여전히 overlay가 얹는다).

        판의 두 캐릭터 모두 새 그림 시트가 없으면(hd를 켜지 않았을 때도) paint를 k배 한 것과 같다. 있으면 바닥(무대·
        어둡게·그림자)을 도트 판에 그려 키우고, 그 위에 캐릭터를 키운 화면 크기로(새 시트면 HdAtlas, 아니면 도트를 k배)
        그린 뒤, 위층(탄·효과·상태 표시)을 투명 도트 판에 그려 키워 얹는다(2026-11-18 기후부 시험 교체).
        """
        self._new_match(match)
        fine = {fighter.shown.id: self.usable_hd(fighter.shown.id) for fighter in match.fighters}
        if not any(fine.values()):
            return upscale(self.paint(match, marks=marks, again=again, final=final, outcome=outcome, arena=arena,
                                      motion=motion), k)
        camera = hud.stage_camera(match, motion)
        backdrop = self.backdrop(arena)
        wade = backdrop.arena.wade if backdrop is not None else None
        ground = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
        painter = QPainter(ground)
        try:
            self._paint_ground(painter, match, camera, backdrop, motion)
        finally:
            painter.end()
        above = QImage(VIEW_W, VIEW_H, QImage.Format_ARGB32_Premultiplied)
        above.fill(Qt.transparent)
        painter = QPainter(above)
        try:
            self._paint_top(painter, match, camera, marks, again, final, outcome, motion)
        finally:
            painter.end()
        image = upscale(ground, k)
        painter = QPainter(image)
        try:
            for fighter in self._order(match):
                self._fighter_scaled(painter, fighter, camera, k, fine[fighter.shown.id], wade, match.tick, motion)
            painter.drawImage(0, 0, upscale(above, k))
        finally:
            painter.end()
        return image

    def hd_atlas(self, ident: str) -> HdAtlas | None:
        """그 캐릭터의 새 그림 시트. hd를 켜지 않았거나 시트가 없으면 None. 처음 부를 때 만들고 그림은 처음 그릴 때 읽는다."""
        if not self.hd:
            return None
        if ident not in self._hd_atlases:
            character = self.edition.fighters.get(ident)
            sheet = character.sheet_hd if character is not None else None
            self._hd_atlases[ident] = HdAtlas(sheet) if sheet is not None else None
        return self._hd_atlases[ident]

    def usable_hd(self, ident: str) -> HdAtlas | None:
        """그릴 수 있는 새 그림 시트(읽어 둔다). 읽지 못하면 그 캐릭터는 이 그림판에서 옛 도트로 그린다."""
        atlas = self.hd_atlas(ident)
        if atlas is not None and not atlas.load():
            self._hd_atlases[ident] = atlas = None
        return atlas

    def _new_match(self, match) -> None:
        """새 판이거나 그릴 캐릭터 모음(제 캐릭터와 앞 연출의 look, 손질 다섯 5절)이 바뀌면 그 모음 밖 아틀라스의 키운
        장·펼친 새 그림 시트·일러스트를 놓고, 모음 안 새 시트는 미리 펼치며(무대 변신이 몸을 바꾸는 틱에 풀지 않게),
        일러스트(초필살기 컷인)는 읽어 둔다."""
        playing = frozenset({fighter.character.id for fighter in match.fighters}
                            | {fighter.shown.id for fighter in match.fighters})
        if match is not self._match or playing != self._playing:
            self._match, self._playing = match, playing
            for identity, atlas in self.atlases.items():
                if identity not in playing:
                    atlas.forget_scaled()
            for identity, fine in self._hd_atlases.items():
                if fine is not None and identity not in playing:
                    fine.release()
            self._arts = {identity: art for identity, art in self._arts.items() if identity in playing}
            for identity in playing:                 # 초필살기 컷인의 일러스트는 판이 시작할 때 읽어 둔다(컷인 첫 장이 늦지 않게)
                self._art(identity)
                self.usable_hd(identity)

    @staticmethod
    def _order(match) -> tuple:
        a, b = match.fighters
        return (b, a) if a.state == "attack" and b.state != "attack" else (a, b)   # 공격하는 쪽을 앞에

    def _paint_ground(self, painter: QPainter, match, camera: int, backdrop: Backdrop | None, motion: bool) -> None:
        """무대, 번쩍일 때 어둡게, 그림자(물 무대는 그림자 대신 물결선)."""
        if backdrop is not None:
            backdrop.paint(painter, camera, match.tick, motion)
        else:
            self._backdrop(painter, camera)
        if match.flash > 0:
            painter.fillRect(0, 0, VIEW_W, GROUND_Y, DIM)
        if backdrop is None or backdrop.arena.wade is None:
            for fighter in match.fighters:
                self._shadow(painter, fighter, camera)

    def _paint_top(self, painter: QPainter, match, camera: int, marks: tuple | None, again: bool, final: bool,
                   outcome: str | None, motion: bool) -> None:
        """캐릭터 위의 층: 탄, 효과, 상태 표시."""
        for shot in match.projectiles:
            frames = self.effects.sheet.animations[shot.spec.effect]
            self._effect(painter, shot.spec.effect, shot.age // EFFECT_FRAME_TICKS % len(frames),
                         shot.x // SUB - camera, GROUND_Y - shot.y // SUB, shot.direction)
        for effect in match.effects:
            self._effect(painter, effect.name, effect.age // EFFECT_FRAME_TICKS,
                         effect.x - camera, GROUND_Y - effect.y, 1)
        self._hud(painter, match, marks, again, final, outcome, motion)

    def _backdrop(self, painter: QPainter, camera: int) -> None:
        paint_backdrop(painter, camera)

    def _shadow(self, painter: QPainter, fighter, camera: int) -> None:
        """발 줄(GROUND_Y) 바로 위아래 네 줄의 둥근 그림자(사용자 2026-11-15 '붕 떠 있고 너무 네모지다' → 발밑에 붙임)."""
        width = max(10, 22 - fighter.y // SUB // 4)                  # 높이 뜰수록 그림자가 작다
        left = fighter.x // SUB - camera - width // 2
        for dy, inset in SHADOW_ROWS:
            painter.fillRect(left + inset, GROUND_Y + dy, width - 2 * inset, 1, SHADOW)

    def _fighter(self, painter: QPainter, fighter, camera: int, wade: Wade | None = None, tick: int = 0,
                 motion: bool = True) -> None:
        atlas = self.atlases[fighter.shown.id]

        def place(x: int, y: int, anim: str, index: int, facing: int) -> tuple:
            origin_x, origin_y = atlas.origin(facing)
            return atlas.frame(anim, index, facing), x // SUB - camera - origin_x, GROUND_Y - y // SUB - origin_y

        frame, left, top = place(fighter.x, fighter.y, fighter.anim, fighter.anim_frame, fighter.facing)

        def ghost_place(g) -> tuple:
            origin_x, origin_y = atlas.origin(g.facing)
            return ((fighter.shown.id, g.anim, g.frame, g.facing >= 0, 1, "dot"),
                    lambda: atlas.frame(g.anim, g.frame, g.facing),
                    g.x // SUB - camera - origin_x, GROUND_Y - g.y // SUB - origin_y)

        _paint_ghosts(painter, fighter, ghost_place, 1, wade, motion)
        if hud.counter_glow(fighter, motion):
            _paint_glow(painter, frame, left, top, 1, wade)
        if wade is None:
            painter.drawImage(left, top, frame)
        else:
            wade_fighter(painter, frame, left, top, wade, tick=tick, motion=motion)

    def _fighter_scaled(self, painter: QPainter, fighter, camera: int, k: int, fine: HdAtlas | None,
                        wade: Wade | None, tick: int, motion: bool) -> None:
        """k배 화면에 캐릭터 하나: 새 시트면 HdAtlas 장, 아니면 도트 장을 k배 해 같은 자리에."""
        atlas = self.atlases[fighter.shown.id]

        def place(x: int, y: int, anim: str, index: int, facing: int) -> tuple:
            x, y = x // SUB - camera, GROUND_Y - y // SUB
            if fine is not None:
                return (fine.frame(anim, index, facing, k), *fine.place(x, y, facing, k))
            origin_x, origin_y = atlas.origin(facing)
            frame = upscale(atlas.frame(anim, index, facing), k)          # 키운 장은 쌓지 않는다
            return frame, (x - origin_x) * k, (y - origin_y) * k

        frame, left, top = place(fighter.x, fighter.y, fighter.anim, fighter.anim_frame, fighter.facing)

        def ghost_place(g) -> tuple:                  # 장은 실루엣이 담겨 있지 않을 때만 꺼낸다
            x, y = g.x // SUB - camera, GROUND_Y - g.y // SUB
            if fine is not None:
                left, top = fine.place(x, y, g.facing, k)
                return ((fighter.shown.id, g.anim, g.frame, g.facing >= 0, k, "hd"),
                        lambda: fine.frame(g.anim, g.frame, g.facing, k), left, top)
            origin_x, origin_y = atlas.origin(g.facing)
            return ((fighter.shown.id, g.anim, g.frame, g.facing >= 0, k, "dot"),
                    lambda: upscale(atlas.frame(g.anim, g.frame, g.facing), k), (x - origin_x) * k, (y - origin_y) * k)

        _paint_ghosts(painter, fighter, ghost_place, k, wade, motion)
        if hud.counter_glow(fighter, motion):
            _paint_glow(painter, frame, left, top, k, wade)
        if wade is None:
            painter.drawImage(left, top, frame)
        else:
            wade_fighter(painter, frame, left, top, wade, tick=tick, motion=motion, unit=k)

    def _effect(self, painter: QPainter, name: str, index: int, x: int, y: int, facing: int) -> None:
        origin_x, origin_y = self.effects.origin(facing)
        painter.drawImage(x - origin_x, y - origin_y, self.effects.frame(name, index, facing))

    def _hud(self, painter: QPainter, match, marks: tuple | None, again: bool, final: bool = True,
             outcome: str | None = None, motion: bool = True) -> None:
        layout = self.hud.layout(match, marks=marks, again=again, final=final, outcome=outcome, motion=motion)
        for box in layout.boxes:
            color = QColor(box.color)
            color.setAlpha(box.alpha)                                # 결과 때 가라앉힘·띠는 반투명
            painter.fillRect(box.x, box.y, box.w, box.h, color)
        for face in layout.portraits:
            if face.shade is None and self.face(face.character_id) is not None:
                continue                                             # 일러스트 얼굴은 overlay가 키운 화면에 그린다
            atlas = self.atlases[face.character_id]
            x, y = _portrait_at(face, atlas)
            painter.save()
            painter.setClipRect(QRect(face.x, face.y, face.w, face.h))
            frame = atlas.frame("idle", 0, face.facing)
            if face.out:                                             # 팀 얼굴 칸의 진 사람(도트 머리): 흑백 + X
                painter.fillRect(face.x, face.y, face.w, face.h, _grey_of(hud.FACE_BG))
                frame = greyed(frame)
            painter.drawImage(x, y, frame)
            if face.out:
                paint_out_mark(painter, face.x, face.y, face.w, face.h, 1)
            painter.restore()

    def face(self, ident: str, flipped: bool = False) -> QImage | None:
        """대전 얼굴 칸 그림(data/<연도>/faces/<캐릭터>.png, 손질 3묶음): 한 번 읽어 둔다. flipped면 좌우를 뒤집은 것.
        없거나 읽지 못하면 None(도트 얼굴을 그린다)."""
        key = (ident, flipped)
        if key not in self._faces:
            if flipped:
                plain = self.face(ident)
                self._faces[key] = plain.flipped(Qt.Horizontal) if plain is not None else None
            else:
                path = content.image_file(content.data_folder() / str(self.edition.year) / "faces"
                                          / f"{ident}.png")
                self._faces[key] = _decoded(path) if path.is_file() else None
        return self._faces[key]

    def _paint_faces(self, painter: QPainter, portraits, k: int) -> None:
        """얼굴 칸에 일러스트 얼굴을 칸 크기(k배)로 부드럽게 줄여 그린다. 오른쪽(facing < 0)은 뒤집어 마주 본다."""
        for face in portraits:
            if face.shade is not None:
                continue
            image = self.face(face.character_id, flipped=face.facing < 0)
            if image is None:
                continue
            if face.out:                                             # 팀 얼굴 칸의 진 사람: 한 장으로 둔 흑백 + X
                painter.drawImage(round(face.x * k), round(face.y * k),
                                  self._out_face(face.character_id, face.facing < 0, round(face.w * k), round(face.h * k),
                                                 max(2, k * 2 // 3)))
                continue
            cell = QRectF(face.x * k, face.y * k, face.w * k, face.h * k)
            painter.save()
            try:
                painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
                painter.drawImage(cell, image)
            finally:
                painter.restore()

    def _out_face(self, ident: str, flipped: bool, w: int, h: int, line: int) -> QImage:
        """진 사람 얼굴 칸 한 장(w×h 화면 화소): 흑백 바탕·부드럽게 줄인 흑백 얼굴·가라앉힘·X. 크기마다 한 번 만든다
        (최종 검토: 프레임마다 1×1 칠하기가 200% 배율에서 한 프레임을 43% 늘렸고, X가 칸 밖 테를 덮었다)."""
        key = (ident, flipped, w, h, line, "out")
        if key not in self._faces:
            image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
            image.fill(_grey_of(hud.FACE_BG))
            painter = QPainter(image)
            try:
                face = greyed(self.face(ident, flipped)).scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                painter.drawImage(0, 0, face)
                paint_out_mark(painter, 0, 0, w, h, line)            # 제 그림 안이라 칸 밖으로 나가지 않는다
            finally:
                painter.end()
            self._faces[key] = image
        return self._faces[key]

    # ── 글자 ──
    def texts(self, match, *, marks: tuple | None = None, again: bool = True, final: bool = True,
              outcome: str | None = None) -> list:
        """상태 표시와 판 결과의 글자(같은 틱에 다시 불러도 상태가 바뀌지 않는다)."""
        return list(self.hud.layout(match, marks=marks, again=again, final=final, outcome=outcome).texts)

    def banner(self, name: str) -> QImage | None:
        """시작·결과 그림('banner:<이름>'): data/banners/<이름>.png를 한 번 읽어 둔다. 없거나 읽지 못하면 None(그 그림은
        비어 보인다)."""
        if name not in self._banners:
            path = content.image_file(content.data_folder() / "banners" / f"{name[len(hud.BANNER):]}.png")
            self._banners[name] = _decoded(path) if path.is_file() else None
        return self._banners[name]

    def overlay(self, painter: QPainter, match, k: int, *, marks: tuple | None = None, again: bool = True,
                final: bool = True, outcome: str | None = None, motion: bool = True) -> None:
        """k배로 키운 장면 위에 얼굴 칸의 일러스트 얼굴, 이번 틱의 시작·결과 그림(보간 없이)을 그린 뒤 상태 표시·결과
        글자를 얹는다."""
        layout = self.hud.layout(match, marks=marks, again=again, final=final, outcome=outcome, motion=motion)
        self._paint_faces(painter, layout.portraits, k)
        for item in layout.pictures:
            image = self._art(item.name[len(ART):]) if item.name.startswith(ART) else self.banner(item.name)
            if image is not None:
                paint_picture(painter, item, k, image)
        for text in layout.texts:
            draw_text(painter, text, k)

    def _art(self, ident: str) -> QImage | None:
        """초필살기 컷인의 대표 일러스트('art:<캐릭터>'): 처음 쓸 때 읽어 두고 새 판이면 판에 없는 캐릭터 것은 놓는다.
        일러스트가 없거나 읽지 못하면 None(띠와 글자만 보인다)."""
        if ident not in self._arts:
            character = self.edition.fighters.get(ident)
            self._arts[ident] = _decoded(character.art) if character is not None and character.art is not None else None
        return self._arts[ident]


def _warm_text() -> None:
    """글자를 한 번 그려 글꼴을 미리 읽는다(창을 만들 때). 오프닝 0.6초의 첫 글자에서 글꼴을 읽느라 한 장이 0.5초 걸렸다."""
    image = QImage(8, 8, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    try:
        for k in (1, 3):                                         # 시스템 글꼴(작은 배율)과 게임 글꼴 둘 다
            draw_text(painter, Text(0, 0, "가", 8, "left", hud.WHITE, True, hud.INK), k)
    finally:
        painter.end()


RECENT_ARTS = 3                          # GamePainter가 기억하는 일러스트 캐릭터 수(선택 화면에서 커서로 훑는 동안)
# 오프닝이 끝나도 남기는 그림: 제목 화면 로고 둘과 제목 바탕·얼굴 띠(제목 명단 띠 2026-11-27)
KEEP_AFTER_OPENING = ("logo_title", "logo_year", "title_backdrop", "title_band")


_UNDECODABLE: set = set()                # app_error에 이미 남긴, 파일은 있는데 풀지 못한 그림


def _note_undecodable(path) -> None:
    """파일은 있는데 Qt가 풀지 못한 그림을 app_error에 한 번 남긴다(2026-11-20 최종 검토 중요 1). 배포 EXE의 그림은
    WebP라 이미지 플러그인이 빠지면 화면이 조용히 비는데, 이 한 줄을 EXE 시나리오의 오류 기록 검사가 잡는다.
    없는 파일은 자료 검사(content)가 먼저 막고, 일부러 없는 그림도 있어 남기지 않는다."""
    path = Path(path)
    if path in _UNDECODABLE or not path.is_file():
        return
    _UNDECODABLE.add(path)
    _logger.error("정부대전 그림을 풀지 못했습니다: %s", path.name)


def _decoded(path) -> QImage | None:
    """그림 파일을 칠하기 좋은 형식(미리 곱한 알파)으로 푼다. 읽지 못하면 None(파일이 있으면 app_error에 한 번 남긴다)."""
    image = QImage(str(path))
    if image.isNull():
        _note_undecodable(path)
        return None
    return image.convertToFormat(QImage.Format_ARGB32_Premultiplied)


class GamePainter:
    """flow.Game의 지금 화면을 k배 그림으로(앱 창과 녹화 도구가 같이 쓴다).

    판이 있는 화면(겨루기·멈춤·기술표)은 장면과 상태 표시를 키운 뒤 그 글자를, 나머지는 메뉴 바닥(무대 가운데)을
    키운 뒤, 그 위에 screens.layers의 층을 칠한다. 자료를 읽지 못했으면(edition None) 안내 화면만 그린다.
    """

    def __init__(self, edition: Edition | None, opening=None, ending=None, *, prologue=None, hd: bool = False):
        """opening은 오프닝 자료(opening.Opening, 없으면 None: 오프닝 그림·제목 로고를 그리지 않는다), ending은 엔딩
        자료(ending.Ending, 없으면 None), prologue는 첫판 이야기 자료(prologue.Prologue, 없으면 None). hd면 판 화면의
        캐릭터와 메뉴·오프닝·엔딩의 몸 그림·얼굴 칸을 새 그림으로 그린다."""
        self.edition = edition
        self.opening = opening if edition is not None else None
        self.ending = ending if edition is not None else None
        self.prologue = prologue if edition is not None else None
        self.scene = ScenePainter(edition, hd=hd) if edition is not None else None
        self.sprites = MenuSprites(edition) if edition is not None and hd else None
        self._arts: dict = {}                # 캐릭터 → 읽은 일러스트(못 읽으면 None). 최근 RECENT_ARTS 캐릭터만, 오래된 것부터
        self._fitted: dict = {}              # (캐릭터, 폭, 높이) → 줄인 그림. 지금 상자 크기·_arts에 남은 캐릭터의 것만 둔다
        self._pictures: dict = {}            # 그림 이름 → 읽은 원본(못 읽으면 None). 오프닝이 끝나면 로고 둘만 남긴다
        self._preload: tuple = ()            # 오프닝 첫 틱들에 한 장씩 미리 읽을 그림(장면 2에서 스무 장을 한꺼번에 읽지 않게)
        self._loading: dict = {}             # 그림 이름 → 다른 스레드에서 풀고 있는 원본(Future). 처음 쓸 때 받는다
        self._loader: ThreadPoolExecutor | None = None
        if self.opening is not None:
            self._preload = tuple(self.opening.pictures) + tuple(f"art:{entry.id}" for entry in self.opening.roll_call)
            _warm_text()

    def picture(self, name: str, shade: str | None = None) -> QImage | None:
        """그림(hud.Picture)의 원본: 'art:<캐릭터>'는 대표 일러스트(명단에 없으면 오프닝 출전 순서의 것), 'banner:<이름>'은
        시작·결과 그림(장면 쪽이 한 번 읽어 둔다. 오프닝 그림처럼 버리지 않는다), 그 밖에는 오프닝 그림. 없거나 읽지
        못하면 None(그 그림은 비어 보인다). shade면 그 원본의 한 색 그림자(이름·색마다 한 번 만들어 같은 곳에 둔다:
        진화 장면, 손질 다섯 7.2)."""
        if shade is not None:
            key = f"{name}{SHADE_KEY}{shade}"
            if key not in self._pictures:
                source = self.picture(name)
                self._pictures[key] = silhouette(source, shade) if source is not None else None
            return self._pictures[key]
        if name.startswith(hud.BANNER):
            return self.scene.banner(name) if self.scene is not None else None
        if name in self._pictures:
            return self._pictures[name]
        if name in self._loading:                                    # 다른 스레드가 풀고 있으면 받는다(아직이면 기다린다)
            self._pictures[name] = self._loading.pop(name).result()
            return self._pictures[name]
        path = self._picture_path(name)
        if path is None:
            return None
        self._pictures[name] = _decoded(path)
        return self._pictures[name]

    def load_ahead(self, names) -> None:
        """그림들을 다른 스레드에서 미리 푼다(QImage는 스레드에서 읽어도 되고 푸는 동안 GIL을 놓는다). 엔딩 장면 그림은
        1344×756 WebP라 한 장에 20ms 남짓이어서 그리는 틱에 풀면 16ms를 넘는다."""
        for name in names:
            if name in self._pictures or name in self._loading:
                continue
            path = self._picture_path(name)
            if path is None:
                continue
            if self._loader is None:
                self._loader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ministry-fighter-pictures")
            self._loading[name] = self._loader.submit(_decoded, path)

    def _keep_captain(self, captain: str) -> None:
        """엔딩 그림은 공통 넷과 지금 주장 한 장(예고가 있으면 예고 그림 한 장 더)만 둔다(엔딩 설계 8절): 엔딩 모음에서 주장을 바꿔 다시 보면 앞 주장의
        그림을 버리고 풀던 것은 취소한다."""
        keep = f"ending:captain_{captain}"
        for name in [name for name in self._pictures if name.startswith("ending:captain_") and name != keep]:
            del self._pictures[name]
        for name in [name for name in self._loading if name.startswith("ending:captain_") and name != keep]:
            self._loading.pop(name).cancel()

    def _forget_prologue(self) -> None:
        """첫판 이야기 그림은 이야기 화면에서만 둔다: 다른 화면이 되면 곧바로 버리고 풀던 것은 취소한다(한 장뿐이라 로고 둘보다
        적어 forget_opening의 '로고보다 많으면' 규칙에 바로 걸리지 않는다)."""
        for name in [name for name in self._pictures if name.startswith(PROLOGUE_PREFIX)]:
            del self._pictures[name]
        for name in [name for name in self._loading if name.startswith(PROLOGUE_PREFIX)]:
            self._loading.pop(name).cancel()

    def loading(self) -> tuple:
        """다른 스레드에서 풀고 있는(아직 받지 않은) 그림 이름."""
        return tuple(self._loading)

    def _picture_path(self, name: str):
        if self.edition is None:
            return None
        if name.startswith("art:"):
            ident = name[len("art:"):]
            character = self.edition.fighters.get(ident)
            if character is not None:
                return character.art
            entries = self.opening.roll_call if self.opening is not None else ()
            return next((entry.art for entry in entries if entry.id == ident), None)
        if name.startswith("ending:"):
            return self.ending.pictures.get(name[len("ending:"):]) if self.ending is not None else None
        if name.startswith(PROLOGUE_PREFIX):
            return self.prologue.pictures.get(name[len(PROLOGUE_PREFIX):]) if self.prologue is not None else None
        return self.opening.pictures.get(name) if self.opening is not None else None

    def forget_opening(self) -> None:
        """오프닝 그림을 버린다(제목 화면이 쓰는 KEEP_AFTER_OPENING만 남긴다)."""
        self._pictures = {name: image for name, image in self._pictures.items() if name in KEEP_AFTER_OPENING}
        for future in self._loading.values():
            future.cancel()                                          # 이미 풀고 있는 것은 끝난 뒤 버려진다
        self._loading = {}

    def picture_cache_size(self) -> int:
        return len(self._pictures) + len(self._loading)

    def art(self, ident: str, width: int, height: int) -> QImage | None:
        """캐릭터 일러스트를 width×height(화면 화소) 상자에 비율을 지켜 부드럽게 맞춘 그림. 일러스트가 없거나
        읽지 못하면 None(그 상자는 비어 보인다. 내용 검사가 PNG 머리를 먼저 본다). 창 크기가 바뀌면 앞 크기의 그림을 버리고,
        커서로 여러 캐릭터를 훑어도 최근 RECENT_ARTS 캐릭터의 그림만 남긴다(한 장이 화면 절반만 해서 쌓이면 수십 MB)."""
        character = self.edition.fighters.get(ident) if self.edition is not None else None
        if character is None or character.art is None:
            return None
        if ident in self._arts:
            self._arts[ident] = self._arts.pop(ident)                # 가장 최근으로
        else:
            self._arts[ident] = _decoded(character.art)
            while len(self._arts) > RECENT_ARTS:
                del self._arts[next(iter(self._arts))]
        key = (ident, width, height)
        self._fitted = {done: picture for done, picture in self._fitted.items()
                        if done[1:] == key[1:] and done[0] in self._arts}
        source = self._arts[ident]
        if source is None:
            return None
        if key not in self._fitted:
            self._fitted[key] = source.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        return self._fitted[key]

    @property
    def atlases(self) -> dict:
        return self.scene.atlases if self.scene is not None else {}

    def frame(self, game, k: int, *, motion: bool = True) -> QImage:
        """motion이 거짓이면(Windows '애니메이션 효과' 끔) 무대의 꾸밈 움직임을 멈춘다. 판 화면은 game.arena 무대,
        메뉴 화면은 연도판의 메뉴 무대(없으면 임시 배경)를 화면 시계(game.clock)로 그린다. 오프닝 화면은
        opening_scenes의 장면(무대·층·흔들림)을 그리고, 오프닝을 벗어나면 오프닝 그림을 버린다(로고 둘만 남긴다).
        진화 장면은 보스전 무대를 바닥에 깔고, 장면 첫 틱들에 그림을 한 장씩 미리 읽으며, 끝나면 그 그림도 버린다."""
        if game.mode == "opening" and self.opening is not None and self.scene is not None:
            return self._opening_frame(game, k, motion)
        if (game.mode == "ending" and self.ending is not None and self.scene is not None
                and getattr(game, "ending_captain", None) in self.ending.captains):
            return self._ending_frame(game, k, motion)
        if (game.mode == "prologue" and self.prologue is not None and self.scene is not None
                and getattr(game, "prologue_captain", None) in self.prologue.lines):
            return self._prologue_frame(game, k, motion)
        if self.prologue is not None:
            self._forget_prologue()
        if game.mode == "evolve" and self.edition is not None:
            wanted = evolution.pictures(self.edition, game.evolving)
            shaded = evolution.shaded(self.edition, game.evolving)
            if game.clock < len(wanted):                         # 번쩍 뒤 진화 일러스트를 처음 그리는 틱에 읽지 않게
                self.picture(wanted[game.clock])
            elif game.clock < len(wanted) + len(shaded):         # 그림자 둘도 그림자 단계 전에 한 틱에 하나씩 만든다
                self.picture(shaded[game.clock - len(wanted)], screens.EVOLVE_SHADE)
        elif game.mode != "endings" and self.picture_cache_size() > len(KEEP_AFTER_OPENING):   # 엔딩 모음은 다시 볼 그림을 둔다
            self.forget_opening()
        match = game.match
        on_stage = self.scene is not None and match is not None and game.mode in _ON_STAGE
        if on_stage:
            if self.sprites is not None:                             # 판 화면에서는 메뉴 시트를 놓는다(대전 시트를 펼친다)
                self.sprites.release()
            options = screens.scene_options(game)
            image = self.scene.paint_scaled(match, k, **options, arena=getattr(game, "arena", None), motion=motion)
        else:
            small = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
            menu = self.scene.backdrop(screens.backdrop_arena(game)) if self.scene is not None else None
            backdrop = QPainter(small)
            try:
                if menu is not None:
                    menu.paint(backdrop, MENU_CAMERA, game.clock, motion)
                else:
                    paint_backdrop(backdrop, MENU_CAMERA)
            finally:
                backdrop.end()
            image = upscale(small, k)
        painter = QPainter(image)
        try:
            if on_stage:                                             # 시작·결과 그림과 글자, 그 위에 멈춤 층
                self.scene.overlay(painter, match, k, **options, motion=motion)
            paint_layers(painter, screens.layers(game), k, self.atlases, self.art, self.picture, self.sprites,
                         battle=self.scene)
        finally:
            painter.end()
        return image

    def _opening_frame(self, game, k: int, motion: bool) -> QImage:
        """오프닝 한 장: 무대(없으면 검은 바탕)를 도트 크기로 그려 키우고 가라앉힌 뒤 층을 칠한다. 흔들림은 무대와 층을
        함께 옮긴다(드러난 가장자리는 검다)."""
        if game.clock < len(self._preload):                  # 장면 1 동안 한 틱에 한 장씩 미리 읽는다
            self.picture(self._preload[game.clock])
        shot = opening_scenes.scene(self.opening, self.edition, game.clock)
        return self._scene_frame(game, k, motion, shot)

    def _ending_frame(self, game, k: int, motion: bool) -> QImage:
        """엔딩 한 장: 장면 그림(다섯과 예고 한 장)을 다른 스레드에서 미리 풀고(처음 쓰는 장면 ②는 9초 뒤), ending_scenes의 장면 위에
        screens의 층(건너뛰기 안내)을 칠한다."""
        self._keep_captain(game.ending_captain)
        self.load_ahead(ending_scenes.pictures(game.ending_captain))
        sizes = self.opening.sizes if self.opening is not None else None
        shot = ending_scenes.scene(self.ending, self.edition, game.ending_captain, game.clock, motion, sizes=sizes)
        image = self._scene_frame(game, k, motion, shot)
        painter = QPainter(image)
        try:
            paint_layers(painter, screens.layers(game), k, self.atlases, self.art, self.picture, self.sprites,
                         battle=self.scene)
        finally:
            painter.end()
        return image

    def _prologue_frame(self, game, k: int, motion: bool) -> QImage:
        """첫판 이야기 한 장(4판 대회·첫판 이야기 설계 6.2): 주장 그림을 다른 스레드에서 미리 풀고, prologue_scenes의 장면 위에
        screens의 층(건너뛰기 안내)을 칠한다. 이야기를 벗어나면 그 그림을 곧바로 버린다(_forget_prologue)."""
        self.load_ahead(prologue_scenes.pictures(game.prologue_captain))
        shot = prologue_scenes.scene(self.prologue, game.prologue_captain, game.clock, motion)
        image = self._scene_frame(game, k, motion, shot)
        painter = QPainter(image)
        try:
            paint_layers(painter, screens.layers(game), k, self.atlases, self.art, self.picture, self.sprites,
                         battle=self.scene)
        finally:
            painter.end()
        return image

    def _scene_frame(self, game, k: int, motion: bool, shot) -> QImage:
        """장면(opening_scenes.Scene) 한 장: 무대를 도트 크기로 그려 키우고 가라앉힌 뒤 층을 칠한다."""
        small = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
        small.fill(QColor("#000000"))
        if shot.stage is not None:
            backdrop = QPainter(small)
            try:
                stage = self.scene.backdrop(shot.stage.arena)
                if stage is not None:
                    stage.paint(backdrop, shot.stage.camera, game.clock, motion)
                else:
                    paint_backdrop(backdrop, shot.stage.camera)
                if shot.stage.dim:
                    shade = QColor(screens.DIM)
                    shade.setAlpha(shot.stage.dim)
                    backdrop.fillRect(0, 0, VIEW_W, VIEW_H, shade)
            finally:
                backdrop.end()
        image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_RGB32)
        image.fill(QColor("#000000"))
        painter = QPainter(image)
        try:
            painter.translate(shot.shake[0] * k, shot.shake[1] * k)
            painter.drawImage(0, 0, upscale(small, k))
            paint_layers(painter, shot.layers, k, self.atlases, self.art, self.picture, self.sprites,
                         battle=self.scene)
        finally:
            painter.end()
        return image
