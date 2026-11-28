"""화면의 표 선을 찾아 칸 격자를 만든다. Qt를 쓰지 않고 numpy만 쓴다.

글자 상자의 위치만으로는 가운데 정렬 머리글과 왼쪽 정렬 본문이 다른 열로 갈리고, 여러 줄로 감긴 칸과 병합 칸을 알 수
없다. 표 선은 화면에 그대로 있으므로 선을 읽어 행·열과 병합을 정한다. 가늘고 긴 밝기 능선만 선으로 보므로 머리글의
바탕색이나 글자 획은 선이 되지 않는다. 선이 없는 표는 격자를 내지 않고 기존 글자 위치 규칙이 맡는다.
글자는 읽지도 바꾸지도 않는다. 계약은 docs/SCREEN_TEXT.md를 따른다.
"""
from bisect import bisect_left, bisect_right
from dataclasses import replace

import numpy as np

from screen_text.layout import Grid, GridCell
from screen_text.leading_symbols import ink_mask, median, row_medians

RIDGE_REACHES = (2, 4)     # 선 양쪽으로 이만큼 떨어진 픽셀과 견준다. 굵기 2×거리-1 까지의 선이 능선으로 보인다
RIDGE_CONTRAST = 16        # 양쪽 모두와 이만큼(0~255) 달라야 선이다. 엑셀 눈금선(#D4D4D4 안팎)이 잡힐 만큼 낮다
STEP_CONTRAST = 24         # 바탕색 경계로 볼 위아래 밝기 차이
STEP_LENGTH = 48           # 밝기 계단을 선으로 믿는 최소 길이
STEP_FILL = 0.95
RIDGE_FILL = 0.7           # 능선 구간의 이 비율 이상이 칠해져야 선이다(짧은 끊김은 이어 붙였다)
MIN_H_LENGTH = 18          # 가로선의 최소 길이(픽셀)
MIN_V_LENGTH = 12          # 세로선의 최소 길이. 글자 획은 양 끝이 가로선에 닿지 않아 걸러진다
MAX_THICKNESS = 8          # 이보다 두꺼우면 선이 아니라 채운 띠다
SAME_LENGTH = 0.5          # 묶인 평행선에서 긴 선의 이 비율 이상 길어야 표 선의 일부로 친다(이중선)
SAME_LINE = 0.8            # 이웃 행의 구간이 긴 쪽의 이 비율 이상 겹쳐야 같은 선이다
BRIDGE_GAP = 3             # 한 선 안에서 이만큼의 끊김은 잇는다(교차점, 점선)
JOIN_TOLERANCE = 3         # 선끼리 닿았다고 보는 거리
LABEL_WIDTH = 2.5          # 행 번호로 볼 글자의 폭 상한(상자 높이 대비)
MIN_LABELLED = 0.7         # 표 왼쪽 바깥의 글자가 든 행의 하한(행 수 대비)
EDGE_REACH = 32            # 표 왼쪽 끝과 고른 영역 끝의 거리가 이 안이면 첫 열을 영역 끝까지 넓힌다(픽셀)
MIN_CROSSED = 3            # 세로 선분이 이만큼의 가로선을 가로지르면 끝이 떠도 표 선이다
END_TOLERANCE = 3          # 세로선 끝과 가로선의 거리. 교차점 옆은 능선이 끊겨 선이 조금 짧게 잡힌다
CLUSTER_GAP = 7            # 이보다 가까운 평행선은 한 선이다(이중선)
MIN_COVER = 0.6            # 칸 경계의 이 비율 이상을 선이 덮어야 경계가 있다고 본다
OPEN_SHAPE_SHARE = 0.3     # ㄱ자로 열린 칸 묶음에 든 칸의 상한(격자 칸 수 대비). 넘으면 그래프·그림의 선이다(막대 그래프 0.75~0.85)
OPEN_SHAPE_PARTS = 2       # 받는 ㄱ자 묶음의 직사각형 조각 수. 통계표 머리글·계단 꼴(들여쓴 하위 항목)·ㄴ자는 둘이다. 2026-11-26에
                           # 흐린 스캔·엑셀 띠 그림에서 표 모양을 망친 가짜 묶음은 조각이 3~8개였거나(지금도 버린다) 두 조각이라도 머리글
                           # 꼴이 아니었다(그때는 버렸다). 그 두 조각 꼴은 2026-11-27부터 받고, 성기거나(_sparse) 놓친 선 자리가 보이거나
                           # (_lost_line) 안에 다른 격자를 품으면(_holds_grid) 버린다(시안 kg4 벤치 0.830→0.838, 29종 엑셀 머리 띠 6장은 버림)
HEADER_MIN_COLUMNS = 3     # 머리글 꼴(_header_shape)의 제목 칸 폭 하한(열). 실제 통계표 ㄱ자 격자 30개가 모두 3열 이상이다
HEADER_MIN_ROWS = 4        # ㄱ자 칸을 받는 격자의 행 수 하한(머리글 꼴도 그 밖의 두 조각 꼴도). 머리글 두 행 아래 본문이 두 행 이상 있다
SCATTER_PIECES = 3         # 머리글 꼴이 아닌 ㄱ자 묶음이 든 격자에서 한 칸의 한 줄이 이만큼 서로 떨어진 상자 토막이면 성긴 격자라 버린다
                           # (엑셀 열 머리 띠 'A B C D E'가 한 칸이 된 꼴). 떨어졌다 = 틈이 그 줄 상자 높이의 중앙값 이상이다
SCATTER_LINE = 0.5         # 칸 안 상자가 줄 첫 상자의 가운데 높이에서 제 높이의 이 비율 안에 있으면 같은 줄이다
MIN_ROWS, MIN_COLUMNS = 2, 2
MIN_FILLED_CELLS = 0.3     # 글자가 든 칸의 하한(칸 수 대비). 실측 표 0.77 이상, 그래프 틀 0.25 이하
MIN_INKED_CELLS = 0.7      # 상자가 모자랄 때 글자 픽셀이 든 칸의 하한. 표시만 든 표는 칸이 찼고 그래프 틀은 비어 있다
MAX_CELL_SHARE = 0.6       # 한 칸에 몰린 글자 상자의 상한
CROWD_MIN_BOXES = 6        # 상자가 이보다 적으면 몰림을 말할 수 없다
STROKE_EDGE = 0.2          # 글자 상자의 위아래 이 비율 안쪽을 지나는 가로 선분이 글자 획이다
STROKE_LINES = 2.5         # 세로 선분이 글자 상자 높이의 이 배수 이상이면 여러 줄을 가로지르는 표 선이다
STROKE_SHARE = 0.5         # 그 길이가 선분의 이 비율 이상이면
EDGE_STROKE_REACH = 1      # 상자 가장자리에 걸친 세로 선분은 상자 안 다른 글자보다 위아래로 이보다(픽셀) 더 뻗지 않아야 글자 획이다
MIN_PART_HEIGHT = 0.4      # 칸으로 나눈 조각의 높이 하한(상자 높이 대비). 옆 행을 살짝 건드린 자투리는 글자가 아니다
GRID_MIN_LINES = 1.8       # 표 높이는 글자 상자 높이의 이 배수 이상이다(글자 획이 만든 격자를 거른다)
EVEN_SHARE = 0.75          # 진짜 선은 길이의 이 비율 이상이 같은 밝기다. 글자 행은 획과 틈이 번갈아 나온다
EVEN_RANGE = 24            # 같은 밝기로 보는 차이(0~255)
MAX_BREAK = 1              # 글자 상자 안을 지나는 긴 선분이 표 선이려면 이보다 긴(행) 끊김이 없어야 한다
CROSS_SHARE = 0.25         # 표 위 끝 아래로 글자 상자 높이의 이 비율 이상 내려온 상자는 그 끝이 가로지른 것이다(칸 경계 양쪽도 같다, _straddles)
TEXT_SHARE = 0.02          # 밝기 계단 선의 행에 행 밝기와 다른 픽셀이 이 비율 이상이면 글자가 든 행이다
TEXT_RUNS = 3              # 그 픽셀이 이만큼의 토막 이상이어야 글자다(비스듬한 경계는 한 덩어리다)
LINE_CONTRAST = 10         # 행의 다수 밝기가 둘레와 이만큼 달라야 선이다
SPREAD_MIN_COLUMNS = 3     # 이만큼 넓은 병합 칸의 글자가 열마다 하나씩 놓이면 병합이 아니다(두 칸은 낱말 둘과 구별되지 않는다)
RULE_GRID_SHARE = 0.3      # 격자 폭 안(CLUSTER_GAP 여유)의 세로선이 제 길이의 이 비율 넘게 격자 높이와 겹치면 그 격자의 선이다(free_rules)
LINE_ROWS = 256            # 능선·계단·행 구간을 한 번에 재는 줄 수(그림 크기의 임시 배열을 만들지 않는다, 결과는 같다)


def _gray(image):
    return image.astype(np.float32) @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


def _ridges(gray):
    """위아래 양쪽과 같은 방향으로 달라지는 가로 능선 픽셀. 양쪽 차이가 모두 크다 = 작은 쪽이 크다(모두 작다 = 큰 쪽이 작다).

    LINE_ROWS 줄씩 잰다. 행마다 같은 계산이라 결과는 한꺼번에 잴 때와 같고, 4K 화면에서 그림 크기의 실수 임시 배열을 만들지 않는다.
    """
    mask = np.zeros(gray.shape, dtype=bool)
    height = gray.shape[0]
    for reach in RIDGE_REACHES:
        for start in range(reach, height - reach, LINE_ROWS):
            stop = min(start + LINE_ROWS, height - reach)
            up = gray[start:stop] - gray[start - reach:stop - reach]
            down = gray[start:stop] - gray[start + reach:stop + reach]
            hit = np.minimum(up, down) > RIDGE_CONTRAST
            np.maximum(up, down, out=up)
            hit |= up < -RIDGE_CONTRAST
            mask[start:stop] |= hit
    return mask


def _steps(gray):
    """머리글 바탕색의 경계처럼 선 없이 밝기만 바뀌는 곳. 글자 획의 위아래도 여기 걸리므로 길게 이어질 때만 쓴다(LINE_ROWS 줄씩 잰다)."""
    mask = np.zeros(gray.shape, dtype=bool)
    for start in range(1, gray.shape[0] - 1, LINE_ROWS):
        stop = min(start + LINE_ROWS, gray.shape[0] - 1)
        mask[start:stop] = np.abs(gray[start + 1:stop + 1] - gray[start - 1:stop - 1]) > STEP_CONTRAST
    return mask


def _row_spans(mask, rows, length):
    """rows 각 행의 True 구간 중 BRIDGE_GAP 이하의 끊김을 이은 뒤 length 이상인 (시작, 끝) 목록(끝 포함)을 행마다.

    모든 행의 구간을 한꺼번에 찾는다(행마다 numpy를 부르던 것이 4K 화면에서 수천 번이었다). 왼쪽부터 이어 붙이는 규칙은 같다.
    """
    spans = [[] for _ in rows]
    for offset in range(0, len(rows), LINE_ROWS):   # 임시 배열이 그림 크기만큼 커지지 않게 LINE_ROWS 행씩
        part = rows[offset:offset + LINE_ROWS]
        padded = np.zeros((len(part), mask.shape[1] + 2), dtype=np.int8)
        padded[:, 1:-1] = mask[part]
        change = np.diff(padded, axis=1)
        row_of, starts = np.nonzero(change == 1)
        ends = np.nonzero(change == -1)[1] - 1
        opens = np.ones(starts.size, dtype=bool)   # 앞 구간과 이어지지 않는 구간(행의 첫 구간이거나 틈이 넓다)
        opens[1:] = (row_of[1:] != row_of[:-1]) | (starts[1:] - ends[:-1] - 1 > BRIDGE_GAP)
        first = np.flatnonzero(opens)
        last = np.append(first[1:], starts.size) - 1
        for row, start, end in zip(row_of[first].tolist(), starts[first].tolist(), ends[last].tolist()):
            if end - start + 1 >= length:
                spans[offset + row].append((start, end))
    return spans


def _segments(mask, length):
    """가로 선분 [(위, 아래, 왼쪽, 오른쪽)]. 이어진 행의 긴 구간을 한 선분으로 묶는다."""
    finished, active = [], []
    rows = np.flatnonzero(mask.sum(axis=1) >= length)
    for y, spans in zip(rows.tolist(), _row_spans(mask, rows, length)):
        carried = []
        for segment in active:
            if segment[1] < y - 1:
                finished.append(segment)
            else:
                carried.append(segment)
        active = carried
        for x0, x1 in spans:
            for segment in active:
                # 굵은 선의 이웃 행만 잇는다. 길이가 다른 구간까지 이으면 대각선이 표 선을 삼켜 너무 두꺼운 띠가 된다
                if min(segment[3], x1) - max(segment[2], x0) >= SAME_LINE * (max(segment[3] - segment[2], x1 - x0) + 1):
                    segment[1] = y
                    segment[2], segment[3] = min(segment[2], x0), max(segment[3], x1)
                    break
            else:
                active.append([y, y, x0, x1])
    finished.extend(active)
    return [tuple(s) for s in finished if s[1] - s[0] + 1 <= MAX_THICKNESS]


def _filled(mask, segment, fill):
    """선분의 한 행이 길이의 fill 이상 칠해졌는가. 글자 획을 이은 구간은 어느 행도 빈 곳이 많다."""
    top, bottom, left, right = segment
    return mask[top:bottom + 1, left:right + 1].mean(axis=1).max() >= fill


def _lines(gray, length):
    """표 선 후보(위, 아래, 왼쪽, 오른쪽). 능선은 짧아도 믿고, 밝기 계단은 길고 빈틈없을 때만 믿는다."""
    ridges = _ridges(gray)
    found = [s for s in _segments(ridges, length) if _filled(ridges, s, RIDGE_FILL)]
    del ridges   # 그림 크기의 표시 배열을 둘 다 쥐지 않는다
    steps = _steps(gray)
    found += [s for s in _segments(steps, STEP_LENGTH) if _filled(steps, s, STEP_FILL)]
    return [_tight(gray, segment) for segment in found]


def _even(pixels):
    """한 줄의 밝기가 고른가. 표 선은 고르고 글자 바닥이 늘어선 행은 획과 틈이 번갈아 나온다."""
    if pixels.size == 0:
        return False
    return np.count_nonzero(np.abs(pixels - median(pixels)) <= EVEN_RANGE) / pixels.size >= EVEN_SHARE


def _tight(gray, segment):
    """선분의 두께를 실제 밝기로 좁힌다. 능선·계단 표시는 선 옆 한 줄까지 번지는데, 글자가 표 선에 붙은 표에서는 그 한 줄이 글자다."""
    top, bottom, left, right = segment
    first, last = max(0, top - 2), min(gray.shape[0], bottom + 3)
    band = gray[first:last, left:right + 1]
    # 선은 그 행 픽셀 대부분의 밝기를 바꾸고 글자는 바꾸지 못한다. 글자 바닥 행이 눈금선보다 진해도 선은 이쪽이다
    majority = row_medians(band)
    changed = np.flatnonzero(np.abs(majority - median(majority)) >= LINE_CONTRAST)
    # 굵은 글씨 행은 다수가 바뀌어도 고르지 않다(_even을 바뀐 행마다 부른 것과 같다. 행의 중앙값이 곧 majority다)
    near = np.abs(band[changed] - majority[changed, None]) <= EVEN_RANGE
    rows = changed[np.count_nonzero(near, axis=1) / band.shape[1] >= EVEN_SHARE].astype(np.int64)
    if rows.size == 0 or rows.size == band.shape[0]:
        profile = band.mean(axis=1)
        contrast = np.abs(profile - median(profile))
        peak = float(contrast.max())
        if peak <= 0:
            return segment
        rows = np.flatnonzero(contrast >= .5 * peak)
    start, stop = int(rows[0]), int(rows[-1])
    if _is_step(majority):
        # 선 없이 밝기만 바뀌는 경계(진한 머리글 띠의 위 끝)는 두 단을 다 선으로 잡는다. 그중 글자 픽셀이 든 행은 칸 몫이고,
        # 선과 글자 사이에 빈 행 하나를 남긴다. 칸 안쪽이 글자 첫 행부터면 2배 크롭의 안쪽 1px이 흰 글자 윗줄을 잘랐다
        # (엑셀 진한 머리글 '측정소'→'측성소', 'T-N T-P'→'교지 ¶ 교', 2026-11-09). 글자가 닿지 않은 경계는 그대로다
        while stop > start and _has_text(band[stop], majority[stop]):
            stop -= 1
        while start < stop and _has_text(band[start], majority[start]):
            start += 1
        if first + stop > 0 and stop + 1 < band.shape[0] and _has_text(band[stop + 1], majority[stop + 1]):
            start, stop = min(start, stop - 1), stop - 1   # 창 위로 한 행 나갈 수 있다(그림 밖으로는 안 나간다)
        elif start > 0 and first + start + 1 < gray.shape[0] and _has_text(band[start - 1], majority[start - 1]):
            start, stop = start + 1, max(stop, start + 1)
    return first + start, first + stop, left, right


def _is_step(majority):
    """창의 행 밝기가 위 한 단, 아래 다른 한 단으로 고르게 나뉘었는가(밝기 계단). 가운데가 다른 선은 계단이 아니다."""
    low, high = float(majority[:2].mean()), float(majority[-2:].mean())
    if abs(high - low) < STEP_CONTRAST:
        return False
    side = (majority - (low + high) / 2) * np.sign(high - low) > 0
    k = int(np.argmax(side))
    return (k > 0 and not side[:k].any() and bool(side[k:].all())
            and np.abs(majority[:k] - low).max() <= EVEN_RANGE and np.abs(majority[k:] - high).max() <= EVEN_RANGE)


def _has_text(row, level):
    """한 행에 행 밝기와 다른 픽셀(글자)이 TEXT_SHARE 이상, TEXT_RUNS토막 이상 든가.

    기운 표의 비스듬한 경계도 행마다 일부 픽셀을 다른 밝기로 만들지만 한 덩어리로 이어진다. 글자 획은 여러 토막이다.
    """
    off = np.abs(row - level) > EVEN_RANGE
    if np.count_nonzero(off) < TEXT_SHARE * row.size:
        return False
    return int(np.count_nonzero(off[1:] & ~off[:-1])) + int(off[0]) >= TEXT_RUNS


def _without_text_rows(gray, lines):
    """고른 선 옆의 고르지 않은 줄을 뺀다. 눈금선 바로 위에 숫자 바닥이 길게 늘어서면 선으로 보이고, 둘을 한 선으로 묶으면 칸이 글자 안쪽까지 좁아진다."""
    even = [line for line in lines if _even(gray[line[0]:line[1] + 1, line[2]:line[3] + 1].mean(axis=0))]
    kept = set(even)
    top, bottom, left, right = np.asarray(even, dtype=np.float64).reshape(-1, 4).T
    centers = (top + bottom) / 2

    def beside(line):
        center = (line[0] + line[1]) / 2
        return bool(np.any((np.abs(centers - center) <= CLUSTER_GAP)
                           & (np.minimum(right, line[3]) - np.maximum(left, line[2]) >= SAME_LINE * (line[3] - line[2] + 1))))
    return [line for line in lines if line in kept or not beside(line)]


def _touches(line, column):
    """가로 선분 line과 세로 선분 column이 닿는가."""
    top, bottom, left, right = line
    v_left, v_right, v_top, v_bottom = column
    return (left - JOIN_TOLERANCE <= v_right and v_left <= right + JOIN_TOLERANCE
            and v_top - JOIN_TOLERANCE <= bottom and top <= v_bottom + JOIN_TOLERANCE)


def _spans_between(column, lines, area, solid=()):
    """세로 선분의 위아래 끝이 모두 가로선이나 고른 영역의 끝에 닿는가. 글자 획은 한쪽 끝이 닿아도 다른 쪽이 비어 있다.

    고른 세로선이 고른 가로선을 여럿 곧게 가로지르면 끝이 뜨더라도 표 선이다. 엑셀 열 머리글 띠는 위에 가로선이 없다.
    글꼴이 굵고 줄 사이가 좁은 글자는 획끼리 이어져 선처럼 보이므로 고른 선만 센다.
    """
    v_left, v_right, v_top, v_bottom = column
    across = [line for line in lines if line[2] - JOIN_TOLERANCE <= v_right and v_left <= line[3] + JOIN_TOLERANCE]

    def reaches(y):
        return (y <= area[0] + JOIN_TOLERANCE or y >= area[1] - JOIN_TOLERANCE
                or any(top - END_TOLERANCE <= y <= bottom + END_TOLERANCE for top, bottom, _, _ in across))
    if reaches(v_top) and reaches(v_bottom):
        return True
    return column in solid and len({line[0] for line in across if line in solid and v_top + END_TOLERANCE < line[0] and line[1] < v_bottom - END_TOLERANCE}) >= MIN_CROSSED


def _groups(horizontal, vertical, area, solid=()):
    """서로 닿은 가로·세로 선분 묶음 [(가로 선분들, 세로 선분들)]. 양 끝이 가로선에 닿는 세로선과 그런 세로선을 둘 이상 만나는 가로선만 남긴다."""
    lines, columns = list(horizontal), list(vertical)
    while True:
        kept_columns = [column for column in columns if _spans_between(column, lines, area, solid)]
        kept_lines = [line for line in lines if sum(_touches(line, column) for column in kept_columns) >= 2]
        if len(kept_columns) == len(columns) and len(kept_lines) == len(lines):
            break
        lines, columns = kept_lines, kept_columns
    parent = list(range(len(lines) + len(columns)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i, line in enumerate(lines):
        for j, column in enumerate(columns):
            if _touches(line, column):
                parent[find(i)] = find(len(lines) + j)
    groups = {}
    for i in range(len(parent)):
        group = groups.setdefault(find(i), ([], []))
        if i < len(lines):
            group[0].append(lines[i])
        else:
            group[1].append(columns[i - len(lines)])
    return [group for group in groups.values() if group[0] and group[1]]


def _cluster(lines):
    """평행선을 긴 선부터 묶은 (가운데, 낮은 끝, 높은 끝) 목록. lines는 (낮은 끝, 높은 끝, 길이).

    짧은 조각은 가까운 긴 선에 흡수만 되고 끝을 넓히지 않는다. 표 선 옆 글자 획이 칸을 좁히지 않게 하려는 것이다.
    """
    groups = []
    for low, high, length in sorted(lines, key=lambda line: -line[2]):
        center = (low + high) / 2
        group = next((g for g in groups if abs(g[0] - center) <= CLUSTER_GAP), None)
        if group is None:
            groups.append([center, low, high, length])
        elif length >= SAME_LENGTH * group[3]:
            group[1], group[2] = min(group[1], low), max(group[2], high)
            group[0] = (group[1] + group[2]) / 2
    return sorted((center, low, high) for center, low, high, _ in groups)


def _covered(segments, start, end):
    """[start, end] 구간을 선분들이 덮는 비율. segments는 (시작, 끝)."""
    length = max(1.0, end - start)
    total, reach = 0.0, start
    for a, b in sorted(segments):
        a, b = max(a, reach), min(b, end)
        if b > a:
            total += b - a
            reach = b
    return total / length


def _edges(positions, lines, cross):
    """positions[k]의 경계가 교차 구간 cross[c]~cross[c+1]을 덮는가. lines는 (가운데, 시작, 끝)."""
    table = []
    for position in positions:
        near = [(a, b) for center, a, b in lines if abs(center - position) <= CLUSTER_GAP]
        table.append([_covered(near, cross[c], cross[c + 1]) >= MIN_COVER for c in range(len(cross) - 1)])
    return table


def _merged_cells(rows, columns, right_open, down_open, straddled=None):
    """경계가 없는 이웃 칸을 묶어 직사각형 칸 (위, 왼쪽, 행 수, 열 수, 묶음)으로. right_open[r][c]: (r,c)와 (r,c+1) 사이가 열려 있다.

    직사각형이 아닌(ㄱ자로 열린) 칸 묶음은 직사각형 조각(_rectangles)이 OPEN_SHAPE_PARTS(둘)일 때만 받는다. 받은 묶음은 그 조각들로
    나누고 조각마다 묶음 번호(0부터, 묶음마다 하나)를 붙인다. 직사각형 칸의 묶음은 -1이다. 조각이 셋 이상이면 대개 그래프·그림의
    선이나 흐린 스캔에서 글자 획이 만든 가짜 경계라 None이다(격자를 버린다). ㄱ자 칸에 든 칸이 격자의 OPEN_SHAPE_SHARE를 넘거나
    격자가 HEADER_MIN_ROWS행보다 적어도 None이다.

    두 조각 묶음은 통계표 머리글('2023년' 아래 가로선을 '남 여 성비' 위에만 긋고 '계'를 터 놓은 꼴, _header_shape), 계단 꼴(위 항목
    칸 아래로 왼쪽 열이 비고 하위 항목만 들여 쓴 꼴), ㄴ자(두 행 병합 칸 옆 한 행이 터진 꼴)다. 이 칸 하나 때문에 격자를 버리면 글자
    위치 규칙이 표를 여럿으로 쪼갰다. 처음(2026-11-26)에는 머리글 꼴만 받았고(실제 Edge·한글 통계표 TEDS 0.666→0.721), 모든 ㄱ자
    묶음을 받은 시안은 흐린 스캔 공문서·엑셀 띠 그림에서 표 중간의 가짜 묶음까지 받아 표 모양이 틀렸다(25종 53장 중 나빠짐 34).
    2026-11-27부터 두 조각 묶음을 모두 받고, 머리글 꼴이 아닌 묶음이 든 격자는 find_grids가 상자로 다시 봐 성기거나(_sparse) 놓친
    선 자리가 보이거나(_lost_line) 안에 다른 격자를 품으면(_holds_grid) 버린다. 벤치 v2 0.830→0.838(나빠짐 통계표 1쪽 −0.009), 29종에서
    글자 상자 다름 0·주머니 ±0, HTML이 바뀐 19장 중 나아짐 17(시안 kg4). 머리글 꼴이 아닌 묶음은 자를 자리를 글자 상자로 고른다
    (_cut_along_text, straddled는 _straddles가 만든 함수, 없으면 행부터 묶은 그대로). 받은 묶음이 든 격자는 engine._reading_grids가
    글자 읽기에서 빼고 표 모양(행·열·병합)에만 쓴다.
    """
    label = [[r * columns + c for c in range(columns)] for r in range(rows)]
    parent = list(range(rows * columns))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for r in range(rows):
        for c in range(columns):
            if c + 1 < columns and right_open[r][c]:
                parent[find(label[r][c])] = find(label[r][c + 1])
            if r + 1 < rows and down_open[r][c]:
                parent[find(label[r][c])] = find(label[r + 1][c])
    areas = {}
    for r in range(rows):
        for c in range(columns):
            areas.setdefault(find(label[r][c]), []).append((r, c))
    cells = []
    opened = pieces = 0
    for members in areas.values():
        top, left = min(r for r, _ in members), min(c for _, c in members)
        bottom, right = max(r for r, _ in members), max(c for _, c in members)
        if len(members) != (bottom - top + 1) * (right - left + 1):  # ㄱ자로 열린 칸
            parts = _rectangles(members, right_open, down_open)
            opened += len(members)
            if opened > OPEN_SHAPE_SHARE * rows * columns or rows < HEADER_MIN_ROWS or len(parts) != OPEN_SHAPE_PARTS:
                return None
            if straddled is not None and not _header_shape(parts):
                parts = _cut_along_text(parts, members, right_open, down_open, straddled)
            cells.extend(part + (pieces,) for part in parts)
            pieces += 1
            continue
        cells.append((top, left, bottom - top + 1, right - left + 1, -1))
    return cells


def _cut_along_text(parts, members, right_open, down_open, straddled):
    """두 조각 묶음(머리글 꼴 아님)을 어디서 자를지 고른다. 행부터 묶은 조각(_rectangles)과 열부터 묶은 조각이 다르면, 글자 상자가
    행부터 자른 자리를 가로지르고 열부터 자른 자리는 가로지르지 않을 때만 열부터 묶은 조각을 쓴다. 아니면 행부터 그대로다.

    두 행 병합 칸('인건비') 옆 세로선이 한 행에서만 끊기면 묶음은 ㄴ자다. 행부터 묶으면 '인건비'를 윗행 한 칸으로 자르고 끊긴 행의
    두 칸을 한 칸으로 묶어 '수당'이 '인건비' 열로 갔다(필드 섞임, Claude 검토 2026-11-28). 두 행 병합 칸의 글자는 두 행 가운데에
    놓여 그 자른 자리에 걸친다. 계단 꼴은 위 항목이 두 열에 걸친 행이라 열부터 자르면 그 글자를 가로지르거나, 짧으면 어느 쪽도
    가로지르지 않는다. 자른 자리 양쪽에 선이 이어지는가로 고른 첫 판은 계단 꼴의 위 항목 행(그 위아래로 세로선이 이어진다)을 끊긴
    선으로 잘못 보아 벤치 표·통계표 4쪽이 조금 나빠졌고(나아짐 1), 이 판은 나아짐 2·나빠짐 0이다(2026-11-28). 열부터 고를 자리에서
    격자를 버리는 안은 그 2쪽의 이득을 잃었다. 머리글 꼴(_header_shape)은 2026-11-26 계약대로 행부터다.
    열부터 묶을 때는 묶음을 둘러싼 직사각형만 행·열을 바꿔 _rectangles에 넣는다(작은 묶음이 많은 큰 격자에서도 묶음 크기만큼).
    """
    top, left = min(r for r, _ in members), min(c for _, c in members)
    bottom, right = max(r for r, _ in members), max(c for _, c in members)
    across = [[down_open[r][c] for r in range(top, bottom)] for c in range(left, right + 1)]    # 바꾼 판의 right_open
    down = [[right_open[r][c] for r in range(top, bottom + 1)] for c in range(left, right)]     # 바꾼 판의 down_open
    flipped = _rectangles({(c - left, r - top) for r, c in members}, across, down)
    other = sorted((top + row, left + column, height, width) for column, row, width, height in flipped)
    if len(other) != OPEN_SHAPE_PARTS or other == sorted(parts):
        return parts
    if straddled(_shared_edge(parts)) and not straddled(_shared_edge(other)):
        return other
    return parts


def _shared_edge(parts):
    """맞닿은 두 조각 사이 경계 (가로인가, k, 처음, 끝). 가로면 행 k와 k+1 사이의 열 처음~끝, 세로면 열 k와 k+1 사이의 행 처음~끝."""
    (top, left, height, width), (top2, left2, height2, width2) = sorted(parts)
    if top + height == top2:
        return True, top2 - 1, max(left, left2), min(left + width, left2 + width2) - 1
    return False, min(left + width, left2 + width2) - 1, max(top, top2), min(top + height, top2 + height2) - 1


def _straddles(boxes, xs, ys):
    """칸 경계 edge(_shared_edge)를 글자 상자가 가로지르는가를 돌려주는 함수. xs·ys는 _grid의 경계 위치 (가운데, 낮은 끝, 높은 끝)다.
    상자가 경계 양쪽으로 제 높이(세로 경계면 폭)의 CROSS_SHARE 이상씩 걸치고, 가운데가 그 경계 토막의 범위 안에 있어야 한다.
    가운데 색인(_middle_index)은 처음 부를 때 한 번 만든다. 경계를 가로지른 상자의 가운데는 경계에서 가장 큰 상자 높이(폭)의 절반 안이다."""
    index = []

    def straddled(edge):
        if not index:
            index.extend((_middle_index(boxes), max((y1 - y0 for _, y0, _, y1 in boxes), default=0), max((x1 - x0 for x0, _, x1, _ in boxes), default=0)))
        within, tallest, widest = index
        across, k, first, last = edge
        if across:
            y, low, high = ys[k + 1][0], xs[first][0], xs[last + 1][0]
            near = (boxes[i] for i in within(low, y - tallest / 2, high, y + tallest / 2))
            return any(min(y - y0, y1 - y) >= CROSS_SHARE * (y1 - y0) and low < (x0 + x1) / 2 < high for x0, y0, x1, y1 in near)
        x, low, high = xs[k + 1][0], ys[first][0], ys[last + 1][0]
        near = (boxes[i] for i in within(x - widest / 2, low, x + widest / 2, high))
        return any(min(x - x0, x1 - x) >= CROSS_SHARE * (x1 - x0) and low < (y0 + y1) / 2 < high for x0, y0, x1, y1 in near)
    return straddled


def _rectangles(members, right_open, down_open):
    """직사각형이 아닌 열린 칸 묶음을 겹치지 않는 직사각형 조각 (위, 왼쪽, 행 수, 열 수)로 나눈다.

    행마다 옆으로 열린 토막을 만들고, 바로 위 행에서 끝난 같은 폭의 조각과 그 사이가 모두 열려 있으면 그 조각을 늘인다.
    조각 안의 경계는 모두 열려 있고, 묶음의 칸은 정확히 한 조각에 든다.
    """
    runs = []
    for r in sorted({r for r, _ in members}):
        columns = sorted(c for row, c in members if row == r)
        start = previous = columns[0]
        for c in columns[1:]:
            if c != previous + 1 or not right_open[r][previous]:
                runs.append((r, start, previous))
                start = c
            previous = c
        runs.append((r, start, previous))
    pieces = []
    for r, first, last in runs:
        above = next((p for p in pieces if p[2] == r - 1 and p[1] == first and p[3] == last
                      and all(down_open[r - 1][c] for c in range(first, last + 1))), None)
        if above is not None:
            above[2] = r
        else:
            pieces.append([r, first, r, last])
    return [(top, left, bottom - top + 1, right - left + 1) for top, left, bottom, right in pieces]


def _header_shape(parts):
    """ㄱ자 묶음의 조각(_rectangles)이 통계표 머리글 꼴인가. 맨 윗행 한 행 높이에 HEADER_MIN_COLUMNS열 이상 걸친 제목과,
    둘째 행에서 제목 열 범위의 왼쪽 끝이나 오른쪽 끝에 놓인 한 칸('계'), 이렇게 두 조각뿐이어야 한다.

    이 꼴만 든 격자에는 새 꼴 판정(_sparse·_lost_line·_holds_grid)을 걸지 않고 조각도 행부터 묶은 그대로다. 2026-11-26부터 받아 온
    꼴이고(실제 통계표 자료의 ㄱ자 격자 30개가 모두 이 꼴이었다), 그 결과는 통계표 자료(stat)로 이미 쟀다. 그 밖의 두 조각 묶음은
    2026-11-27부터 받되 그 판정에 걸리면 버린다.
    """
    if len(parts) != 2:
        return False
    (top, left, height, width), corner = sorted(parts)
    return (top == 0 and height == 1 and width >= HEADER_MIN_COLUMNS
            and corner[0] == 1 and corner[2:] == (1, 1) and corner[1] in (left, left + width - 1))


def _open_groups(grid):
    """격자의 ㄱ자 묶음별 조각 {묶음 번호: [(행, 열, 행 수, 열 수)]}. _grid가 만든 그대로의 격자면 _merged_cells의 조각과 같다."""
    groups = {}
    for cell in grid.cells:
        if cell.piece >= 0:
            groups.setdefault(cell.piece, []).append((cell.row, cell.column, cell.row_span, cell.column_span))
    return groups


def _new_open_shape(grid):
    """머리글 꼴(_header_shape)이 아닌 ㄱ자 묶음이 든 격자인가(2026-11-27부터 받는 꼴). _grid가 만든 칸 그대로 보아야 한다."""
    return not all(_header_shape(parts) for parts in _open_groups(grid).values())


def _sparse(grid, boxes):
    """머리글 꼴(_header_shape)이 아닌 ㄱ자 묶음이 든 격자가 성긴가(_scattered). 그런 격자는 진짜 표가 아니라 버린다.

    엑셀 화면은 행·열 머리 띠의 구분선이 옅어 잡히지 않으므로, 맨 윗행 'A B C D E'와 맨 왼쪽 열 '1 2 …'가 큰 ㄱ자 묶음 하나가
    된다. 두 조각이라 _merged_cells는 받지만 그 격자로 조립하면 표 모양과 순서가 틀렸다. 이 판정 없이 두 조각 묶음을 모두 받은
    시안은 29종의 엑셀 행·열 머리 띠 그림 6장과 벤치 통계표 3쪽(2026-11-26에 나빠졌던 4쪽 중)을 크게 나쁘게 했다. 열 머리 글자처럼
    한 칸의 한 줄에 상자가 띄엄띄엄 놓인 것이 표지이고, 29종에서는 이 판정으로 7장의 격자를 버린다(2026-11-27 시안 kg4).
    열이 좁아 글자 틈이 상자 높이보다 작은 머리 띠는 이 판정을 빠져나가고 _lost_line이 잡는다.
    격자의 칸은 _grid가 만든 그대로여야 한다(_open_spread_cells가 칸을 나누면 묶음의 조각이 달라진다). 위 끝만 _clear_top으로 올린
    격자를 본다. 엑셀 열 머리 띠는 위 끝 선이 잡히지 않아 세로선 끝이 머리 글자 아래에서 시작하기도 하고, 그 글자는 올린 뒤에야
    칸에 든다(Claude 검토, 2026-11-28). find_grids는 _clear_top 뒤, _open_spread_cells 전에 부른다.
    """
    return _new_open_shape(grid) and _scattered(grid, boxes)


def _middle_index(boxes):
    """상자 가운데의 색인. 돌려준 함수 (왼, 위, 오른, 아래, at_least)는 가운데가 그 안(경계 포함)에 든 상자의 번호를 원래 순서로 낸다.
    x 범위나 y 범위에 든 상자가 at_least보다 적으면 빈 목록이다(그 범위에 그만한 상자가 없다).

    칸마다 모든 상자를 훑으면 칸 수 × 상자 수다. 상자 가운데를 x 순·y 순으로 한 번씩 정렬해 두고, 이분 탐색으로 x 범위와 y 범위의
    상자 수를 센 뒤 적은 쪽 범위의 상자만 다른 축으로 견준다.
    """
    middles = [((box[0] + box[2]) / 2, (box[1] + box[3]) / 2) for box in boxes]
    by_x = sorted(range(len(boxes)), key=lambda index: middles[index][0])
    by_y = sorted(range(len(boxes)), key=lambda index: middles[index][1])
    xs, ys = [middles[index][0] for index in by_x], [middles[index][1] for index in by_y]

    def within(left, top, right, bottom, at_least=0):
        x_start, x_stop = bisect_left(xs, left), bisect_right(xs, right)
        y_start, y_stop = bisect_left(ys, top), bisect_right(ys, bottom)
        if min(x_stop - x_start, y_stop - y_start) < at_least:
            return []
        if x_stop - x_start <= y_stop - y_start:
            return sorted(index for index in by_x[x_start:x_stop] if top <= middles[index][1] <= bottom)
        return sorted(index for index in by_y[y_start:y_stop] if left <= middles[index][0] <= right)
    return within


def _scattered(grid, boxes):
    """어느 칸의 한 줄에 서로 떨어진 상자 토막이 SCATTER_PIECES 이상인가. 상자는 가운데가 든 칸(경계 포함)의 것이다.

    칸마다 모든 상자를 훑으면 칸 수 × 상자 수다(상자 약 1,000개에 칸 1,000개면 0.08~0.11초, 5,000칸이면 0.37초. 색인 판
    _middle_index는 1~8ms, 2026-11-27 합성 최악 꼴. 칸마다 상자 하나인 5,000칸 × 1,024개는 약 11ms, 2026-11-28). x 범위나 y 범위의
    상자가 SCATTER_PIECES보다 적은 칸에는 그만한 줄이 없어 건너뛴다. 칸에 든 상자는 원래 순서대로 (가운데 높이, 왼쪽)으로 안정
    정렬하므로 줄 묶기가 칸마다 다 훑을 때와 같다.
    """
    within = _middle_index(boxes)
    for cell in grid.cells:
        hit = within(cell.left, cell.top, cell.right, cell.bottom, SCATTER_PIECES)
        inside = sorted((boxes[index] for index in hit), key=lambda box: ((box[1] + box[3]) / 2, box[0]))
        if any(_line_pieces(line) >= SCATTER_PIECES for line in _cell_lines(inside)):
            return True
    return False


def _lost_line(grid, boxes):
    """머리글 꼴이 아닌 ㄱ자 묶음의 조각 안에 표 선이 있어야 할 자리가 보이는가. 그런 격자는 받지 않는다(2026-11-26까지처럼 버린다).

    흐린 선 하나를 놓치면 서로 다른 칸이 두 조각 묶음이 되어 한 칸으로 합쳐졌다(일정표 '오전'·'교육'이 colspan=2 한 칸, Codex 검토
    2026-11-28). 열 폭이 30px 안팎으로 좁은 엑셀 머리 띠는 열 머리 글자의 틈이 상자 높이보다 작아 _sparse를 빠져나갔다(Claude 검토).
    표지는 둘이다. 조각의 한 행 토막이 두 열 이상이고 글자 상자가 밑 열마다 하나씩 놓였다(_one_each). 조각의 한 열 토막이 두 행
    이상이고 글줄이 밑 행마다 하나씩 놓였다. 다른 조각과 맞닿은 모서리 칸 하나는 비어도 된다(엑셀 왼쪽 위 빈 칸). 모서리를 빼면
    하나만 남는 두 칸 토막('합계' 한 상자)은 표지가 아니다.
    넓은 병합 칸 나누기(_open_spread_cells)와 같은 표지지만 거기는 SPREAD_MIN_COLUMNS(3열)부터다. 거기서는 진짜 두 칸 병합에 든
    낱말 둘을 갈라 맞는 표를 틀리게 만들고, 여기서는 새로 받던 격자를 예전처럼 버릴 뿐이라 두 칸부터 본다.
    """
    groups = [parts for parts in _open_groups(grid).values() if not _header_shape(parts)]
    if not groups:
        return False
    xs, ys = {}, {}   # 열·행마다 (왼, 오)·(위, 아래). _grid의 칸은 같은 열에서 시작하는 칸의 왼쪽 끝이 같다
    for cell in grid.cells:
        xs.setdefault(cell.column, [None, None])[0] = cell.left
        xs.setdefault(cell.column + cell.column_span - 1, [None, None])[1] = cell.right
        ys.setdefault(cell.row, [None, None])[0] = cell.top
        ys.setdefault(cell.row + cell.row_span - 1, [None, None])[1] = cell.bottom
    within = _middle_index(boxes)
    for parts in groups:
        for part in parts:
            row, column, height, width = part
            other = {(r, c) for piece in parts if piece != part
                     for r in range(piece[0], piece[0] + piece[2]) for c in range(piece[1], piece[1] + piece[3])}
            columns = [tuple(xs.get(c, (None, None))) for c in range(column, column + width)]
            rows = [tuple(ys.get(r, (None, None))) for r in range(row, row + height)]
            if None in (value for band in columns + rows for value in band):
                continue   # 칸 끝이 없는 열·행(병합 칸 속에서만 닫힌 경계)은 볼 수 없다
            if width >= 2:   # 행 토막마다: 글자 상자가 밑 열마다 하나씩
                for r, (y0, y1) in enumerate(rows, row):
                    found = [boxes[index] for index in within(columns[0][0], y0, columns[-1][1], y1)]
                    corners = {k for k, c in ((0, column), (width - 1, column + width - 1)) if (r - 1, c) in other or (r + 1, c) in other}
                    if all(y0 <= box[1] and box[3] <= y1 for box in found) and _one_each([(box[0], box[2]) for box in found], columns, corners):
                        return True
            if height >= 2:  # 열 토막마다: 글줄이 밑 행마다 하나씩
                for c, (x0, x1) in enumerate(columns, column):
                    found = sorted((boxes[index] for index in within(x0, rows[0][0], x1, rows[-1][1])), key=lambda box: ((box[1] + box[3]) / 2, box[0]))
                    corners = {k for k, r in ((0, row), (height - 1, row + height - 1)) if (r, c - 1) in other or (r, c + 1) in other}
                    lines = [(min(box[1] for box in line), max(box[3] for box in line)) for line in _cell_lines(found)]
                    if all(x0 <= box[0] and box[2] <= x1 for box in found) and _one_each(lines, rows, corners):
                        return True
    return False


def _one_each(spans, bands, corners=()):
    """구간 spans(낮은 끝, 높은 끝)가 띠 bands마다 하나씩 놓였는가. 구간마다 한 띠 안에 들어야 하고, corners의 띠(번호)는 비어도
    되며, 구간이 둘 이상이어야 한다. 넓은 병합 칸 나누기(_spread_over_columns)와 표 선을 놓친 자리 찾기(_lost_line)가 같이 쓴다."""
    counts = [0] * len(bands)
    for low, high in spans:
        band = next((k for k, (start, stop) in enumerate(bands) if start <= low and high <= stop), None)
        if band is None:
            return False
        counts[band] += 1
    return len(spans) >= 2 and all(count == 1 or count == 0 and k in corners for k, count in enumerate(counts))


def _cell_lines(inside):
    """(가운데 높이, 왼쪽) 순으로 놓인 칸 안 상자를 줄로 묶는다. 줄 첫 상자의 가운데에서 제 높이의 SCATTER_LINE 안이면 같은 줄이다."""
    lines = []
    for box in inside:
        middle, height = (box[1] + box[3]) / 2, box[3] - box[1]
        if lines and abs(middle - lines[-1][0]) <= SCATTER_LINE * height:
            lines[-1][1].append(box)
        else:
            lines.append((middle, [box]))
    return [line for _, line in lines]


def _line_pieces(line):
    """한 줄의 상자를 왼쪽부터 놓고, 틈이 그 줄 상자 높이의 중앙값(짝수 개면 위쪽) 이상인 곳에서 가른 토막 수.

    틈은 다음 상자의 왼쪽 끝과 지금까지 놓인 상자들의 오른쪽 끝 최댓값 사이다. 바로 앞 상자의 오른쪽 끝만 보면 긴 상자 안에
    겹쳐 든 작은 상자 사이를 틈으로 세어, 이어진 토막 하나를 셋으로 보고 진짜 표를 버렸다(Codex 검토, 2026-11-28).
    """
    line = sorted(line)
    height = sorted(box[3] - box[1] for box in line)[len(line) // 2]
    pieces, reach = 1, line[0][2]
    for box in line[1:]:
        pieces += box[0] - reach >= height
        reach = max(reach, box[2])
    return pieces


def _grid(horizontal, vertical, boxes=()):
    h_lines = [((top + bottom) / 2, left, right) for top, bottom, left, right in horizontal]
    v_lines = [((left + right) / 2, top, bottom) for left, right, top, bottom in vertical]
    left, right = min(line[1] for line in h_lines), max(line[2] for line in h_lines)
    top, bottom = min(line[1] for line in v_lines), max(line[2] for line in v_lines)
    xs = _cluster([(a, b, y1 - y0) for a, b, y0, y1 in vertical if left - CLUSTER_GAP <= (a + b) / 2 <= right + CLUSTER_GAP])
    ys = _cluster([(a, b, x1 - x0) for a, b, x0, x1 in horizontal if top - CLUSTER_GAP <= (a + b) / 2 <= bottom + CLUSTER_GAP])
    # 바깥 세로선(또는 가로선)이 없는 표는 맞닿은 선의 끝을 경계로 쓴다
    if xs[0][0] - left > CLUSTER_GAP:
        xs.insert(0, (float(left), left, left))
    if right - xs[-1][0] > CLUSTER_GAP:
        xs.append((float(right), right, right))
    if ys[0][0] - top > CLUSTER_GAP:
        ys.insert(0, (float(top), top, top))
    if bottom - ys[-1][0] > CLUSTER_GAP:
        ys.append((float(bottom), bottom, bottom))
    # 어느 칸의 변도 되지 못한 위치는 글자 획이나 작은 조각이다
    for _ in range(4):
        x_centers, y_centers = [x[0] for x in xs], [y[0] for y in ys]
        across = _edges(x_centers[1:-1], v_lines, y_centers)   # across[k][r]: k+1번 세로 경계가 r행을 덮는다
        down = _edges(y_centers[1:-1], h_lines, x_centers)     # down[k][c]: k+1번 가로 경계가 c열을 덮는다
        keep_x = [0] + [k + 1 for k, column in enumerate(across) if any(column)] + [len(xs) - 1]
        keep_y = [0] + [k + 1 for k, row in enumerate(down) if any(row)] + [len(ys) - 1]
        if len(keep_x) == len(xs) and len(keep_y) == len(ys):
            break
        xs, ys = [xs[k] for k in keep_x], [ys[k] for k in keep_y]
    rows, columns = len(ys) - 1, len(xs) - 1
    if rows < MIN_ROWS or columns < MIN_COLUMNS:
        return None
    right_open = [[not across[c][r] for c in range(columns - 1)] for r in range(rows)]
    down_open = [[not down[r][c] for c in range(columns)] for r in range(rows - 1)]
    merged = _merged_cells(rows, columns, right_open, down_open, _straddles(boxes, xs, ys))
    if merged is None or len(merged) < 2:
        return None
    # 칸의 네 변은 표 선 바로 안쪽이다. 글자가 표 선에 붙은 표가 있어 한 픽셀도 더 먹어 들어가지 않는다
    cells = [GridCell(r, c, rs, cs, xs[c][2] + 1, ys[r][2] + 1, xs[c + cs][1], ys[r + rs][1], piece) for r, c, rs, cs, piece in merged]
    return Grid(rows, columns, tuple(sorted(cells, key=lambda cell: (cell.row, cell.column))), xs[0][1], ys[0][1], xs[-1][2], ys[-1][2])


def _keep_real(grids, boxes, image):
    """글자 획이 격자처럼 보인 것을 버린다. 진짜 표는 글자 줄 두 줄 이상의 높이이고 글자 상자가 표를 덮지 않는다."""
    if not boxes:
        return []
    heights = sorted(y1 - y0 for _, y0, _, y1 in boxes)
    line = heights[len(heights) // 2]
    kept = []
    for grid in grids:
        width, height = grid.right - grid.left, grid.bottom - grid.top
        if height < GRID_MIN_LINES * line or width < 3 * line:
            continue
        area = width * height
        covered = any((min(x1, grid.right) - max(x0, grid.left)) * (min(y1, grid.bottom) - max(y0, grid.top)) >= .6 * area
                      for x0, y0, x1, y1 in boxes if x1 > grid.left and x0 < grid.right and y1 > grid.top and y0 < grid.bottom)
        if not covered and _holds_text(grid, boxes, image):
            kept.append(grid)
    return kept


def _holds_text(grid, boxes, image):
    """글자가 칸에 고루 들어야 표다. 그래프 틀과 머리선이 만든 격자는 칸 대부분이 비거나 한 칸에 쪽 전체가 몰린다.

    표시만 든 칸(○ ● ■)은 글자 상자가 없다. 상자로 모자라면 칸의 글자 픽셀까지 센다.
    """
    counts = {}
    for x0, y0, x1, y1 in boxes:
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if grid.left <= x <= grid.right and grid.top <= y <= grid.bottom:
            cell = next((c for c in grid.cells if c.left <= x <= c.right and c.top <= y <= c.bottom), None)
            counts[cell] = counts.get(cell, 0) + 1
    total = sum(counts.values())
    if len(counts) < MIN_FILLED_CELLS * len(grid.cells):
        marked = sum(cell not in counts and ink_mask(image[int(cell.top) + 2:int(cell.bottom) - 1, int(cell.left) + 2:int(cell.right) - 1]).any() for cell in grid.cells)
        if len(counts) + marked < MIN_INKED_CELLS * len(grid.cells):
            return False
    return total < CROWD_MIN_BOXES or max(counts.values()) <= MAX_CELL_SHARE * total


def _spread_over_columns(cell, edges, boxes):
    """병합 칸의 글자 상자가 아래 열마다 하나씩 놓였는가(_one_each, 비어도 되는 열은 없다)."""
    columns = range(cell.column, cell.column + cell.column_span)
    inside = [box for box in boxes if cell.left <= (box[0] + box[2]) / 2 <= cell.right and cell.top <= (box[1] + box[3]) / 2 <= cell.bottom]
    return all(column in edges for column in columns) and _one_each([(box[0], box[2]) for box in inside], [edges[column] for column in columns])


def _open_spread_cells(grid, boxes):
    """머리글에서 세로선이 끊긴 표를 고친다. 넓은 병합 칸의 글자가 열마다 하나씩 놓이면 병합이 아니라 각 열의 칸이다.

    나눈 칸은 원래 칸의 ㄱ자 묶음 번호를 이어받는다(나눈 자리에도 묶음의 다른 조각과의 사이에도 표 선이 없다)."""
    edges = {}
    for cell in grid.cells:
        if cell.column_span == 1:
            left, right = edges.get(cell.column, (cell.left, cell.right))
            edges[cell.column] = (min(left, cell.left), max(right, cell.right))
    cells = []
    for cell in grid.cells:
        if cell.column_span >= SPREAD_MIN_COLUMNS and cell.row_span == 1 and _spread_over_columns(cell, edges, boxes):
            cells.extend(replace(cell, column=column, column_span=1, left=edges[column][0], right=edges[column][1])
                         for column in range(cell.column, cell.column + cell.column_span))
        else:
            cells.append(cell)
    return replace(grid, cells=tuple(sorted(cells, key=lambda cell: (cell.row, cell.column))))


def _is_stroke(column, boxes, solid=False, image=None, table=None):
    """세로 선분 대부분이 글자 상자 안쪽에 있으면 글자 획이다. 여러 줄을 곧게 가로지르면 표 선이다.

    눈금선이 옅으면 위치 찾기가 옆 칸까지 한 상자로 묶어 표 선이 상자 안을 지난다. solid는 선분의 밝기가 고른가다.
    상자는 첫 글자나 끝 글자의 획에서 끝나기도 한다(엑셀 표 '미리'의 'ㅣ'가 열 경계가 되어 12행 6열이 됐다). 상자 가장자리
    1px에 걸친 선분은 그 상자 하나가 거의 다 덮고 상자 안 다른 글자보다 위아래로 더 뻗지 않을 때만 획이다(image가 있을 때).
    상자 끝에 놓인 표 선은 칸 높이를 다 달려 글자보다 길고, 여러 행에 걸친 표 선은 상자 하나로 덮이지 않는다.
    """
    left, right, top, bottom = column
    length = bottom - top + 1
    x0, y0, x1, y1 = (_box_table(boxes) if table is None else table).T   # 상자마다 돌던 계산을 배열로 한 번에 한다
    overlap = np.maximum(0, np.minimum(bottom + 1, y1) - np.maximum(top, y0))
    near = overlap > 0
    around = near & (x0 < left) & (right < x1)
    heights = y1 - y0
    inside = sum(overlap[around].tolist())
    tallest = max(heights[around].tolist(), default=0)
    edge = False
    if image is not None:
        for index in np.flatnonzero(near & ~around & (x0 - 1 <= left) & (right <= x1) & (overlap >= .9 * length)).tolist():
            if _within_text(column, boxes[index], image):
                edge = True
                tallest = max(tallest, heights[index])
    return (inside >= .9 * length or edge) and not (solid and length >= STROKE_LINES * tallest
                                                    and (image is None or _unbroken(image, column)))


def _unbroken(image, column):
    """세로 선분이 글자 줄 사이에서도 끊기지 않는가. 진짜 표 선은 줄 사이 빈 행에서도 이어지고, 행마다 같은 x에 선
    낱말 끝 세로획('유역계획과'의 'ㅏ')은 3px 틈 잇기로 한 선분이 되어도 줄 사이에서 2행 넘게 끊긴다(2026-11-09)."""
    left, right, top, bottom = column
    values = _gray(image[top:bottom + 1, left:right + 1]).mean(axis=1)
    off = np.abs(values - median(values)) > EVEN_RANGE
    run = longest = 0
    for flag in off.tolist():
        run = run + 1 if flag else 0
        longest = max(longest, run)
    return longest <= MAX_BREAK


def _box_table(boxes):
    """상자 목록을 (개수, 4) float64 배열로. 정수 좌표는 float64에서도 정확해 상자마다 계산하던 것과 같은 값이 나온다."""
    return np.asarray(boxes, dtype=np.float64).reshape(-1, 4)


def _within_text(column, box, image):
    """세로 선분이 상자 안 다른 글자의 위아래 끝을 EDGE_STROKE_REACH보다 넘지 않는가. 가로로 꽉 찬 행(표 가로선)은 글자로 치지 않는다."""
    left, right, top, bottom = column
    x0, y0, x1, y1 = (max(0, value) for value in box)
    ink = ink_mask(image[y0:y1, x0:x1])
    ink[:, max(0, left - 1 - x0):max(0, right + 2 - x0)] = False
    ink[ink.mean(axis=1) > .8] = False
    rows = np.flatnonzero(ink.any(axis=1))
    return rows.size > 0 and max(y0 + int(rows[0]) - top, bottom - y0 - int(rows[-1])) <= EDGE_STROKE_REACH


def _in_text_row(line, boxes, table=None):
    """가로 선분이 글자 상자의 위아래 안쪽을 지나면 글자 획이다. 한글 가로획은 한 행에 나란히 놓여 표 선처럼 길게 이어진다."""
    top, bottom, left, right = line
    x0, y0, x1, y1 = (_box_table(boxes) if table is None else table).T
    reach = STROKE_EDGE * (y1 - y0)
    across = (y0 + reach < top) & (bottom < y1 - reach)
    inside = sum(np.maximum(0, np.minimum(right + 1, x1[across]) - np.maximum(left, x0[across])).tolist())
    return inside >= STROKE_SHARE * (right - left + 1)


def _to_area_edge(grid, margin, vertical):
    """표 왼쪽이 고른 영역 끝 바로 옆에서 선 없이 끝나면 첫 열을 영역 끝까지 넓힌다. 엑셀 행 머리글의 구분선은 왼쪽으로 갈수록 옅어져 끝까지 잡히지 않는다.

    왼쪽에 세로선이 있으면 넓히지 않는다. 표 선이 크롭에 들어가 '|'로 읽힌다."""
    closed = any(abs((left + right) / 2 - grid.left) <= CLUSTER_GAP for left, right, _, _ in vertical)
    if not margin or closed or not 0 < grid.left - margin <= EDGE_REACH:
        return grid
    return replace(grid, left=margin, cells=tuple(replace(cell, left=margin) if cell.column == 0 else cell for cell in grid.cells))


def _clear_top(grid, boxes, horizontal, margin):
    """선 없이 세로선 끝으로 정한 표 위 끝이 글자 상자를 가로지르면 그 글자 위까지 올린다. 위 끝에 가로선이 있으면 그대로다.

    엑셀 열 머리글의 구분선은 위로 갈수록 옅어져 머리글 띠 중간부터 잡힌다. 위 끝이 머리글 글자를 가로질러 글자 아랫부분만
    든 얇은 빈 행이 생겼고, 그 칸의 조각이 '−', '±'로 읽혔다(2026-11-09). 행 머리글 쪽은 _to_area_edge가 맡는다.
    """
    width = grid.right - grid.left
    if grid.top - margin <= JOIN_TOLERANCE or any(
            abs((top + bottom) / 2 - grid.top) <= CLUSTER_GAP and min(right, grid.right) - max(left, grid.left) >= .5 * width
            for top, bottom, left, right in horizontal):
        return grid   # 고른 영역 끝까지 이어진 세로선은 영역이 표를 자른 것이다. 거기 걸친 상자는 끝에서 잘린 줄이다
    crossing = [y0 for x0, y0, x1, y1 in boxes
                if y0 < grid.top < y1 and grid.left <= (x0 + x1) / 2 <= grid.right and y1 - grid.top >= CROSS_SHARE * (y1 - y0)]
    if not crossing:
        return grid
    top = max(margin, min(crossing) - 1)
    return replace(grid, top=top, cells=tuple(replace(cell, top=top) if cell.row == 0 else cell for cell in grid.cells))


def _with_outer_labels(grid, boxes, margin):
    """표 왼쪽 선 바깥에 행마다 짧은 글자가 하나씩 있으면 첫 열로 넣는다. 엑셀 행 번호가 표 뒤로 밀렸다.

    긴 글자는 넣지 않는다. 2단 문서의 왼쪽 단 글자가 오른쪽 단 표에 끌려 들어왔다."""
    rows = {}
    for cell in grid.cells:
        if cell.row_span == 1:
            rows.setdefault(cell.row, (cell.top, cell.bottom))
    labels = [box for box in boxes if box[2] <= grid.left + JOIN_TOLERANCE and grid.left - box[2] <= EDGE_REACH
              and box[2] - box[0] <= LABEL_WIDTH * (box[3] - box[1])]
    labelled = {row for x0, y0, x1, y1 in labels for row, (top, bottom) in rows.items() if top <= (y0 + y1) / 2 <= bottom}
    if len(labelled) < MIN_LABELLED * grid.rows:
        return grid
    left = max(margin, min(box[0] for box in labels) - JOIN_TOLERANCE)
    moved = [replace(cell, column=cell.column + 1) for cell in grid.cells]
    added = [GridCell(row, 0, 1, 1, left, top, grid.left, bottom) for row, (top, bottom) in rows.items()]
    return replace(grid, columns=grid.columns + 1, left=left, cells=tuple(sorted(moved + added, key=lambda cell: (cell.row, cell.column))))


def grid_gray(image):
    """표 선을 찾을 회색 그림(grid_lines에 미리 만들어 넘길 수 있다). 그림 크기의 float32 사본을 잠깐 만든다."""
    return _gray(image)


def grid_lines(image, gray=None):
    """글자 상자와 상관없는 표 선 후보. (가로선 후보, 그중 밝기가 고른 선, 세로선 후보 [(왼쪽, 오른쪽, 위, 아래, 고른가)]). 너무 작으면 None.

    위치 찾기 모델이 도는 동안 미리 잴 수 있게 find_grids에서 떼어 냈다(2026-11-09). 상자로 거르기 전의 후보를 모두 재지만
    find_grids가 같은 순서로 거르므로 결과는 한꺼번에 잴 때와 같다. gray는 같은 image의 grid_gray 결과다(없으면 여기서 만든다).
    """
    if min(image.shape[:2]) < 2 * max(RIDGE_REACHES) + 1:
        return None
    gray = _gray(image) if gray is None else gray
    across = _without_text_rows(gray, _lines(gray, MIN_H_LENGTH))
    even = {line for line in across if _even(gray[line[0]:line[1] + 1, line[2]:line[3] + 1].mean(axis=0))}
    down = [(left, right, top, bottom, _even(gray[top:bottom + 1, left:right + 1].mean(axis=1)))
            for left, right, top, bottom in _lines(gray.T, MIN_V_LENGTH)]
    return across, even, down


def find_grids(image, boxes, margin=0, lines=None):
    """RGB 이미지에서 표 격자 목록. 좌표는 이미지 픽셀이고, 표 선이 없으면 빈 목록이다.

    boxes는 위치 찾기 상자, margin은 이미지 둘레에 두른 여백이다. 영역을 표 중간에서 잘라 고른 세로선은 고른 영역의 끝에서 끝난다
    (여백까지 이어 그린 선도 그 끝에서 자른다). lines는 같은 image로 미리 잰 grid_lines 결과다(없으면 여기서 잰다).
    """
    found = grid_lines(image) if lines is None else lines
    if found is None:
        return []
    across, even_across, down = found
    table = _box_table(boxes)
    horizontal = [line for line in across if not _in_text_row(line, boxes, table)]
    solid = {line for line in horizontal if line in even_across}
    if len(horizontal) < 2:
        return []
    area = (margin, image.shape[0] - 1 - margin)
    vertical = []
    for left, right, top, bottom, even in down:
        if not _is_stroke((left, right, top, bottom), boxes, even, image, table):
            vertical.append((left, right, max(top, area[0]), min(bottom, area[1])))
            if even:
                solid.add(vertical[-1])
    grids = []
    for lines, columns in _groups(horizontal, vertical, area, solid):
        grid = _grid(lines, columns, boxes)
        if grid is not None:
            grids.append(grid)
    kept = []
    for grid in _keep_real(grids, boxes, image):
        grid = _clear_top(grid, boxes, horizontal, margin)
        # 새로 받는 ㄱ자 꼴 판정은 _grid가 만든 칸 나눔 그대로(위 끝만 올린 격자) 본다. _open_spread_cells가 칸을 나누면 조각이 달라진다
        new_shape = _new_open_shape(grid)
        if new_shape and (_sparse(grid, boxes) or _lost_line(grid, boxes)):
            continue
        kept.append((_to_area_edge(_open_spread_cells(grid, boxes), margin, vertical), new_shape))
    found = [grid for grid, new_shape in kept if not (new_shape and _holds_grid(grid, [other for other, _ in kept]))]
    return sorted((_with_outer_labels(grid, boxes, margin) for grid in found), key=lambda grid: grid.top)


def _holds_grid(grid, grids):
    """grid 안에 다른 격자가 들었는가. 머리글 꼴이 아닌 ㄱ자 묶음이 든 격자는 안에 다른 격자가 있으면 받지 않는다.

    layout.build_blocks는 상자를 먼저 만난(위 끝이 위인) 격자에 넣으므로, 새로 받은 바깥 격자가 칸 안의 통계표 머리글·결재란을
    한 칸으로 뭉갰다(Codex 검토, 2026-11-28). 예전에는 바깥 격자를 버려 안쪽 격자가 쓰였다. 직사각형 칸이나 머리글 꼴만 든 바깥
    격자는 예전에도 받았고 같은 일이 있지만(안쪽 표가 바깥 한 칸에 든다) 이번에 바꾸지 않는다.
    """
    return any(other is not grid and grid.left - CLUSTER_GAP <= other.left and other.right <= grid.right + CLUSTER_GAP
               and grid.top - CLUSTER_GAP <= other.top and other.bottom <= grid.bottom + CLUSTER_GAP for other in grids)


def free_rules(image, boxes, grids, margin=0, lines=None):
    """격자에 쓰이지 않은 긴 세로선 [(x 가운데, 위, 아래)]. 좌표는 image 픽셀이고 위·아래는 고른 영역 안으로 자른다. 위아래는
    상자(y, y + h)처럼 반열림이다: 아래는 선의 마지막 행 다음 행이다(길이 = 아래 − 위).

    밝기가 고르고(grid_lines의 '고른가') 글자 획이 아니며(_is_stroke, find_grids와 같은 판정) 글자 상자 높이 중앙값의 STROKE_LINES배
    이상 달리는 세로선 가운데, 격자 폭 안에서 격자 높이와 제 길이의 RULE_GRID_SHARE 넘게 겹치지 않는 것이다. 시험지·관보는 두 단 사이에
    세로선을 긋는다. 상자가 수식·선지 조각뿐인 2단 쪽은 빈 띠로는 단을 가를 수 없어 layout이 이 선을 2단의 증거로 쓴다(2026-11-28).
    boxes·grids·margin·lines는 find_grids에 넘긴 것과 그 결과다(lines가 없으면 여기서 잰다). 격자는 바꾸지 않는다.
    """
    found = grid_lines(image) if lines is None else lines
    if found is None or not boxes:
        return []
    table = _box_table(boxes)
    reach = STROKE_LINES * float(np.median(table[:, 3] - table[:, 1]))
    area = (margin, image.shape[0] - 1 - margin)
    rules = []
    for left, right, top, bottom, even in found[2]:
        start, end = max(top, area[0]), min(bottom, area[1])
        if not even or end - start + 1 < reach:
            continue
        middle = (left + right) / 2
        if any(grid.left - CLUSTER_GAP <= middle <= grid.right + CLUSTER_GAP
               and min(end, grid.bottom) - max(start, grid.top) > RULE_GRID_SHARE * (end - start) for grid in grids):
            continue
        if (middle, start, end + 1) not in rules and not _is_stroke((left, right, top, bottom), boxes, even, image, table):
            rules.append((middle, start, end + 1))   # 한 선의 능선과 양옆 밝기 계단이 같은 자리로 좁혀져 겹쳐 나온다
    return rules


def fit_boxes(image, boxes, grids, factor=1):
    """표 안의 글자 상자를 칸 안쪽으로 맞춘다. 칸을 가로지른 상자는 칸별로 나누고, 표 선이 든 쪽은 잘라낸다.

    표 선이 크롭에 들어가면 모델이 '|', '1', 'I'로 읽는다. 글자 없는 조각은 버리고 표 밖 상자는 그대로 둔다.
    factor는 image가 격자를 찾은 이미지의 몇 배인지다(격자 좌표는 이미 image 좌표다).
    """
    out = []
    for box in boxes:
        x0, y0, x1, y1 = box
        center_x, center_y = (x0 + x1) / 2, (y0 + y1) / 2
        grid = next((g for g in grids if g.left <= center_x <= g.right and g.top <= center_y <= g.bottom), None)
        if grid is None:
            out.append(box)
            continue
        parts = []
        inset = factor - 1   # 2배 이미지는 표 선이 옆 픽셀로 번져 있다
        for cell in grid.cells:
            left, top = int(max(x0, cell.left + inset)), int(max(y0, cell.top + inset))
            right, bottom = int(min(x1, cell.right - inset)), int(min(y1, cell.bottom - inset))
            if (right - left >= 3 and bottom - top >= max(4 * factor, MIN_PART_HEIGHT * (y1 - y0))
                    and ink_mask(image[top:bottom, left:right]).any()):
                parts.append((left, top, right, bottom))
        out.extend(parts or [box])
    return out
