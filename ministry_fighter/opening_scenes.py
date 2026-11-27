"""오프닝 여섯 장면의 층(오프닝 설계 5절). Qt·시계를 쓰지 않는다.

scene(오프닝 자료, 연도판, 틱)이 그 틱에 칠할 장면(무대·층·흔들림)을 낸다. 앱 창(render.GamePainter)과 브라우저
확인판이 같은 장면을 칠한다. 장면 시작 틱은 자료(opening.scenes)에서 읽는다.

1. 대회 날 아침: 대회장 그림(hall)이 흐르고 검은 화면에서 밝아진다. 글 두 줄.
2. 대회 이름: 스무 명의 얼굴 조각이 모였다가 흩어지고 금속 틀 판에 대회 이름.
3. 출전 선수: 스무 명이 같은 시간·같은 배율로 한 명씩(대표색 판·빛줄기·속도선·약칭과 정식 이름).
4. 맞대결: 눈매 띠 둘 → 사선 분할과 VS → 대전 도트 둘이 달려듦 → 충돌 그림과 흔들림.
5. 보스 그림자 예고: 결승 무대 위 정체를 알 수 없는 그림자 둘, 눈빛·???·붉은 잉크 띠(이름·일러스트 없음).
6. 제목: 스무 명이 한 장면에 어울린 단체 그림(Codex 한 장, 사용자 2026-11-15)이 번쩍과 함께 화면을 채운 채 당겨
   보였다가 물러나고, 로고가 박힌 뒤 그림이 옅어지며 메뉴 무대가 드러나고 로고가 제목 화면 자리로 간다.

흰 번쩍은 네 번(장면 2·4·6, 1초 넘게 떨어짐)이고 4틱 동안 옅어진다. 서열이 생기지 않게 스무 명은 시간·배율이 같다.
"""
from dataclasses import dataclass
import math

from ministry_fighter import opening as opening_data, screens
from ministry_fighter.hud import GOLD, INK, WHITE, Box, Figure, Layout, Picture, Text, frame_boxes
from ministry_fighter.view_math import GROUND_Y, STAGE_W, VIEW_H, VIEW_W

MENU_CAMERA = (STAGE_W - VIEW_W) // 2           # render.MENU_CAMERA와 같다(무대 가운데)
ROLL_SCALE = 0.135                               # 출전 선수 일러스트: 그림 화소당 도트(스무 명 같다)
FACE_OFF_SCALE = 0.13                            # 맞대결 사선 분할의 두 일러스트
FLASH_ALPHA = (200, 150, 100, 50)                # 흰 번쩍 4틱
SHAKE = ((2, 0), (-2, 1), (1, -1), (-1, 2), (2, -1), (-2, 0))     # 흔들림(도트), 12틱 동안 차례로
SHAKE_TICKS = 12
FADE_IN = 42                                     # 장면 1: 검은 화면에서 밝아지는 틱
NIGHT = "#141c38"                                # 장면 2 바탕
BLACK = "#000000"
LOGO_BIG, YEAR_BIG = (34, 2, 128, 32), (166, 10, 44, 14)          # 장면 6의 큰 로고·연도(단체 그림 뒷줄 머리 위, 연도는 옆)
GRID_X, GRID_Y, CELL, GAP = 63, 24, 18, 2                        # 장면 2 얼굴 격자(5×4)
STREAKS = ((150, 6), (176, 3), (214, 10))                        # 출전 선수 빛줄기(맨 위 줄 왼쪽 x, 폭)
BOSS_EYES = ((0.281, 0.271), (0.724, 0.152))     # 보스 그림자 그림 안 두 눈 가운데(폭·높이 비율, 2026-11-16 진화 보스 그림에서 잼)
GROUP_FOCUS, GROUP_ZOOM = (0.53, 0.15), 1.3       # 단체 그림: 노을 해 자리(폭·높이 비율)를 당겨 보였다가 물러난다


@dataclass(frozen=True)
class Stage:
    """무대를 카메라 자리에 그리고 화면을 바탕색(screens.DIM)으로 알파 dim만큼 가라앉힌다."""
    arena: str
    camera: int
    dim: int


@dataclass(frozen=True)
class Scene:
    stage: Stage | None                          # None이면 검은 바탕
    layers: tuple                                # hud.Layout들(차례로 칠한다)
    shake: tuple = (0, 0)                        # 무대·층 전체를 옮기는 도트


def _ease(t: float) -> float:
    """빨리 들어와 부드럽게 멈춘다(0~1 밖은 끝값)."""
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _ease_in(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t ** 3


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _scaled(box: tuple, zoom: float) -> tuple:
    """상자를 가운데를 축으로 zoom배."""
    x, y, w, h = box
    return x + w / 2 - w * zoom / 2, y + h / 2 - h * zoom / 2, w * zoom, h * zoom


class _Layer:
    def __init__(self):
        self.boxes, self.texts, self.figures, self.pictures = [], [], [], []

    def box(self, x, y, w, h, color: str, alpha: int = 255) -> None:
        self.boxes.append(Box(round(x), round(y), round(w), round(h), color, alpha))

    def text(self, x: int, y: int, words: str, px: int, color: str = WHITE) -> None:
        self.texts.append(Text(x, y, words, px, "center", color, True, INK))

    def picture(self, box: tuple, name: str, **options) -> None:
        self.pictures.append(Picture(*box, name, **options))

    def done(self) -> Layout:
        return Layout(tuple(self.boxes), (), tuple(self.texts), tuple(self.figures), (), tuple(self.pictures))


def _fitted(opening, name: str, box: tuple) -> tuple:
    return screens.fit_box(box, opening.sizes[name])


def _art_box(entry, scale: float, centre_x: float, feet_y: float) -> tuple:
    width, height = entry.art_size[0] * scale, entry.art_size[1] * scale
    return centre_x - width / 2, feet_y - height, width, height


def _speed_band(opening, layer: _Layer, x: float, alpha: int, flip: bool = False) -> None:
    """속도선 그림을 화면 폭에 맞춰(비율 그대로) 세로 가운데에."""
    height = VIEW_W * opening.sizes["speed"][1] / opening.sizes["speed"][0]
    layer.picture((x, (VIEW_H - height) / 2, VIEW_W, height), "speed", alpha=alpha, flip=flip)


def _streaks(layer: _Layer, shift: int) -> None:
    for left, width in STREAKS:
        for row in range(0, VIEW_H, 2):
            layer.box(left - row // 2 - shift, row, width, 2, WHITE, 60)


# ── 장면 1: 대회 날 아침 ──
def _dawn(opening, edition, local: int, length: int) -> Scene:
    layer = _Layer()
    width = VIEW_H * opening.sizes["hall"][0] / opening.sizes["hall"][1]
    pan = -(width - VIEW_W) * local / max(1, length - 1)
    layer.picture((pan, 0, width, VIEW_H), "hall")
    if local < FADE_IN:
        layer.box(0, 0, VIEW_W, VIEW_H, BLACK, round(255 * (1 - local / FADE_IN)))
    if local >= 36:
        layer.text(VIEW_W // 2, 44, opening.texts["dawn_1"], 10)
    if local >= 96:
        layer.text(VIEW_W // 2, 60, opening.texts["dawn_2"], 10)
    return Scene(None, (layer.done(),))


# ── 장면 2: 대회 이름 ──
def _festival(opening, edition, local: int, length: int) -> Scene:
    back, faces, front = _Layer(), _Layer(), _Layer()
    back.box(0, 0, VIEW_W, VIEW_H, NIGHT)
    count = len(opening.roll_call)
    for index, entry in enumerate(opening.roll_call):
        target_x = GRID_X + index % 5 * (CELL + GAP)
        target_y = GRID_Y + index // 5 * (CELL + GAP)
        angle = index * 2 * math.pi / count
        start_x, start_y = VIEW_W / 2 + math.cos(angle) * 180 - CELL / 2, VIEW_H / 2 + math.sin(angle) * 130 - CELL / 2
        if local < 60:
            t = _ease(local / 60)
        else:
            t = 1 - _ease_in((local - 60) / 16)
        if t <= 0:
            continue
        x, y = _lerp(start_x, target_x, t), _lerp(start_y, target_y, t)
        faces.box(x - 1, y - 1, CELL + 2, CELL + 2, INK)
        faces.picture((x, y, CELL, CELL), f"art:{entry.id}", source=opening.faces[entry.id])
    if local >= 60:
        pop = (local - 60) / 20
        if pop < 1:
            size = _lerp(40, 110, _ease(pop))
            front.picture((VIEW_W / 2 - size / 2, VIEW_H / 2 - size / 2, size, size), "burst",
                          alpha=round(255 * (1 - pop)), angle=local * 3)
        title = opening.texts["festival"]
        width = screens.text_width(title, 10) + 16
        left = VIEW_W // 2 - width // 2
        front.boxes.extend(frame_boxes(left, 52, width, 22))
        front.box(left + 2, 54, width - 4, 18, "#2d3a66")
        front.text(VIEW_W // 2, 57, title, 10, GOLD)
    return Scene(None, (back.done(), faces.done(), front.done()))


# ── 장면 3: 출전 선수 ──
def _roll(opening, edition, local: int, length: int) -> Scene:
    per = length // len(opening.roll_call)
    index, step = min(local // per, len(opening.roll_call) - 1), local % per
    entry = opening.roll_call[index]
    left_side = index % 2 == 0
    back, front = _Layer(), _Layer()
    back.box(0, 0, VIEW_W, VIEW_H, entry.accent)
    _streaks(back, step * 2)
    flow = step * 12 % VIEW_W
    for offset in (-VIEW_W, 0):
        x = flow + offset if left_side else -flow - offset
        _speed_band(opening, back, x, 140, flip=not left_side)
    centre = 66 if left_side else 158
    box = _art_box(entry, ROLL_SCALE, centre, VIEW_H - 2)
    start = -box[2] / 2 - 10 if left_side else VIEW_W + box[2] / 2 + 10
    slide = _lerp(start, centre, _ease(step / 6)) - centre
    front.picture((box[0] + slide, box[1], box[2], box[3]), f"art:{entry.id}")
    if step >= 8:
        side = 162 if left_side else 62
        front.text(side, 46, entry.short_name, 16, GOLD)
        front.text(side, 66, entry.name, 7)
    if step >= per - 4:
        edge = VIEW_W + 60 - (step - (per - 4) + 1) * 80
        for row in range(0, VIEW_H, 2):
            front.box(edge - row // 2, row, 400, 2, INK)
    return Scene(None, (back.done(), front.done()))


# ── 장면 4: 맞대결 ──
def _face_off(opening, edition, local: int, length: int) -> Scene:
    left_id, right_id = opening.pair
    if local < 48:
        layer = _Layer()
        layer.box(0, 0, VIEW_W, VIEW_H, BLACK)
        for name, top, sign in (("eyes_climate", 20, -1), ("eyes_defense", None, 1)):
            width = VIEW_W
            height = width * opening.sizes[name][1] / opening.sizes[name][0]
            y = top if top is not None else VIEW_H - 20 - height
            x = sign * VIEW_W * (1 - _ease(local / 10)) - sign * local * 0.1
            layer.picture((x, y, width, height), name)
        return Scene(None, (layer.done(),))
    if local < 120:
        back, front = _Layer(), _Layer()
        colors = edition.characters[left_id].accent, edition.characters[right_id].accent
        for row in range(0, VIEW_H, 2):
            edge = round(150 - row * 0.6)
            back.box(0, row, edge, 2, colors[0])
            back.box(edge, row, VIEW_W - edge, 2, colors[1])
        spin = local - 48
        back.picture((20, 20, 80, 80), "wind", angle=spin * 8)
        pulse = 1 + 0.05 * math.sin(spin / 3)
        back.picture(_scaled((124, 26, 80, 80), pulse), "spirit")
        entries = {entry.id: entry for entry in opening.roll_call}
        for ident, centre, sign, flip in ((left_id, 58, -1, False), (right_id, 166, 1, True)):
            box = _art_box(entries[ident], FACE_OFF_SCALE, centre, VIEW_H + 4)
            shift = sign * 120 * (1 - _ease(spin / 8))
            front.picture((box[0] + shift, box[1], box[2], box[3]), f"art:{ident}", flip=flip)
        if spin >= 12:
            zoom = _lerp(2.0, 1.0, _ease((spin - 12) / 8))
            front.picture(_scaled(_fitted(opening, "versus", (80, 43, 64, 40)), zoom), "versus")
        return Scene(None, (back.done(), front.done()))
    if local < 240:
        layer = _Layer()
        run = local - 120
        _speed_band(opening, layer, 0, 110)
        for ident, start, finish, facing in ((left_id, 36, 96, 1), (right_id, 188, 128, -1)):
            frames = len(edition.characters[ident].sheet.animations["stand_main_heavy"])
            if run < 90:
                x, anim, frame = round(_lerp(start, finish, run / 90)), "run", run // 4 % 6
            else:
                x, anim, frame = finish, "stand_main_heavy", min(frames - 1, (run - 90) // 5)
            layer.figures.append(Figure(x, GROUND_Y, ident, anim, frame, facing))
        return Scene(Stage(opening.arenas["clash"], MENU_CAMERA, 0), (layer.done(),))
    layer = _Layer()
    hit = local - 240
    layer.picture(_scaled((0, 0, VIEW_W, VIEW_H), _lerp(1.08, 1.0, _ease(hit / 30))), "clash")
    size = 60 + 50 * _ease(hit / 12)
    layer.picture((VIEW_W / 2 - size / 2, VIEW_H / 2 - size / 2, size, size), "burst", angle=hit * 4,
                  alpha=255 if hit < 30 else max(0, round(255 * (1 - (hit - 30) / 20))))
    return Scene(None, (layer.done(),))


# ── 장면 5: 보스 그림자 예고 ──
def _bosses(opening, edition, local: int, length: int) -> Scene:
    layer = _Layer()
    box = _fitted(opening, "bosses", (6, 4, 212, 122))
    alpha = round(170 * _ease(local / 60)) if local < 120 else 255
    layer.picture(box, "bosses", alpha=alpha)
    if local >= 120:
        x, y, w, h = box
        size = _lerp(14, 8, _ease((local - 120) / 12))
        for spot_x, spot_y in BOSS_EYES:
            layer.picture((x + w * spot_x - size / 2, y + h * spot_y - size / 2, size, size), "sparkle")
        layer.text(VIEW_W // 2, 104, opening.texts["boss"], 14)
    if local >= 192:
        width = 50 * opening.sizes["ink"][0] / opening.sizes["ink"][1]
        x = _lerp(VIEW_W + 6, (VIEW_W - width) / 2, _ease((local - 192) / 12))
        layer.picture((x, 38, width, 50), "ink")
    return Scene(Stage(opening.arenas["boss"], MENU_CAMERA, 170), (layer.done(),))


# ── 장면 6: 제목 ──
def _title(opening, edition, local: int, length: int) -> Scene:
    leave = length - opening_data.LEAVE_TICKS          # 로고가 제목 자리로 옮겨 가기 시작하는 틱(키를 누른 뒤)
    move = _ease((local - leave) / (length - 1 - leave)) if local >= leave else 0.0
    dim = round(120 * (1 - (local - leave) / (length - 1 - leave))) if local >= leave else 120
    group, logo = _Layer(), _Layer()
    # 단체 그림: 번쩍과 함께 화면을 꽉 채운 채 노을 해 쪽을 당겨 보였다가 로고가 박히는 순간(60틱) 전체가 되고,
    # 끝에 옅어지며 제목 바탕(명단 띠, 2026-11-27)이 드러난다. 올라오게 하면 그 위로 메뉴 무대가 비쳐 어색했다(사용자 2026-11-15).
    zoom = _lerp(GROUP_ZOOM, 1.0, _ease(local / 60))
    focus_x, focus_y = VIEW_W * GROUP_FOCUS[0], VIEW_H * GROUP_FOCUS[1]
    fade = round(255 * (1 - (local - leave) / (length - 1 - leave))) if local >= leave else 255
    if fade > 0:
        group.picture((focus_x - focus_x * zoom, focus_y - focus_y * zoom, VIEW_W * zoom, VIEW_H * zoom), "group",
                      alpha=fade)
    if local >= 60:
        pop = 1 + 0.6 * (1 - _ease((local - 60) / 6))
        big = _fitted(opening, "logo_title", LOGO_BIG)
        final = screens.fit_box(screens.LOGO_BOX, opening.sizes["logo_title"])
        box = tuple(_lerp(a, b, move) for a, b in zip(big, final))
        burst = (local - 60) / 20
        if burst < 1:
            size = _lerp(50, 150, _ease(burst))
            centre_x, centre_y = box[0] + box[2] / 2, box[1] + box[3] / 2
            logo.picture((centre_x - size / 2, centre_y - size / 2, size, size), "burst",
                         alpha=round(255 * (1 - burst)), angle=local * 3)
        logo.picture(_scaled(box, pop), "logo_title")
    if local >= 96:
        big = _fitted(opening, "logo_year", YEAR_BIG)
        final = screens.fit_box(screens.YEAR_BOX, opening.sizes["logo_year"])
        logo.picture(tuple(_lerp(a, b, move) for a, b in zip(big, final)), "logo_year")
        if local < leave:
            for spot_x, spot_y, phase in ((30, 10, 0), (190, 16, 2), (150, 52, 4)):
                size = 8 + 4 * math.sin((local + phase * 5) / 5)
                logo.picture((spot_x - size / 2, spot_y - size / 2, size, size), "sparkle")
    start, blink = opening_data.PROMPT_FROM, opening_data.PROMPT_BLINK
    if start <= local < leave and (local - start) // blink % 2 == 0:     # 키를 기다리는 동안 flow가 되감는다
        logo.text(VIEW_W // 2, 117, opening.texts["press"], 7)
    back = _Layer()                                    # 제목 바탕·띠(제목 첫 틱과 같은 자리): 단체 그림이 옅어지면 드러난다
    screens.title_backdrop(back, 0, False)
    return Scene(Stage(opening.arenas["menu"], MENU_CAMERA, dim), (back.done(), group.done(), logo.done()))


_SCENES = (_dawn, _festival, _roll, _face_off, _bosses, _title)


def flashes(opening) -> tuple:
    """흰 번쩍이 시작하는 틱: 대회 이름이 박힐 때·충돌·제목 시작·로고가 박힐 때."""
    _, festival, _, face_off, _, title = opening.scenes
    return festival + 60, face_off + 240, title, title + 60


def _shakes(opening) -> tuple:
    _, _, _, face_off, _, title = opening.scenes
    return face_off + 240, title + 60


def scene(opening, edition, tick: int) -> Scene:
    """tick(0~opening.length−1)의 장면. 범위 밖이면 가장 가까운 끝 틱의 장면이다."""
    tick = min(max(tick, 0), opening.length - 1)
    starts = opening.scenes + (opening.length,)
    number = max(index for index, start in enumerate(opening.scenes) if start <= tick)
    shot = _SCENES[number](opening, edition, tick - starts[number], starts[number + 1] - starts[number])
    layers, shake = shot.layers, (0, 0)
    for start in flashes(opening):
        if start <= tick < start + len(FLASH_ALPHA):
            flash = Layout((Box(0, 0, VIEW_W, VIEW_H, WHITE, FLASH_ALPHA[tick - start]),), (), ())
            layers = layers + (flash,)
    for start in _shakes(opening):
        if start <= tick < start + SHAKE_TICKS:
            shake = SHAKE[(tick - start) % len(SHAKE)]
    return Scene(shot.stage, layers, shake)
