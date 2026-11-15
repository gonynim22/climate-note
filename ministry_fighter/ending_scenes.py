"""엔딩 여섯 장면의 층(엔딩 설계 2026-11-16 5절, 계획 '정한 것' 표). Qt·시계를 쓰지 않는다.

scene(엔딩 자료, 연도판, 주장, 틱, 움직임)이 그 틱에 칠할 장면(무대·층)을 낸다. 앱 창(render.GamePainter)과 브라우저
확인판이 같은 장면을 칠한다. 장면 시작 틱은 자료(ending.scenes)에서 읽는다.

1. 정신을 차림: 결승 무대에 지쳐 주저앉은 진화 보스 둘. 옅은 흰 빛이 감쌌다 걷히며 원래 모습 도트로 바뀐다.
2. 흑화한 이유(dusk): 노을 진 계단의 두 사람. 그림이 아주 천천히 다가온다.
3. 연말 겨울밤(night): 그림이 아래로 내려오며(눈길이 위로) 눈송이가 내린다.
4. 주장 장면(captain_<주장>): 그림이 옆으로 흐르고, 위 왼쪽에 두 부처의 대표색 점과 약칭.
5. 봄, 다시 함께(spring): 그림이 물러나며 꽃잎이 날린다.
6. 크레딧: 봄 그림이 가라앉고 위 가운데 로고 아래로 크레딧이 올라와 마지막 인사 둘이 가운데에 멈춘다.

글 띠는 한 번에 한 줄이고 떠오르고 옅어진다. 흰 번쩍은 없다. 움직임 끄기(Windows '애니메이션 효과' 끔)면 같은
시간표로 바뀌되 화면 이동·겹쳐 바뀜·눈송이·꽃잎·글의 옅어짐 없이 끊어서 바뀐다.
"""
import math

from ministry_fighter import screens
from ministry_fighter.hud import INK, WHITE, Box, Figure, Layout, Picture, Text
from ministry_fighter.opening_scenes import MENU_CAMERA, Scene, Stage, _ease, _lerp
from ministry_fighter.view_math import GROUND_Y, VIEW_H, VIEW_W

TEXT_PX = 6                                      # 글 띠·크레딧 글자(배율 3에서 16화소)
NARRATION, NIGHT, BLOSSOM, ROLE = "#FFF3DC", "#DCEBFF", "#FFC8DA", "#F4D58D"     # 엔딩 설계 9.2
READABLE = 0.45                                  # 말하는 사람 색의 가장 낮은 상대 밝기
WAKE_TEXT_FROM, TEXT_FROM = 180, 30              # 장면 첫 줄이 나오는 틱(① 기운이 걷힌 뒤, 나머지는 겹쳐 바뀐 뒤)
FADE = 24                                        # 글이 떠오르고 옅어지는 틱
OVERLAP = 30                                     # 장면이 겹쳐 바뀌는 틱
BAND_Y, BAND_H, BAND_ALPHA = 100, 17, 140        # 글 띠(화면 아래 4분의 1, 건너뛰기 안내 119 위)
GAP = 3                                          # 말하는 사람 약칭과 대사 사이(도트)
ARENA, WAKE_DIM = "cyber", 110                   # 장면 ① 결승 무대와 가라앉힘
WAKE_SPOTS = (("boss_finance", "finance", screens.MIDDLE - 30, 1),
              ("boss_budget", "budget", screens.MIDDLE + 30, -1))       # (보스, 원래 모습, 발 x, 보는 쪽)
GLOW_FROM, GLOW_SWAP, GLOW_TO, GLOW_PEAK = 120, 150, 180, 110            # 흰 빛이 감쌌다 걷힘(알파), 150틱에 몸이 바뀐다
GLOW_SHAPE = ((-10, -58, 20, 60), (-16, -52, 32, 50), (-20, -44, 40, 36))  # 겹친 세 상자: 가운데가 진한 둥근 빛(발 기준)
EXHAUSTED_LAST = 7                               # exhausted 마지막 장(주저앉음)
ZOOM = {"dusk": (1.0, 1.06), "night": (1.08, 1.08), "captain": (1.06, 1.06), "spring": (1.06, 1.0)}
FLAKES = 40                                      # 눈송이·꽃잎 수
SNOW, PETAL = "#FFFFFF", "#FFB7CF"
CREDIT_DIM, CREDIT_DIM_TICKS = 110, 60           # 크레딧: 봄 그림을 알파 110으로 가라앉힌다(150은 글이 덜 읽혔다)
ROW, FAREWELL_AT = 12, 60                        # 크레딧 줄 간격, 마지막 인사 첫 줄의 자리(블록 위 끝에서)
FAREWELL_Y = 54                                  # 마지막 인사 첫 줄이 멈추는 y(두 줄이 화면 가운데)
HOLD = 180                                       # 마지막 인사가 멈춘 뒤 머무는 틱
LOGO_SCALE, LOGO_TOP = 0.6, 4                    # 크레딧 위 가운데 로고(제목 판 로고의 0.6배)
FADE_TOP, FADE_BOTTOM = 40, VIEW_H - TEXT_PX - 2  # 크레딧 줄이 옅어지기 시작하는 위(로고 아래)·아래 끝
STILL_TOP = 34                                   # 움직임 끄기: 크레딧 전체가 멈춰 보이는 위 끝
_LINE_KEYS = ("wake", "dusk", "night", None, "spring")       # 장면 번호 → 글(None은 주장 장면의 두 줄)


def pictures(captain: str) -> tuple:
    """엔딩이 쓰는 장면 그림(render가 엔딩 첫 네 틱에 한 장씩 미리 읽는다)."""
    return "ending:dusk", "ending:night", f"ending:captain_{captain}", "ending:spring"


def _channel(value: float) -> float:
    value /= 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _luminance(rgb: tuple) -> float:
    red, green, blue = (_channel(value) for value in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def speaker_color(accent: str) -> str:
    """대표색을 흰색과 섞어 어두운 띠 위에서 읽히게(상대 밝기 READABLE 이상이 될 때까지) 밝힌 색."""
    base = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
    for step in range(21):
        mixed = tuple(round(value + (255 - value) * step / 20) for value in base)
        if _luminance(mixed) >= READABLE:
            return "#{:02X}{:02X}{:02X}".format(*mixed)
    return WHITE


def _bounds(ending, number: int) -> tuple:
    starts = ending.scenes + (ending.length,)
    return starts[number], starts[number + 1]


def _lines(ending, number: int, captain: str) -> tuple:
    key = _LINE_KEYS[number]
    if key is None:
        return tuple((None, text) for text in ending.captains[captain].lines)
    return tuple((line.who, line.text) for line in ending.lines[key])


def slots(ending, number: int) -> tuple:
    """장면 number(0~4)의 글 줄마다 (시작 틱, 끝 틱): 첫 줄 자리부터 장면 끝까지 고르게 나눈다(주장 장면은 두 줄)."""
    start, end = _bounds(ending, number)
    count = 2 if _LINE_KEYS[number] is None else len(ending.lines[_LINE_KEYS[number]])
    first = start + (WAKE_TEXT_FROM if number == 0 else TEXT_FROM)
    step = (end - first) / count
    return tuple((round(first + index * step), round(first + (index + 1) * step)) for index in range(count))


def _fade(tick: int, start: int, end: int, motion: bool) -> int:
    """start~end 동안 보이는 것의 알파: FADE틱에 걸쳐 떠오르고 끝 FADE틱 전부터 옅어진다(움직임 끄기면 255)."""
    if not start <= tick < end:
        return 0
    if not motion:
        return 255
    return round(255 * max(0.0, min(1.0, (tick - start + 1) / FADE, (end - tick) / FADE)))


class _Layer:
    def __init__(self):
        self.boxes, self.texts, self.figures, self.pictures = [], [], [], []

    def box(self, x, y, w, h, color: str, alpha: int = 255) -> None:
        if alpha > 0:
            self.boxes.append(Box(round(x), round(y), round(w), round(h), color, alpha))

    def text(self, x: int, y: int, words: str, color: str, alpha: int, align: str = "center") -> None:
        if alpha > 0:
            self.texts.append(Text(round(x), round(y), words, TEXT_PX, align, color, True, INK, alpha))

    def picture(self, box: tuple, name: str, alpha: int = 255) -> None:
        if alpha > 0:
            self.pictures.append(Picture(*box, name, alpha=alpha))

    def done(self) -> Layout:
        return Layout(tuple(self.boxes), (), tuple(self.texts), tuple(self.figures), (), tuple(self.pictures))


def _pair(layer: _Layer, y: int, left_words: str, left_color: str, right_words: str, right_color: str,
          alpha: int) -> None:
    """두 글을 GAP 띄워 한 줄로, 줄 전체를 화면 가운데에(앞 글은 오른쪽 끝, 뒤 글은 왼쪽 끝을 맞춰 틈이 늘 같다)."""
    left_width, right_width = screens.text_width(left_words, TEXT_PX), screens.text_width(right_words, TEXT_PX)
    split = round(screens.MIDDLE - (left_width + GAP + right_width) / 2 + left_width)
    layer.text(split, y, left_words, left_color, alpha, "right")
    layer.text(split + GAP, y, right_words, right_color, alpha, "left")


def _band(layer: _Layer, ending, number: int, captain: str, tick: int, motion: bool) -> None:
    """글 띠: 지금 줄 하나(대사는 말하는 사람 약칭을 대표색으로 앞에)와 그 아래 옅은 어두운 띠."""
    lines = _lines(ending, number, captain)
    for index, (start, end) in enumerate(slots(ending, number)):
        alpha = _fade(tick, start, end, motion)
        if alpha == 0:
            continue
        who, words = lines[index]
        layer.box(0, BAND_Y, VIEW_W, BAND_H, screens.DIM, round(BAND_ALPHA * alpha / 255))
        y = BAND_Y + (BAND_H - TEXT_PX) // 2
        if who is not None:
            short, accent = ending.names[who]
            _pair(layer, y, short, speaker_color(accent), words, WHITE, alpha)
        else:
            color = NIGHT if number == 2 else NARRATION
            if number == 4 and index == len(lines) - 1:
                color = BLOSSOM
            layer.text(screens.MIDDLE, y, words, color, alpha)


def _cover(name: str, zoom: float, focus_x: float = 0.5, focus_y: float = 0.5, alpha: int = 255) -> tuple:
    """화면을 덮는 그림 상자: zoom배 그림의 넘치는 부분 가운데 focus 비율 자리를 보인다."""
    width, height = VIEW_W * zoom, VIEW_H * zoom
    return (-(width - VIEW_W) * focus_x, -(height - VIEW_H) * focus_y, width, height), name, alpha


def _picture(kind: str, name: str, local: int, length: int, motion: bool, alpha: int = 255) -> tuple:
    """장면 그림의 움직임(계획 '정한 것': ② 다가감, ③ 아래로 내려옴, ④ 옆으로 흐름, ⑤ 물러남)."""
    if not motion:
        return _cover(name, 1.0, alpha=alpha)
    share = min(1.0, max(0.0, local / max(1, length - 1)))
    zoom = _lerp(*ZOOM[kind], share)
    if kind == "night":
        return _cover(name, zoom, focus_y=1 - share, alpha=alpha)
    if kind == "captain":
        return _cover(name, zoom, focus_x=share, alpha=alpha)
    return _cover(name, zoom, alpha=alpha)


def _flakes(layer: _Layer, tick: int, color: str, fall: float, drift: float, alpha: int) -> None:
    """눈송이·꽃잎 FLAKES개: 틱과 번호로만 정한다(난수 없음, 녹화·시험이 늘 같다). 화면 안에서 돌아 나온다."""
    for index in range(FLAKES):
        width, height = (2, 1) if color == PETAL else ((2, 2) if index % 3 == 0 else (1, 1))
        speed = fall * (0.6 + 0.2 * (index % 5))
        sway = 4 * math.sin((tick + index * 23) / 45)
        x = (index * 57 + sway + tick * drift) % (VIEW_W - width)
        y = (index * 37 + tick * speed) % (VIEW_H - height)
        layer.box(min(x, VIEW_W - width), min(y, VIEW_H - height), width, height, color, alpha)


# ── 장면 ①: 정신을 차림 ──
def _wake(ending, edition, captain, local: int, length: int, motion: bool, tick: int, sizes) -> tuple:
    bodies, glow = _Layer(), _Layer()
    for boss, base, x, facing in WAKE_SPOTS:
        ident = boss if local < GLOW_SWAP else base
        bodies.figures.append(Figure(x, GROUND_Y, ident, "exhausted", EXHAUSTED_LAST, facing))
        if motion and GLOW_FROM <= local < GLOW_TO:
            alpha = round(GLOW_PEAK * (1 - abs(local - GLOW_SWAP) / (GLOW_SWAP - GLOW_FROM)))
            for left, top, width, height in GLOW_SHAPE:
                glow.box(x + left, GROUND_Y + top, width, height, WHITE, round(alpha / len(GLOW_SHAPE)))
            size = 10 + 4 * math.sin((local - GLOW_FROM) / 5)
            glow.picture((x - size / 2, GROUND_Y - 50 - size / 2, size, size), "sparkle",
                         round(255 * (1 - abs(local - GLOW_SWAP) / (GLOW_SWAP - GLOW_FROM))))
    band = _Layer()
    _band(band, ending, 0, captain, tick, motion)
    return Stage(ARENA, MENU_CAMERA, WAKE_DIM), [bodies.done(), glow.done(), band.done()]


def _scene_picture(kind: str, name: str):
    def draw(ending, edition, captain, local: int, length: int, motion: bool, tick: int, sizes) -> tuple:
        number = {"dusk": 1, "night": 2, "captain": 3, "spring": 4}[kind]
        back, front, band = _Layer(), _Layer(), _Layer()
        picture = name.format(captain=captain)
        back.picture(*_picture(kind, picture, local, length, motion))
        if motion and kind == "night":
            _flakes(front, tick, SNOW, 0.35, 0.0, 210)
        if motion and kind == "spring":
            _flakes(front, tick, PETAL, 0.2, 0.15, 230)
        if kind == "captain":
            _tag(front, ending, captain, _fade(tick, *_tag_span(ending), motion))
        _band(band, ending, number, captain, tick, motion)
        return None, [back.done(), front.done(), band.done()]
    return draw


def _tag_span(ending) -> tuple:
    start, end = _bounds(ending, 3)
    return start + TEXT_FROM, end


def _tag(layer: _Layer, ending, captain: str, alpha: int) -> None:
    """주장 장면 위 왼쪽: 부처마다 대표색 점 하나와 흰 약칭(`기후부 · 산업부`처럼, 점이 둘을 가른다)."""
    if alpha == 0:
        return
    pair = (captain, ending.captains[captain].partner)
    widths = [screens.text_width(ending.names[ident][0], TEXT_PX) for ident in pair]
    plate = 4 + sum(6 + width for width in widths) + 4 * (len(pair) - 1) + 4
    layer.box(3, 3, plate, 12, screens.DIM, round(150 * alpha / 255))
    x = 7
    for ident, width in zip(pair, widths):
        short, accent = ending.names[ident]
        layer.box(x, 7, 4, 4, accent, alpha)
        layer.text(x + 6, 6, short, WHITE, alpha, "left")
        x += 6 + width + 4


# ── 장면 ⑥: 크레딧 ──
def _credits(ending, edition, captain, local: int, length: int, motion: bool, tick: int, sizes) -> tuple:
    back, front, words = _Layer(), _Layer(), _Layer()
    dim = round(_lerp(255, CREDIT_DIM, min(1.0, local / CREDIT_DIM_TICKS))) if motion else CREDIT_DIM
    back.picture(*_cover("ending:spring", 1.0, alpha=dim))
    if motion:
        _flakes(front, tick, PETAL, 0.2, 0.15, 230)
    logo_alpha = _fade(local, TEXT_FROM, length + FADE, motion)
    for name, box in (("logo_title", screens.LOGO_BOX), ("logo_year", screens.YEAR_BOX)):
        if sizes and name in sizes:
            x, y, w, h = box
            small = (screens.MIDDLE + (x - screens.MIDDLE) * LOGO_SCALE, LOGO_TOP + (y - screens.LOGO_BOX[1]) * LOGO_SCALE,
                     w * LOGO_SCALE, h * LOGO_SCALE)
            words.picture(screens.fit_box(small, sizes[name]), name, logo_alpha)
    rows = [(index * ROW, role, name) for index, (role, name) in enumerate(ending.credits)]
    rows += [(FAREWELL_AT + index * ROW, None, line) for index, line in enumerate(ending.farewell)]
    final_top, start_top = FAREWELL_Y - FAREWELL_AT, VIEW_H + 2
    if motion:
        roll = (length - HOLD) - TEXT_FROM
        top = _lerp(start_top, final_top, min(1.0, max(0.0, (local - TEXT_FROM) / roll)))
    else:
        top = final_top
    if not motion:
        top = STILL_TOP
    for offset, role, name in rows:
        y = round(top + offset)
        if motion:
            alpha = round(255 * max(0.0, min(1.0, (y - (FADE_TOP - ROW)) / ROW, (FADE_BOTTOM - y + 1) / ROW)))
            if not FADE_TOP - ROW < y <= FADE_BOTTOM:
                continue
        else:
            alpha = 255
        if role is None:
            words.text(screens.MIDDLE, y, name, BLOSSOM, alpha)
        else:
            _pair(words, y, f"{role} ·", ROLE, name, WHITE, alpha)
    return None, [back.done(), front.done(), words.done()]


_SCENES = (_wake, _scene_picture("dusk", "ending:dusk"), _scene_picture("night", "ending:night"),
           _scene_picture("captain", "ending:captain_{captain}"), _scene_picture("spring", "ending:spring"), _credits)


def _faded(layout: Layout, share: float) -> Layout:
    """겹쳐 바뀌는 동안 들어오는 장면의 그림·상자(눈송이·꽃잎)를 share만큼 옅게."""
    boxes = tuple(Box(b.x, b.y, b.w, b.h, b.color, round(b.alpha * share)) for b in layout.boxes
                  if round(b.alpha * share) > 0)
    pictures = tuple(Picture(p.x, p.y, p.w, p.h, p.name, alpha=round(p.alpha * share)) for p in layout.pictures
                     if round(p.alpha * share) > 0)
    return Layout(boxes, (), layout.texts, layout.figures, (), pictures)


def scene(ending, edition, captain: str, clock: int, motion: bool = True, sizes: dict | None = None) -> Scene:
    """clock(0~ending.length−1)의 장면. 범위 밖이면 가장 가까운 끝 틱의 장면이다. sizes는 오프닝 그림 크기
    (opening.sizes, 크레딧 로고를 비율대로 맞춘다. None이면 로고를 그리지 않는다)."""
    tick = min(max(clock, 0), ending.length - 1)
    number = max(index for index, start in enumerate(ending.scenes) if start <= tick)
    start, end = _bounds(ending, number)
    stage, layers = _SCENES[number](ending, edition, captain, tick - start, end - start, motion, tick, sizes)
    if motion and 1 <= number <= 4 and tick - start < OVERLAP:          # 겹쳐 바뀜: 앞 장면 마지막 모습 위로 떠오른다
        before_start, before_end = _bounds(ending, number - 1)
        stage, before = _SCENES[number - 1](ending, edition, captain, before_end - 1 - before_start,
                                            before_end - before_start, motion, tick, sizes)
        share = (tick - start) / OVERLAP
        incoming = [_faded(layout, share) for layout in layers[:2]]
        layers = [*before[:-1], *incoming, *layers[2:]]
    return Scene(stage, tuple(layers))
