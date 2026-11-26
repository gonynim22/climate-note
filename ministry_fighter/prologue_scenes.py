"""첫판 이야기 장면(4판 대회·첫판 이야기 설계 2026-11-26 6.2·6.3절). Qt·시계를 쓰지 않는다.

scene(첫판 이야기 자료, 주장, 틱, 움직임)이 그 틱에 칠할 장면(검은 바탕 위 층)을 낸다. 앱 창(render.GamePainter)과 브라우저
체험판이 같은 장면을 칠한다. 엔딩 장면 ④(주장 장면)와 같은 틀이라 엔딩 장면의 도우미(그림 흐르기·글 띠·글 옅어짐·말하는
사람 색 speaker_color)를 그대로 쓴다.

- 시간표: 그림이 FADE_IN틱 동안 떠오르고, 대사 LINES줄이 줄마다 LINE_TICKS틱 머물고, 끝 FADE_OUT틱 동안 어두워진다(LENGTH).
  흐름(flow)은 확인 키로 skip_to(지금 틱)까지 건너뛴다.
- 그림은 엔딩 주장 장면처럼 천천히 옆으로 흐른다. 위 왼쪽에 주장의 대표색 점과 `대회 전날 밤 · 약칭` 판.
- 글 띠는 한 번에 한 줄이고 말하는 사람(늘 주장) 약칭을 대표색으로 앞에 붙인다.
- 움직임 끄기(Windows '애니메이션 효과' 끔)면 같은 시간표로 바뀌되 그림이 흐르지 않고 떠오름·옅어짐 없이 끊어서 바뀐다.
"""
from ministry_fighter import labels, screens
from ministry_fighter.ending_scenes import (BAND_ALPHA, BAND_H, BAND_Y, TEXT_PX, _fade, _Layer, _pair, _picture,
                                            speaker_color)
from ministry_fighter.hud import WHITE
from ministry_fighter.opening_scenes import Scene
from ministry_fighter.prologue import LINES, picture_name
from ministry_fighter.view_math import VIEW_W

FADE_IN = 30                                     # 그림이 검은 화면에서 떠오르는 틱(0.5초)
LINE_TICKS = 210                                 # 대사 한 줄이 머무는 틱(3.5초)
FADE_OUT = 30                                    # 끝에 어두워지는 틱(0.5초)
LENGTH = FADE_IN + LINES * LINE_TICKS + FADE_OUT  # 690틱(11.5초, 화면 흐름 60틱/초)


def line_start(index: int) -> int:
    """index번째(0부터) 대사가 나오기 시작하는 틱(index가 LINES면 마지막 줄이 끝나는 틱)."""
    return FADE_IN + index * LINE_TICKS


def skip_to(clock: int) -> int:
    """확인 키로 건너뛸 틱: 지금 줄의 다음 줄 시작, 마지막 줄이면 LENGTH(이야기 끝)."""
    index = max(0, (clock - FADE_IN) // LINE_TICKS)
    return LENGTH if index + 1 >= LINES else line_start(index + 1)


def pictures(captain: str) -> tuple:
    """첫판 이야기가 쓰는 그림(render가 첫 틱에 다른 스레드에서 미리 푼다)."""
    return (picture_name(captain),)


def _picture_alpha(tick: int, motion: bool) -> int:
    if not motion:
        return 255
    if tick < FADE_IN:
        return round(255 * (tick + 1) / FADE_IN)
    if tick >= LENGTH - FADE_OUT:
        return round(255 * (LENGTH - tick) / (FADE_OUT + 1))
    return 255


def _tag(layer: _Layer, prologue, captain: str, alpha: int) -> None:
    """위 왼쪽: 주장의 대표색 점 하나와 흰 `대회 전날 밤 · 약칭`(엔딩 주장 장면의 판과 같은 모양)."""
    if alpha == 0:
        return
    short, accent = prologue.names[captain]
    words = f"{labels.PROLOGUE_TAG} · {short}"
    width = screens.text_width(words, TEXT_PX)
    layer.box(3, 3, 4 + 6 + width + 4, 12, screens.DIM, round(150 * alpha / 255))
    layer.box(7, 7, 4, 4, accent, alpha)
    layer.text(13, 6, words, WHITE, alpha, "left")


def _band(layer: _Layer, prologue, captain: str, tick: int, motion: bool) -> None:
    """글 띠: 지금 줄 하나(주장 약칭을 대표색으로 앞에)와 그 아래 옅은 어두운 띠."""
    short, accent = prologue.names[captain]
    for index, words in enumerate(prologue.lines[captain]):
        alpha = _fade(tick, line_start(index), line_start(index + 1), motion)
        if alpha == 0:
            continue
        layer.box(0, BAND_Y, VIEW_W, BAND_H, screens.DIM, round(BAND_ALPHA * alpha / 255))
        _pair(layer, BAND_Y + (BAND_H - TEXT_PX) // 2, short, speaker_color(accent), words, WHITE, alpha)


def scene(prologue, captain: str, clock: int, motion: bool = True) -> Scene:
    """clock(0~LENGTH−1)의 장면. 범위 밖이면 가장 가까운 끝 틱의 장면이다. 무대 없이 검은 바탕 위에 그림·판·글 띠."""
    tick = min(max(clock, 0), LENGTH - 1)
    back, front, band = _Layer(), _Layer(), _Layer()
    back.picture(*_picture("captain", picture_name(captain), tick, LENGTH, motion, _picture_alpha(tick, motion)))
    _tag(front, prologue, captain, _fade(tick, FADE_IN, LENGTH - FADE_OUT, motion))
    _band(band, prologue, captain, tick, motion)
    return Scene(None, (back.done(), front.done(), band.done()))
