"""첫판 이야기 장면(4판 대회·첫판 이야기 설계 2026-11-26 6.2·6.3절). Qt·시계를 쓰지 않는다.

scene(첫판 이야기 자료, 주장, 틱, 움직임)이 그 틱에 칠할 장면(검은 바탕 위 층)을 낸다. 앱 창(render.GamePainter)과 브라우저
체험판이 같은 장면을 칠한다. 엔딩 장면 ④(주장 장면)와 같은 틀이라 엔딩 장면의 도우미(그림 흐르기·글 띠·글 옅어짐·말하는
사람 색 speaker_color)를 그대로 쓴다.

- 시간표: 그림이 FADE_IN틱 동안 떠오르고, 대사 LINES줄이 줄마다 LINE_TICKS틱 머물고, 끝 FADE_OUT틱 동안 어두워진다(LENGTH).
  흐름(flow)은 확인 키로 skip_to(지금 틱)까지 건너뛴다. 시간표는 prologue에 있고(import가 돌지 않게) 여기서 그대로 내보낸다.
- 두 컷(설계 6.7, 2026-11-27): 1컷은 엔딩 주장 장면처럼 천천히 옆으로 흐르고 첫째 대사, 둘째 대사가 시작되는 CUT_AT틱부터
  2컷(가까이 잡은 그림)이 CUT_FADE틱 동안 1컷 위로 떠올라 둘째·셋째 대사, 2컷은 가운데를 기준으로 천천히 다가간다(ZOOM_CUT2).
  위 왼쪽에 주장의 대표색 점과 `대회 전날 밤 · 약칭` 판(두 컷 내내 그대로).
- 글 띠는 한 번에 한 줄이고 말하는 사람(늘 주장) 약칭을 대표색으로 앞에 붙인다.
- 움직임 끄기(Windows '애니메이션 효과' 끔)면 같은 시간표로 바뀌되 그림이 흐르지 않고 떠오름·옅어짐 없이 끊어서 바뀐다.
"""
from ministry_fighter import labels, screens
from ministry_fighter.ending_scenes import (BAND_ALPHA, BAND_H, BAND_Y, TEXT_PX, _cover, _fade, _Layer, _pair, _picture,
                                            speaker_color)
from ministry_fighter.opening_scenes import _lerp
from ministry_fighter.hud import WHITE
from ministry_fighter.opening_scenes import Scene
from ministry_fighter.prologue import (CUT_AT, CUT_FADE, FADE_IN, FADE_OUT, LENGTH, LINE_TICKS, line_start, picture_name,
                                      skip_to)
from ministry_fighter.view_math import VIEW_W

__all__ = ("CUT_AT", "CUT_FADE", "FADE_IN", "FADE_OUT", "LENGTH", "LINE_TICKS", "ZOOM_CUT2", "line_start", "pictures",
           "scene", "skip_to", "speaker_color")

ZOOM_CUT2 = (1.0, 1.06)                          # 2컷이 다가가는 배율(처음 → 끝, 가운데 기준)


def pictures(captain: str) -> tuple:
    """첫판 이야기가 쓰는 그림 두 컷(render가 첫 틱에 다른 스레드에서 미리 푼다)."""
    return picture_name(captain, 1), picture_name(captain, 2)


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
    alpha = _picture_alpha(tick, motion)
    if tick < CUT_AT + (CUT_FADE if motion else 0):                   # 1컷: 옆으로 흐름(지금까지와 같은 빠르기)
        back.picture(*_picture("captain", picture_name(captain, 1), tick, LENGTH, motion, alpha))
    if tick >= CUT_AT:                                                # 2컷: 1컷 위로 떠오르고 가운데 기준으로 다가감
        rise = 255 if not motion else min(255, round(255 * (tick - CUT_AT + 1) / (CUT_FADE + 1)))
        share = 0.0 if not motion else (tick - CUT_AT) / (LENGTH - 1 - CUT_AT)
        back.picture(*_cover(picture_name(captain, 2), _lerp(*ZOOM_CUT2, share), alpha=round(alpha * rise / 255)))
    _tag(front, prologue, captain, _fade(tick, FADE_IN, LENGTH - FADE_OUT, motion))
    _band(band, prologue, captain, tick, motion)
    return Scene(None, (back.done(), front.done(), band.done()))
