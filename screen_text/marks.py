"""모델이 놓친 문장 부호와 작은 표시를 되살린다. Qt를 쓰지 않고 numpy만 쓴다.

네 가지다. (1) 모델이 blank로 넘긴 단계에도 문장 부호의 확률이 충분하면 그 부호를 낸다(모델 자신의 판단이다). (2) 큰따옴표로
읽힌 작은 덩어리의 모양이 별표면 '*'로 바꾸고 건너뛴 별표를 넣는다. (3) 숫자로 읽힌 글자를 고리가 둘러싸고 있으면 원문자로
바꾼다. 위치 찾기가 상자를 내지 않은 혼자 놓인 고리(시험지 선지 '①   6')에는 상자를 만들어 읽게 한다(lone_ring_boxes).
(4) 대문자 뒤의 가는 세로획을 'I'로 넣는다. 화면에 있는 모양과 모델의 확률만 읽고 글자를 추정하지 않는다.
계약은 docs/SCREEN_TEXT.md를 따른다.
"""
import math

import numpy as np

from screen_text.corner_brackets import components
from screen_text.leading_symbols import ink_mask

RESCUE_MARKS = "()[],.:·'*%-"   # 모델이 blank에 묻어 버리기 쉬운 부호
RESCUE_MIN = 0.3                # blank 뒤에 이 확률 이상 남아 있어야 낸다
CIRCLED = dict(zip("123456789", "①②③④⑤⑥⑦⑧⑨"))
RING_MIN_HEIGHT = 0.6           # 고리 높이의 하한(줄 글자 높이 대비)
RING_ASPECT = (0.75, 1.35)
RING_MAX_CORE = 0.12            # 고리 덩어리의 가운데는 비어 있다(숫자는 고리와 떨어진 다른 덩어리다)
RING_MIN_INSIDE = 0.12          # 고리 안쪽 칸에 든 글자 픽셀의 하한(가운데 칸 대비). 'G' 옆 '5'처럼 빈 고리를 거른다
RING_MAX_TIPS = 0.5             # 네 꼭짓점 칸이 차 있으면 네모다
TIP_SIZE = 0.1
LONE_RING_HEIGHT = (0.6, 1.6)   # 혼자 놓인 고리의 높이(위치 찾기 상자 높이 중앙값 대비)
LONE_RING_FILL = 0.5            # 고리 덩어리의 채움 상한(획이 가늘다. 색 배지처럼 속이 찬 원은 넘는다)
LONE_RING_COVERED = 0.5         # 있는 상자 하나가 고리 넓이의 이만큼을 덮으면 그 상자가 읽는다
LONE_RING_PAD = 2               # 고리 상자의 둘레 여백(픽셀)
LONE_RING_TILE = 2.0            # 무늬 칸 한 변(고리 높이 상한 대비). 고리 하나가 칸 둘 안에 든다
LONE_RING_TILE_RUNS = 6         # 칸의 상자 밖 글자 토막(행마다 이어진 글자 픽셀)이 칸 한 변의 이 배수를 넘으면 무늬 칸이다(사진·빗금·망점·
                                # 잡음). 고리와 안 숫자는 행마다 토막 넷 이하라 칸 한 변의 두 배를 넘지 않는다
LONE_RING_MAX_RUNS = 40000      # 한 번 덩어리로 묶을 토막 수 상한. 넘으면 그 화면은 고리를 찾지 않는다(판독은 고리 찾기 전과 같다).
                                # 벤치 쪽 최대 36,104(그림 많은 한국사 쪽, 무늬 칸을 빼기 전). 토막 하나 묶는 데 약 2.7µs
LONE_RING_MAX_PAIRS = 1500000   # 한 번 묶을 때 이웃 행 토막끼리 견주는 수(행마다 토막 수 × 윗행 토막 수의 합) 상한. 벤치 최대 1,362,161,
                                # 하나에 약 0.06µs. 4K 3화소 줄무늬는 행마다 1,280×1,280이라 이것 없이 묶으면 몇 분이 걸렸다
LONE_RING_INNER = 0.43          # 고리 안 글자 높이의 하한(고리 높이 대비). 원문자 글리프는 숫자가 고리에 꽉 찬다(벤치 수능 고리 후보 617개
                                # 최소 0.444·중앙 0.724, 그 밖 벤치는 아래 둘을 빼면 0.514 이상, 합성 시험지·문서 0.50~0.57). 화면의 숫자 둘레 원(달력 오늘·
                                # 선택 날짜)은 두 자리 수가 들 만큼 헐렁해 낮다(합성 오늘 날짜 0.42, Fluent·기호 0.417, 프로필 원 0.405,
                                # MDL2 0.400, 달력 0.359). 그 사이(위로 0.014, 아래로 0.01 여유)에 두었다(2026-11-28 후보 분포를 보고 정함).
                                # 벤치 사용자 쪽의 0.412·0.421 후보 둘은 모델이 원문자로 읽지 않아 원래 내지 않던 것이다
LONE_RING_PAINT = 4             # 고리 둘레 사각형 넓이 합이 그림 넓이의 이 배수를 넘으면 합집합을 한 번에 칠한다(_near, 결과는 같다)
LONE_RING_BAND = 256            # 토막 수를 한 번에 잴 행 수(그림 크기의 임시 배열을 만들지 않는다, 결과는 같다)
LONE_RING_CORNER = 0.2          # 모서리 삼각형(모서리에서 가로+세로 거리가 이 비율 × (높이+폭)/2 미만) 셋 이상에 획이 있으면 둥근 네모다
                                # (키보드 키 표시 '[1]', 반지름 4/18은 넷 다 참). 원은 모서리가 빈다(벤치 고리 후보 683개 중 셋 이상 0)
THIN_MIN_ROOM = 0.7             # 대문자와 다음 글자가 줄 글자 높이의 이만큼 떨어져야 그 사이를 본다
THIN_LEFT_ROOM = 0.3            # 왼쪽 대문자 몫
THIN_RIGHT_ROOM = 0.2           # 오른쪽 글자 몫
THIN_MIN_HEIGHT = 0.7           # 세로획 높이의 하한(줄 글자 높이 대비)
THIN_MAX_WIDTH = 0.2            # 세로획 폭의 상한
THIN_MIN_FILL = 0.8
STAR_QUOTES = frozenset('"\'^`´“”‘’')
STAR_MAX_HEIGHT = 0.5           # 별표 높이의 상한(줄 글자 높이 대비)
STAR_MIN_HEIGHT = 0.2
STAR_ASPECT = (0.9, 1.45)
STAR_FILL = (0.4, 0.82)         # 팔이 있어 네모처럼 꽉 차지 않고, 가운데는 찬다
STAR_MIN_CORE = 0.6
STAR_MAX_TOP = 0.4              # 덩어리 위끝이 줄 위에서 이 비율 안에 있어야 위첨자 자리다
STAR_SKIP_GAP = 1.15            # 이웃한 CTC 글자가 줄 글자 높이의 이만큼 떨어져야 건너뛴 자리로 본다
STAR_LEFT_ROOM = 0.45           # 왼쪽 글자 몫(줄 글자 높이 대비)
STAR_RIGHT_ROOM = 0.35          # 오른쪽 글자 몫


def rescue_marks(pieces, probabilities, charset):
    """blank로 넘어간 단계의 문장 부호를 [(글자, 중심 단계)]에 끼워 넣는다. 없으면 받은 목록을 그대로 돌려준다."""
    classes = _rescue_classes(charset)
    if not classes.size or not pieces:  # 아무 글자도 읽지 못한 상자의 부호는 대부분 글자 조각이다('('). 맞은 것 20, 없는 글자 65
        return pieces
    best = probabilities.argmax(axis=1)
    marks = probabilities[:, classes]
    strongest = marks.max(axis=1)
    found = []
    steps = np.flatnonzero((best == 0) & (strongest >= RESCUE_MIN))
    for run in np.split(steps, np.flatnonzero(np.diff(steps) > 1) + 1) if steps.size else ():
        step = int(run[strongest[run].argmax()])
        klass = int(classes[marks[step].argmax()])
        if (step and best[step - 1] == klass) or (step + 1 < best.size and best[step + 1] == klass):
            continue    # 바로 옆 단계에서 모델이 이미 낸 글자다
        found.append((charset[klass - 1], float(step)))
    return sorted(pieces + found, key=lambda piece: piece[1]) if found else pieces


_RESCUE_CACHE = {}


def _rescue_classes(charset):
    key = id(charset)
    if key not in _RESCUE_CACHE:
        lookup = {char: index + 1 for index, char in enumerate(charset)}
        _RESCUE_CACHE[key] = np.array([lookup[char] for char in RESCUE_MARKS if char in lookup], dtype=np.int64)
    return _RESCUE_CACHE[key]


def _line_span(ink):
    rows = np.flatnonzero(ink.any(axis=1))
    return (int(rows[0]), int(rows[-1])) if rows.size else None


def _ring_inside(ink, glyph, top, left, line_height):
    """덩어리가 고리이고 그 안에 다른 글자 픽셀이 있는가."""
    height, width = glyph.shape
    if height < 6 or width < 6 or height < RING_MIN_HEIGHT * line_height or not RING_ASPECT[0] <= width / height <= RING_ASPECT[1]:
        return False
    y0, y1, x0, x1 = int(height * .3), int(height * .7), int(width * .3), int(width * .7)
    if glyph[y0:y1, x0:x1].mean() > RING_MAX_CORE:
        return False
    tip_h, tip_w = max(1, round(height * TIP_SIZE)), max(1, round(width * TIP_SIZE))
    tips = np.mean([glyph[:tip_h, :tip_w].any(), glyph[:tip_h, -tip_w:].any(), glyph[-tip_h:, :tip_w].any(), glyph[-tip_h:, -tip_w:].any()])
    if tips > RING_MAX_TIPS:
        return False
    # 근호와 그 위 가로줄(√)은 숫자를 위·왼쪽에서 두르고 오른쪽과 아래가 함께 트였다('√3'이 '√③'이 됐다, 수능 수학 25곳). 한쪽만
    # 트인 덩어리는 원문자로 둔다: ClearType으로 오른쪽 획이 떨어진 작은 고리(C 꼴, 엣지 화면), 흐린 스캔·JPEG·축소에서 옅은 왼쪽·아래
    # 획이 빠진 고리(⌝ 꼴, cond 3곳), 상자가 고리 위·왼쪽을 자른 crop(수능 9곳). crop 끝에 닿은 쪽은 상자가 잘랐을 수 있어 트였다고 보지 않는다
    right_closed = _closed(glyph, (True, True, True, left + width == ink.shape[1]))
    if not right_closed and not _closed(glyph, (True, top + height == ink.shape[0], True, True)):
        return False
    return ink[top + y0:top + y1, left + x0:left + x1].mean() >= RING_MIN_INSIDE


def _closed(glyph, cut=(False, False, False, False)):
    """가운데 세 열의 위·아래 1/3과 가운데 세 행의 왼쪽·오른쪽 1/3에서 모두 글자 픽셀을 만나는가. cut(위, 아래, 왼쪽, 오른쪽)이 참인 쪽은
    잘려 안 보이므로 보지 않는다. 세 줄을 보는 것은 가는 고리가 한가운데에서 1화소 끊기기 때문이다(PDF 18화소 ③, 맨 위 가운데 한 칸)."""
    height, width = glyph.shape
    columns = glyph[:, max(0, width // 2 - 1):width // 2 + 2]
    rows = glyph[max(0, height // 2 - 1):height // 2 + 2]
    sides = (columns[:height // 3].any(), columns[height - height // 3:].any(), rows[:, :width // 3].any(), rows[:, width - width // 3:].any())
    return all(seen or hidden for seen, hidden in zip(sides, cut))


def lone_ring_boxes(ink, boxes, label, checkpoint=lambda: None):
    """위치 찾기가 상자를 내지 않은 혼자 놓인 원문자의 고리 상자 [(x0, y0, x1, y1)](반열림). 없으면 빈 목록.

    ink는 화면 전체의 글자 픽셀, boxes는 같은 좌표의 글자 상자, label은 마스크의 덩어리를 묶는 함수(engine.label_components)다.
    checkpoint는 묶기 뒤와 후보마다 부른다(엔진은 취소됐으면 RecognitionCancelled를 낸다).
    위치 찾기 모델은 글과 떨어진 원문자 하나(시험지 선지 '①   6', '① 조선 태형령이…'의 ①)에 상자를 내지 않는다(벤치 v2 수능
    87쪽의 ①~⑤ 1,320개 중 580개). 고리이고 안에 다른 글자 픽셀이 든 덩어리 가운데 있는 상자가 덮지 않은 것만 낸다. 글자는 인식
    모델이 읽고(숫자로 읽으면 restore_circled_digits가 원문자로 바꾼다) 원문자로 읽히지 않은 상자는 엔진이 버린다.
    화면 전체를 덩어리로 묶으면 글이 빽빽한 쪽에서 0.5초 넘게 걸려, 상자 밖 글자 픽셀 조각 가운데 고리보다 작은 것의 둘레만
    묶는다(상자 밖 픽셀이 하나도 없는 덩어리는 상자가 읽는다). 둘레는 고리 하나가 통째로 드는 넓이라 화면 전체로 묶은 덩어리와 같다.
    상자 밖에 무늬(사진·빗금·망점·잡음)가 많으면 묶기가 행마다 토막 수의 제곱으로 늘어(4K 줄무늬 수 분) 묶기 전에 numpy로 작업량을
    잰다. 토막이 빽빽한 칸은 빼고, 그래도 상한을 넘으면 그 화면은 고리를 찾지 않는다.
    """
    if not boxes:
        return []
    table = np.asarray(boxes, dtype=np.int64).reshape(-1, 4)
    line_height = float(np.median(table[:, 3] - table[:, 1]))
    low, high = LONE_RING_HEIGHT[0] * line_height, LONE_RING_HEIGHT[1] * line_height
    wide = RING_ASPECT[1] * high
    loose = ink.copy()
    for x0, y0, x1, y1 in table.tolist():
        loose[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = False
    texture = _texture(loose, max(1, math.ceil(LONE_RING_TILE * high)))
    seeds = loose if texture is None else np.greater(loose, texture)   # 무늬 칸을 뺀 상자 밖 픽셀(참 > 거짓, 임시 배열 없이)
    if not seeds.any() or not _workable(seeds):
        return []
    # 고리보다 큰 조각(표 선·그림)은 고리의 일부가 아니다
    spots = [(y0, y1, x0, x1) for x0, y0, x1, y1, _ in label(seeds) if y1 - y0 + 1 <= high and x1 - x0 + 1 <= wide]
    checkpoint()
    near = _near(ink.shape, spots, math.ceil(high) + 1, math.ceil(wide) + 1)
    pieces = ink & near
    if texture is not None:   # 무늬 칸의 글자 픽셀은 묶지 않는다(작업량). 덩어리가 무늬로 이어졌는지는 후보마다 따로 본다(_joined)
        np.greater(pieces, texture, out=pieces)
    if not pieces.any() or not _workable(pieces):
        return []
    found = []
    for x0, y0, x1, y1, runs in label(pieces):
        checkpoint()
        height, width = y1 - y0 + 1, x1 - x0 + 1
        # 높이·폭 비는 _ring_inside도 보지만 높이 하한은 고리 상자 높이 중앙값 대비다. 폭 비는 덩어리를 그리기 전에 싸게 거르려고 먼저 본다
        if not low <= height <= high or not RING_ASPECT[0] <= width / height <= RING_ASPECT[1]:
            continue
        # 둘레 1화소까지 near 안이어야 near 밖으로 이어지지 않은 온전한 덩어리다. 상자 밖 픽셀이 없는 덩어리는 상자가 읽는다
        if not near[max(0, y0 - 1):y1 + 2, max(0, x0 - 1):x1 + 2].all() or not any(loose[y, a:b + 1].any() for y, a, b in runs):
            continue
        overlap = (np.maximum(0, np.minimum(table[:, 2], x1 + 1) - np.maximum(table[:, 0], x0))
                   * np.maximum(0, np.minimum(table[:, 3], y1 + 1) - np.maximum(table[:, 1], y0)))
        if overlap.max() >= LONE_RING_COVERED * height * width:
            continue
        glyph = np.zeros((height, width), dtype=bool)
        for y, start, end in runs:
            glyph[y - y0, start - x0:end - x0 + 1] = True
        if texture is not None and _joined(ink, texture, glyph, y0, x0):
            continue
        if (glyph.mean() > LONE_RING_FILL or not _closed(glyph) or _corners(glyph) >= 3
                or not _ring_inside(ink, glyph, y0, x0, height)):
            continue
        inner = _inner(ink[y0:y1 + 1, x0:x1 + 1], glyph)
        if _inner_height(inner) < LONE_RING_INNER * height or _dotted_i(label(inner)):
            continue
        found.append((max(0, x0 - LONE_RING_PAD), max(0, y0 - LONE_RING_PAD),
                      min(ink.shape[1], x1 + 1 + LONE_RING_PAD), min(ink.shape[0], y1 + 1 + LONE_RING_PAD)))
    return found


def _joined(ink, texture, glyph, top, left):
    """덩어리(glyph, 왼쪽 위 top·left)에 8방향으로 닿은 무늬 칸(texture)의 글자 픽셀(ink)이 있는가. 묶을 때 무늬 칸을 뺐으므로 무늬로
    이어진 덩어리는 잘려 고리처럼 보일 수 있다. 무늬 칸 경계 1화소 옆에 떨어져 놓인 고리는 받는다(전에는 둘레 검사에서 빠졌다)."""
    height, width = glyph.shape
    grown = np.zeros((height + 2, width + 2), dtype=bool)   # 행 top − 1 ~ top + height, 열 left − 1 ~ left + width
    for dy in range(3):
        for dx in range(3):
            grown[dy:dy + height, dx:dx + width] |= glyph
    y0, x0 = max(0, top - 1), max(0, left - 1)
    y1, x1 = min(ink.shape[0], top + height + 1), min(ink.shape[1], left + width + 1)
    return bool((grown[y0 - top + 1:y1 - top + 1, x0 - left + 1:x1 - left + 1] & ink[y0:y1, x0:x1] & texture[y0:y1, x0:x1]).any())


def _near(shape, spots, reach_y, reach_x):
    """조각 상자 spots [(y0, y1, x0, x1)](포함 좌표)를 위아래 reach_y·좌우 reach_x만큼 넓힌 사각형들의 합집합 마스크.

    넓힌 넓이의 합이 그림 넓이의 LONE_RING_PAINT배 이하이면 사각형마다 칠한다. 넘으면 조각 상자만 칠한 뒤 가로·세로로 한 번씩
    넓힌다(결과는 같다). 줄 높이 중앙값이 큰 화면(높이 1,000px 상자)의 성긴 점 1만 개는 사각형마다 칠하면 4K에서 67G화소를 써 3초가 걸렸다.
    """
    height, width = shape
    near = np.zeros(shape, dtype=bool)
    if not spots:
        return near
    table = np.asarray(spots, dtype=np.int64)
    area = int(np.sum((np.minimum(height, table[:, 1] + reach_y + 1) - np.maximum(0, table[:, 0] - reach_y))
                      * (np.minimum(width, table[:, 3] + reach_x + 1) - np.maximum(0, table[:, 2] - reach_x))))
    if area <= LONE_RING_PAINT * near.size:
        for y0, y1, x0, x1 in spots:
            near[max(0, y0 - reach_y):y1 + reach_y + 1, max(0, x0 - reach_x):x1 + reach_x + 1] = True
        return near
    for y0, y1, x0, x1 in spots:
        near[y0:y1 + 1, x0:x1 + 1] = True
    return _spread(_spread(near, reach_x, 1), reach_y, 0)


def _spread(mask, reach, axis):
    """mask의 참 칸을 axis 방향 앞뒤로 reach 칸씩 넓힌 마스크. 넓힐 폭을 두 배씩 늘려 가며 밀어 겹친다(한 방향에 log₂ reach번 남짓)."""
    out = mask.copy()
    length = mask.shape[axis]

    def part(start, stop):
        return (slice(start, stop), slice(None)) if axis == 0 else (slice(None), slice(start, stop))

    def push(step, forward):   # 뒤로 밀면 out[i] |= out[i − step], 앞으로 밀면 out[i] |= out[i + step]
        if 0 < step < length:
            if forward:
                out[part(0, length - step)] |= out[part(step, length)]
            else:
                out[part(step, length)] |= out[part(0, length - step)]
    for forward in (False, True):
        span = 1   # out[i]가 이미 덮은 폭: 뒤로 밀 때 mask[i − span + 1 .. i]
        while span < length and span * 2 <= reach + 1:
            push(span, forward)
            span *= 2
        push(reach + 1 - span, forward)
    return out


def _runs(mask):
    """행마다 토막(이어진 참 칸) 수. 그림 크기의 임시 배열을 만들지 않게 LONE_RING_BAND 행씩 잰다."""
    counts = np.empty(mask.shape[0], dtype=np.int64)
    for top in range(0, mask.shape[0], LONE_RING_BAND):
        band = mask[top:top + LONE_RING_BAND]
        counts[top:top + LONE_RING_BAND] = np.count_nonzero(band[:, 1:] & ~band[:, :-1], axis=1) + band[:, 0]
    return counts


def _workable(mask):
    """engine.label_components로 묶을 작업량(토막 수, 이웃 행 토막끼리 견주는 수)이 상한 안인가."""
    runs = _runs(mask)
    return int(runs.sum()) <= LONE_RING_MAX_RUNS and int(np.dot(runs[1:], runs[:-1])) <= LONE_RING_MAX_PAIRS


def _texture(loose, side):
    """상자 밖 글자 토막이 LONE_RING_TILE_RUNS × side보다 많은 side×side 칸(무늬)을 참으로 한 마스크. 무늬 칸이 없으면 None.
    그림 끝의 덜 찬 칸은 넓이에 비례한 한도로 본다(끝의 두 행짜리 칸이 줄무늬를 남겼다). 칸 한 줄(side 행)씩 재서 그림 크기의 임시
    배열을 만들지 않는다."""
    height, width = loose.shape
    lefts = np.arange(0, width, side)
    widths = np.diff(np.append(lefts, width))
    starts = np.empty(width, dtype=np.int64)
    dense = []
    for top in range(0, height, side):
        band = loose[top:top + side]
        starts[0] = np.count_nonzero(band[:, 0])
        starts[1:] = np.count_nonzero(band[:, 1:] & ~band[:, :-1], axis=0)
        dense.append(np.add.reduceat(starts, lefts) * side > LONE_RING_TILE_RUNS * band.shape[0] * widths)
    dense = np.array(dense)
    if not dense.any():
        return None
    return np.repeat(np.repeat(dense, side, axis=0), side, axis=1)[:height, :width]


def _inner(ink, glyph):
    """고리(glyph) 안쪽(행마다 고리의 왼쪽 끝~오른쪽 끝 사이)에 든 다른 글자 픽셀. ink는 glyph와 같은 자리의 글자 픽셀이다."""
    rows = glyph.any(axis=1)
    columns = np.arange(glyph.shape[1])
    first = glyph.argmax(axis=1)
    last = glyph.shape[1] - 1 - glyph[:, ::-1].argmax(axis=1)
    hull = rows[:, None] & (columns >= first[:, None]) & (columns <= last[:, None])
    return ink & hull & ~glyph


def _inner_height(inner):
    """고리 안쪽 글자 픽셀(_inner)의 높이. 없으면 0."""
    rows = np.flatnonzero(inner.any(axis=1))
    return int(rows[-1] - rows[0] + 1) if rows.size else 0


def _corners(glyph):
    """네 모서리 삼각형(LONE_RING_CORNER) 가운데 획이 든 것의 수. 원은 0, 둥근 네모·네모는 4다."""
    height, width = glyph.shape
    reach = LONE_RING_CORNER * (height + width) / 2
    ys, xs = np.nonzero(glyph)
    return sum(bool(((dy + dx) < reach).any()) for dy, dx in ((ys, xs), (ys, width - 1 - xs), (height - 1 - ys, xs),
                                                               (height - 1 - ys, width - 1 - xs)))


def _dotted_i(parts):
    """고리 안 덩어리(label 결과)가 위의 작은 점과 아래의 세로 획, 곧 정보 아이콘 ⓘ의 i인가. 두 덩어리가 세로로 쌓이고 가로로는
    겹치며 위 것이 작다. 모델이 i를 1로 읽어 ①이 됐다(Segoe UI Symbol 20px). 벤치 원문자 668개 가운데 안이 두 덩어리인 ② 2개는
    작은 조각이 큰 획의 높이 안에 들어 있어 쌓인 꼴이 아니다."""
    if len(parts) != 2:
        return False
    upper, lower = sorted(parts, key=lambda part: part[1])
    pixels = [sum(end - start + 1 for _, start, end in part[4]) for part in (upper, lower)]
    return (upper[3] < lower[1] and upper[0] <= lower[2] and lower[0] <= upper[2] and pixels[0] < pixels[1]
            and lower[3] - lower[1] >= lower[2] - lower[0])


def restore_circled_digits(pieces, crop, steps, width):
    """숫자로 읽힌 글자를 고리가 둘러싸고 있으면 원문자로 바꾼다. 없으면 받은 목록을 그대로 돌려준다."""
    if width <= 0 or not any(char in CIRCLED for char, _ in pieces):
        return pieces
    ink = ink_mask(crop)
    span = _line_span(ink)
    if span is None:
        return pieces
    line_height = span[1] - span[0] + 1
    out = list(pieces)
    per_step = width / steps
    for index, (char, center) in enumerate(pieces):
        if char not in CIRCLED:
            continue
        neighbors = "".join(pieces[k][0] for k in (index - 1, index + 1) if 0 <= k < len(pieces))
        if any(other.isdigit() for other in neighbors):   # 여러 자리 수는 원문자가 아니다
            continue
        x = min(width - 1, max(0, int(center * per_step)))
        for glyph, top, _, left in components(ink, x, max(2, line_height // 2)):
            if left <= x <= left + glyph.shape[1] - 1 and _ring_inside(ink, glyph, top, left, line_height):
                out[index] = (CIRCLED[char], center)
                break
    return out


def _is_star(glyph, top, span):
    """덩어리가 위첨자 자리의 별표 모양인가. 두 개가 붙은 '**'는 폭이 두 배다."""
    line_top, line_bottom = span
    line_height = line_bottom - line_top + 1
    height, width = glyph.shape
    if (top - line_top > STAR_MAX_TOP * line_height or not STAR_MIN_HEIGHT * line_height <= height <= STAR_MAX_HEIGHT * line_height
            or height < 4 or not STAR_FILL[0] <= glyph.mean() <= STAR_FILL[1]):
        return 0
    if STAR_ASPECT[0] <= width / height <= STAR_ASPECT[1]:
        count = 1
    elif 2 * STAR_ASPECT[0] <= width / height <= 2 * STAR_ASPECT[1]:
        count = 2
    else:
        return 0
    one = glyph[:, :width // count]
    y0, x0 = int(height * .3), int(one.shape[1] * .3)
    core = one[y0:max(y0 + 1, int(height * .7)), x0:max(x0 + 1, int(one.shape[1] * .7))]
    return count if core.mean() >= STAR_MIN_CORE else 0


def _star_near(ink, x, span):
    """x 가까이의 덩어리가 별표면 그 개수, 아니면 0."""
    line_height = span[1] - span[0] + 1
    reach = max(2, int(.6 * line_height))
    near = [(abs(left + glyph.shape[1] / 2 - x), glyph, top) for glyph, top, _, left in components(ink, x, reach)
            if glyph.shape[0] <= .7 * line_height and top - span[0] <= STAR_MAX_TOP * line_height and glyph.size >= 9]
    if not near:
        return 0
    near.sort(key=lambda item: item[0])
    _, glyph, top = near[0]
    if len(near) > 1 and abs(near[1][2] - top) <= max(1, .15 * line_height) and abs(near[1][1].shape[0] - glyph.shape[0]) <= max(2, .4 * glyph.shape[0])             and near[1][0] <= 1.5 * line_height * STAR_MAX_HEIGHT:
        return 0    # 나란한 둘째 획: 큰따옴표다
    return _is_star(glyph, top, span)


def _skipped_stars(ink, xs, span):
    """이웃한 CTC 글자가 벌어진 자리에서 모델이 건너뛴 별표의 (개수, 가운데 x) 목록."""
    line_height = span[1] - span[0] + 1
    found = []
    for low, high in zip(xs, xs[1:]):
        if high - low < STAR_SKIP_GAP * line_height:
            continue
        inner_low, inner_high = low + STAR_LEFT_ROOM * line_height, high - STAR_RIGHT_ROOM * line_height
        middle = int((low + high) / 2)
        for glyph, top, _, left in components(ink, middle, int((high - low) / 2)):
            if inner_low <= left and left + glyph.shape[1] - 1 <= inner_high:
                count = _is_star(glyph, top, span)
                if count:
                    found.append((count, left + glyph.shape[1] / 2))
    return found


def restore_stars(pieces, crop, steps, width):
    """따옴표로 읽힌 글자의 화면 모양이 별표면 '*'로 바꾸고, 건너뛴 별표를 끼워 넣는다. 없으면 받은 목록을 그대로 돌려준다."""
    if width <= 0:
        return pieces
    ink = ink_mask(crop)
    span = _line_span(ink)
    if span is None:
        return pieces
    per_step = width / steps
    out, changed = [], False
    for index, (char, center) in enumerate(pieces):
        following = next((other for other, _ in pieces[index + 1:] if other != " "), "")
        is_quote = char in STAR_QUOTES and not (char in "'‘’`´" and following.isdigit())  # '25 의 따옴표
        count = _star_near(ink, min(width - 1, max(0, int(center * per_step))), span) if is_quote else 0
        changed = changed or count > 0
        out.extend([("*", center + k * .01) for k in range(count)] or [(char, center)])
    for count, x in _skipped_stars(ink, [center * per_step for char, center in pieces if char != " "], span):
        out.extend(("*", x / per_step + k * .01) for k in range(count))
        changed = True
    return sorted(out, key=lambda piece: piece[1]) if changed else pieces


def restore_thin_capitals(pieces, crop, steps, width):
    """대문자 뒤에서 모델이 건너뛴 가는 세로획을 'I'로 넣는다('AI'가 'A'로 읽히곤 한다). 없으면 받은 목록을 그대로 돌려준다."""
    if width <= 0 or not any(char.isascii() and char.isupper() for char, _ in pieces):
        return pieces
    ink = ink_mask(crop)
    span = _line_span(ink)
    if span is None:
        return pieces
    line_height = span[1] - span[0] + 1
    per_step = width / steps
    read = [(char, center * per_step, center) for char, center in pieces if char != " "]
    found = []
    for (left_char, left_x, left_step), (_, right_x, right_step) in zip(read, read[1:] + [("", float(width), steps)]):
        if not (left_char.isascii() and left_char.isupper()) or right_x - left_x < THIN_MIN_ROOM * line_height:
            continue
        low, high = left_x + THIN_LEFT_ROOM * line_height, right_x - THIN_RIGHT_ROOM * line_height
        for glyph, top, bottom, column in components(ink, int((left_x + right_x) / 2), int((right_x - left_x) / 2)):
            middle = column + glyph.shape[1] / 2
            if (low <= middle <= high and glyph.shape[0] >= THIN_MIN_HEIGHT * line_height and glyph.shape[1] <= max(2, THIN_MAX_WIDTH * line_height)
                    and glyph.mean() >= THIN_MIN_FILL):
                found.append(("I", middle / per_step))
                break
    return sorted(pieces + found, key=lambda piece: piece[1]) if found else pieces
