"""화면 크기·도트 배율·카메라 계산. Qt를 쓰지 않는다.

게임 화면은 224×126 도트이고 도트 하나를 기기 픽셀 정수배로 키운다. 무대는 화면보다 넓어(320 도트)
화면이 두 사람의 가운데를 따라간다. 대전 좌표는 1/16 도트 정수(SUB)다.
"""
import math

VIEW_W, VIEW_H = 224, 126
GROUND_Y = 104          # 발이 닿는 화면 y(도트)
STAGE_W = 320           # 무대 폭(도트)
SUB = 16                # 도트 하나를 나눈 수(대전 좌표 단위)
ART_PX_PER_DOT = 19     # 선택 화면 일러스트 파일에서 대전 도트 한 칸의 화소 수(배율 6에서도 키우지 않고 줄여 그린다)
GLYPH = 16              # 게임 글꼴(Neo둥근모)의 한 칸: 이 화소의 배수에서만 도트가 또렷하다(엔딩 설계 9절)
LAYOUT_SCALES = (3, 4, 5, 6)   # 판 짜기가 맞추는 배율(100%~200% 화면)


def dot_scale(dpr: float, max_w_px: int, max_h_px: int) -> int:
    """도트 하나의 기기 픽셀 수. 100%에서 3, 화면이 좁으면 들어갈 때까지 줄인다(최소 1)."""
    k = max(1, math.floor(3 * dpr + 0.5))
    while k > 1 and (VIEW_W * k > max_w_px or VIEW_H * k > max_h_px):
        k -= 1
    return k


def glyph_pixels(px: int, k: int) -> int | None:
    """글자 높이 px도트를 배율 k에서 그릴 게임 글꼴 화소: px·k에 가장 가까운 GLYPH 배수(같으면 작은 쪽, 최소 GLYPH).
    GLYPH가 px·k의 1.5배를 넘으면 None(글자가 너무 커지므로 시스템 글꼴로 그린다). 판 짜기가 맞추지 않는 배율(2·7·8 등)
    에서는 판 짜기 어림 glyph_dots(px)·k를 넘지 않는 가장 큰 배수이고, 그것이 GLYPH보다 작으면 None이다(판을 넘지 않게)."""
    size = _nearest_glyph(px, k)
    if size is None or k in LAYOUT_SCALES:
        return size
    cap = math.floor(glyph_dots(px) * k / GLYPH + 1e-9) * GLYPH
    if size <= cap:
        return size
    return cap if cap >= GLYPH else None


def _nearest_glyph(px: int, k: int) -> int | None:
    want = px * k
    if GLYPH > 1.5 * want:
        return None
    lower = want // GLYPH * GLYPH
    size = lower + GLYPH if want - lower > lower + GLYPH - want else lower
    return max(GLYPH, size)


def glyph_dots(px: int) -> float:
    """글자 높이 px의 게임 글꼴이 판에서 차지하는 높이(도트): LAYOUT_SCALES 가운데 가장 큰 값(배율 5에서 5·6은 6.4)."""
    return max((size / k if (size := _nearest_glyph(px, k)) is not None else px) for k in LAYOUT_SCALES)


def text_width(words: str, px: int) -> int:
    """글자 폭 어림(도트): 게임 글꼴(Neo둥근모)에서 한글·전각은 glyph_dots(px), 나머지는 그 절반이다. glyph_dots가 배율
    3~6 가운데 가장 큰 글자라 어느 배율에서도 실제보다 좁지 않다."""
    wide = sum(1 for letter in words if ord(letter) >= 0x1100)
    return math.ceil(round(glyph_dots(px) * (2 * wide + len(words) - wide) / 2, 6))


def camera_x(a_x: int, b_x: int) -> int:
    """두 사람의 x(1/16 도트) → 화면 왼쪽 끝의 무대 x(도트). 무대 밖을 보이지 않는다."""
    middle = (a_x + b_x) // (2 * SUB)
    return max(0, min(middle - VIEW_W // 2, STAGE_W - VIEW_W))
