"""엔딩 일곱 장면의 층(엔딩 설계 2026-11-16 5절, 계획 '정한 것' 표). Qt·시계를 쓰지 않는다.

scene(엔딩 자료, 연도판, 주장, 틱, 움직임)이 그 틱에 칠할 장면(무대·층)을 낸다. 앱 창(render.GamePainter)과 브라우저
확인판이 같은 장면을 칠한다. 장면 시작 틱은 자료(ending.scenes)에서 읽는다.

1. 정신을 차림: 결승 무대에 지쳐 주저앉은 진화 보스 둘. 옅은 흰 빛이 감쌌다 걷히며 원래 모습 도트로 바뀐다.
2. 흑화한 이유(dusk): 노을 진 계단의 두 사람. 그림이 아주 천천히 다가온다.
3. 연말 겨울밤(night): 그림이 아래로 내려오며(눈길이 위로) 눈송이가 내린다.
4. 내민 손(comfort, 2026-11-27): 눈 내린 계단의 두 사람에게 검은 실루엣이 손을 내민다. 그림이 아주 천천히 다가오고
   옅은 눈송이가 내린다.
5. 주장 장면(captain_<주장>): 그림이 옆으로 흐르고, 위 왼쪽에 두 부처의 대표색 점과 약칭.
6. 봄, 다시 함께(spring): 그림이 물러나며 꽃잎이 날린다.
7. 크레딧: 봄 그림이 가라앉고 위 가운데 로고 아래로 크레딧이 올라와 마지막 인사 둘이 가운데에 멈춘다.
   자료에 예고(ending.teaser)가 있으면 굴러가던 크레딧 중간에 21.5초 동안 2027 예고가 끼어든다(계획 2026-11-19, 손질 다섯 2026-11-25): 화면이
   깨지고 → 암전 → '??? 글' → 예고 그림이 떠오름(10초) → 다시 깨지고 암전 → 끝 문구(card, 3초) → 크레딧이 멈춘
   자리부터 다시 굴러간다.

글 띠는 한 번에 한 줄이고 떠오르고 옅어진다. 흰 번쩍은 없다. 움직임 끄기(Windows '애니메이션 효과' 끔)면 같은
시간표로 바뀌되 화면 이동·겹쳐 바뀜·눈송이·꽃잎·글의 옅어짐 없이 끊어서 바뀐다.
"""
import math
from dataclasses import replace

from ministry_fighter import screens
from ministry_fighter.prelude import GLOW_PEAK, GLOW_SHAPE
from ministry_fighter.ending import PICTURE_SIZE, SCENE_KEYS, TEASER_TICKS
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
WAKE_DIM = 110                                    # 장면 ① 가라앉힘(무대는 연도판의 보스전 무대 edition.final_arena)
WAKE_SPOTS = ((screens.MIDDLE - 30, 1), (screens.MIDDLE + 30, -1))       # 보스 차례대로 (발 x, 보는 쪽)
GLOW_FROM, GLOW_SWAP, GLOW_TO = 120, 150, 180     # 흰 빛이 감쌌다 걷힘, 150틱에 몸이 바뀐다(빛 모양·세기는 무대 변신과 같은 prelude 것)
EXHAUSTED_LAST = 7                               # exhausted 마지막 장(주저앉음)
ZOOM = {"dusk": (1.0, 1.06), "night": (1.08, 1.08), "comfort": (1.0, 1.05), "captain": (1.06, 1.06),
        "spring": (1.06, 1.0)}
FLAKES = 40                                      # 눈송이·꽃잎 수
SNOW, PETAL = "#FFFFFF", "#FFB7CF"
CREDIT_DIM, CREDIT_DIM_TICKS = 110, 60           # 크레딧: 봄 그림을 알파 110으로 가라앉힌다(150은 글이 덜 읽혔다)
ROW, FAREWELL_AT = 12, 60                        # 크레딧 줄 간격, 마지막 인사 첫 줄의 자리(블록 위 끝에서)
FAREWELL_Y = 54                                  # 마지막 인사 첫 줄이 멈추는 y(두 줄이 화면 가운데)
HOLD = 180                                       # 마지막 인사가 멈춘 뒤 머무는 틱
LOGO_SCALE, LOGO_TOP = 0.6, 4                    # 크레딧 위 가운데 로고(제목 판 로고의 0.6배)
FADE_TOP, FADE_BOTTOM = 40, VIEW_H - TEXT_PX - 2  # 크레딧 줄이 옅어지기 시작하는 위(로고 아래)·아래 끝
STILL_TOP = 34                                   # 움직임 끄기: 크레딧 전체가 멈춰 보이는 위 끝
_LINE_KEYS = ("wake", "dusk", "night", "comfort", None, "spring")    # 장면 번호 → 글(None은 주장 장면의 두 줄)
CAPTAIN, SPRING = SCENE_KEYS.index("captain"), SCENE_KEYS.index("spring")
PICTURE_SCENES = range(1, SCENE_KEYS.index("credits"))       # 겹쳐 바뀌는 그림 장면(②~⑥)
NIGHT_SCENES = ("night", "comfort")                          # 이야기 글이 밤 색인 장면
# 크레딧 중간 2027 예고(계획 2026-11-19 '정한 것', 손질 다섯 2026-11-25 8절에서 깨짐을 길고 세게): 예고 안의 틱.
# 그동안 크레딧 시계는 멈춘다. 시작 깨짐이 90 → 150틱이 되며 그 뒤 시간표는 모두 60틱씩 뒤로 갔다.
BREAK_TO, DARK_TO = 150, 180                     # 멈춘 크레딧이 깨진다(2.5초) → 암전
LINE_FROM, LINE_TO = 180, 540                    # 글 띠 '??? 글'
SHOW_FROM, SHOW_IN, SHUT_FROM, SHUT_TO = 360, 120, 960, 990     # 그림 떠오름·다시 깨짐(그림 10초, 11-19 사용자 '두 배')
CARD_FROM, CARD_TO, RETURN_FROM = 1020, 1200, 1230  # 검은 화면 끝 문구 3초(마블식 '돌아온다') → 크레딧 떠오름
BLACKOUTS = ((30, 33), (88, 91), (146, 150))     # 깨지는 동안 짧은 암전 셋(끝 틱 제외). 어느 1초에도 밝기 변화 3번 이하
TWITCHES = (260, 440)                            # 글 띠가 2틱 동안 1도트 떨리는 틱
TEASER_ZOOM = (1.0, 1.05)                        # 예고 그림이 아주 천천히 다가온다
SLICE_ZOOM = 1.25                                # 조각은 이만큼 덮은 그림의 같은 줄을 옆으로 민다(그림 안)
SLICE_SHIFT = 24                                 # 조각이 밀리는 최대 도트((SLICE_ZOOM − 1) / 2 ≥ 24 / 224라 그림 밖이 안 보인다)
SLICES = ((0, 20, 3), (40, 70, 6), (70, 100, 10), (100, 150, 14), (960, 990, 10))     # (시작, 끝, 조각 수)
GLITCHES = ((490, 508), (610, 628), (700, 718), (860, 878))    # 그림이 다 떠오른(480) 뒤 0.3초씩 깨짐(암전 없음)
GLITCH_SLICES = 6                                # 그 깨짐의 조각 수
LONE_LINE = (20, 40)                             # 조각 없이 색 줄만 하나
LINE_ALPHA = 150                                 # 색 줄 알파
GHOST_ALPHA = 90                                 # 색 번짐: 같은 줄을 반대로 절반 민 옅은 겹침
SCAN_ALPHA, SCAN_STEP = 70, 2                    # 주사선(깨지는 동안 2도트 간격의 어두운 줄)
NOISE_DOTS = 36                                  # 깨지는 동안 잡음 점 수(1~2도트)
QUIET_NOISE = (30, 3, 10)                        # '??? 글' 검은 화면: 30틱마다 3틱 동안 잡음 점 10개·색 줄 하나(옅게)
QUIET_ALPHA = 90
SHADOW, CYAN, PINK, BLACK = "#AEB8D0", "#3FE0FF", "#FF3FA8", "#000000"


def pictures(captain: str) -> tuple:
    """엔딩이 쓰는 장면 그림(render가 엔딩 첫 틱에 다른 스레드에서 미리 푼다. 예고가 없는 자료면 예고 그림은 건너뛴다)."""
    return ("ending:dusk", "ending:night", "ending:comfort", f"ending:captain_{captain}", "ending:spring",
            "ending:teaser")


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
    """장면 number(0~5, 크레딧 앞)의 글 줄마다 (시작 틱, 끝 틱): 첫 줄 자리부터 장면 끝까지 고르게 나눈다(주장 장면은 두 줄)."""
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

    def text(self, x: int, y: int, words: str, color: str, alpha: int, align: str = "center", lead: str = "",
             lead_color: str | None = None) -> None:
        if alpha > 0:
            self.texts.append(Text(round(x), round(y), words, TEXT_PX, align, color, True, INK, alpha, lead, lead_color))

    def picture(self, box: tuple, name: str, alpha: int = 255, source: tuple | None = None) -> None:
        if alpha > 0:
            self.pictures.append(Picture(*box, name, alpha=alpha, source=source))

    def done(self) -> Layout:
        return Layout(tuple(self.boxes), (), tuple(self.texts), tuple(self.figures), (), tuple(self.pictures))


def _pair(layer: _Layer, y: int, left_words: str, left_color: str, right_words: str, right_color: str,
          alpha: int) -> None:
    """두 글을 한 칸 띄워 한 줄로, 줄 전체를 화면 가운데에. 글자 하나(앞 글은 lead)라 그리는 쪽이 그 배율의 실제 폭으로
    가운데에 놓는다(판 짜기 어림으로 둘을 나눠 놓으면 배율마다 치우쳤다)."""
    layer.text(screens.MIDDLE, y, right_words, right_color, alpha, lead=left_words, lead_color=left_color)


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
            color = NIGHT if SCENE_KEYS[number] in NIGHT_SCENES else NARRATION
            if number == SPRING and index == len(lines) - 1:
                color = BLOSSOM
            layer.text(screens.MIDDLE, y, words, color, alpha)


def _cover(name: str, zoom: float, focus_x: float = 0.5, focus_y: float = 0.5, alpha: int = 255) -> tuple:
    """화면을 덮는 그림 상자: zoom배 그림의 넘치는 부분 가운데 focus 비율 자리를 보인다."""
    width, height = VIEW_W * zoom, VIEW_H * zoom
    return (-(width - VIEW_W) * focus_x, -(height - VIEW_H) * focus_y, width, height), name, alpha


def _picture(kind: str, name: str, local: int, length: int, motion: bool, alpha: int = 255) -> tuple:
    """장면 그림의 움직임(계획 '정한 것': ② 다가감, ③ 아래로 내려옴, ④ 아주 천천히 다가감, ⑤ 옆으로 흐름, ⑥ 물러남)."""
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
    for boss, (x, facing) in zip(edition.bosses, WAKE_SPOTS):
        base = edition.boss_bases[boss]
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
    return Stage(edition.final_arena, MENU_CAMERA, WAKE_DIM), [bodies.done(), glow.done(), band.done()]


def _scene_picture(kind: str, name: str):
    def draw(ending, edition, captain, local: int, length: int, motion: bool, tick: int, sizes) -> tuple:
        number = SCENE_KEYS.index(kind)
        back, front, band = _Layer(), _Layer(), _Layer()
        picture = name.format(captain=captain)
        back.picture(*_picture(kind, picture, local, length, motion))
        if motion and kind == "night":
            _flakes(front, tick, SNOW, 0.35, 0.0, 210)
        if motion and kind == "comfort":
            _flakes(front, tick, SNOW, 0.25, 0.0, 150)               # 밤 장면보다 느리고 옅게
        if motion and kind == "spring":
            _flakes(front, tick, PETAL, 0.2, 0.15, 230)
        if kind == "captain":
            _tag(front, ending, captain, _fade(tick, *_tag_span(ending), motion))
        _band(band, ending, number, captain, tick, motion)
        return None, [back.done(), front.done(), band.done()]
    return draw


def _tag_span(ending) -> tuple:
    start, end = _bounds(ending, CAPTAIN)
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


# ── 장면 ⑥ 안: 크레딧 중간 2027 예고 ──
def _slices(t: int, count: int) -> list:
    """깨진 조각 count개의 (y, 높이, 밀림 도트): 3틱마다 바뀌고 틱·번호로만 정한다(난수 없음, 녹화·시험이 늘 같다)."""
    beat = t // 3
    span = 2 * SLICE_SHIFT + 1
    return [((index * 29 + beat * 17) % (VIEW_H - 8), 2 + (index * 7 + beat * 5) % 7,
             (index * 13 + beat * 11) % span - SLICE_SHIFT) for index in range(count)]


def _in_glitch(t: int) -> bool:
    return any(start <= t < end for start, end in GLITCHES)


def _slice_count(t: int) -> int:
    found = next((count for start, end, count in SLICES if start <= t < end), 0)
    return found or (GLITCH_SLICES if _in_glitch(t) else 0)


def _noise(layer: "_Layer", t: int, count: int, alpha: int) -> None:
    """잡음 점 count개(1~2도트, 흰·청록·분홍): 2틱마다 자리가 바뀌고 틱·번호로만 정한다."""
    beat = t // 2
    for index in range(count):
        size = 1 + (index + beat) % 2
        color = (WHITE, CYAN, PINK)[(index * 5 + beat) % 3]
        layer.box((index * 47 + beat * 53) % (VIEW_W - 2), (index * 23 + beat * 31) % (VIEW_H - 2), size, 1, color,
                  alpha)


def _breakage(name: str, alpha: int, t: int) -> list:
    """깨짐 층(조각 뒤 검은 띠, 밀린 조각 그림과 반대로 절반 민 옅은 겹침, 주사선·잡음 점, 색 줄). 조각은 화면 상자
    그대로에 그림을 SLICE_ZOOM배로 덮었을 때의 같은 줄을 옆으로 민 source를 칠한다(상자를 옮기면 화면 밖으로 나간다)."""
    count = _slice_count(t)
    rows = _slices(t, count) if count else (_slices(t, 1) if LONE_LINE[0] <= t < LONE_LINE[1] else [])
    width, height = PICTURE_SIZE
    seen_w, seen_h = width / SLICE_ZOOM, height / SLICE_ZOOM
    left, top = (width - seen_w) / 2, (height - seen_h) / 2
    unit_x, unit_y = seen_w / VIEW_W, seen_h / VIEW_H
    strips, pieces, grain, lines = _Layer(), _Layer(), _Layer(), _Layer()
    for index, (y, rows_h, shift) in enumerate(rows):
        if count:
            strips.box(0, y, VIEW_W, rows_h, BLACK)
            pieces.picture((0, y, VIEW_W, rows_h), name, alpha,
                           source=(left - shift * unit_x, top + y * unit_y, seen_w, rows_h * unit_y))
            pieces.picture((0, y, VIEW_W, rows_h), name, round(alpha * GHOST_ALPHA / 255),       # 색 번짐(반대로 절반)
                           source=(left + shift / 2 * unit_x, top + y * unit_y, seen_w, rows_h * unit_y))
        lines.box((index * 41 + t // 3 * 23) % (VIEW_W // 2), y, VIEW_W // 2, 1, CYAN if index % 2 == 0 else PINK,
                  LINE_ALPHA)
    if count:
        for y in range(t % SCAN_STEP, VIEW_H, SCAN_STEP):
            grain.box(0, y, VIEW_W, 1, BLACK, SCAN_ALPHA)
        _noise(grain, t, NOISE_DOTS, 255)
    return [strips.done(), pieces.done(), grain.done(), lines.done()]


def _quiet_noise(t: int) -> list:
    """'??? 글' 검은 화면(DARK_TO~SHOW_FROM)에 30틱마다 3틱 옅게 스치는 잡음 점·색 줄."""
    every, ticks, dots = QUIET_NOISE
    if not (DARK_TO <= t < SHOW_FROM and t % every < ticks):
        return []
    layer = _Layer()
    _noise(layer, t, dots, QUIET_ALPHA)
    layer.box((t * 7) % (VIEW_W // 2), (t * 13) % VIEW_H, VIEW_W // 2, 1, CYAN if t // every % 2 else PINK, QUIET_ALPHA)
    return [layer.done()]


def _shifted(layout: Layout, dx: int) -> Layout:
    return replace(layout, texts=tuple(replace(text, x=text.x + dx) for text in layout.texts))


def _teaser(ending, edition, captain, t: int, motion: bool, tick: int, sizes) -> tuple:
    """예고 한 장(t는 예고 안의 틱 0~TEASER_TICKS−1). 처음과 끝은 at 자리에 멈춘 크레딧이다."""
    top = _Layer()
    if t < BREAK_TO or t >= RETURN_FROM:
        _, layers = _credits(ending, edition, captain, ending.teaser.at, ending.credit_ticks(), motion, tick, sizes)
        if motion and t < BREAK_TO:
            back, front, words = layers
            if _slice_count(t):
                words = _shifted(words, t // 3 * 7 % 5 - 2)
            layers = [back, front, *_breakage("ending:spring", CREDIT_DIM, t), words]
            if any(start <= t < end for start, end in BLACKOUTS):
                top.box(0, 0, VIEW_W, VIEW_H, BLACK)
        if motion and t >= RETURN_FROM:                                   # 검은 데서 떠오른다
            top.box(0, 0, VIEW_W, VIEW_H, BLACK, round(255 * (TEASER_TICKS - 1 - t) / (TEASER_TICKS - RETURN_FROM)))
        return None, [*layers, top.done()]
    floor, picture, band = _Layer(), _Layer(), _Layer()
    floor.box(0, 0, VIEW_W, VIEW_H, BLACK)
    layers = [floor.done()]
    if SHOW_FROM <= t < (SHUT_TO if motion else SHUT_FROM):
        if motion:
            alpha = round(255 * min(1.0, (t - SHOW_FROM + 1) / SHOW_IN))
            zoom = _lerp(*TEASER_ZOOM, (t - SHOW_FROM) / (SHUT_TO - 1 - SHOW_FROM))
        else:
            alpha, zoom = 255, 1.0
        picture.picture(*_cover("ending:teaser", zoom, alpha=alpha))
        layers.append(picture.done())
        if motion and (t >= SHUT_FROM or _in_glitch(t)):
            layers += _breakage("ending:teaser", 255, t)
    if motion:
        layers += _quiet_noise(t)
    alpha = _fade(t, LINE_FROM, LINE_TO, motion)
    if alpha:
        band.box(0, BAND_Y, VIEW_W, BAND_H, screens.DIM, round(BAND_ALPHA * alpha / 255))
        nudge = 1 if motion and any(start <= t < start + 2 for start in TWITCHES) else 0
        band.text(screens.MIDDLE + nudge, BAND_Y + (BAND_H - TEXT_PX) // 2, ending.teaser.text, WHITE, alpha,
                  lead=ending.teaser.who, lead_color=SHADOW)
    layers.append(band.done())
    alpha = _fade(t, CARD_FROM, CARD_TO, motion)
    if alpha:                                                         # 화면 가운데. 첫 줄은 ???와 같은 그림자 색, 나머지는 흰색
        card, lines = _Layer(), ending.teaser.card
        first = (VIEW_H - (len(lines) - 1) * ROW - TEXT_PX) // 2       # 두 줄이면 FAREWELL_Y(마지막 인사와 같은 자리)
        for index, words in enumerate(lines):
            card.text(screens.MIDDLE, first + index * ROW, words, SHADOW if index == 0 else WHITE, alpha)
        layers.append(card.done())
    return None, layers


def _credits_scene(ending, edition, captain, local: int, length: int, motion: bool, tick: int, sizes) -> tuple:
    """장면 ⑥: 예고가 있으면 at~at+TEASER_TICKS 동안 예고, 그 뒤 크레딧은 멈춘 자리부터(굴림 길이는 예고를 뺀 길이)."""
    rolls = ending.credit_ticks()
    if ending.teaser is None or local < ending.teaser.at:
        return _credits(ending, edition, captain, local, rolls, motion, tick, sizes)
    if local >= ending.teaser.at + TEASER_TICKS:
        return _credits(ending, edition, captain, local - TEASER_TICKS, rolls, motion, tick, sizes)
    return _teaser(ending, edition, captain, local - ending.teaser.at, motion, tick, sizes)


_SCENES = (_wake, _scene_picture("dusk", "ending:dusk"), _scene_picture("night", "ending:night"),
           _scene_picture("comfort", "ending:comfort"), _scene_picture("captain", "ending:captain_{captain}"),
           _scene_picture("spring", "ending:spring"), _credits_scene)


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
    if motion and number in PICTURE_SCENES and tick - start < OVERLAP:          # 겹쳐 바뀜: 앞 장면 마지막 모습 위로 떠오른다
        before_start, before_end = _bounds(ending, number - 1)
        stage, before = _SCENES[number - 1](ending, edition, captain, before_end - 1 - before_start,
                                            before_end - before_start, motion, tick, sizes)
        share = (tick - start) / OVERLAP
        incoming = [_faded(layout, share) for layout in layers[:2]]
        layers = [*before[:-1], *incoming, *layers[2:]]
    return Scene(stage, tuple(layers))
